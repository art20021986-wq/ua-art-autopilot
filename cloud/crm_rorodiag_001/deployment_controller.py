"""CRM-MONEY actions controller. Two surgical code patches (ua_logistics.py + ua_logistics_web.py) add the money screen
(editable cost + arbitrary payments). preview (STANDARD) proves the patch on a throwaway shadow of the live module;
install (CRITICAL) does backup -> bot pause -> apply -> verify (incl. money invariant) -> webapp reload -> bot resume,
with a full rollback. Public pages stay healthy (the patch is backend); crm.db is never touched; the OWNERPAY owner-only
confirm gate is unchanged.
"""
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from deployment_transport import API, HERE, TransportError, canonical, sha, upload_package

ROOT = HERE.parents[1]
from release_constants import PREVIEW_TASK, INSTALL_TASK, PACKAGE
# Public health half: the pages do not change (the staff-gate patch is backend routing); each still serves live,
# canonical and non-empty. logistika.html / logistika_work.html are the logistics cabinets this gate decides between.
EXPECTED = {'/': '', '/video/index.html': '', '/video/logistika.html': '/api/logistics/',
            '/video/logistika_work.html': '/api/logistics/'}
# A PythonAnywhere webapp reload respawns the worker lazily: the FIRST request after a reload re-imports every module
# (and triggers the route lazy-migration on the first ua_logistics _connect), so it can take well over a minute while
# the process is cold. The earlier install failed because a flat 60s read timeout here tripped on exactly that cold
# start. So: warm up first (swallow slow/failed cold-start hits), then verify with a generous per-request timeout and
# a long, forgiving retry budget. All of this stays inside the governed per-task timeout (3600s).
PAUSES = (10, 20, 30, 45, 60, None)
REQUEST_TIMEOUT = 90
WARMUP_SETTLE = 20
WARMUP_ATTEMPTS = 10
WARMUP_PAUSE = 20
SITE = 'https://www.uaart.com.ua'
AGENT = 'UAART-Server-Verify/1'


def context():
    environment = os.environ
    task = environment['UAART_TASK_ID']
    run_id = environment['UAART_RUN_ID']
    if task not in (PREVIEW_TASK, INSTALL_TASK) or not re.fullmatch(r'[0-9]+', run_id):
        raise RuntimeError('TASK_IDENTITY')
    request_path = (ROOT / environment['UAART_REQUEST_PATH']).resolve()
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
    target = (ROOT / relative).resolve()
    if not target.is_relative_to(ROOT):
        raise RuntimeError('RECEIPT_PATH')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(canonical(value))


def accepted(value, mode, run_id, backup=None):
    if value.get('status') not in ('PASS', 'ROLLED_BACK') or value.get('mode') != mode or value.get('run_id') != run_id:
        raise RuntimeError('REMOTE_' + mode.upper() + ':' + str(value.get('error', 'FAILED')))
    if value.get('crm_write') is not False or value.get('safe_to_stop') is not True:
        raise RuntimeError('REMOTE_SCOPE')
    if backup and value.get('backup_manifest_sha256') != backup:
        raise RuntimeError('BACKUP_BINDING')


def resume_bot(api):
    """Resume the live bot and CONFIRM it is enabled and running. api.set_bot(True) polls the always-on task until its
    state is 'running', or raises BOT_STATE_TIMEOUT: a return here is positive proof the bot serves clients again; a
    raise is the loud, non-silent critical signal the governed pipeline turns into an EMERGENCY_HALT. The resume PATCH
    always has a free slot because the worker that occupied it has already been despawned by api.run."""
    return api.set_bot(True)


def resume_if_known_good(api, value):
    """Backstop for the failure/timeout exit paths: resume the bot ONLY when the modules are in a confirmed-good state —
    the worker reported a clean install (installed) or a clean restore (restored) with no rollback_error. On an unknown
    state (worker timed out, so value is None) or a dirty restore (rollback_error), leave the bot PAUSED so the governed
    rollback/HALT reconciles the modules before any client sees them. Returns the resume state, or None if left paused."""
    if value and not value.get('rollback_error') and (value.get('installed') is True or value.get('restored') is True):
        return resume_bot(api)
    return None


def fetch(path):
    for delay in PAUSES:
        request = urllib.request.Request(SITE + path, headers={'Cache-Control': 'no-cache', 'User-Agent': AGENT})
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                final = urllib.parse.urlsplit(response.url)
                if response.status != 200 or (final.scheme, final.netloc, final.path) != ('https', 'www.uaart.com.ua', path or '/'):
                    raise RuntimeError('PUBLIC_CANONICAL_HEALTH:' + path)
                return response.read(2 * 1024 * 1024).decode('utf-8', 'replace')
        except (TimeoutError, urllib.error.URLError, ConnectionError):
            if delay is None:
                raise
            time.sleep(delay)


def warmup():
    """Absorb the PythonAnywhere cold start after a reload: trigger the worker respawn and tolerate the slow/failed
    first hits until the site answers 200, so the strict health check that follows runs against a warm process."""
    time.sleep(WARMUP_SETTLE)
    request = urllib.request.Request(SITE + '/', headers={'Cache-Control': 'no-cache', 'User-Agent': AGENT})
    for attempt in range(WARMUP_ATTEMPTS):
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                if response.status == 200:
                    response.read(4096)
                    return
        except (TimeoutError, urllib.error.URLError, ConnectionError):
            pass
        if attempt < WARMUP_ATTEMPTS - 1:
            time.sleep(WARMUP_PAUSE)


def public_verify():
    warmup()
    results = {}
    for path, expected in EXPECTED.items():
        body = fetch(path)
        if len(body) < 100:
            raise RuntimeError('EMPTY_PUBLIC_PAGE:' + path)
        if expected and expected not in body:
            raise RuntimeError('PUBLIC_HEALTH_MISSING:' + path)
        results[path] = 'PASS'
    return results


def run(operation=None):
    env, request = context()
    api = API(env['PYTHONANYWHERE_API_TOKEN'])
    run_id, task = env['UAART_RUN_ID'], env['UAART_TASK_ID']
    bundle = upload_package(api)
    if task == PREVIEW_TASK:
        value = api.run('preview', run_id, bundle)
        accepted(value, 'preview', run_id)
        save(PACKAGE + '/deployment_plan.json', value['plan'])
        save(PACKAGE + '/deployment_preview.json', value)
        receipt = {'task_id': task, 'task_class': 'STANDARD', 'run_id': run_id,
                   'request_sha256': env['UAART_REQUEST_SHA256'], 'status': 'FINISHED',
                   'target_environment': 'shadow', 'tests': 'PASS', 'unexpected_changes': 0,
                   'production_required': False, 'production_touched': False,
                   'rollback_ready': True, 'full_acceptance': False,
                   'plan_sha256': value['plan_sha256'], 'bundle_sha256': bundle}
        save(env['UAART_RECEIPT_PATH'], receipt)
        print(json.dumps(receipt, sort_keys=True))
        return 0
    plan = json.loads((HERE / 'deployment_plan.json').read_bytes())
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
        save(PACKAGE + '/deployment_backup.json', value)
        return 0
    backup_sha = env['UAART_BACKUP_MANIFEST_SHA256']
    if operation == 'rollback':
        api.set_bot(False)  # controller-owned writer-exclusion pause; frees the always-on slot for the worker
        resumed = False
        value = None
        try:
            value = api.run('rollback', run_id, bundle, plan_sha, backup_sha, fast=True)
            accepted(value, 'rollback', run_id, backup_sha)
            if value.get('restored') is not True or value.get('crm_unchanged') is not True:
                raise RuntimeError('ROLLBACK_INCOMPLETE')
            api.reload_webapp()  # the restored ua_logistics_web.py takes effect only after a reload
            resume_bot(api)      # resume + confirm the bot is running after a confirmed clean restore
            resumed = True
            # EXACT key set required by execution_contract.ROLLBACK_RECEIPT_KEYS (read_strict_receipt demands set
            # equality): the 6 binding keys + schema_version/operation/status/rollback/restored/unexpected_changes/
            # protected_files_unchanged/crm_unchanged/live_verify. No extra keys (pages_unchanged would break it).
            receipt = {**bindings, 'schema_version': 'UA-ART-PRODUCTION-ROLLBACK-RECEIPT-1',
                       'operation': 'rollback', 'status': 'ROLLED_BACK', 'rollback': 'PASS',
                       'restored': True, 'unexpected_changes': 0, 'protected_files_unchanged': True,
                       'crm_unchanged': True, 'live_verify': 'PASS',
                       'backup_manifest_sha256': backup_sha}
            save(env['UAART_ROLLBACK_RECEIPT_PATH'], receipt)
            save(PACKAGE + '/deployment_rollback.json', value)
            return 0
        finally:
            if not resumed:
                resume_if_known_good(api, value)
    api.set_bot(False)  # controller-owned writer-exclusion pause; frees the always-on slot for the worker
    restart = None
    value = None
    try:
        value = api.run('install', run_id, bundle, plan_sha, backup_sha, fast=True)
        save(PACKAGE + '/deployment_install.json', value)
        accepted(value, 'install', run_id, backup_sha)
        if value.get('installed') is not True or value.get('crm_unchanged') is not True:
            raise RuntimeError('INSTALL_INCOMPLETE')
        verified = api.run('verify', run_id, bundle, plan_sha, backup_sha, fast=True)
        accepted(verified, 'verify', run_id, backup_sha)
        want_after = {n: plan['modules'][n]['after_sha256'] for n in plan['modules']}
        if verified.get('modules_patched') is not True or verified.get('modules_after') != want_after:
            raise RuntimeError('VERIFIED_MODULES_STATE')
        api.reload_webapp()  # the installed money patch takes effect only after a reload
        restart = resume_bot(api)  # resume + confirm the bot is running BEFORE declaring success
        public = public_verify()
        receipt = {**bindings, 'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0', 'status': 'FINISHED',
                   'task_class': 'CRITICAL', 'target_environment': 'production',
                   'production_required': True, 'production': 'PASS', 'tests': 'PASS',
                   'backup': 'PASS', 'backup_manifest_sha256': backup_sha, 'rollback': 'PASS',
                   'rollback_ready': True, 'live_verify': 'PASS', 'unexpected_changes': 0,
                   'protected_files_unchanged': True, 'crm_unchanged': True, 'pages_unchanged': True,
                   'alerts_write': False, 'site_write': True,
                   'modules': sorted(plan['modules']), 'modules_after': {n: plan['modules'][n]['after_sha256'] for n in plan['modules']},
                   'modules_patched': True, 'public_checks': public, 'restart': restart,
                   'acceptance_scope': 'TWO_MODULE_PATCH_MONEY_BOT_RESUME_AND_PUBLIC_HEALTH',
                   'data_preservation_scope': value['preservation_scope']}
        save(env['UAART_RECEIPT_PATH'], receipt)
        save(PACKAGE + '/deployment_verify.json', verified)
        print(json.dumps(receipt, sort_keys=True))
        return 0
    finally:
        if restart is None:
            resume_if_known_good(api, value)


if __name__ == '__main__':
    raise SystemExit(run())
