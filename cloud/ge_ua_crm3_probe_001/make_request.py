#!/usr/bin/env python3
"""Write tasks/requests/GE-UA-CRM3-PROBE-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/ge_ua_crm3_probe_001/make_request.py request <suffix>
       python3 cloud/ge_ua_crm3_probe_001/make_request.py launch  <suffix>
"""
import datetime
import hashlib
import json
import re
import sys

P = 'cloud/ge_ua_crm3_probe_001/'
DEPENDENCIES = [P + 'make_request.py']
TESTS = [P + 'test_probe.py']
HEX64 = re.compile(r'[0-9a-f]{64}')


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'GE-UA-CRM3-PROBE-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1,
        'control_plane_version': 'TASK107-R2',
        'description': 'Read-only diagnostics after the failed GE-UA-CRM3-INSTALL-20261215-R2 (run 49448210675, PythonAnywhere HTTP 403 on install and rollback; coordinator asked for this probe): GET requests only with the PythonAnywhere API token from the Actions environment. Reports the CRM bot (always-on 266084) enabled/state, the list of always-on tasks (quota), the server receipts and install-journal stage of that run, and the live kabinet.html / logistika_work.html fingerprints. No site, CRM, HTML, media, task or bot change; no transaction opened.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES,
                      'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 600},
                'production_required': False, 'read_only': False, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'GE-UA-CRM3 read-only probe'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'GE-UA-CRM3-PROBE-' + day
    path = 'tasks/requests/%s.json' % task
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    stamp = now.strftime('%Y%m%dT%H%M%SZ')
    value = {'action': 'RUN_EXACT_TASK', 'created_at': now.strftime('%Y-%m-%dT%H:%M:%SZ'),
             'expires_at': (now + datetime.timedelta(minutes=115)).strftime('%Y-%m-%dT%H:%M:%SZ'),
             'mode_epoch': json.load(open('state/EXECUTION_MODE.json'))['mode_epoch'],
             'nonce': (task + '-' + stamp).lower(), 'owner_authorized': True, 'production_allowed': False,
             'request_path': path, 'request_sha256': sha(path), 'schema_version': 'UA-ART-AUTOSTART-LAUNCH-1',
             'task_id': task}
    marker = 'tasks/launch/AUTO-%s-%s.json' % (task, stamp)
    with open(marker, 'x') as handle:
        handle.write(json.dumps(value, indent=2, sort_keys=True) + '\n')
    return marker


if __name__ == '__main__':
    cmd, day = sys.argv[1], sys.argv[2]
    if cmd == 'request':
        print(request(day))
    elif cmd == 'launch':
        print(launch(day))
    else:
        raise SystemExit('unknown command')
