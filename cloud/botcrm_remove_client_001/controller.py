#!/usr/bin/env python3
"""BOTCRM-REMOVE-CLIENT controller: run the scoped clients.db operation once on the server
via a one-shot scheduled task (removed after its receipt), then save the PII-safe report.

Two task ids, two modes:
- RMCLIENT-PREVIEW-20261210  -> 'preview': read-only «before» (counts, masked list, target card,
  separate managers.db, orphan-bid count). No write.
- RMCLIENT-APPLY-20261210    -> 'apply': back up clients.db, delete exactly the one target row
  under guards, verify the rest is unchanged. Only clients.db is touched.
Both are STANDARD, production_required False. No site/HTML/CRM-vehicle change.
"""
import hashlib
import json
import os
from pathlib import Path
import re

from transport import API, upload_package

TASK = re.compile(r'RMCLIENT-(PREVIEW|APPLY)-20261210(?:-R[0-9]+)?')
MODE = {'PREVIEW': 'preview', 'APPLY': 'apply'}
PACKAGE = 'cloud/botcrm_remove_client_001'
ROOT = Path(__file__).resolve().parents[2]
SECRET = re.compile(r'-----BEGIN|private_key"|\d{5,}:[A-Za-z0-9_-]{30,}')


class ProbeError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate_identity(env, root):
    task = env.get('UAART_TASK_ID', '')
    match = TASK.fullmatch(task)
    if not match or env.get('UAART_RECEIPT_PATH') != 'state/receipts/%s.json' % task \
            or env.get('UAART_REQUEST_PATH') != 'tasks/requests/%s.json' % task:
        raise ProbeError('IDENTITY')
    request = root / env['UAART_REQUEST_PATH']
    expected = env.get('UAART_REQUEST_SHA256', '')
    if sha(request.read_bytes()) != expected or not re.fullmatch(r'\d+', env.get('UAART_RUN_ID', '')):
        raise ProbeError('BINDING')
    raw = json.loads(request.read_bytes())
    if raw.get('production_required') is not False:
        raise ProbeError('SCOPE')
    mode = MODE[match.group(1)]
    if raw.get('read_only') is not (mode == 'preview'):
        raise ProbeError('READ_ONLY_SCOPE')
    return expected, env['UAART_RUN_ID'], mode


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


def execute(env, *, root=None, api=None, upload=upload_package):
    root = ROOT if root is None else Path(root)
    request_sha, run_id, mode = validate_identity(env, root)
    api = api or API(env.get('PYTHONANYWHERE_API_TOKEN', ''))
    report = api.run(mode, run_id, upload(api))
    task = env['UAART_TASK_ID']
    if report.get('status') != 'PASS':
        raise ProbeError('REMOTE_%s:%s' % (mode.upper(), report.get('error', report.get('status'))))
    # The apply must have written exactly once; the preview nothing.
    expected_writes = 1 if mode == 'apply' else 0
    if report.get('remote_write_count') != expected_writes:
        raise ProbeError('WRITE_COUNT:%s' % report.get('remote_write_count'))
    evidence = '%s/%s.json' % (PACKAGE, task)
    write(root, evidence, dump({'task_id': task, 'run_id': run_id, 'mode': mode, **report}))
    receipt = {'task_id': task, 'status': 'FINISHED', 'task_class': 'STANDARD',
               'target_environment': 'production' if mode == 'apply' else 'shadow',
               'live_source_environment': 'production', 'tests': 'PASS', 'tests_scope': 'BOTCRM_REMOVE_CLIENT',
               'unexpected_changes': 0, 'rollback_ready': True,
               'rollback_ready_scope': 'CLIENTS_DB_BACKUP' if mode == 'apply' else 'NO_WRITES',
               'production_required': False, 'mode': mode, 'crm_write': report.get('crm_write', mode == 'apply'),
               'remote_write_count': report.get('remote_write_count', 0),
               'request_sha256': request_sha, 'run_id': run_id,
               'evidence_path': evidence, 'remote_status': report.get('status')}
    write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
    return receipt


if __name__ == '__main__':
    try:
        execute(os.environ)
    except Exception as exc:
        print('RMCLIENT_STOP:' + (str(exc) if isinstance(exc, ProbeError) else type(exc).__name__))
        raise SystemExit(1) from None
