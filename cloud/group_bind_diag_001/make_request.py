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
        'description': 'Read-only hunt for the stale DUPLICATE client-bot process. R4 proved a second process (old code: '
                       'storefront reply, no group bind, no HANDLERDIAG diagnostic) serves the client bot and survives the '
                       'always-on 266084 restart. This probe writes NOTHING (no link_code, no /start, no delete) and only '
                       'READS the host: (1) every copy of the bot entry files (run_all.py/lead_bot.py/ua_lot_alerts_bot.py/'
                       'start_safe.py/team_bot.py) under /home/Carix with sha8/mtime and whether it carries the current '
                       'HANDLERDIAG+start_link (to spot an OLD copy a rogue process runs); (2) lock/pid files (a PID pins '
                       'the live process; two PIDs = duplicate); (3) the tail and signal lines of the bot logs (polling '
                       'start, PIDs, Conflict, restart/singleton); (4) a live getUpdates conflict peek; plus the controller '
                       'lists always-on tasks and consoles and scans console output for a poller. Tokens/ids masked '
                       'throughout. Goal: locate the duplicate so it can be removed directly (no token change). One-shot '
                       'scheduled task.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': True, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Hunt the duplicate client-bot process (read-only)'}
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
