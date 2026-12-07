"""GROUPDROP on the server: delete the empty duplicate client group made on 2026-12-06 (owner 07.12 «второе да, чтобы
все было централизовано», event 3b6942c0), keeping the one made by GROUPMAKE-20261207.

The client is found by the SHA-256 of the phone; his groups by title among the work account's dialogs (compared on the
server only). Only if exactly two such basic groups exist, the older one was created on 2026-12-06, is not linked in the
client base and has no messages but its creation, the link command and the bot's storefront answer: the work account
(its creator) deletes that one group. The report holds flags only. Nothing else is written or sent.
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
DAY = '2026-12-06'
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
    title = text.title(found[0]['name'])
    linked = {abs(int(c['chat_id'])) for c in alerts.contacts() if c.get('chat_id')}
    session = work._load().get('session')

    async def job():
        from telethon import functions
        tg = work._client(session)
        await tg.connect()
        try:
            me = await tg.get_me()
            groups = []
            async for dialog in tg.iter_dialogs(limit=80):
                if dialog.is_group and (dialog.name or '') == title:
                    groups.append(dialog.entity)
            out = {'groups_before': len(groups), 'deleted': False}
            if len(groups) != 2:
                return out
            old = min(groups, key=lambda e: e.date)
            out['old_day'] = old.date.strftime('%Y-%m-%d')
            out['old_linked'] = old.id in linked
            messages = [m async for m in tg.iter_messages(old, limit=10)]
            out['old_messages'] = len(messages)
            out['old_people_messages'] = sum(1 for m in messages if m.sender_id not in (me.id, None) and not m.out
                                             and not getattr(m.sender, 'bot', False))
            if out['old_day'] != DAY or out['old_linked'] or out['old_messages'] > 3 or out['old_people_messages']:
                return out
            await tg(functions.messages.DeleteChatRequest(old.id))
            out['deleted'] = True
            left = 0
            async for dialog in tg.iter_dialogs(limit=80):
                if dialog.is_group and (dialog.name or '') == title:
                    left += 1
            out['groups_after'] = left
            return out
        finally:
            await tg.disconnect()

    async def bounded():
        return await asyncio.wait_for(job(), TIMEOUT)
    value.update(asyncio.run(bounded()))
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
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=1 if value.get('deleted') else 0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
