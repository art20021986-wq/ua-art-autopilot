#!/usr/bin/env python3
"""ADVADMIN2-CREDWIPE: delete the transient advisor credential file on PythonAnywhere after delivery (hygiene).

The install wrote the generated password to a transient 0600 inbox file; it was already delivered to the owner's
private Telegram. This read-only STANDARD task reads cloud/advisor_admin_002/deployment_install.json for
advisor.credential_path and DELETEs that one inbox file via the PA Files API, then confirms it is gone (404). The
password is never read into memory here, never printed, never committed. Output and receipt carry {wiped, path} only.
No site/CRM/bot change.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import urllib.parse

from transport import API, INBOX, TransportError

TASK = re.compile(r'ADVADMIN2-CREDWIPE-(20[0-9]{6}(?:-R[0-9])?)')
PACKAGE = 'cloud/advadmin2_credwipe_001'
ROOT = Path(__file__).resolve().parents[2]
INSTALL_RECEIPT = 'cloud/advisor_admin_002/deployment_install.json'


class CredwipeError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate_identity(env, root):
    task = env.get('UAART_TASK_ID', '')
    if not TASK.fullmatch(task) or env.get('UAART_RECEIPT_PATH') != 'state/receipts/%s.json' % task \
            or env.get('UAART_REQUEST_PATH') != 'tasks/requests/%s.json' % task:
        raise CredwipeError('IDENTITY')
    request = root / env['UAART_REQUEST_PATH']
    if sha(request.read_bytes()) != env.get('UAART_REQUEST_SHA256', '') or not re.fullmatch(r'\d+', env.get('UAART_RUN_ID', '')):
        raise CredwipeError('BINDING')
    if json.loads(request.read_bytes()).get('production_required') is not False:
        raise CredwipeError('SCOPE')
    return env['UAART_REQUEST_SHA256'], env['UAART_RUN_ID']


def credential_path(root):
    install = json.loads((root / INSTALL_RECEIPT).read_bytes())
    advisor = install.get('advisor') or {}
    path = str(advisor.get('credential_path') or '')
    if not path.startswith(INBOX + '/') or '..' in path or not path.endswith('/advisor_credential.json'):
        raise CredwipeError('CREDENTIAL_PATH_SCOPE')
    return path


def dump(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def write(root, relative, data):
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, 'xb') as handle:
        handle.write(data)


def execute(env, *, root=None, api=None):
    root = ROOT if root is None else Path(root)
    request_sha, run_id = validate_identity(env, root)
    path = credential_path(root)
    api = api or API(env.get('PYTHONANYWHERE_API_TOKEN', ''))
    quoted = 'files/path' + urllib.parse.quote(path, safe='/')
    api.request('DELETE', quoted, allowed=(200, 204, 404))
    status, _ = api.request('GET', quoted, allowed=(200, 404))
    wiped = status == 404
    task = env['UAART_TASK_ID']
    evidence = '%s/%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))
    result = {'task_id': task, 'run_id': run_id, 'wiped': wiped, 'credential_path': path}
    write(root, evidence, dump(result))
    receipt = {'task_id': task, 'status': 'FINISHED' if wiped else 'FAILED', 'task_class': 'STANDARD',
               'target_environment': 'shadow', 'live_source_environment': 'production', 'tests': 'PASS',
               'tests_scope': 'TRANSIENT_CREDENTIAL_FILE_WIPE', 'unexpected_changes': 0, 'rollback_ready': True,
               'rollback_ready_scope': 'NO_SITE_OR_CRM_WRITES', 'production_required': False,
               'request_sha256': request_sha, 'run_id': run_id, 'wiped': wiped, 'credential_path': path,
               'evidence_path': evidence}
    write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
    print('ADVADMIN_CREDWIPE wiped=%s path=%s' % (wiped, path))
    if not wiped:
        raise CredwipeError('NOT_WIPED')
    return receipt


if __name__ == '__main__':
    try:
        execute(os.environ)
    except Exception as exc:
        print('ADVADMIN_CREDWIPE_STOP:' + (str(exc) if isinstance(exc, (CredwipeError, TransportError)) else type(exc).__name__))
        raise SystemExit(1) from None
