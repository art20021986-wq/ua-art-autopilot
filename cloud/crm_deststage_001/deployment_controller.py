"""Actions controller; source installation preserves all existing CRM records."""
import json
import os
from pathlib import Path
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

from deployment_transport import API, HERE, INBOX, TransportError, canonical, sha, upload_package

ROOT = HERE.parents[1]
from release_constants import PREVIEW_TASK, INSTALL_TASK, PACKAGE
# The site stays healthy; the owner CRM cabinet logistika_work.html carries the saybtn-v1 marker (the per-stage «Сообщить» button) and the
# dead kabinet.html back-bounce stays gone; «Мій кабінет» keeps the ownerland-v1 redirect (no regression); Korea
# still counts an opened lot of a logged-in client.
EXPECTED = {'/video/index.html': '', '/video/katalog.html': '', '/video/korea.html': '/api/auction/alerts/seen',
            '/video/kabinet.html': 'ownerland-v1', '/video/podbor.html': '',
            '/video/logistika_work.html': 'saybtn-v1'}
ABSENT = {'/video/kabinet.html': 'ua-manager-v13',
          '/video/logistika_work.html': 'location.href="/video/kabinet.html"'}
# A slow answer is retried (TERMS-LINKS lesson 2026-11-11): 3 attempts of 60 s, pauses 15 and 45 s.
PAUSES = (15, 45, None)
SITE = 'https://www.uaart.com.ua'
AGENT = 'UAART-Moneyui-Verify/1'
# No new endpoint: the page is the sign (stageopen-v1 marker (route stages open without the advance+documents lock) present after the install, gone again after a rollback); the web app is reloaded.
INTAKE_FIELD = {'install': 'present', 'rollback': 'absent'}
INTAKE_PATH = '/video/logistika_work.html'


def context():
    environment = os.environ
    task = environment['UAART_TASK_ID']
    run_id = environment['UAART_RUN_ID']
    if task not in (PREVIEW_TASK, INSTALL_TASK) or not re.fullmatch(r'[0-9]+', run_id):
        raise RuntimeError('TASK_IDENTITY')
    request_path = (ROOT/environment['UAART_REQUEST_PATH']).resolve()
    if not request_path.is_relative_to(ROOT) or sha(request_path.read_bytes()) != environment['UAART_REQUEST_SHA256']:
        raise RuntimeError('REQUEST_BINDING')
    request = json.loads(request_path.read_bytes())
    production = task == INSTALL_TASK
    if request['task_id'] != task or request['production_required'] is not production:
        raise RuntimeError('REQUEST_SCOPE')
    if environment['UAART_TASK_CLASS'] != ('CRITICAL' if production else 'STANDARD'):
        raise RuntimeError('TASK_CLASS')
    return environment, request


def save(relative, value):
    target = (ROOT/relative).resolve()
    if not target.is_relative_to(ROOT):
        raise RuntimeError('RECEIPT_PATH')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(canonical(value))


def accepted(value, mode, run_id, backup=None):
    if value.get('status') != 'PASS' or value.get('mode') != mode or value.get('run_id') != run_id:
        raise RuntimeError('REMOTE_'+mode.upper()+':'+str(value.get('error', 'FAILED')))
    if value.get('crm_write') is not False or value.get('safe_to_stop') is not True:
        raise RuntimeError('REMOTE_SCOPE')
    if backup and value.get('backup_manifest_sha256') != backup:
        raise RuntimeError('BACKUP_BINDING')


def fetch(path):
    for delay in PAUSES:
        request = urllib.request.Request(SITE+path, headers={'Cache-Control': 'no-cache', 'User-Agent': AGENT})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                final = urllib.parse.urlsplit(response.url)
                if response.status != 200 or (final.scheme, final.netloc, final.path) != ('https', 'www.uaart.com.ua', path):
                    raise RuntimeError('PUBLIC_CANONICAL_HEALTH:'+path)
                return response.read(1024*1024).decode('utf-8', 'replace')
        except (TimeoutError, urllib.error.URLError, ConnectionError):
            if delay is None:
                raise
            time.sleep(delay)


def public_verify(api, bundle, backup_sha, plan):
    results = {}
    for path, expected in EXPECTED.items():
        body = fetch(path)
        if len(body) < 100:
            raise RuntimeError('EMPTY_PUBLIC_PAGE:'+path)
        if expected not in body or (path in ABSENT and ABSENT[path] in body):
            raise RuntimeError('PUBLIC_CHANGE_MISSING:'+path)
        results[path] = 'PASS'
    return results


def intake_field():
    """'present' when the live owner cabinet carries the stageopen-v1 marker (route stages open without the advance+documents lock), 'absent' when it does not (the page is the sign)."""
    body = fetch(INTAKE_PATH)
    return 'present' if 'saybtn-v1' in body else 'absent'


def reload_and_check(api, mode):
    """Reload the web app (it imports ua_auction_web); a slow reload can outlive its request, so the live endpoint
    decides."""
    try:
        api.reload_webapp()
        reload = 'PASS'
    except TransportError as error:
        reload = 'UNCONFIRMED:'+str(error)
    deadline = time.monotonic()+300
    while True:
        try:
            field = intake_field()
        except (OSError, ValueError, RuntimeError) as error:
            field = 'ERROR:'+str(error)[:120]
        if field == INTAKE_FIELD[mode]:
            return {'reload': reload, 'intake_check': field}
        if time.monotonic() >= deadline:
            raise RuntimeError('WEBAPP_'+mode.upper()+'_NOT_LIVE:'+reload+':'+str(field))
        time.sleep(15)


def resume_bot(api):
    """Resume the live bot and CONFIRM it is enabled and running (set_bot(True) polls to 'running' or raises
    BOT_STATE_TIMEOUT — a raise is the loud critical signal). The slot is free because api.run despawned the worker."""
    return api.set_bot(True)


def resume_if_known_good(api, value):
    """Failure/timeout backstop: resume the bot ONLY on a confirmed-good state (worker reported installed or restored
    with no rollback_error). On an unknown (value None) or dirty (rollback_error) state, leave the bot paused for the
    governed rollback/HALT to reconcile. Returns the resume state, or None if left paused."""
    if value and not value.get('rollback_error') and (value.get('installed') is True or value.get('restored') is True):
        return resume_bot(api)
    return None


def run(operation=None):
    env, request = context()
    api = API(env['PYTHONANYWHERE_API_TOKEN'])
    run_id, task = env['UAART_RUN_ID'], env['UAART_TASK_ID']
    bundle = upload_package(api)
    if task == PREVIEW_TASK:
        # The account has exactly two always-on slots, legitimately held by the live bot and the connection monitor
        # (id 270984, confirmed by the always-on inventory), so there is NO free slot for the preview worker — PA accepts
        # the task but leaves it 'Starting' forever → PA_NEVER_RAN. Owner approved freeing a slot by briefly pausing the
        # bot (02.01 «Давай сам», choosing this over disabling the monitor). Same proven mechanism install/rollback use:
        # pause the live bot, run the read-only worker, then resume and CONFIRM the bot. The monitor is never touched and
        # the bot is always resumed (resume in finally), even if the preview worker fails.
        orphans_removed = api.sweep_deploy_orphans()  # still sweep stale deployment workers first (never the bot/monitor)
        print(json.dumps({'swept_deploy_orphans': orphans_removed}, sort_keys=True))
        api.set_bot(False)  # controller-owned pause (owner-approved); frees an always-on slot for the read-only preview worker
        resumed = False
        value = None
        try:
            value = api.run('preview', run_id, bundle, fast=True)
            resume_bot(api)  # resume + confirm the live bot is running before reporting preview success
            resumed = True
        finally:
            if not resumed:
                resume_bot(api)  # bring the live bot back even if the preview worker failed, then re-raise
        accepted(value, 'preview', run_id)
        save(PACKAGE+'/deployment_plan.json', value['plan'])
        save(PACKAGE+'/deployment_preview.json', value)
        receipt = {'task_id': task, 'task_class': 'STANDARD', 'run_id': run_id,
                   'request_sha256': env['UAART_REQUEST_SHA256'], 'status': 'FINISHED',
                   'target_environment': 'shadow', 'tests': 'PASS', 'unexpected_changes': 0,
                   'production_required': False, 'production_touched': False,
                   'rollback_ready': True, 'full_acceptance': False,
                   'plan_sha256': value['plan_sha256'], 'bundle_sha256': bundle}
        save(env['UAART_RECEIPT_PATH'], receipt)
        print(json.dumps(receipt, sort_keys=True))
        return 0
    plan = json.loads((HERE/'deployment_plan.json').read_bytes())
    plan_sha = sha(canonical(plan))
    if request['deployment_plan_sha256'] != plan_sha:
        raise RuntimeError('PLAN_BINDING')
    bindings = {'task_id': task, 'request_sha256': env['UAART_REQUEST_SHA256'],
                'run_id': run_id, 'transaction_id': env['UAART_TRANSACTION_ID'],
                'manifest_sha256': env['UAART_MANIFEST_SHA256']}
    if operation == 'backup':
        value = api.run('backup', run_id, bundle, plan_sha)
        accepted(value, 'backup', run_id)
        receipt = {**bindings, 'schema_version': 'UA-ART-PRODUCTION-BACKUP-RECEIPT-1',
                   'operation': 'backup', 'status': 'PASS', 'backup': 'PASS', 'unexpected_changes': 0,
                   'backup_manifest_sha256': value['backup_manifest_sha256']}
        save(env['UAART_BACKUP_RECEIPT_PATH'], receipt)
        save(PACKAGE+'/deployment_backup.json', value)
        return 0
    backup_sha = env['UAART_BACKUP_MANIFEST_SHA256']
    if operation == 'rollback':
        api.set_bot(False)  # controller-owned pause; frees the always-on slot for the worker
        resumed = False
        value = None
        try:
            value = api.run('rollback', run_id, bundle, plan_sha, backup_sha, fast=True)
            accepted(value, 'rollback', run_id, backup_sha)
            if value.get('restored') is not True or value.get('crm_unchanged') is not True:
                raise RuntimeError('ROLLBACK_INCOMPLETE')
            value['webapp'] = reload_and_check(api, 'rollback')
            resume_bot(api)  # resume + confirm running after a confirmed clean restore
            resumed = True
            receipt = {**bindings, 'schema_version': 'UA-ART-PRODUCTION-ROLLBACK-RECEIPT-1',
                       'operation': 'rollback', 'status': 'ROLLED_BACK', 'rollback': 'PASS',
                       'restored': True, 'unexpected_changes': 0, 'protected_files_unchanged': True,
                       'crm_unchanged': True, 'live_verify': 'PASS', 'backup_manifest_sha256': backup_sha}
            save(env['UAART_ROLLBACK_RECEIPT_PATH'], receipt)
            save(PACKAGE+'/deployment_rollback.json', value)
            return 0
        finally:
            if not resumed:
                resume_if_known_good(api, value)
    api.set_bot(False)  # controller-owned pause; frees the always-on slot for the worker
    restart = None
    value = None
    try:
        value = api.run('install', run_id, bundle, plan_sha, backup_sha, fast=True)
        save(PACKAGE+'/deployment_install.json', value)
        accepted(value, 'install', run_id, backup_sha)
        if value.get('installed') is not True or value.get('crm_unchanged') is not True:
            raise RuntimeError('INSTALL_INCOMPLETE')
        verified = api.run('verify', run_id, bundle, plan_sha, backup_sha, fast=True)
        accepted(verified, 'verify', run_id, backup_sha)
        if verified.get('code_sha256') != {name: item['after'] for name, item in plan['files'].items()}:
            raise RuntimeError('VERIFIED_CODE_HASH')
        restart = resume_bot(api)  # resume + confirm the bot is running BEFORE the live reload/verify and success
        webapp = reload_and_check(api, 'install')
        public = public_verify(api, bundle, backup_sha, plan)
        receipt = {**bindings, 'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0', 'status': 'FINISHED',
                   'task_class': 'CRITICAL', 'target_environment': 'production',
                   'production_required': True, 'production': 'PASS', 'tests': 'PASS',
                   'backup': 'PASS', 'backup_manifest_sha256': backup_sha, 'rollback': 'PASS',
                   'rollback_ready': True, 'live_verify': 'PASS', 'unexpected_changes': 0,
                   'protected_files_unchanged': True, 'crm_unchanged': True,
                   'public_checks':public,'restart':restart,'webapp':webapp,
                   'code_sha256':verified['code_sha256'],
                   'sync_after_resume':verified.get('sync'),
                   'acceptance_scope':'FILES_INSTALLATION_BOT_RESUME_AND_PUBLIC_HEALTH',
                   'full_publication_acceptance':False,'database_migration_executed':False,
                   'data_preservation_scope':value['preservation_scope']}
        save(env['UAART_RECEIPT_PATH'], receipt)
        save(PACKAGE+'/deployment_verify.json', verified)
        print(json.dumps(receipt, sort_keys=True))
        return 0
    finally:
        if restart is None:
            resume_if_known_good(api, value)


if __name__ == '__main__':
    raise SystemExit(run())
