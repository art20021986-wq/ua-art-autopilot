"""Read-only probe on the server after the CABFIX4-INSTALL R3/R4 HALTs (PA API HTTP 403 inside install and rollback).

Reads only: stage and result/error fields of journal-*.json (backups/<digest>/) and receipt-*.json (runs/<run>/) of the
cabfix4 and googleid packages in the inbox; with the server API_TOKEN it GETs the always-on list (id, enabled, state,
whether the command is the CRM bot) and the CRM bot record. No token, CRM data or file content beyond those fields.
Nothing is written outside this run's own receipt.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import resource
import time
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
INBOX = Path('/home/Carix/autopilot_inbox/cloud/task_068_ferry_vin')
BASE = 'https://www.pythonanywhere.com/api/v0/user/Carix/'
BOT_ID = 266084
BOT_COMMAND = 'python3.10 /home/Carix/start_safe.py'
PACKAGES = ('cabfix4-', 'googleid-')
RESULT_KEYS = ('status', 'error', 'rollback_error', 'restored', 'installed', 'interrupted_install', 'crm_resume', 'mode',
               'run_id')
SAFE = re.compile(r'[^\w .:/=+()-]')


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def clean(value):
    if isinstance(value, str):
        return SAFE.sub('?', value)[:200]
    if isinstance(value, dict):
        return {str(k)[:40]: clean(v) for k, v in list(value.items())[:12] if not isinstance(v, (dict, list)) or k == 'crm_resume'}
    return value if isinstance(value, (bool, int, float)) or value is None else str(type(value).__name__)


def pick(path):
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        return {'unreadable': type(error).__name__}
    out = {'mtime': stamp(path.stat().st_mtime), 'stage': clean(value.get('stage'))}
    result = value.get('result') if isinstance(value.get('result'), dict) else value
    out.update({k: clean(result.get(k)) for k in RESULT_KEYS if k in result})
    return out


def journals(since):
    found = {}
    for package in sorted(INBOX.iterdir()) if INBOX.is_dir() else ():
        if not package.is_dir() or not package.name.startswith(PACKAGES):
            continue
        for path in sorted(package.glob('backups/*/journal-*.json')) + sorted(package.glob('runs/*/receipt-*.json')):
            if path.stat().st_mtime >= since:
                found[str(path.relative_to(INBOX))[:160]] = pick(path)
    return found


def get(token, endpoint, opener=urllib.request.urlopen):
    request = urllib.request.Request(BASE + endpoint, headers={'Authorization': 'Token ' + token}, method='GET')
    try:
        with opener(request, timeout=40) as response:
            return response.status, json.loads(response.read(262144) or b'null')
    except urllib.error.HTTPError as error:
        return error.code, None
    except Exception as error:
        return type(error).__name__, None


def tasks(token, opener=urllib.request.urlopen):
    code, value = get(token, 'always_on/', opener)
    out = {'http': code}
    if isinstance(value, list):
        out['tasks'] = [{'id': t.get('id'), 'enabled': t.get('enabled'), 'state': t.get('state'),
                         'crm_bot_command': t.get('command') == BOT_COMMAND} for t in value[:20] if isinstance(t, dict)]
    code, bot = get(token, 'always_on/%d/' % BOT_ID, opener)
    out['bot'] = {'http': code}
    if isinstance(bot, dict):
        out['bot'].update(enabled=bot.get('enabled'), state=bot.get('state'), command_ok=bot.get('command') == BOT_COMMAND)
    return out


def report(env=None, opener=urllib.request.urlopen, since=None):
    env = os.environ if env is None else env
    since = datetime.datetime(2026, 12, 1, tzinfo=datetime.timezone.utc).timestamp() if since is None else since
    value = {'status': 'PASS', 'now': stamp(time.time())}
    try:
        value['journals'] = journals(since)
    except Exception as error:
        value['journals'] = {'error': type(error).__name__}
    token = env.get('API_TOKEN', '')
    value['always_on'] = tasks(token, opener) if token else {'token': False}
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (60, 70))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
