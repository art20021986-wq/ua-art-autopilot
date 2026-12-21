#!/usr/bin/env python3
"""Write tasks/requests/DELIVPROBE-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/delivery_jobqueue_probe_001/make_request.py request 20261221   # after merge to main:
       python3 cloud/delivery_jobqueue_probe_001/make_request.py launch 20261221
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/delivery_jobqueue_probe_001/'
DEPENDENCIES = [P + 'source_remote.py', P + 'bootstrap.py', P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_delivery_probe.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'DELIVPROBE-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Read-only runtime check: why do auto-search cars reach NOBODY. In a bounded temporary task in the '
                       'existing private inbox (removed after its receipt; never the live bot 266084), source_remote.py '
                       'reproduces the live client-bot assembly with lead_bot.build_application() in that temp process and '
                       'reports: whether app.job_queue is None, whether the delivery jobs ua-lot-alerts-004 and '
                       'ua-lot-alerts-fresh-001 are scheduled on it, the telegram version and whether telegram.ext.JobQueue '
                       'and apscheduler import (the [job-queue] extra), whether the live bot process is alive and its start '
                       'time, counts of two known warning strings in home log files (counts only, no log line), and per '
                       'linked group the chat_id, request count and total cars posted (counts only). It never touches, '
                       'restarts, reloads or connects the live bot; nothing is sent or written. Only versions, booleans, '
                       'counts, ids and exception-type names are reported; no tokens, names, phones, chat content or source.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': True, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task,
        'title': 'Why auto-search cars reach nobody: delivery job_queue check (read-only)'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'DELIVPROBE-' + day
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
