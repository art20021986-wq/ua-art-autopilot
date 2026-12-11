#!/usr/bin/env python3
"""ADVISOR-ADMIN-001 read-only diagnostics on PythonAnywhere — NO writes of any kind (only GET requests).

Answers, for the coordinator, after a failed install whose rollback did not run:
  * is the CRM bot (266084) running?
  * are there leftover advadmin Always-On tasks (orphan 287625)?
  * ARE THE TWO PRODUCTION FILES APPLIED (candidate «after») OR still the original («before»)?
  * how far did the install get (install journal stage/result) and was the «aleksandr» login ever issued?

Usage (API_TOKEN in env, run from the repo root or this folder):
    python3 pa_readprobe.py [BUNDLE_SHA256] [BACKUP_SHA256] [RUN_ID]
BUNDLE/BACKUP/RUN are optional: with them the install journal, the issue marker and the receipts of that run are read
from the inbox too. Prints one JSON object to stdout and exits 0 on a clean read, 2 if the token is missing.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import urllib.parse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deployment_transport import API, INBOX, PREFIX, BOT_ID, BOT_COMMAND, TransportError  # noqa: E402
import candidate_builder as cb  # noqa: E402

ROOT = '/home/Carix'
HERE = Path(__file__).resolve().parent
PROD_FILES = ('ua_site_managers.py', 'ua_site_roles.py')
# Candidate («after») fingerprints, computed locally from the package — used only to compare, nothing is uploaded.
MANAGERS_BEFORE = cb.LIVE_SHA256['ua_site_managers.py']
MANAGERS_AFTER = hashlib.sha256((HERE / 'ua_site_managers.py').read_bytes()).hexdigest()
ROLES_APPLIED_MARKERS = ("FIXED_ADMINS = ('aleksandr',)", 'or phone in FIXED_ADMINS')
MANAGERS_APPLIED_MARKERS = ('def login_key(', 'def create_login(')


def read_prod(api, name):
    path = ROOT + '/' + name
    status, body = api.request('GET', 'files/path' + urllib.parse.quote(path, safe='/'), allowed=(200, 404))
    if status == 404:
        return {'name': name, 'present': False}
    text = body.decode('utf-8', 'replace')
    return {'name': name, 'present': True, 'sha256': hashlib.sha256(body).hexdigest(), 'bytes': len(body),
            'applied_markers': {m: (m in text) for m in (
                MANAGERS_APPLIED_MARKERS if name == 'ua_site_managers.py' else ROLES_APPLIED_MARKERS)}}


def classify(files):
    out = {}
    for item in files:
        if not item['present']:
            out[item['name']] = 'MISSING'
        elif item['name'] == 'ua_site_managers.py':
            out[item['name']] = ('AFTER_applied' if item['sha256'] == MANAGERS_AFTER
                                 else 'BEFORE_original' if item['sha256'] == MANAGERS_BEFORE
                                 else 'OTHER_unknown_version')
        else:  # roles: version-agnostic, judged by the edit marker only
            out[item['name']] = 'AFTER_applied' if all(item['applied_markers'].values()) else 'BEFORE_or_other'
    return out


def inbox_json(api, path):
    raw = api.file(path, missing=True)
    return json.loads(raw) if raw else None


def main():
    token = os.environ.get('API_TOKEN')
    if not token:
        sys.stderr.write('API_TOKEN not set — this probe needs the PA API token in the environment (read-only).\n')
        return 2
    api = API(token)
    report = {'read_only': True, 'wrote_anything': False}

    bot = api.json('GET', 'always_on/%d/' % BOT_ID)
    report['bot'] = {'id': bot.get('id'), 'enabled': bot.get('enabled'), 'state': bot.get('state'),
                     'command_matches': bot.get('command') == BOT_COMMAND}

    try:
        tasks = api.json('GET', 'always_on/')
    except TransportError as error:
        tasks, report['always_on_error'] = None, str(error)
    items = tasks if isinstance(tasks, list) else (tasks.get('results') or []) if isinstance(tasks, dict) else []
    report['advadmin_tasks'] = [
        {'id': t.get('id'), 'enabled': t.get('enabled'), 'state': t.get('state'), 'command': t.get('command')}
        for t in items if isinstance(t, dict) and t.get('id') != BOT_ID and PREFIX + '_bootstrap.py' in str(t.get('command', ''))]

    files = [read_prod(api, name) for name in PROD_FILES]
    report['production_files'] = files
    report['production_state'] = classify(files)
    report['reference'] = {'managers_before_sha256': MANAGERS_BEFORE, 'managers_after_sha256': MANAGERS_AFTER}

    bundle = sys.argv[1] if len(sys.argv) > 1 else ''
    backup = sys.argv[2] if len(sys.argv) > 2 else ''
    run_id = sys.argv[3] if len(sys.argv) > 3 else ''
    if bundle and not re.fullmatch(r'[0-9a-f]{64}', bundle):
        report['args_error'] = 'BUNDLE_SHA'
        bundle = ''
    if bundle and backup and re.fullmatch(r'[0-9a-f]{64}', backup):
        base = INBOX + '/' + PREFIX + '-' + bundle + '/backups/' + backup
        journal = inbox_json(api, base + '/journal-install.json')
        report['install_journal'] = None if journal is None else {
            'stage': journal.get('stage'), 'mode': journal.get('mode'), 'result': journal.get('result')}
        report['advisor_issued'] = inbox_json(api, base + '/advisor_issued.json')  # holds login only, never a password
        if run_id and re.fullmatch(r'[0-9]+', run_id):
            runs = INBOX + '/' + PREFIX + '-' + bundle + '/runs/' + run_id
            report['receipts'] = {m: (inbox_json(api, runs + '/receipt-' + m + '.json') is not None)
                                  for m in ('install', 'rollback', 'verify')}

    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
