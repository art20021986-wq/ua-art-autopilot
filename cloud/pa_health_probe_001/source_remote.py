"""Read-only probe on the server after the CABFIX4-INSTALL-R3 HALT (PA API answered HTTP 403 inside the install task).

With the server's own API_TOKEN (the one deployment_remote uses) it only GETs the CRM bot always-on record and the CPU
usage, and reports HTTP codes, enabled and state. The token appears only as an 8-char sha256 prefix, to compare with
the GitHub token. Nothing is written outside this run's own receipt.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import time
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
BASE = 'https://www.pythonanywhere.com/api/v0/user/Carix/'
BOT_ID = 266084


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def get(token, endpoint, opener=urllib.request.urlopen):
    """GET -> (HTTP code, parsed JSON or None). Never raises on HTTP errors."""
    request = urllib.request.Request(BASE + endpoint, headers={'Authorization': 'Token ' + token}, method='GET')
    try:
        with opener(request, timeout=40) as response:
            return response.status, json.loads(response.read(65536) or b'{}')
    except urllib.error.HTTPError as error:
        return error.code, None
    except Exception as error:
        return type(error).__name__, None


def report(env=None, opener=urllib.request.urlopen):
    env = os.environ if env is None else env
    token = env.get('API_TOKEN', '')
    value = {'status': 'PASS', 'now': stamp(time.time()), 'server_token_present': bool(token),
             'server_token_sha8': hashlib.sha256(token.encode()).hexdigest()[:8] if token else ''}
    if not token:
        return value
    code, bot = get(token, 'always_on/%d/' % BOT_ID, opener)
    value['bot_server'] = {'http': code}
    if isinstance(bot, dict):
        value['bot_server'].update(enabled=bot.get('enabled'), state=bot.get('state'), id_ok=bot.get('id') == BOT_ID)
    code, cpu = get(token, 'cpu/', opener)
    value['cpu_server'] = {'http': code}
    if isinstance(cpu, dict):
        value['cpu_server'].update({k: cpu.get(k) for k in ('daily_cpu_limit_seconds', 'daily_cpu_total_usage_seconds',
                                                            'next_reset_time')})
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
