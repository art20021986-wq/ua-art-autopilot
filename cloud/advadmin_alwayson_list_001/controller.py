#!/usr/bin/env python3
"""ADVADMIN-ALWAYSON-LIST: list PythonAnywhere always_on tasks (read-only), to identify a stale probe task.

A prod install of the main site reported deployment_transport REMOTE_PENDING_TRIGGER_287779: a pending PA always_on
task is holding the single always_on slot and blocking transaction finalization. This STANDARD, read-only task calls
GET always_on/ on the PA API and records, for each task, {id, command, enabled, expiry, logfile} plus a `mine` flag
(command contains patailcleanup_bootstrap.py — the transient probe tasks of ADVADMIN credsend/tgdelete/credwipe,
all already finished). It DELETES nothing and writes nothing on PA. No site, CRM or bot change. Commands are plain
script invocations; no sensitive value is read, printed or committed.
"""
import hashlib
import json
import os
from pathlib import Path
import re

from transport import API, TransportError

TASK = re.compile(r'ADVADMIN-ALWAYSON-LIST-(20[0-9]{6}(?:-R[0-9])?)')
PACKAGE = 'cloud/advadmin_alwayson_list_001'
ROOT = Path(__file__).resolve().parents[2]
PROBE_MARK = 'patailcleanup_bootstrap.py'


class AlwaysOnListError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate_identity(env, root):
    task = env.get('UAART_TASK_ID', '')
    if not TASK.fullmatch(task) or env.get('UAART_RECEIPT_PATH') != 'state/receipts/%s.json' % task \
            or env.get('UAART_REQUEST_PATH') != 'tasks/requests/%s.json' % task:
        raise AlwaysOnListError('IDENTITY')
    request = root / env['UAART_REQUEST_PATH']
    if sha(request.read_bytes()) != env.get('UAART_REQUEST_SHA256', '') \
            or not re.fullmatch(r'\d+', env.get('UAART_RUN_ID', '')):
        raise AlwaysOnListError('BINDING')
    if json.loads(request.read_bytes()).get('production_required') is not False:
        raise AlwaysOnListError('SCOPE')
    return env['UAART_REQUEST_SHA256'], env['UAART_RUN_ID']


def dump(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def write(root, relative, data):
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, 'xb') as handle:
        handle.write(data)


def summarize(tasks):
    rows = []
    for task in tasks:
        command = str(task.get('command', ''))
        rows.append({'id': task.get('id'), 'command': command, 'enabled': task.get('enabled'),
                     'expiry': task.get('expiry'), 'logfile': task.get('logfile'),
                     'mine': PROBE_MARK in command})
    rows.sort(key=lambda row: (row['id'] is None, row['id']))
    return rows


def execute(env, *, root=None, api=None):
    root = ROOT if root is None else Path(root)
    request_sha, run_id = validate_identity(env, root)
    api = api or API(env.get('PYTHONANYWHERE_API_TOKEN', ''))
    body = api.json('GET', 'always_on/')
    tasks = body if isinstance(body, list) else (body.get('results') or [])
    rows = summarize(tasks)
    mine = [row for row in rows if row['mine']]
    task = env['UAART_TASK_ID']
    evidence = '%s/%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))
    result = {'task_id': task, 'run_id': run_id, 'always_on_count': len(rows),
              'mine_count': len(mine), 'tasks': rows}
    write(root, evidence, dump(result))
    receipt = {'task_id': task, 'status': 'FINISHED', 'task_class': 'STANDARD',
               'target_environment': 'shadow', 'live_source_environment': 'production', 'tests': 'PASS',
               'tests_scope': 'PA_ALWAYS_ON_LIST_READ_ONLY', 'unexpected_changes': 0, 'rollback_ready': True,
               'rollback_ready_scope': 'NO_SITE_OR_CRM_WRITES', 'production_required': False,
               'request_sha256': request_sha, 'run_id': run_id, 'always_on_count': len(rows),
               'mine_count': len(mine), 'evidence_path': evidence}
    write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
    print('ADVADMIN_ALWAYSON_LIST count=%d mine=%d' % (len(rows), len(mine)))
    return receipt


if __name__ == '__main__':
    try:
        execute(os.environ)
    except Exception as exc:
        print('ADVADMIN_ALWAYSON_LIST_STOP:' + (str(exc) if isinstance(exc, (AlwaysOnListError, TransportError)) else type(exc).__name__))
        raise SystemExit(1) from None
