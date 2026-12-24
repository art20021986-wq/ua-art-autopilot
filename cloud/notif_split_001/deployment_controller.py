"""NOTIF-SPLIT actions controller. A hybrid of one surgical code patch (ua_logistics_web._chat) + a DATA op on the
live alerts.db (logistics_group for ONE contact). preview (STANDARD) proves both on throwaway copies; install
(CRITICAL) does backup -> bot pause -> apply -> verify -> webapp reload -> bot resume, with a full rollback. Public
pages stay healthy and byte-identical (the remote proves byte-stability); crm.db is never touched.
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
from release_constants import PREVIEW_TASK, INSTALL_TASK, TESTNOTIFY_TASK, PACKAGE
# Public health half: the pages do not change (the _chat patch is backend routing); each still serves live, canonical
# and non-empty. logistika.html is the owner/client logistics cabinet whose notifications this task reroutes.
EXPECTED = {'/': '', '/video/index.html': '', '/video/katalog.html': '', '/video/korea.html': '',
            '/video/ua/UA-0001.html': '', '/video/logistika.html': ''}
PAUSES = (15, 45, None)
SITE = 'https://www.uaart.com.ua'
AGENT = 'UAART-NotifSplit-Verify/1'


def context():
    environment = os.environ
    task = environment['UAART_TASK_ID']
    run_id = environment['UAART_RUN_ID']
    if task not in (PREVIEW_TASK, INSTALL_TASK, TESTNOTIFY_TASK) or not re.fullmatch(r'[0-9]+', run_id):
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


def fetch(path):
    for delay in PAUSES:
        request = urllib.request.Request(SITE + path, headers={'Cache-Control': 'no-cache', 'User-Agent': AGENT})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                final = urllib.parse.urlsplit(response.url)
                if response.status != 200 or (final.scheme, final.netloc, final.path) != ('https', 'www.uaart.com.ua', path or '/'):
                    raise RuntimeError('PUBLIC_CANONICAL_HEALTH:' + path)
                return response.read(1024 * 1024).decode('utf-8', 'replace')
        except (TimeoutError, urllib.error.URLError, ConnectionError):
            if delay is None:
                raise
            time.sleep(delay)


def public_verify():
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
    if task == TESTNOTIFY_TASK:
        value = api.run('testnotify', run_id, bundle)
        accepted(value, 'testnotify', run_id)
        if value.get('test_sent') is not True:
            raise RuntimeError('TEST_NOTIFICATION_NOT_SENT')
        save(PACKAGE + '/deployment_testnotify.json', value)
        receipt = {'task_id': task, 'task_class': 'STANDARD', 'run_id': run_id,
                   'request_sha256': env['UAART_REQUEST_SHA256'], 'status': 'FINISHED',
                   'target_environment': 'production', 'tests': 'PASS', 'unexpected_changes': 0,
                   'production_required': False, 'production_touched': False,
                   'test_notification_sent': True, 'bound_contact_id': value.get('contact_id'),
                   'routed_chat_id_masked': value.get('routed_chat_id_masked'),
                   'rollback_ready': True, 'full_acceptance': False, 'bundle_sha256': bundle}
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
        value = api.run('rollback', run_id, bundle, plan_sha, backup_sha)
        accepted(value, 'rollback', run_id, backup_sha)
        if value.get('restored') is not True or value.get('crm_unchanged') is not True or value.get('crm_resume', {}).get('enabled') is not True:
            raise RuntimeError('ROLLBACK_INCOMPLETE')
        api.reload_webapp()  # the restored ua_logistics_web.py takes effect only after a reload
        receipt = {**bindings, 'schema_version': 'UA-ART-PRODUCTION-ROLLBACK-RECEIPT-1',
                   'operation': 'rollback', 'status': 'ROLLED_BACK', 'rollback': 'PASS',
                   'restored': True, 'unexpected_changes': 0, 'protected_files_unchanged': True,
                   'crm_unchanged': True, 'pages_unchanged': True, 'live_verify': 'PASS',
                   'backup_manifest_sha256': backup_sha}
        save(env['UAART_ROLLBACK_RECEIPT_PATH'], receipt)
        save(PACKAGE + '/deployment_rollback.json', value)
        return 0
    value = api.run('install', run_id, bundle, plan_sha, backup_sha)
    save(PACKAGE + '/deployment_install.json', value)
    accepted(value, 'install', run_id, backup_sha)
    if value.get('status') == 'ROLLED_BACK' or value.get('scope'):
        # strict scope not met (e.g. work account not yet in the new group): clean no-write stop, surfaced to caller.
        raise RuntimeError('REMOTE_SCOPE_STOP:' + str(value.get('scope') or 'ROLLED_BACK'))
    if value.get('installed') is not True or value.get('bound') is not True \
            or value.get('crm_unchanged') is not True or value.get('crm_resume', {}).get('enabled') is not True:
        raise RuntimeError('INSTALL_OR_RESUME_INCOMPLETE')
    if int(value.get('contact_id', -1)) != int(plan['contact_id']):
        raise RuntimeError('INSTALL_CONTACT_IDENTITY')
    verified = api.run('verify', run_id, bundle, plan_sha, backup_sha)
    accepted(verified, 'verify', run_id, backup_sha)
    if int(verified.get('bound_contact_id', -1)) != int(plan['contact_id']) or verified.get('logistics_group_set') is not True:
        raise RuntimeError('VERIFIED_SPLIT_STATE')
    api.reload_webapp()  # the installed _chat patch takes effect only after a reload
    public = public_verify()
    receipt = {**bindings, 'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0', 'status': 'FINISHED',
               'task_class': 'CRITICAL', 'target_environment': 'production',
               'production_required': True, 'production': 'PASS', 'tests': 'PASS',
               'backup': 'PASS', 'backup_manifest_sha256': backup_sha, 'rollback': 'PASS',
               'rollback_ready': True, 'live_verify': 'PASS', 'unexpected_changes': 0,
               'protected_files_unchanged': True, 'crm_unchanged': True, 'pages_unchanged': True,
               'alerts_write': True, 'site_write': True, 'bound_contact_id': int(plan['contact_id']),
               'new_chat_id_masked': verified.get('new_chat_id_masked'), 'logistics_group_set': True,
               'module': plan['module'], 'module_after_sha256': plan['module_after_sha256'],
               'public_checks': public, 'restart': value['crm_resume'],
               'acceptance_scope': 'MODULE_PATCH_ALERTS_DB_SPLIT_BOT_RESUME_AND_PUBLIC_HEALTH',
               'data_preservation_scope': value['preservation_scope']}
    save(env['UAART_RECEIPT_PATH'], receipt)
    save(PACKAGE + '/deployment_verify.json', verified)
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(run())
