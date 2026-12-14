#!/usr/bin/env python3
"""Write tasks/requests/BOTHDUMP-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/bot_handler_dump_001/make_request.py request 20261209   # after merge to main:
       python3 cloud/bot_handler_dump_001/make_request.py launch 20261209
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/bot_handler_dump_001/'
DEPENDENCIES = [P + 'source_remote.py', P + 'bootstrap.py', P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_handler_dump.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'BOTHDUMP-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Read-only RUNTIME handler dump to find why the storefront /start beats start_link in the LIVE '
                       'bot. Runs through a one-shot scheduled task in the existing private inbox (created at the next '
                       'minute, polled for its receipt, then removed) — no always-on slot, the live bot process is never '
                       'touched. source_remote.py first reads the live entrypoint files (start_safe.py, run_all.py) for '
                       'structure only (sha/size/imports/defs and which lines spawn a child or build an app, all masked). '
                       'It then builds the REAL Application in-process by running the true entrypoint under hard guards: '
                       'subprocess/os.fork/os.exec/os.system/os.popen and socket.connect are replaced with functions that '
                       'raise, and telegram Application.run_polling/run_webhook/initialize/start (and Updater.start_polling) '
                       'are replaced with functions that capture the assembled Application and raise before the event loop '
                       'starts. So the bot never goes online, nothing is sent, no network, no child process. It then reads '
                       'Application.handlers = {group: [handler]} and reports, per group, each handler type, callback '
                       '(module.qualname), command name(s) and chat-type filter, plus which groups hold start_link, '
                       'start_screen and _zaglushka. Tokens, 4+ digit runs and string-literal contents are masked. '
                       'Nothing is written on the server; no Telegram, CRM, site, source or bot change. '
                       'remote_write_count is always 0.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': True, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 67108864, 'task_id': task, 'title': 'Runtime handler-group dump of the live bot (scheduled, read-only)'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'BOTHDUMP-' + day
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
