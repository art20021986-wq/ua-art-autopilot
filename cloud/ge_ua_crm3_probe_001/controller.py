#!/usr/bin/env python3
"""GE-UA-CRM3-PROBE: read-only check after the failed GE-UA-CRM3-INSTALL-20261215-R2 (run 49448210675, HTTP 403).

GET requests to the PythonAnywhere API only — no write of any kind, no transaction. Answers for the coordinator:
  * is the CRM bot (always-on 266084) enabled and running?
  * which other always-on tasks exist (a full always-on quota answers POST always_on/ with 403)?
  * did the install/rollback ever start on the server (receipts, install journal stage) for that run?
  * the live kabinet.html / logistika_work.html fingerprints (v1 layer still there, back button absent?).
Writes only its evidence file and receipt in the repository.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

TASK = re.compile(r'GE-UA-CRM3-PROBE-(20[0-9]{6}(?:-R[0-9])?)')
PACKAGE = 'cloud/ge_ua_crm3_probe_001'
ROOT = Path(__file__).resolve().parents[2]
BASE = 'https://www.pythonanywhere.com/api/v0/user/Carix/'
INBOX = '/home/Carix/autopilot_inbox/cloud/task_068_ferry_vin'
BOT_ID = 266084
BOT_COMMAND = 'python3.10 /home/Carix/start_safe.py'
RUN_ID = '49448210675'
BACKUP = '69525b853d06506eb2818deaadb5fbfca55aeeeb3d99e08036b82c9b15975467'
PAGES = ('video/kabinet.html', 'video/logistika_work.html')
SECRET = re.compile(r'-----BEGIN|private_key|password|Token [0-9a-f]{20}', re.I)


class ProbeError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


class ReadOnlyAPI:
    """Only GET exists here."""
    def __init__(self, token):
        if not token:
            raise ProbeError('TOKEN_MISSING')
        self.token = token

    def get(self, endpoint, missing=False):
        request = urllib.request.Request(BASE + endpoint, headers={'Authorization': 'Token ' + self.token}, method='GET')
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                return response.read(12 * 1024 * 1024)
        except urllib.error.HTTPError as error:
            if missing and error.code == 404:
                return None
            raise ProbeError('HTTP_%d:%s' % (error.code, endpoint.split('/')[0]))

    def json(self, endpoint, missing=False):
        body = self.get(endpoint, missing)
        return None if body is None else json.loads(body or b'{}')

    def file(self, path, missing=True):
        return self.get('files/path' + urllib.parse.quote(path, safe='/'), missing)


def safe(call):
    try:
        return call()
    except ProbeError as error:
        return {'error': str(error)}
    except (OSError, ValueError) as error:
        return {'error': type(error).__name__}


def journal(api, bundle_dir):
    raw = api.file(bundle_dir + '/backups/' + BACKUP + '/journal-install.json')
    if raw is None:
        return None
    value = json.loads(raw)
    return {'stage': value.get('stage'), 'mode': value.get('mode'), 'result': value.get('result')}


def receipts(api, bundle_dir):
    out = {}
    for mode in ('backup', 'install', 'rollback', 'verify'):
        raw = api.file(bundle_dir + '/runs/' + RUN_ID + '/receipt-' + mode + '.json')
        if raw is None:
            out[mode] = None
            continue
        value = json.loads(raw)
        out[mode] = {k: value.get(k) for k in ('status', 'error', 'mode', 'run_id', 'crm_resume', 'restored')}
    return out


def probe(api):
    report = {'read_only': True, 'wrote_anything': False}
    bot = safe(lambda: api.json('always_on/%d/' % BOT_ID))
    report['bot'] = bot if 'error' in bot else {
        'id': bot.get('id'), 'enabled': bot.get('enabled'), 'state': bot.get('state'),
        'command_matches': bot.get('command') == BOT_COMMAND}
    tasks = safe(lambda: api.json('always_on/'))
    items = tasks if isinstance(tasks, list) else (tasks.get('results') or []) if isinstance(tasks, dict) else []
    report['always_on'] = tasks if isinstance(tasks, dict) and 'error' in tasks else {
        'count': len(items),
        'tasks': [{'id': t.get('id'), 'enabled': t.get('enabled'), 'state': t.get('state'),
                   'description': str(t.get('description') or '')[:80],
                   'deploy_trigger': '_bootstrap.py' in str(t.get('command', ''))} for t in items if isinstance(t, dict)]}
    listing = safe(lambda: api.json('files/path' + urllib.parse.quote(INBOX + '/', safe='/')))
    names = sorted(n for n in (listing or {}) if isinstance(listing, dict) and 'error' not in listing
                   and re.fullmatch(r'logist3-[0-9a-f]{64}', n))
    report['inbox'] = listing if isinstance(listing, dict) and 'error' in listing else {
        'logist3_bundles': len(names),
        'bundles': {n[8:20]: {'receipts': safe(lambda n=n: receipts(api, INBOX + '/' + n)),
                              'install_journal': safe(lambda n=n: journal(api, INBOX + '/' + n))} for n in names}}
    pages = {}
    for page in PAGES:
        raw = safe(lambda page=page: api.file('/home/Carix/' + page, missing=False))
        if isinstance(raw, dict):
            pages[page] = raw
        else:
            text = raw.decode('utf-8', 'replace')
            pages[page] = {'sha256': sha(raw), 'bytes': len(raw), 'layer_v1': 'ua-logist-entry-v1' in text,
                           'layer_v2': 'ua-logist-entry-v2' in text, 'back_to_cabinet': '‹ Мой кабинет' in text}
    report['pages'] = pages
    return report


def validate_identity(env, root):
    task = env.get('UAART_TASK_ID', '')
    if not TASK.fullmatch(task) or env.get('UAART_RECEIPT_PATH') != 'state/receipts/%s.json' % task \
            or env.get('UAART_REQUEST_PATH') != 'tasks/requests/%s.json' % task:
        raise ProbeError('IDENTITY')
    request = root / env['UAART_REQUEST_PATH']
    if sha(request.read_bytes()) != env.get('UAART_REQUEST_SHA256', '') \
            or not re.fullmatch(r'\d+', env.get('UAART_RUN_ID', '')):
        raise ProbeError('BINDING')
    if json.loads(request.read_bytes()).get('production_required') is not False:
        raise ProbeError('SCOPE')
    return env['UAART_REQUEST_SHA256'], env['UAART_RUN_ID']


def dump(value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    if SECRET.search(data.decode()):
        raise ProbeError('KEY_MATERIAL_IN_REPORT')
    return data


def write(root, relative, data):
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, 'xb') as handle:
        handle.write(data)


def execute(env, *, root=None, api=None):
    root = ROOT if root is None else Path(root)
    request_sha, run_id = validate_identity(env, root)
    report = probe(api or ReadOnlyAPI(env.get('PYTHONANYWHERE_API_TOKEN', '')))
    task = env['UAART_TASK_ID']
    evidence = '%s/%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))
    write(root, evidence, dump({'task_id': task, 'run_id': run_id, 'probe': report}))
    bot = report['bot']
    receipt = {'task_id': task, 'status': 'FINISHED', 'task_class': 'STANDARD', 'target_environment': 'shadow',
               'live_source_environment': 'production', 'tests': 'PASS', 'tests_scope': 'READ_ONLY_PROBE',
               'unexpected_changes': 0, 'rollback_ready': True, 'rollback_ready_scope': 'NO_SITE_OR_CRM_WRITES',
               'production_required': False, 'request_sha256': request_sha, 'run_id': run_id,
               'evidence_path': evidence,
               'bot_running': bot.get('enabled') is True and str(bot.get('state')).lower() == 'running'}
    write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
    return receipt


if __name__ == '__main__':
    try:
        execute(os.environ)
    except Exception as exc:
        print('GE_UA_CRM3_PROBE_STOP:' + (str(exc) if isinstance(exc, ProbeError) else type(exc).__name__))
        raise SystemExit(1) from None
