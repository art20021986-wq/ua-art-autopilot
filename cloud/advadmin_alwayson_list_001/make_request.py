#!/usr/bin/env python3
"""Write tasks/requests/ADVADMIN-ALWAYSON-LIST-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/advadmin_alwayson_list_001/make_request.py request 20261211[-R2]   # after merge to main:
       python3 cloud/advadmin_alwayson_list_001/make_request.py launch 20261211[-R2]
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/advadmin_alwayson_list_001/'
DEPENDENCIES = [P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_alwayson_list.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'ADVADMIN-ALWAYSON-LIST-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'List PythonAnywhere always_on tasks (read-only) to identify a stale probe task that holds the '
                       'single always_on slot and blocks install finalization. Calls GET always_on/ on the PA API and '
                       'records id, command, enabled and expiry per task, plus a flag for the finished ADVADMIN probe '
                       'tasks (command runs patailcleanup_bootstrap.py). Deletes nothing and writes nothing on PA. No '
                       'site, CRM, bot-state or application file change.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 300},
        'production_required': False, 'read_only': False, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 16777216, 'task_id': task, 'title': 'PA always_on task list'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'ADVADMIN-ALWAYSON-LIST-' + day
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
