#!/usr/bin/env python3
"""Write tasks/requests/BOTSRC-FILES-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/bot_file_fetch_001/make_request.py request 20261208   # after merge to main:
       python3 cloud/bot_file_fetch_001/make_request.py launch 20261208
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/bot_file_fetch_001/'
DEPENDENCIES = [P + 'transport.py', P + 'make_request.py']
TESTS = [P + 'test_bot_file_fetch.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'BOTSRC-FILES-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Read-only file-fetch: the always-on probe path kept timing out under PythonAnywhere congestion, so '
                       'the controller reads the live bot source directly via the PythonAnywhere Files API (plain GET, PA '
                       'token injected as for other probes) — no always-on task. It returns run_all.py and ua_order/host.py '
                       'with Telegram tokens, secret assignments and key blocks redacted (and a redaction count), so the '
                       'run_all assembly of the client bot can be read and the group-link cause pinned. Nothing is executed '
                       'on the server; no Telegram, CRM, source or bot change.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 600},
        'production_required': False, 'read_only': False, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Fetch run_all.py (read-only, Files API)'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'BOTSRC-FILES-' + day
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
