#!/usr/bin/env python3
"""Write tasks/requests/GLOVIS-LOGIN-PROBE-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/glovis_login_probe_001/make_request.py request 20261025[-R2]   # after merge to main:
       python3 cloud/glovis_login_probe_001/make_request.py launch 20261025[-R2]
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/glovis_login_probe_001/'
DEPENDENCIES = [P + 'source_remote.py', P + 'bootstrap.py', P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_glovis_probe.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'GLOVIS-LOGIN-PROBE-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Read-only probe (owner 2026-11-30T07:24:09Z, session 40 chat, event dceaeefd-f447-4e8f-b146-b6ec971243c3: '
                       '«Glovis разрешили нашему сайту автоматически входить вашим аккаунтом и брать у них список машин?» — '
                       '«да, конечно»; coordinator conditions). Bounded run in the existing private inbox: upload this package, '
                       'run source_remote.py once in a temporary always-on task (removed after its receipt; never the CRM bot). '
                       'One login to autobell.co.kr with one owner account (member number, not yet tried on Glovis) the way '
                       'the site does it (checkMemberType, token); stop without retry on an SMS/e-mail code, captcha or '
                       'refusal; then one read of the next auction and its exhibited-car list (shape and three cleaned rows). '
                       'Marks the attempt next to the Lotte mark in /home/Carix/auction_login_sites.json (600). Honest client '
                       'name, a pause between requests. No login or password in the report; no bid; no account, site, CRM, '
                       'source, HTML, media or bot change.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': False, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Glovis login probe'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'GLOVIS-LOGIN-PROBE-' + day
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
