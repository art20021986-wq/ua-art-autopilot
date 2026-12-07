"""GROUPMAKE on the server: make the Telegram group of one existing client who joined before groups were made
automatically (owner 07.12: «Создай группу … в Телеграме», event edad2d2b).

The client is found in the shared client base (ua_lot_alerts contacts) by the SHA-256 of the phone only — the phone and
the name are not in the repository or in the report. Exactly one match without a group -> the work Telegram account
makes the group the same way the cabinet does (ua_work_tg.create_group with a fresh link code); the client bot then
links it by the code and sends the greeting and the client's search. A match that already has a group is left alone.
The report holds only counts and flags (no phone, name, title or invite link). Nothing else is written.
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


def modules():
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    import ua_lot_alerts as alerts
    import ua_work_tg as work
    return alerts, work


def report(alerts=None, work=None):
    if alerts is None:
        alerts, work = modules()
    value = {'status': 'PASS', 'now': stamp(time.time())}
    found = [c for c in alerts.contacts() if c.get('phone')
             and hashlib.sha256(str(c['phone']).encode()).hexdigest() == PHONE_SHA256]
    value['matches'] = len(found)
    if len(found) != 1:
        value.update(status='FAIL', error='MATCHES')
        return value
    client = found[0]
    value['had_group'] = bool(client.get('chat_id'))
    value['has_search'] = bool(alerts.requests(contact_id=client['id']))
    if client.get('chat_id'):
        value['made'] = False
        return value
    if not work.connected():
        value.update(status='FAIL', error='WORK_TG_OFF')
        return value
    try:
        made = work.create_group(alerts.contact(client['id']), alerts.link_code(client['id']), alerts.members(client['id']))
    except work.WorkError as error:
        value.update(status='FAIL', error='WORK:' + str(error)[:40])
        return value
    value.update(made=True, invite_link=bool(made.get('invite')), missing=len(made.get('missing') or []))
    for _ in range(12):  # the client bot links the group by the code within seconds
        time.sleep(5)
        if alerts.contact(client['id']).get('chat_id'):
            break
    value['linked'] = bool(alerts.contact(client['id']).get('chat_id'))
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (90, 100))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=1 if value.get('made') else 0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
