#!/usr/bin/env python3
"""Write the BOTCRM-REMOVE-CLIENT requests and their launch markers (run from the repository root).

Usage: python3 cloud/botcrm_remove_client_001/make_request.py preview            # read-only «before»
       python3 cloud/botcrm_remove_client_001/make_request.py launch RMCLIENT-PREVIEW-20261210
       python3 cloud/botcrm_remove_client_001/make_request.py apply              # guarded single-row delete
       python3 cloud/botcrm_remove_client_001/make_request.py launch RMCLIENT-APPLY-20261210
Each launch marker is a separate one-file commit (owner-approved; coordinator «можно» per run).
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/botcrm_remove_client_001/'
PREVIEW_TASK = 'RMCLIENT-PREVIEW-20261210'
APPLY_TASK = 'RMCLIENT-APPLY-20261210'
DEPENDENCIES = [P + n for n in ('client_delete.py', 'source_remote.py', 'bootstrap.py', 'transport.py', 'make_request.py')]
TESTS = [P + n for n in ('test_client_delete.py', 'test_remove_client.py')]


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def _execution(task):
    return {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
            'dependency_paths': DEPENDENCIES,
            'evidence_paths': [P + task + '.json', 'state/receipts/%s.json' % task],
            'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS},
            'production_required': False, 'receipt_path': 'state/receipts/%s.json' % task,
            'test_paths': TESTS, 'timeout_seconds': 900}


def _request(task, read_only, description, title):
    value = {'ai_requested': False, 'changed_paths': [P + task + '.json'], 'complexity': 1,
             'control_plane_version': 'TASK107-R2', 'description': description, 'execution': _execution(task),
             'production_required': False, 'read_only': read_only, 'requested_min_class': 'STANDARD',
             'storage_required_bytes': 33554432, 'task_id': task, 'title': title}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def preview():
    return _request(
        PREVIEW_TASK, True,
        'BOTCRM-REMOVE-CLIENT preview (owner 2026-12-10, session 54): READ-ONLY «before» of the auction clients. '
        'Opens clients.db read-only and reports, PII-safe (initials + last 4 digits; set fingerprint), the client '
        'count and list, that the card +380992222002 («Боровинський Артём») is present, that the owner\'s MANAGER '
        'record is in a separate managers.db, and the count of that phone\'s bids (left untouched). No write, no '
        'Telegram, no site/CRM-vehicle change. Runs once via a one-shot scheduled task.',
        'Preview: before-list for client +380992222002 removal')


def apply():
    return _request(
        APPLY_TASK, False,
        'BOTCRM-REMOVE-CLIENT apply (owner 2026-12-10, session 54): delete exactly the one auction-client card '
        '+380992222002 («Боровинський Артём») from clients.db. Backs up clients.db first, then DELETE WHERE '
        'phone=+380992222002 under guards (surname name-marker, rowcount==1), then verifies the remaining client '
        'set and fingerprint are unchanged and that managers.db (the owner\'s manager record) and bids.db are '
        'byte-identical. Orphan bids are NOT deleted (only the card was asked for) — their count is reported. '
        'Reports before/after (masked). Only clients.db is written. Runs once via a one-shot scheduled task.',
        'Apply: remove client card +380992222002')


def launch(task):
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
    action = sys.argv[1]
    if action == 'preview':
        print(preview())
    elif action == 'apply':
        print(apply())
    elif action == 'launch':
        print(launch(sys.argv[2]))
    else:
        raise SystemExit('ACTION')
