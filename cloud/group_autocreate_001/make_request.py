#!/usr/bin/env python3
"""Write tasks/requests/AUTOCREATE-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/group_autocreate_001/make_request.py request 20261210 dryrun
       python3 cloud/group_autocreate_001/make_request.py launch 20261210
`mode` is one of dryrun | run | install (see controller.py).
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/group_autocreate_001/'
DEPENDENCIES = [P + 'creator.py', P + 'transport.py', P + 'make_request.py']
TESTS = [P + 'test_autocreate.py', P + 'test_controller.py']
DESCRIPTIONS = {
    'dryrun': 'Preview only: upload the auto group creator to the host and run it once in dry-run — it reports which '
              'real clients have an auto-search request but no bound Telegram group yet, and creates NOTHING. No '
              'writes, no permanent task, bot not touched. PII-safe (ids/booleans/counts).',
    'run': 'Run the auto group creator once for real: for each currently-eligible client the work account creates ONE '
           'group «{Name} · UA ART», makes the bot admin, adds the client (by CRM phone, else @nick), best-effort adds '
           'manager Oleg, and binds via alerts.link_group. Any client not on Telegram / blocked by privacy is skipped '
           'and leaves no partial group. The live bot job then delivers the approved greeting + request echo + cars. '
           'At most 5 per run. PII-safe.',
    'adopt': 'Bind EXISTING groups only, never create: for each eligible (unbound) client, if the work account is a '
             'member of a group that also holds the client and the bot, bind THAT group (link_group) + lock read-only + '
             'welcome. Used when the owner adds the work account to his existing group. Writes alerts.db bind + lock. '
             'PII-safe (ids/booleans/counts).',
    'off': 'Emergency stop: remove the always-on auto-creator loop and any hourly fallback scheduled task. No upload, '
           'no Telegram calls, no group creation — just stops the running process. Reversible by re-installing.',
    'diag': 'Read-only diagnostics: upload the creator and run it once in diag mode — reports, per bound client '
            '(ids/booleans/counts only, no names/phones/titles), whether the title is the approved «· UA ART» or the '
            'old one, request/welcome state, and group membership (work account / bot / Oleg) where visible. No writes.',
    'install': 'Go live: upload the creator, install the PERMANENT hourly scheduled task (idempotent — replaces any '
               'earlier copy), and run one immediate real pass. From then on the host creates every new client\'s '
               'group by itself each hour (work account + bot admin + client + manager Oleg best-effort + direct '
               'bind), with no manual step and no reliance on the broken /start. Reversible: delete the scheduled '
               'task. PII-safe.'}


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day, mode):
    assert mode in ('dryrun', 'run', 'install', 'diag', 'off', 'adopt'), mode
    task = 'AUTOCREATE-' + day
    value = {
        'ai_requested': False, 'autocreate_mode': mode, 'changed_paths': [P + day + '.json'], 'complexity': 1,
        'control_plane_version': 'TASK107-R2', 'description': DESCRIPTIONS[mode],
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES,
                      'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': mode in ('dryrun', 'diag'), 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task,
        'title': 'Auto group creator — ' + mode}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'AUTOCREATE-' + day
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
    day = sys.argv[2]
    print(request(day, sys.argv[3]) if action == 'request' else launch(day))
