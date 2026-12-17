#!/usr/bin/env python3
"""Write tasks/requests/ADVADMIN2-CREDSEND-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/advadmin2_credsend_001/make_request.py request 20261217[-R2]   # after merge to main:
       python3 cloud/advadmin2_credsend_001/make_request.py launch 20261217[-R2]
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/advadmin2_credsend_001/'
DEPENDENCIES = [P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_credsend.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'ADVADMIN2-CREDSEND-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Deliver the «zina» and «olya» site logins to the owner in his private Telegram via the team bot '
                       '(owner request 17.12). Reads cloud/advisor_admin_002/deployment_install.json for '
                       'advisor.credential_path + advisor.logins, GETs that one inbox file and the bot token from '
                       'PythonAnywhere, and sends ONE private Telegram message per login to the owner (OWNER_ID) with the '
                       'login and password. The passwords are never printed to the run log, never written to the repo, '
                       'never to any public place — only into the owner private DM. Output and receipt carry {sent, chat, '
                       'logins} only. No site, CRM, bot-state or file change.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': False, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Zina and Olya credential send'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'ADVADMIN2-CREDSEND-' + day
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
