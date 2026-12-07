"""GROUPDIAG on the server, read-only: why the client group made by GROUPMAKE-20261207 is not linked by the bot.

With the work Telegram session (read only: dialogs and the last messages of one chat) it finds the basic group whose
title is the client's group title (the client is found in the shared base by the SHA-256 of the phone; the title is
compared on the server only) and reports flags: group found, members count, the client bot a member and an admin,
and for the last messages only who sent them (work account / bot / other) and whether it is a /start command or a bot
reply. No phone, name, title, message text or link in the report. Nothing is written or sent.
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
        return value
    title = text.title(found[0]['name'])
    names = [w for w in str(found[0]['name']).split() if len(w) > 1]

    def mask(words):  # the client's name never goes into the report
        for w in names:
            words = words.replace(w, '<name>')
        return re.sub(r'\+?\d[\d ]{7,}', '<number>', words)
    linked = {abs(int(c['chat_id'])) for c in alerts.contacts() if c.get('chat_id')}
    value['code_waiting'] = bool(found[0].get('code'))
    session = work._load().get('session')
    if not session:
        value['work'] = 'off'
        return value

    async def job():
        from telethon import functions
        client = work._client(session)
        await client.connect()
        try:
            me = await client.get_me()
            bot = await client.get_entity(work.BOT)
            out = {'chats_same_title': 0, 'groups': []}
            async for dialog in client.iter_dialogs(limit=60):
                if not dialog.is_group or (dialog.name or '') != title:
                    continue
                out['chats_same_title'] += 1
                full = await client(functions.messages.GetFullChatRequest(dialog.entity.id))
                people = full.full_chat.participants.participants
                ids = {p.user_id for p in people}
                g = {}
                out['groups'].append(g)
                g.update(created=stamp(dialog.entity.date.timestamp()), linked=dialog.entity.id in linked, members=len(people),
                         bot_in=bot.id in ids,
                           bot_admin=any(p.user_id == bot.id and type(p).__name__ == 'ChatParticipantAdmin' for p in people),
                           no_forwards=bool(getattr(dialog.entity, 'noforwards', False)))
                last = []
                async for m in client.iter_messages(dialog.entity, limit=10):
                    who = 'me' if m.sender_id == me.id else 'bot' if m.sender_id == bot.id else 'other' if m.sender_id else 'service'
                    words = (m.message or '')
                    last.append({'who': who, 'start_command': words.startswith('/start'),
                                 'start_addressed': words.startswith('/start@' + work.BOT),
                                 'code_ok': bool(re.fullmatch(r'/start@\w+ [A-Za-z0-9_-]{16}', words)),
                                 'bot_reply': ('bad_code' if words == text.TEXT['bad_code'] else 'hello' if words.startswith('🛡')
                                               else 'other') if who == 'bot' else '',
                                 'bot_text': mask(words)[:160] if who == 'bot' else '',
                                 'service': type(getattr(m, 'action', None)).__name__ if getattr(m, 'action', None) else ''})
                g['last'] = last
            return out
        finally:
            await client.disconnect()

    async def bounded():
        return await asyncio.wait_for(job(), TIMEOUT)
    value['telegram'] = asyncio.run(bounded())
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
