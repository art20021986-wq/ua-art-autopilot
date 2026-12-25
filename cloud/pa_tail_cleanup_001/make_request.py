#!/usr/bin/env python3
"""Write tasks/requests/PATAIL-CLEANUP-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/pa_tail_cleanup_001/make_request.py request 20261025[-R2]   # after merge to main:
       python3 cloud/pa_tail_cleanup_001/make_request.py launch 20261025[-R2]
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/pa_tail_cleanup_001/'
DEPENDENCIES = [P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_pa_tail_cleanup.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'PATAIL-CLEANUP-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Remove two leftover always-on tasks (coordinator 25.12, owner approved in chat): 289870 (CRM menu labels preview 51570037951) and 290058 (nscli install 51749445041, left enabled after REMOTE_PENDING_TRIGGER_290058); both keep restarting in Starting, seen by the read-only probes BOTSTATE-PROBE-20261225 and LOGISTDB-20261225. The controller refuses unless exactly these two targets are pinned and no kept task is targeted, snapshots the always-on list, GETs each task, checks id, description and command against the pinned values, DELETEs only on an exact match, GETs again for 404, snapshots the list after, and checks that the CRM bot (266084) is running and the monitor (270984) is still listed. No other task, no file, site or CRM change.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': False, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'PATAIL cleanup'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'PATAIL-CLEANUP-' + day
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
