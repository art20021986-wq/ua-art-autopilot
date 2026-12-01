#!/usr/bin/env python3
"""Write tasks/requests/ADS-PAUSE-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/ads_pause_001/make_request.py request 20261201[-R2] [resume]   # pause unless «resume» is given
       python3 cloud/ads_pause_001/make_request.py launch 20261201[-R2]             # after merge to main
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/ads_pause_001/'
DEPENDENCIES = [P + 'source_remote.py', P + 'source_check.py', P + 'bootstrap.py', P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_ads_pause.py']
CAMPAIGNS = ('«Пошук — Україна — Корея (UA ART)» and «Пошук — США (UA ART)» (and «Пошук — Японія (UA ART)» if it '
             'exists)')
WHAT = {
    'pause': 'Owner 2026-12-01 (event b6acdca3: «временно отключи рекламу; пусть заполняет все ключевые слова»): pause '
             'for now the Search campaigns %s. ' % CAMPAIGNS,
    'resume': 'Owner\'s word to turn the ads back on: resume the paused Search campaigns %s. ' % CAMPAIGNS}
FROM_TO = {'pause': ('ENABLED', 'PAUSED'), 'resume': ('PAUSED', 'ENABLED')}


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day, action='pause'):
    task = 'ADS-PAUSE-' + day
    start, target = FROM_TO[action]
    value = {
        'action': action, 'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1,
        'control_plane_version': 'TASK107-R2',
        'description': WHAT[action] + 'Bounded run in the existing private inbox: upload this package, run '
                       'source_remote.py once in a temporary always-on task (removed after its receipt; never the CRM '
                       'bot) which reads the campaigns and sends one all-or-nothing googleAds:mutate with one '
                       'CampaignOperation update (mask status, value %s) per campaign that is %s (re-run: 0 '
                       'operations). Campaign level only: ad groups, ads, keywords, negatives, budget, bidding, ceiling '
                       'and networks are not sent and are checked before/after (the nightly keyword loader keeps '
                       'filling the campaigns). No site, CRM or bot change.' % (target, start),
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': False, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task,
        'title': 'Google Ads campaigns ' + ('paused' if action == 'pause' else 'resumed')}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'ADS-PAUSE-' + day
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
    if action == 'request':
        mode = sys.argv[3] if len(sys.argv) > 3 else 'pause'
        if mode not in FROM_TO:
            raise SystemExit('ACTION: pause or resume')
        print(request(day, mode))
    else:
        print(launch(day))
