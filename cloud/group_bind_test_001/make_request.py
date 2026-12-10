#!/usr/bin/env python3
"""Write tasks/requests/BINDTEST-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/group_bind_test_001/make_request.py request 20261209   # after merge to main:
       python3 cloud/group_bind_test_001/make_request.py launch 20261209
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/group_bind_test_001/'
DEPENDENCIES = [P + 'source_remote.py', P + 'bootstrap.py', P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_bind_test.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'BINDTEST-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Owner-approved clean restart of the client bot + read-only health check (owner said «Давай» '
                       '10.12). The controller (holds the PA API token) POSTs always_on/266084/restart/ — a reversible '
                       'restart of the client bot always-on task (~1 min; it comes back up on its own, which is the '
                       'rollback). This clears any stuck polling state so the freshly re-registered process handles the '
                       'next /start. Then a one-shot scheduled task runs source_remote.py on the host, which only READS: '
                       'it waits for a FRESH startup snapshot of ua_handler_diag.json (proves run_all re-ran and '
                       're-installed handlers), reports the handler groups of that fresh process (is start_link present), '
                       'and reads the work account identity (get_me). No group is created, no Telegram message is sent, '
                       'and nothing is written to the site or CRM — remote_write_count stays 0. The controlled /start '
                       'bind test is a separate later step.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': False, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Bot clean restart + health check (owner-approved)'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'BINDTEST-' + day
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
