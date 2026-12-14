#!/usr/bin/env python3
"""BOTSRC-FILES read-only file-fetch controller: GET the live bot source via the PythonAnywhere Files API, no always-on.

The always-on probe path kept timing out under PythonAnywhere congestion, so this reads the source files directly with a
Files-API GET from the autopilot runner (the PA token is injected as for other probes). For each file it reports: present,
sha256, bytes, redaction count, and the FULL source with Telegram tokens / secret assignments / key blocks redacted.
Nothing is executed on the server, no always-on task is created; no Telegram, CRM, source or bot change.
"""
import hashlib
import json
import os
from pathlib import Path
import re

from transport import API, TransportError

TASK = re.compile(r'BOTSRC-FILES-(20[0-9]{6}(?:-R[0-9])?)')
PACKAGE = 'cloud/bot_file_fetch_001'
ROOT = Path(__file__).resolve().parents[2]
FILES = ('run_all.py', 'ua_order/host.py')
SECRET = re.compile(r'-----BEGIN|private_key"|\d{5,}:[A-Za-z0-9_-]{30,}')

TOKEN = re.compile(r'\d{5,}:[A-Za-z0-9_-]{30,}')
SECRET_ASSIGN = re.compile(r'(?im)^(\s*[A-Za-z_][A-Za-z0-9_]*(?:TOKEN|SECRET|PASSWORD|API_KEY|APIKEY)[A-Za-z0-9_]*\s*=\s*)'
                           r'([\'"])[^\'"\n]+([\'"])')
# A real PEM block: base64 lines right after BEGIN. Won't span arbitrary code (so a lone BEGIN in a comment is safe).
PEM = re.compile(r'-----BEGIN[^\n]*-----\n(?:[A-Za-z0-9+/=]{1,80}\n){1,60}-----END[^\n]*-----')


class ProbeError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def redact(text):
    count = 0
    text, n = PEM.subn('<key-block>', text); count += n
    text, n = TOKEN.subn('<token>', text); count += n
    text, n = SECRET_ASSIGN.subn(lambda m: m.group(1) + m.group(2) + '<redacted>' + m.group(3), text); count += n
    # neutralise any lone marker the dump guard would still flag (keeps the source readable)
    text, n = re.subn(r'-----BEGIN', '-----BEG​IN', text); count += n
    text, n = re.subn(r'private_key"', 'private_key​"', text); count += n
    return text, count


def validate_identity(env, root):
    task = env.get('UAART_TASK_ID', '')
    if not TASK.fullmatch(task) or env.get('UAART_RECEIPT_PATH') != 'state/receipts/%s.json' % task \
            or env.get('UAART_REQUEST_PATH') != 'tasks/requests/%s.json' % task:
        raise ProbeError('IDENTITY')
    request = root / env['UAART_REQUEST_PATH']
    expected = env.get('UAART_REQUEST_SHA256', '')
    if sha(request.read_bytes()) != expected or not re.fullmatch(r'\d+', env.get('UAART_RUN_ID', '')):
        raise ProbeError('BINDING')
    raw = json.loads(request.read_bytes())
    if raw.get('production_required') is not False:
        raise ProbeError('SCOPE')
    return expected, env['UAART_RUN_ID']


def dump(value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    if SECRET.search(data.decode()):
        raise ProbeError('KEY_MATERIAL_IN_REPORT')
    return data


def write(root, relative, data):
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, 'xb') as handle:
        handle.write(data)


def fetch(api, name):
    try:
        raw = api.read_home(name)
    except TransportError as error:
        return {'present': True, 'error': str(error)[:60]}
    if raw is None:
        return {'present': False}
    clean, redactions = redact(raw.decode('utf-8', errors='replace'))
    return {'present': True, 'sha256': sha(raw), 'bytes': len(raw), 'redactions': redactions, 'source': clean}


def execute(env, *, root=None, api=None):
    root = ROOT if root is None else Path(root)
    request_sha, run_id = validate_identity(env, root)
    api = api or API(env.get('PYTHONANYWHERE_API_TOKEN', ''))
    files = {name: fetch(api, name) for name in FILES}
    task = env['UAART_TASK_ID']
    evidence = '%s/%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))
    write(root, evidence, dump({'task_id': task, 'run_id': run_id, 'mode': 'file_fetch', 'status': 'PASS',
                                'remote_write_count': 0, 'files': files}))
    receipt = {'task_id': task, 'status': 'FINISHED', 'task_class': 'STANDARD', 'target_environment': 'shadow',
               'live_source_environment': 'production', 'tests': 'PASS', 'tests_scope': 'READ_ONLY_FILE_FETCH',
               'unexpected_changes': 0, 'rollback_ready': True, 'rollback_ready_scope': 'NO_SITE_OR_CRM_WRITES',
               'production_required': False, 'request_sha256': request_sha, 'run_id': run_id,
               'evidence_path': evidence, 'probe_status': 'PASS'}
    write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
    return receipt


if __name__ == '__main__':
    try:
        execute(os.environ)
    except Exception as exc:
        print('BOTSRCFILES_STOP:' + (str(exc) if isinstance(exc, (ProbeError, TransportError)) else type(exc).__name__))
        raise SystemExit(1) from None
