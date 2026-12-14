#!/usr/bin/env python3
"""Write tasks/requests/BOTRT2-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/bot_runtime_probe_002/make_request.py request 20261208   # after merge to main:
       python3 cloud/bot_runtime_probe_002/make_request.py launch 20261208
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/bot_runtime_probe_002/'
DEPENDENCIES = [P + 'source_remote.py', P + 'bootstrap.py', P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_runtime_probe.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'BOTRT2-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Read-only runtime check to design the group-link fix. A fresh build of the client bot already '
                       'registers the group /start handler first, yet the live bot still answers a group code with the '
                       'storefront. This checks whether the long-running bot process was restarted after the fix was '
                       'installed. In a bounded temporary task in the existing private inbox (removed after its receipt; '
                       'never the live bot), source_remote.py reports the bot process start time, the mtime and sha256 of '
                       'the installed launcher files, and re-confirms the fresh build (which handler groups match a '
                       'group /start). The controller adds the account task list (id/command/state, redacted). Only '
                       'timestamps, checksums and handler group numbers are reported; no tokens, no chat content, no '
                       'source. Nothing is sent or written; no Telegram, CRM, source or bot change.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': True, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Check if live bot runs the installed fix (read-only)'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'BOTRT2-' + day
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
