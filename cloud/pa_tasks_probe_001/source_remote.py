"""Read-only probe: identify every always-on task of the account (coordinator 01.12: suspected leftovers of failed installs).

With the server API_TOKEN it only GETs always_on/ and reports, per task: id, enabled, state, description and command
(secrets, e-mails and long numbers redacted), and whether the script the command runs exists and when it was modified.
Nothing is written outside this run's own receipt.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import resource
import shlex
import time
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
BASE = 'https://www.pythonanywhere.com/api/v0/user/Carix/'
SECRET = re.compile(r'(?i)(token|password|passwd|secret|api_key|api_hash|authorization|key)\s*[=:]\s*\S+'
                    r'|\b\d{6,12}:[A-Za-z0-9_-]{25,}\b')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+')
PHONE = re.compile(r'\+\d[\d\s()-]{8,}\d|\b0\d{9}\b|\b380\d{9}\b')
FLAG_SECRET = re.compile(r'(?i)^--?(token|password|secret|key|api[-_]?key)$')


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def redact(text):
    text = SECRET.sub('[REDACTED]', str(text or ''))
    text = EMAIL.sub('[EMAIL]', text)
    parts = text.split(' ')
    for i in range(1, len(parts)):
        if FLAG_SECRET.match(parts[i - 1]):
            parts[i] = '[REDACTED]'
    text = ' '.join(parts)
    return PHONE.sub('[N]', text)[:300]


def script_of(command):
    try:
        args = shlex.split(str(command or ''))
    except ValueError:
        return {}
    for arg in args[1:]:
        if arg.endswith('.py') or arg.endswith('.sh'):
            path = Path(arg)
            info = {'script': redact(arg), 'exists': path.is_file()}
            if path.is_file():
                info['mtime'] = stamp(path.stat().st_mtime)
            return info
    return {}


def get(token, endpoint, opener=urllib.request.urlopen):
    request = urllib.request.Request(BASE + endpoint, headers={'Authorization': 'Token ' + token}, method='GET')
    try:
        with opener(request, timeout=40) as response:
            return response.status, json.loads(response.read(262144) or b'null')
    except urllib.error.HTTPError as error:
        return error.code, None
    except Exception as error:
        return type(error).__name__, None


def report(env=None, opener=urllib.request.urlopen):
    env = os.environ if env is None else env
    token = env.get('API_TOKEN', '')
    value = {'status': 'PASS', 'now': stamp(time.time())}
    if not token:
        value['token'] = False
        return value
    code, tasks = get(token, 'always_on/', opener)
    value['http'] = code
    value['tasks'] = []
    for task in tasks if isinstance(tasks, list) else ():
        if not isinstance(task, dict):
            continue
        item = {'id': task.get('id'), 'enabled': task.get('enabled'), 'state': task.get('state'),
                'description': redact(task.get('description')), 'command': redact(task.get('command'))}
        item.update(script_of(task.get('command')))
        value['tasks'].append(item)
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
