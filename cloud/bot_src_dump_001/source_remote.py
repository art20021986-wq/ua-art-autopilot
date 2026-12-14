"""BOTSRC2 read-only probe: return the full source of the bot assembly files so Variant B can be authored precisely.

GROUP-LINK-FIX-001 (fixed -10000) and GROUP-LINK-FIX-002 (min(handlers)-1) both lost to the storefront /start in the
live bot (GROUPDIAG-20261208 / -R2: the bot answers the group code with the storefront, never links). The handler
order in the real assembly cannot be fixed from ua_lot_alerts_bot.py alone, so Variant B must edit the storefront
registration itself — which is not in the repo. This probe statically reads a fixed set of files under /home/Carix and
returns, per file: whether it exists, its sha256, its FULL source with Telegram tokens and obvious secret assignments
redacted, and whether any redaction happened (so we know if the file can be shipped as a byte-identical candidate).
Nothing is sent or written; no Telegram, CRM, source or bot change. remote_write_count is always 0.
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

# The bot assembly files that register /start handlers; needed in full to author and ship Variant B.
FILES = ('lead_bot.py', 'vitrina.py', 'start_safe.py')

TOKEN = re.compile(r'\d{5,}:[A-Za-z0-9_-]{30,}')  # a Telegram bot token
SECRET_ASSIGN = re.compile(r'(?im)^(\s*[A-Za-z_][A-Za-z0-9_]*(?:TOKEN|SECRET|PASSWORD|API_KEY|APIKEY)[A-Za-z0-9_]*\s*=\s*)'
                           r'([\'"])[^\'"\n]+([\'"])')


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def redact(text):
    """Hide a bot token or a secret string literal; leave all code structure (incl. numbers) intact."""
    count = 0
    text, n = TOKEN.subn('<token>', text)
    count += n
    text, n = SECRET_ASSIGN.subn(lambda m: m.group(1) + m.group(2) + '<redacted>' + m.group(3), text)
    count += n
    return text, count


def report(home=HOME):
    value = {'status': 'PASS', 'now': stamp(time.time()), 'files': {}}
    for name in FILES:
        path = Path(home) / name
        try:
            if not path.is_file():
                value['files'][name] = {'present': False}
                continue
            raw = path.read_bytes()
            text = raw.decode('utf-8', errors='replace')
            clean, redactions = redact(text)
            value['files'][name] = {'present': True, 'sha256': hashlib.sha256(raw).hexdigest(),
                                    'bytes': len(raw), 'redactions': redactions, 'source': clean}
        except Exception as error:
            value['files'][name] = {'present': True, 'error': type(error).__name__}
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
