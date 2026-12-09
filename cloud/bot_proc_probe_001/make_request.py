#!/usr/bin/env python3
"""Write tasks/requests/BOTPROC-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/bot_proc_probe_001/make_request.py request 20261209   # after merge to main:
       python3 cloud/bot_proc_probe_001/make_request.py launch 20261209
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/bot_proc_probe_001/'
DEPENDENCIES = [P + 'source_remote.py', P + 'bootstrap.py', P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_bot_proc.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'BOTPROC-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Read-only liveness check of the live client-bot process via the shared filesystem (scheduled '
                       'tasks run in a different container than the always-on bot, so /proc is not shared, but /home is). '
                       'source_remote.py reads start_safe.py source to find the singleton-lock filename and log filename '
                       'it declares, then stats those files: the lock-file mtime approximates when the live process last '
                       'started (older than the 08:48Z deploy => the deploy restart did not replace the process; ~08:48Z '
                       '=> the process is fresh). It also lists .log/.lock/.pid files under HOME with mtime+size and parses '
                       'the log tail for marker TIMESTAMPS only (startup/apply_all/register/polling/token/traceback) — '
                       'never raw log text. PII-safe: paths, mtimes, counts, booleans and matched-marker timestamps only; '
                       'no names/phones/codes. Runs via a one-shot scheduled task in the inbox; nothing is written on the '
                       'server; no Telegram/CRM/bot change.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': True, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Live bot process liveness & start-time (scheduled, read-only)'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'BOTPROC-' + day
    path = 'tasks/requests/%s.json' % task
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    stamp = now.strftime('%Y%m%dT%H%M%SZ')
    value = {'action': 'RUN_EXACT_TASK', 'created_at': now.strftime('%Y-%m-%dT%H:%M:%SZ'),
             'expires_at': (now + datetime.timedelta(minutes=115)).strftime('%Y-%m-%dT%H:%M:%SZ'),
             'mode_epoch': json.load(open('state/EXECUTION_MODE.json'))['mode_epoch'],
             'nonce': (task + '-' + stamp).lower(), 'owner_authorized': True, 'production_allowed': False,
             'request_path': path, 'request_sha256': sha(path), 'schema_version': 'UA-ART-AUTOSTART-LAUNCH-1', 'task_id': task}
    marker = 'tasks/launch/AUTO-%s-%s.json' % (task, stamp)
    with open(marker, 'x') as handle:
        handle.write(json.dumps(value, indent=2, sort_keys=True) + '\n')
    return marker


if __name__ == '__main__':
    action = sys.argv[1]
    day = sys.argv[2]
    print(request(day) if action == 'request' else launch(day))
