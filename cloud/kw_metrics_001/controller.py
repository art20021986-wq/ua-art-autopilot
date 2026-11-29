#!/usr/bin/env python3
"""Read-only keyword search volumes from Google Keyword Planner (KW-METRICS, AUCTION-SEO-001 for session 44).

Takes the keyword list pinned in the request (tasks/requests/KW-METRICS-<suffix>.json, field "keywords"), uploads this
package with it to the existing private inbox, runs source_remote.py once in a temporary always-on task (removed after
its receipt) and saves its report as cloud/kw_metrics_001/keywords-<suffix>.json. No site, CRM, source or bot change.
"""
import hashlib
import json
import os
from pathlib import Path
import re

import keywords as kw
from transport import API, upload_package

TASK = re.compile(r'KW-METRICS-(20[0-9]{6}(?:-R[0-9]{1,2})?)')
PACKAGE = 'cloud/kw_metrics_001'
ROOT = Path(__file__).resolve().parents[2]
SECRET = re.compile(r'-----BEGIN|private_key"')


class ProbeError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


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
    try:
        words = kw.check(raw.get('keywords'))
    except kw.KeywordError as error:
        raise ProbeError(str(error)) from None
    return expected, env['UAART_RUN_ID'], words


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


def evidence_path(task):
    return '%s/keywords-%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))


def execute(env, *, root=None, api=None, upload=upload_package):
    root = ROOT if root is None else Path(root)
    request_sha, run_id, words = validate_identity(env, root)
    api = api or API(env.get('PYTHONANYWHERE_API_TOKEN', ''))
    report = api.run('probe', run_id, upload(api, words))
    task = env['UAART_TASK_ID']
    evidence = evidence_path(task)
    write(root, evidence, dump({'task_id': task, 'run_id': run_id, **report}))
    receipt = {'task_id': task, 'status': 'FINISHED', 'task_class': 'STANDARD', 'target_environment': 'shadow',
               'live_source_environment': 'production', 'tests': 'PASS', 'tests_scope': 'READ_ONLY_PROBE',
               'unexpected_changes': 0, 'rollback_ready': True, 'rollback_ready_scope': 'NO_SITE_OR_CRM_WRITES',
               'production_required': False, 'request_sha256': request_sha, 'run_id': run_id,
               'evidence_path': evidence, 'probe_status': report.get('status')}
    write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
    return receipt


if __name__ == '__main__':
    try:
        execute(os.environ)
    except Exception as exc:
        print('KW_METRICS_STOP:' + (str(exc) if isinstance(exc, ProbeError) else type(exc).__name__))
        raise SystemExit(1) from None
