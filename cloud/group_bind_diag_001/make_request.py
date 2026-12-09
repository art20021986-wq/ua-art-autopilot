#!/usr/bin/env python3
"""Write tasks/requests/BINDDIAG-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/group_bind_diag_001/make_request.py request 20261209   # after merge to main:
       python3 cloud/group_bind_diag_001/make_request.py launch 20261209
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/group_bind_diag_001/'
DEPENDENCIES = [P + 'source_remote.py', P + 'bootstrap.py', P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_group_bind_diag.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'BINDDIAG-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Read-only diagnosis of why OP-A did not link group 5464248373 / send the greeting. Finds the client '
                       'by phone-SHA and reports, WITHOUT any write (no link_code call — it rotates the stored code; no '
                       '/start; no delete): current chat_id (bound? which Bot-API sign vs -id / -100id of 5464248373), '
                       'whether a link code is stored and still valid (read from the row), each request welcomed flag, and '
                       'the last bot messages in the group. For each bot reply it reports a PII-SAFE identity: which '
                       'text.TEXT key it equals (e.g. bad_code), which client_ui storefront constant it matches, whether '
                       'it starts with the welcome marker, its reply_markup button shape and a salted short hash — never '
                       'the raw text. For the most recent user /start it reports whether it carried a bot_command entity '
                       'addressed to this bot and the arg count. This tells apart filter-mismatch (storefront answered) '
                       'from bad_code from success. PII-safe (names/keys/booleans only). Runs via a one-shot scheduled task.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': True, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Diagnose group bind (scheduled, read-only)'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'BINDDIAG-' + day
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
