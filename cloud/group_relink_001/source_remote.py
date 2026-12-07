"""GROUPRELINK on the server: after GROUP-LINK-FIX-001, send the group link command again into the newest client
group made by GROUPMAKE-20261207 (owner 07.12 «Создай группу…», event edad2d2b; the first command was taken by the
storefront start). The client is found by the SHA-256 of the phone; the group by its title among the work account's
dialogs, compared on the server only. Only if the client is not linked, its link code is still valid and exactly one
newest group matches: the work account sends «/start@<bot> <code>» there once and waits for the bot to link it.
The report holds flags only (no phone, name, title, code or link). Nothing else is written or sent.
"""
import argparse
import asyncio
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
TIMEOUT = 60


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def report():
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    import ua_lot_alerts as alerts
    import ua_lot_alerts_telegram as text
    import ua_work_tg as work
    value = {'status': 'PASS', 'now': stamp(time.time())}
    found = [c for c in alerts.contacts() if c.get('phone')
             and hashlib.sha256(str(c['phone']).encode()).hexdigest() == PHONE_SHA256]
    value['matches'] = len(found)
    if len(found) != 1:
        value.update(status='FAIL', error='MATCHES')
        return value
    client = found[0]
    value.update(already_linked=bool(client.get('chat_id')), code_valid=bool(client.get('code'))
                 and str(client.get('code_until') or '') > alerts._now())
    if value['already_linked'] or not value['code_valid']:
        value['sent'] = False
        return value
    title, code, session = text.title(client['name']), client['code'], work._load().get('session')

    async def job():
        tg = work._client(session)
        await tg.connect()
        try:
            groups = []
            async for dialog in tg.iter_dialogs(limit=60):
                if dialog.is_group and (dialog.name or '') == title:
                    groups.append(dialog.entity)
            if not groups:
                return {'groups': 0, 'sent': False}
            newest = max(groups, key=lambda e: e.date)
            await tg.send_message(newest, '/start@%s %s' % (work.BOT, code))
            return {'groups': len(groups), 'sent': True}
        finally:
            await tg.disconnect()

    async def bounded():
        return await asyncio.wait_for(job(), TIMEOUT)
    value.update(asyncio.run(bounded()))
    if value.get('sent'):
        for _ in range(12):
            time.sleep(5)
            if alerts.contact(client['id']).get('chat_id'):
                break
        row = alerts.contact(client['id'])
        value.update(linked=bool(row.get('chat_id')), invite_link=bool(row.get('invite_link')))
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
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=1 if value.get('sent') else 0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
