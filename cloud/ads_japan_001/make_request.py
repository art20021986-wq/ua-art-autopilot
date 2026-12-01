#!/usr/bin/env python3
"""Write tasks/requests/ADS-JAPAN-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/ads_japan_001/make_request.py request 20261129[-R2]   # after merge to main:
       python3 cloud/ads_japan_001/make_request.py launch 20261129[-R2]
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/ads_japan_001/'
DEPENDENCIES = [P + 'source_remote.py', P + 'source_check.py', P + 'keywords_jpus.py', P + 'bootstrap.py', P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_ads_japan.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'ADS-JAPAN-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Owner 2026-11-29 «да» (event a8fbf17b-25c5-43c6-b69e-8f049ccb63aa) to the Search campaign «Пошук — '
                       'Японія (UA ART)»: 100 UAH/day, Maximize clicks with a 2 UAH ceiling, created PAUSED (owner '
                       '2026-12-01, event b6acdca3: ads off for now, keywords keep loading; turned on later by ADS-PAUSE '
                       'action resume), and the Japan keyword plan (7 133 keywords in 42 groups). Bounded run in the existing private inbox: upload this package, '
                       'run source_remote.py once in a temporary always-on task (removed after its receipt; never the CRM '
                       'bot) which creates, only if missing, the budget and campaign (Google Search and search partners, no '
                       'display; the USA campaign\'s places, languages, schedule, negatives and sitelinks) in one '
                       'all-or-nothing mutate, then the missing groups with one ad each (uk to the Ukrainian, ru to the '
                       'Russian Japan page) and the missing keywords (phrase, chunks of 600, partialFailure, nothing '
                       'twice; a quota answer stops sending). The USA and Korea campaigns are only read. No site, CRM or '
                       'bot change.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': False, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Google Ads Japan campaign and keywords'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'ADS-JAPAN-' + day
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
