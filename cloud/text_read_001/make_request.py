#!/usr/bin/env python3
"""Write tasks/requests/TEXTREAD-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/text_read_001/make_request.py request 20261209   # after merge to main:
       python3 cloud/text_read_001/make_request.py launch 20261209
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/text_read_001/'
DEPENDENCIES = [P + 'source_remote.py', P + 'bootstrap.py', P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_text_read.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'TEXTREAD-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Read-only text read to author the Ukrainian welcome / "not found yet" feature. The exact current '
                       'wording the alerts bot sends must be seen, but the text module ua_lot_alerts_telegram.py is not in '
                       'the repo. This runs the same proven read-only reader as BOTSCHED through a one-shot scheduled task '
                       'in the existing private inbox (created at the next minute, polled for its receipt, then removed) — '
                       'it does not use an always-on slot and never touches the live bot. source_remote.py parses that one '
                       'module with ast and returns, VERBATIM, the source of ONLY an allow-list of client-facing text names '
                       '(hello, welcome, HELLO, WELCOME, WAIT, CHANGE_BUTTON, CHANGE_URL), plus the bare list of top-level '
                       'names (identifiers only, no values). Any Telegram token or run of 4+ digits is masked even inside '
                       'the returned text. The module code is never executed (ast parse only); nothing else is returned. '
                       'Nothing is sent or written on the server; no Telegram, CRM, source or bot change.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': True, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Read client-text constants verbatim (scheduled, read-only)'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'TEXTREAD-' + day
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
