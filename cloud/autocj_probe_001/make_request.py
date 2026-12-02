#!/usr/bin/env python3
"""Write tasks/requests/AUTOCJ-PROBE-<suffix>.json and its launch marker (run from the repository root).

Usage: python3 cloud/autocj_probe_001/make_request.py request 20261025[-R2]   # after merge to main:
       python3 cloud/autocj_probe_001/make_request.py launch 20261025[-R2]
"""
import datetime
import hashlib
import json
import sys

P = 'cloud/autocj_probe_001/'
DEPENDENCIES = [P + 'source_remote.py', P + 'bootstrap.py', P + 'make_request.py', P + 'transport.py']
TESTS = [P + 'test_autocj_probe.py']


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def request(day):
    task = 'AUTOCJ-PROBE-' + day
    value = {
        'ai_requested': False, 'changed_paths': [P + day + '.json'], 'complexity': 1, 'control_plane_version': 'TASK107-R2',
        'description': 'Read-only probe, AUTOCJ-001 step 2 (owner 2026-12-01T20:40:04Z, session 52 chat, event '
                       '663af48d-da64-46bf-b9ef-e2d982bacfb1: «Один раз захожу в ваш кабинет AutoCJ, только читаю историю '
                       'покупок и карточку Nissan Note NE12-212514, на сайт и в CRM ничего не пишу. Запускать?» — «Да»; '
                       'coordinator conditions). Bounded run in the existing private inbox: upload this package, run '
                       'source_remote.py once in a temporary always-on task (removed after its receipt; never the CRM bot). '
                       'One login to autocj.co.jp in headless Chrome (its own User-Agent) with ONLY the owner account saved last in '
                       'the bot (auction_logins.json, read only; R3 2026-12-01 refused both saved accounts, no captcha; '
                       'owner 2026-12-02T05:38:42Z, session 52 chat, event e034222a-a658-4a89-9fb7-c76091d7b456: «Делаю ещё одну попытку '
                       'входа в ваш кабинет AutoCJ последним сохранённым логином, только чтение, а если сайт откажет — '
                       'записываю причину?» — «да» (his AutoCJ login is the e-mail one); coordinator «можно» 2026-12-02 for '
                       'this single attempt; stop without retry on a captcha, code or '
                       'block); then one read of the my-page and purchases pages and the Nissan Note NE12-212514 page '
                       '(cleaned text, photo count); if refused, the reason only (page path, status codes of the site\'s /api/ '
                       'calls, visible text with login and password masked). No '
                       'login or password in the report; no download, no AI call; no account, site, CRM, source, HTML, media '
                       'or bot change.',
        'execution': {'controller_path': P + 'controller.py', 'controller_sha256': sha(P + 'controller.py'),
                      'dependency_paths': DEPENDENCIES, 'evidence_paths': [P + day + '.json', 'state/receipts/%s.json' % task],
                      'file_sha256': {f: sha(f) for f in DEPENDENCIES + TESTS}, 'production_required': False,
                      'receipt_path': 'state/receipts/%s.json' % task, 'test_paths': TESTS, 'timeout_seconds': 900},
        'production_required': False, 'read_only': False, 'requested_min_class': 'STANDARD',
        'storage_required_bytes': 33554432, 'task_id': task, 'title': 'AutoCJ login probe'}
    path = 'tasks/requests/%s.json' % task
    with open(path, 'x') as handle:
        handle.write(json.dumps(value, sort_keys=True, separators=(',', ':')))
    return path


def launch(day):
    task = 'AUTOCJ-PROBE-' + day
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
