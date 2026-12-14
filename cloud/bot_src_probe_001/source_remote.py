"""BOTSRC read-only probe: how the client bot registers its /start handlers, so the group bind can be fixed right.

Static source read only. For a fixed set of bot source files under /home/Carix it reports structure flags: which exist
(with sha256), the order of `*.register(app...)` / `register_*(app...)` calls, every `CommandHandler('start', ...)`
registration with its chat-type filter and handler group, whether a ChatType.PRIVATE / ChatType.GROUPS filter is used,
and how many bot tokens / Application instances are built (one bot or several). Token-like strings, long digit runs and
obvious secrets are redacted. The controller adds the account's always-on task list (id / command / state) so we can see
which process is the client bot and which is something else. Nothing is sent or written; no Telegram, no CRM, no bot
change. remote_write_count is always 0.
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

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')

# Bot source files to inspect (relative to HOME). Missing ones are reported as absent, not an error.
FILES = (
    'lead_bot.py', 'run_all.py', 'start_safe.py', 'vitrina.py', 'ua_lot_alerts_bot.py',
    'ua_lead_desk.py', 'team_bot.py', 'ua_order/telegram.py', 'ua_order/bindings.py',
)

TOKEN = re.compile(r'\d{5,}:[A-Za-z0-9_-]{30,}')              # a Telegram bot token
LONGNUM = re.compile(r'\b\d{7,}\b')                            # chat ids / long numbers
SECRET_ASSIGN = re.compile(r'(?i)(token|secret|password|api_key)\s*=\s*[\'"][^\'"]+[\'"]')
REGISTER = re.compile(r'^\s*(?:await\s+)?(?:([\w.]+)\.register|(_?register_\w+))\(\s*app', re.M)
START_CMD = re.compile(r'CommandHandler\(\s*[\'"]start[\'"]')


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def redact(text):
    text = TOKEN.sub('<token>', text)
    text = SECRET_ASSIGN.sub(lambda m: m.group(0).split('=')[0] + '=<redacted>', text)
    text = LONGNUM.sub('<num>', text)
    return text


def inspect(text):
    """Structural flags for one source file; no raw secrets."""
    lines = text.splitlines()
    register_order = [redact((m.group(1) or m.group(2)).strip()) for m in REGISTER.finditer(text)]
    starts = []
    for i, line in enumerate(lines):
        if START_CMD.search(line):
            window = ' '.join(lines[i:i + 3])  # the registration often spans a couple of lines (filters, group=)
            group = re.search(r'group\s*=\s*([^\s,)]+)', window)
            starts.append({
                'line': redact(line.strip())[:200],
                'private_filter': 'ChatType.PRIVATE' in window,
                'group_filter': 'ChatType.GROUPS' in window,
                'group_arg': redact(group.group(1)) if group else None,
            })
    return {
        'sha256': hashlib.sha256(text.encode('utf-8', 'replace')).hexdigest(),
        'register_order': register_order,
        'start_handlers': starts,
        'application_builds': len(re.findall(r'ApplicationBuilder\(|Application\.builder\(', text)),
        'token_calls': len(re.findall(r'\.token\(', text)),
        'imports_vitrina': bool(re.search(r'\bimport\s+vitrina\b|\bvitrina\b\.register', text)),
    }


def report(home=HOME):
    value = {'status': 'PASS', 'now': stamp(time.time()), 'files': {}}
    for name in FILES:
        path = Path(home) / name
        try:
            if not path.is_file():
                value['files'][name] = {'present': False}
                continue
            text = path.read_text(encoding='utf-8', errors='replace')
            value['files'][name] = {'present': True, **inspect(text)}
        except Exception as error:
            value['files'][name] = {'present': True, 'error': type(error).__name__}
    value['total_application_builds'] = sum(f.get('application_builds', 0) for f in value['files'].values())
    value['total_token_calls'] = sum(f.get('token_calls', 0) for f in value['files'].values())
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
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:80]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
