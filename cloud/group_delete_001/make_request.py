#!/usr/bin/env python3
"""Write tasks/requests/GRPDEL-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/group_delete_001/make_request.py request 20261209   # after merge to main:
       python3 cloud/group_delete_001/make_request.py launch 20261209
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/group_delete_001/'
DEPENDENCIES = [P + 'source_remote.py', P + 'bootstrap.py', P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_group_delete.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'GRPDEL-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'RESET: delete BOTH of the client\'s auto-search groups 5464248373 and 5347153313 (owner-approved, '
                       '09.12, to wipe and rebuild the connection from scratch). The work account is the creator of both, so '
                       'it deletes them fully (messages.DeleteChat for a basic group, channels.DeleteChannel for a supergroup). '
                       'Safety: it touches ONLY these two hard-coded ids, and ABORTS the delete of any group that unexpectedly '
                       'has more than 6 members (so a wrong/re-used id resolving to a large chat is never destroyed); a group '
                       'already gone is reported as such. Bot accounts are NOT touched; no CRM or site change. Report PII-safe '
                       '(per-group type, member count, deleted/verified_gone booleans only). Runs via a one-shot scheduled task.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': False, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Delete both client auto-search groups (reset)'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'GRPDEL-' + day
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
