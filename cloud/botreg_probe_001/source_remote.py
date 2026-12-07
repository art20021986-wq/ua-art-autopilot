"""BOTREG-PROBE on the server, read-only: is the client bot's group link handler (ua_lot_alerts_bot.register) wired into
the running bot. Reads only lines of the bot start files that register handlers or start bots (no line with a token,
key or password is reported) and the modification time and SHA-256 of the files. Nothing is written.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import resource

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
FILES = ('lead_bot.py', 'run_all.py', 'start_safe.py', 'ua_auction_clients_bot.py', 'ua_lot_alerts_bot.py', 'team_bot.py')
KEEP = re.compile(r'register\(|add_handler\(|ApplicationBuilder|run_polling|^\s*import |^from |subprocess|Popen|\.py[\'"]')
DROP = re.compile(r'token|TOKEN|key|KEY|pass|PASS|secret|SECRET|[0-9]{8,}:')


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def report(home=None):
    home = Path(home or HOME)
    value = {'status': 'PASS', 'files': {}}
    for name in FILES:
        path = home / name
        if not path.is_file():
            value['files'][name] = {'exists': False}
            continue
        data = path.read_bytes()
        lines = data.decode('utf-8', 'replace').splitlines()
        kept = ['%d: %s' % (i + 1, line.strip()[:160]) for i, line in enumerate(lines)
                if KEEP.search(line) and not DROP.search(line)]
        value['files'][name] = {'exists': True, 'sha256': hashlib.sha256(data).hexdigest(),
                                'mtime': stamp(path.stat().st_mtime), 'lines': kept[:160],
                                'alerts_hook': 'ua_lot_alerts_bot.register' in data.decode('utf-8', 'replace')}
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
