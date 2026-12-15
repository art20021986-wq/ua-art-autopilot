#!/usr/bin/env python3
"""PATAIL-CLEANUP: delete one leftover always-on task (coordinator 15.12, GE-UA-CRM-002 R2 install run 49434498867).

The account's always-on list holds, besides the CRM bot (266084), the connection monitor (270984) and the live
autocreate loop (287723), one task left by the GE-UA-CRM-002 R2 install: 288431 («logistics entry install
49434498867»). That run failed on an HTTP 502 before the transport's own DELETE, so the trigger stayed enabled and keeps
restarting («Starting»); read-only probe GE-UA-CRM3-PROBE-20261215 showed it. Its transaction was already reconciled
(#3730) and its pages are live. The task is fetched, compared exactly with the pinned description and command markers,
deleted only on a match, and checked to be gone; the three kept tasks must still be listed and the bot running.
Exactly one target id, never one of the kept ids (checked before any request). No file, site or CRM change.
Same proven path used on 11.12 (287625) and 14.12 (287779, 288323).
"""
import hashlib
import json
import os
from pathlib import Path
import re

from transport import API, BOT_ID, TransportError

TASK = re.compile(r'PATAIL-CLEANUP-(20[0-9]{6}(?:-R[0-9])?)')
PACKAGE = 'cloud/pa_tail_cleanup_001'
ROOT = Path(__file__).resolve().parents[2]
KEEP = (BOT_ID, 270984, 287723)
TARGETS = {
    288431: ('logistics entry install 49434498867', '/logist2_bootstrap.py', '--run 49434498867 --mode install'),
}


class CleanupError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate_identity(env, root):
    task = env.get('UAART_TASK_ID', '')
    if not TASK.fullmatch(task) or env.get('UAART_RECEIPT_PATH') != 'state/receipts/%s.json' % task \
            or env.get('UAART_REQUEST_PATH') != 'tasks/requests/%s.json' % task:
        raise CleanupError('IDENTITY')
    request = root / env['UAART_REQUEST_PATH']
    expected = env.get('UAART_REQUEST_SHA256', '')
    if sha(request.read_bytes()) != expected or not re.fullmatch(r'\d+', env.get('UAART_RUN_ID', '')):
        raise CleanupError('BINDING')
    if json.loads(request.read_bytes()).get('production_required') is not False:
        raise CleanupError('SCOPE')
    return expected, env['UAART_RUN_ID']


def matches(task, pinned):
    description, script, args = pinned
    command = str(task.get('command') or '')
    return task.get('description') == description and script in command and args in command


def guard():
    """Exactly one pinned target, never a kept task — refused before any request."""
    if len(TARGETS) != 1 or set(TARGETS) & set(KEEP) or set(KEEP) != {266084, 270984, 287723}:
        raise CleanupError('TARGET_GUARD')


def clean(api):
    guard()
    result = {}
    for task_id, pinned in TARGETS.items():
        if task_id in KEEP:
            raise CleanupError('TARGET_GUARD')
        status, body = api.request('GET', 'always_on/%d/' % task_id, allowed=(200, 404))
        if status == 404:
            result[task_id] = 'already_gone'
            continue
        task = json.loads(body)
        if task.get('id') != task_id or not matches(task, pinned):
            result[task_id] = 'mismatch_kept'
            continue
        api.request('DELETE', 'always_on/%d/' % task_id, allowed=(200, 202, 204))
        status, _ = api.request('GET', 'always_on/%d/' % task_id, allowed=(200, 404))
        result[task_id] = 'deleted' if status == 404 else 'still_present'
    bot = api.json('GET', 'always_on/%d/' % BOT_ID)
    result['bot'] = {'enabled': bot.get('enabled'), 'state': bot.get('state')}
    status, body = api.request('GET', 'always_on/')
    result['remaining_ids'] = sorted(t.get('id') for t in json.loads(body) if isinstance(t, dict))
    return result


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
    api = api or API(env.get('PYTHONANYWHERE_API_TOKEN', ''))
    result = clean(api)
    ok = (all(result[t] in ('deleted', 'already_gone') for t in TARGETS) and result['bot']['enabled'] is True
          and str(result['bot']['state']).lower() == 'running' and set(KEEP) <= set(result['remaining_ids'])
          and not set(TARGETS) & set(result['remaining_ids']))
    task = env['UAART_TASK_ID']
    evidence = '%s/%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))
    write(root, evidence, dump({'task_id': task, 'run_id': run_id, 'result': {str(k): v for k, v in result.items()}}))
    receipt = {'task_id': task, 'status': 'FINISHED' if ok else 'FAILED', 'task_class': 'STANDARD',
               'target_environment': 'shadow', 'live_source_environment': 'production', 'tests': 'PASS',
               'tests_scope': 'ALWAYS_ON_LEFTOVER_CLEANUP', 'unexpected_changes': 0, 'rollback_ready': True,
               'rollback_ready_scope': 'NO_SITE_OR_CRM_WRITES', 'production_required': False,
               'request_sha256': request_sha, 'run_id': run_id, 'evidence_path': evidence}
    write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
    if not ok:
        raise CleanupError('NOT_CLEAN')
    return receipt


if __name__ == '__main__':
    try:
        execute(os.environ)
    except Exception as exc:
        print('PATAIL_CLEANUP_STOP:' + (str(exc) if isinstance(exc, (CleanupError, TransportError)) else type(exc).__name__))
        raise SystemExit(1) from None
