#!/usr/bin/env python3
"""Write tasks/requests/LOGISTDB-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/logistics_db_probe_001/make_request.py request 20261225   # after merge to main:
       python3 cloud/logistics_db_probe_001/make_request.py launch 20261225
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/logistics_db_probe_001/'
DEPENDENCIES = [P + 'source_remote.py', P + 'bootstrap.py', P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_logistics_db.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'LOGISTDB-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Read-only logistics.db check: which car-shipment orders exist and did the logistics greeting '
                       'reach the car group? In a bounded temporary task in the existing private inbox (removed after its '
                       'receipt; never the live bot), source_remote.py opens /home/Carix/logistics/logistics.db and '
                       '/home/Carix/auction_clients/alerts.db in SQLite READ-ONLY mode (file:...?mode=ro — never the live '
                       'modules, so no schema is created or migrated and nothing is written) and reports ONLY ids, route '
                       'numbers, origin/dest, timestamps and booleans: orders total / active / on-route / accepted / ready '
                       '/ cancelled; per recent order whether the "accepted" greeting notification is recorded in feed and '
                       'whether the contact has a logistics_group / chat_id bound (masked tails only). No car model, VIN, '
                       'phone, client name or full chat id is ever emitted. Nothing is sent or written; '
                       'remote_write_count is always 0; no Telegram, CRM, source or bot change.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': True, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task,
        'title': 'Read-only logistics.db check (shipment greeting audit)'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'LOGISTDB-' + day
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
