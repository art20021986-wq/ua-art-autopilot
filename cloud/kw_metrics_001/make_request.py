#!/usr/bin/env python3
"""Write tasks/requests/KW-METRICS-<suffix>.json and its launch marker; publish the result (run from the repository root).

Usage: python3 cloud/kw_metrics_001/make_request.py request 20261129[-R2] [extra_list.txt]
       python3 cloud/kw_metrics_001/make_request.py launch 20261129[-R2]    # after merge to main
       python3 cloud/kw_metrics_001/make_request.py publish 20261129[-R2]   # after the run: copy the report to
                                                                            # cloud/auction_seo_001/keywords.json
The keyword list (the «Ядро запросов» section of cloud/auction_seo_001/plan.md, plus the optional extra list file) is
put into the request itself, so the request's sha256 pins exactly what is asked.
"""
import datetime
import hashlib
import json
import sys

import keywords as kw

P = 'cloud/kw_metrics_001/'
PLAN = 'cloud/auction_seo_001/plan.md'
TARGET = 'cloud/auction_seo_001/keywords.json'
DEPENDENCIES = [P + n for n in ('source_remote.py', 'source_check.py', 'keywords.py', 'bootstrap.py', 'transport.py',
                                'make_request.py')]
TESTS = [P + 'test_kw_metrics.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day, extra=None):
    task = 'KW-METRICS-' + day
    evidence = P + 'keywords-%s.json' % day
    sources = [PLAN] + ([extra] if extra else [])
    words = kw.build(open(PLAN, encoding='utf-8').read(), open(extra, encoding='utf-8').read() if extra else None)
    value = {
        'ai_requested': False, 'changed_paths': [evidence], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Read-only keyword search volumes (AUCTION-SEO-001, session 44). Bounded run in the existing '
                       'private inbox: upload this package with the keyword list below, run source_remote.py once in a '
                       'temporary always-on task (removed after its receipt; never the CRM bot) which, with the keys file '
                       'on the server, gets an access token and makes only reading Google Ads API calls: the account '
                       'currency (googleAds:search) and KeywordPlanIdeaService.GenerateKeywordHistoricalMetrics for '
                       'Ukraine, Google Search, the last 12 months, one request per language (uk, ru) and per chunk of '
                       'at most 10,000 keywords. Report: average monthly searches, competition, top-of-page bids (UAH), '
                       'monthly volumes and close variants. No key value in the report; nothing is created, changed or '
                       'spent; no site, CRM or bot change.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [evidence, 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'keywords': words, 'keywords_sources': {f: sha(f) for f in sources},
        'production_required': False, 'read_only': False, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Keyword search volumes (read-only)'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x', encoding='utf-8') as handle:
        handle.write(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'KW-METRICS-' + day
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


def publish(day):
    """The run's report, unchanged, at the path session 44 reads (the run may only write inside its package)."""
    data = open(P + 'keywords-%s.json' % day, 'rb').read()
    if json.loads(data).get('status') not in ('PASS', 'PARTIAL'):
        raise SystemExit('REPORT_NOT_PASS')
    with open(TARGET, 'wb') as handle:
        handle.write(data)
    return TARGET


if __name__ == '__main__':
    action, day = sys.argv[1], sys.argv[2]
    print({'request': lambda: request(day, *sys.argv[3:4]), 'launch': lambda: launch(day),
           'publish': lambda: publish(day)}[action]())
