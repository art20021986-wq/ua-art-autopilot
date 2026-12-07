"""GROUPCHECK on the server, read-only: after GROUPMAKE-20261207 (run 47752159990) — is the client's group linked by
the bot, does it have its title and invite link, and how many searches and sent cars it has. The client is found by
the SHA-256 of the phone only; the report holds flags and counts (no phone, name, title or link). Nothing is written.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import sys
import time

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
PHONE_SHA256 = '94a00c6e25f3beecbf1c34cf1a044a9efdf939a23aca3de65a24ff1ee2a0747f'


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def report(alerts=None):
    if alerts is None:
        if str(HOME) not in sys.path:
            sys.path.insert(0, str(HOME))
        import ua_lot_alerts as alerts
    value = {'status': 'PASS', 'now': stamp(time.time())}
    found = [c for c in alerts.contacts() if c.get('phone')
             and hashlib.sha256(str(c['phone']).encode()).hexdigest() == PHONE_SHA256]
    value['matches'] = len(found)
    if len(found) == 1:
        c = found[0]
        own = alerts.requests(contact_id=c['id'])
        value.update(linked=bool(c.get('chat_id')), title=bool(c.get('chat_title')), invite_link=bool(c.get('invite_link')),
                     code_waiting=bool(c.get('code')), searches=len(own), welcomed=sum(1 for r in own if r['welcomed']))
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
