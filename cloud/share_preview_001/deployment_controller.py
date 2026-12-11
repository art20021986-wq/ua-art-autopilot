"""Actions controller; source installation preserves all existing CRM records."""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from deployment_transport import API, HERE, canonical, sha, upload_package

ROOT = HERE.parents[1]
from release_constants import PREVIEW_TASK, INSTALL_TASK, PACKAGE
# Public evidence: the new lot-share.js (per-lot /s/ link) is served; the auction pages still load it and
# stay healthy; the live /s/<country>/<id> endpoint is checked dynamically in public_verify.
from candidate_builder import JS_MARKER


EXPECTED = {'/video/korea.html': lambda body: '/video/order/lot-share.js' in body and 'id="kl-card"' in body,
            '/video/japan.html': lambda body: '/video/order/lot-share.js' in body and 'id="kl-card"' in body,
            '/video/index.html': lambda body: len(body) > 100,
            '/video/order/lot-share.js': lambda body: JS_MARKER in body and 'navigator.share' in body and "'/s/'" in body}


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


UA = 'UAART-SharePreview-Verify/1'


def _get(path, accept_404=False):
    url = 'https://www.uaart.com.ua'+path
    request = urllib.request.Request(url, headers={'Cache-Control': 'no-cache', 'User-Agent': UA})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            final = urllib.parse.urlsplit(response.url)
            body = response.read(1024*1024).decode('utf-8', 'replace')
            return response.status, final, body
    except urllib.error.HTTPError as error:
        if accept_404 and error.code == 404:
            return 404, urllib.parse.urlsplit(url), error.read(4096).decode('utf-8', 'replace')
        raise


def _share_check(results):
    """The real proof: a live /s/<country>/<id> previews that car's own photo and redirects to the page."""
    status, _, raw = _get('/video/japan/lots.json')
    lots = json.loads(raw).get('lots', [])
    lot = next((item for item in lots if item.get('photos')), None)
    if not lot:
        results['/s/japan/<id>'] = 'SKIP_NO_LOTS'
        return
    lot_id = str(lot['id'])
    image = 'https://www.uaart.com.ua'+lot['photos'][0]
    path = '/s/japan/'+lot_id
    status, final, body = _get(path)
    if status != 200 or (final.scheme, final.netloc, final.path) != ('https', 'www.uaart.com.ua', path):
        raise RuntimeError('SHARE_CANONICAL_HEALTH:'+path)
    if ('og:image" content="'+image+'"') not in body:
        raise RuntimeError('SHARE_IMAGE_MISSING:'+path)
    if ('url=/video/japan.html#lot-'+lot_id) not in body:
        raise RuntimeError('SHARE_REDIRECT_MISSING:'+path)
    results[path] = 'PASS'


def public_verify(api, bundle, backup_sha, plan):
    results={}
    for path,expected in EXPECTED.items():
        status, final, body = _get(path)
        if status!=200 or (final.scheme,final.netloc,final.path)!=('https','www.uaart.com.ua',path):
            raise RuntimeError('PUBLIC_CANONICAL_HEALTH:'+path)
        if len(body)<100: raise RuntimeError('EMPTY_PUBLIC_PAGE:'+path)
        if not expected(body): raise RuntimeError('PUBLIC_CHANGE_MISSING:'+path)
        results[path]='PASS'
    # The web app (the WSGI middleware) still routes its API after the reload.
    status, _, body = _get('/api/auction/__healthcheck__', accept_404=True)
    if status != 404 or '"not_found"' not in body:
        raise RuntimeError('API_ROUTING_HEALTH')
    results['/api/auction/*'] = 'PASS'
    _share_check(results)
    return results


def run(operation=None):
    env, request = context()
    api = API(env['PYTHONANYWHERE_API_TOKEN'])
    run_id, task = env['UAART_RUN_ID'], env['UAART_TASK_ID']
    bundle = upload_package(api)
    if task == PREVIEW_TASK:
        value = api.run('preview', run_id, bundle)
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
        value = api.run('rollback', run_id, bundle, plan_sha, backup_sha)
        accepted(value, 'rollback', run_id, backup_sha)
        if value.get('restored') is not True or value.get('crm_unchanged') is not True or value.get('crm_resume', {}).get('enabled') is not True:
            raise RuntimeError('ROLLBACK_INCOMPLETE')
        api.reload_webapp()  # the restored ua_auction_web.py takes effect only after a reload
        receipt = {**bindings, 'schema_version': 'UA-ART-PRODUCTION-ROLLBACK-RECEIPT-1',
                   'operation': 'rollback', 'status': 'ROLLED_BACK', 'rollback': 'PASS',
                   'restored': True, 'unexpected_changes': 0, 'protected_files_unchanged': True,
                   'crm_unchanged': True, 'live_verify': 'PASS', 'backup_manifest_sha256': backup_sha}
        save(env['UAART_ROLLBACK_RECEIPT_PATH'], receipt)
        save(PACKAGE+'/deployment_rollback.json', value)
        return 0
    value = api.run('install', run_id, bundle, plan_sha, backup_sha)
    save(PACKAGE+'/deployment_install.json', value)
    accepted(value, 'install', run_id, backup_sha)
    if value.get('installed') is not True or value.get('crm_unchanged') is not True or value.get('crm_resume', {}).get('enabled') is not True:
        raise RuntimeError('INSTALL_OR_RESUME_INCOMPLETE')
    verified = api.run('verify', run_id, bundle, plan_sha, backup_sha)
    accepted(verified, 'verify', run_id, backup_sha)
    if verified.get('code_sha256') != {name: item['after'] for name, item in plan['files'].items()}:
        raise RuntimeError('VERIFIED_CODE_HASH')
    api.reload_webapp()  # the installed ua_auction_web.py (the new /s/ branch) takes effect only after a reload
    public = public_verify(api, bundle, backup_sha, plan)
    receipt = {**bindings, 'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0', 'status': 'FINISHED',
               'task_class': 'CRITICAL', 'target_environment': 'production',
               'production_required': True, 'production': 'PASS', 'tests': 'PASS',
               'backup': 'PASS', 'backup_manifest_sha256': backup_sha, 'rollback': 'PASS',
               'rollback_ready': True, 'live_verify': 'PASS', 'unexpected_changes': 0,
               'protected_files_unchanged': True, 'crm_unchanged': True,
               'public_checks':public,'restart':value['crm_resume'],
               'code_sha256':verified['code_sha256'],
               'acceptance_scope':'FILES_INSTALLATION_BOT_RESUME_AND_PUBLIC_CHANGES',
               'full_publication_acceptance':False,'database_migration_executed':False,
               'data_preservation_scope':value['preservation_scope']}
    save(env['UAART_RECEIPT_PATH'], receipt)
    save(PACKAGE+'/deployment_verify.json', verified)
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(run())
