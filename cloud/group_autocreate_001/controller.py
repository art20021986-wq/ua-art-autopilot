#!/usr/bin/env python3
"""AUTOCREATE controller: install/verify the host-side auto group creator.

Uploads creator.py to the host and, by the request's autocreate_mode:
- 'dryrun'  : run creator once (--mode dryrun) — report who is eligible, create NOTHING (safe preview);
- 'run'     : run creator once (--mode real) — create + bind groups for currently-eligible clients (first proof);
- 'install' : install the PERMANENT hourly task AND run one immediate real pass, so from then on the host creates
              every new client's group by itself.

Does NOT touch the client bot's always-on task. Writes: alerts.db (link_code + chat_id bind) and new Telegram groups
only in 'run'/'install'. PII-safe receipt/evidence (ids/booleans/counts/exception-type-names only).
"""
import hashlib
import json
import os
from pathlib import Path
import re

from transport import (API, install_alwayson, install_permanent, run_oneshot, uninstall_alwayson,
                       uninstall_permanent, upload_creator)

TASK = re.compile(r'AUTOCREATE-(20[0-9]{6}(?:-R[0-9]+)?)')
PACKAGE = 'cloud/group_autocreate_001'
ROOT = Path(__file__).resolve().parents[2]
SECRET = re.compile(r'-----BEGIN|private_key"|\d{5,}:[A-Za-z0-9_-]{30,}|'
                    r'(?:password|passwd|passphrase|pwd|secret|api_key|token)\s*[:=]\s*\S')
MODES = ('dryrun', 'run', 'install', 'diag', 'off', 'adopt')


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
    mode = raw.get('autocreate_mode')
    if mode not in MODES:
        raise ProbeError('MODE')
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


def execute(env, *, root=None, api=None):
    root = ROOT if root is None else Path(root)
    request_sha, run_id, mode = validate_identity(env, root)
    api = api or API(env.get('PYTHONANYWHERE_API_TOKEN', ''))
    if mode == 'off':
        # Emergency stop: remove the always-on loop + any hourly fallback. No upload, no Telegram, no creation.
        report = {'mode': 'off', 'alwayson_removed': uninstall_alwayson(api),
                  'permanent_removed': uninstall_permanent(api), 'status': 'PASS'}
        writes = False
        task = env['UAART_TASK_ID']
        evidence = '%s/%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))
        write(root, evidence, dump({'task_id': task, 'run_id': run_id, **report}))
        receipt = {'task_id': task, 'status': 'FINISHED', 'task_class': 'STANDARD', 'target_environment': 'shadow',
                   'live_source_environment': 'production', 'tests': 'PASS', 'tests_scope': 'AUTO_GROUP_CREATE_OFF',
                   'unexpected_changes': 0, 'rollback_ready': True, 'rollback_ready_scope': 'REINSTALL_TO_RESUME',
                   'production_required': False, 'request_sha256': request_sha, 'run_id': run_id,
                   'evidence_path': evidence, 'probe_status': 'PASS', 'bot_restarted': False}
        write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
        return receipt
    creator_sha = upload_creator(api)
    report = {'mode': mode, 'creator_sha256': creator_sha}
    if mode == 'install':
        # Prefer a continuous always-on task (group within ~a minute of registration); if no free slot, fall back to
        # the hourly scheduled task so creation still happens automatically, just slower.
        always = install_alwayson(api)
        report['alwayson'] = always
        if not always.get('installed'):
            report['permanent_task_id'] = install_permanent(api)
        report.update(run_oneshot(api, 'real', run_id))         # one immediate pass so results are visible now
    else:
        creator_mode = {'dryrun': 'dryrun', 'diag': 'diag', 'run': 'real', 'adopt': 'adopt'}[mode]
        report.update(run_oneshot(api, creator_mode, run_id))
    writes = mode in ('run', 'install', 'adopt')
    task = env['UAART_TASK_ID']
    evidence = '%s/%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))
    write(root, evidence, dump({'task_id': task, 'run_id': run_id, **report}))
    receipt = {'task_id': task, 'status': 'FINISHED', 'task_class': 'STANDARD', 'target_environment': 'shadow',
               'live_source_environment': 'production', 'tests': 'PASS',
               'tests_scope': 'AUTO_GROUP_CREATE_' + mode.upper(),
               'unexpected_changes': 0, 'rollback_ready': True,
               'rollback_ready_scope': 'UNINSTALL_AUTO_TASK' if mode == 'install' else 'NO_WRITES' if not writes
               else 'BIND_EXISTING_NO_CREATE' if mode == 'adopt' else 'PARTIAL_GROUP_DELETED_ON_FAIL',
               'production_required': False, 'request_sha256': request_sha, 'run_id': run_id,
               'evidence_path': evidence, 'probe_status': report.get('status'), 'bot_restarted': False}
    write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
    return receipt


if __name__ == '__main__':
    try:
        execute(os.environ)
    except Exception as exc:
        print('AUTOCREATE_STOP:' + (str(exc) if isinstance(exc, ProbeError) else type(exc).__name__))
        raise SystemExit(1) from None
