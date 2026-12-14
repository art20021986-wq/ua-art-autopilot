#!/usr/bin/env python3
"""Write tasks/requests/ADVADMIN-READPROBE-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/advisor_readprobe_001/make_request.py request <suffix> [BUNDLE_SHA256] [BACKUP_SHA256]
       python3 cloud/advisor_readprobe_001/make_request.py launch  <suffix>
"""
import datetime
import hashlib
import json
import re
import sys

P = 'cloud/advisor_readprobe_001/'
# pa_readprobe.py and its imports live in cloud/advisor_admin_001/; the controller runs that script by path at
# runtime (a trusted main file), so only this package's own .py files are the declared execution closure.
DEPENDENCIES = [P + 'make_request.py']
TESTS = [P + 'test_readprobe_wrap.py']
HEX64 = re.compile(r'[0-9a-f]{64}')


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day, probe_args):
    for a in probe_args:
        if not HEX64.fullmatch(a):
            raise ValueError('BUNDLE/BACKUP must be 64 hex: ' + a)
    task = 'ADVADMIN-READPROBE-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1,
        'control_plane_version': 'TASK107-R2',
        'description': 'Read-only diagnostics (coordinator): run the advisor pa_readprobe helper once in the runner '
                       'with the PythonAnywhere API token from the Actions environment — GET requests only, no write of '
                       'any kind. Reports the CRM bot (266084) state, leftover advadmin always-on tasks, the live state '
                       'of ua_site_managers.py and ua_site_roles.py (AFTER_applied / BEFORE_original) and the '
                       'install-journal stage for the given bundle and backup. No site, CRM, HTML, media, task or bot '
                       'change; no transaction opened.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES,
                      'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 600},
        'probe_args': probe_args,
        'production_required': False, 'read_only': False, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'ADVADMIN readprobe'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'ADVADMIN-READPROBE-' + day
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
        print(request(day, sys.argv[3:]))
    elif cmd == 'launch':
        print(launch(day))
    else:
        raise SystemExit('unknown command')
