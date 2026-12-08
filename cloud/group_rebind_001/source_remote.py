"""GROUPREBIND on the server: re-send the link code into the existing client group so the client bot links it.

Background: the client group of one existing client was made earlier (GROUPMAKE-20261207) but was NOT linked, because
the «/start@бот <код>» command was answered by the storefront (ua_vitrina) before the client bot. GROUP-LINK-FIX-001 is
now in production (the client bot handles that command first), but the fix does not re-process the command that was
already consumed, so the group stays unlinked until the code is sent again.

This package finds the client in the shared client base by the SHA-256 of the phone only (the phone and the name are not
in the repository or in the report). If the client still has no linked group, the work Telegram account sends ONE
message — «/start@<bot> <fresh code>» — into the NEWEST same-title group where the client bot is a member and an admin
(that is the existing group, not a new one). The client bot then links that group and sends the greeting and the search.
Afterwards it confirms from the base that the client is linked and reads the last messages of the linked group to report
whether the greeting and a car card were sent. The report holds only counts and flags (no phone, name, title, link or the
code itself). Exactly one Telegram message is sent; no site, CRM, source or bot change.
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


def modules():
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    import ua_lot_alerts as alerts
    import ua_lot_alerts_telegram as text
    import ua_work_tg as work
    return alerts, work, text


def _send_code(work, title, code, linked_ids):
    """One write: send «/start@<bot> <code>» into the newest same-title group the bot is an admin of; return flags."""
    from telethon import functions

    async def job():
        session = work._load().get('session')
        if not session:
            return {'work': 'off', 'sent': False}
        client = work._client(session)
        await client.connect()
        try:
            bot = await client.get_entity(work.BOT)
            candidates = []
            async for dialog in client.iter_dialogs(limit=60):
                if not dialog.is_group or (dialog.name or '') != title or dialog.entity.id in linked_ids:
                    continue
                full = await client(functions.messages.GetFullChatRequest(dialog.entity.id))
                people = full.full_chat.participants.participants
                ids = {p.user_id for p in people}
                admin = any(p.user_id == bot.id and type(p).__name__ == 'ChatParticipantAdmin' for p in people)
                if bot.id in ids and admin:
                    candidates.append((dialog.entity.date.timestamp(), dialog.entity))
            out = {'candidates': len(candidates)}
            if not candidates:
                out.update(sent=False, error='NO_TARGET_GROUP')
                return out
            candidates.sort(key=lambda item: item[0])
            target = candidates[-1][1]  # newest unlinked, bot-admin group = the existing client group
            await client.send_message(target, '/start@' + work.BOT + ' ' + code)
            out.update(sent=True, target_id=target.id, target_created=stamp(target.date.timestamp()))
            return out
        finally:
            await client.disconnect()

    return asyncio.run(asyncio.wait_for(job(), TIMEOUT))


def _read_back(work, text, target_id):
    """Read only: the last messages of the linked group -> whether the greeting and a car card were sent."""
    async def job():
        session = work._load().get('session')
        client = work._client(session)
        await client.connect()
        try:
            bot = await client.get_entity(work.BOT)
            async for dialog in client.iter_dialogs(limit=60):
                if dialog.is_group and dialog.entity.id == target_id:
                    replies = []
                    async for message in client.iter_messages(dialog.entity, limit=8):
                        if message.sender_id != bot.id:
                            continue
                        words = message.message or ''
                        replies.append('hello' if words.startswith('🛡')
                                        else 'bad_code' if words == text.TEXT['bad_code']
                                        else 'car' if ('🚗' in words or message.media) else 'other')
                    return {'bot_hello': 'hello' in replies, 'bot_car': 'car' in replies, 'bot_replies': replies}
            return {'group_gone': True}
        finally:
            await client.disconnect()

    return asyncio.run(asyncio.wait_for(job(), TIMEOUT))


def report(alerts=None, work=None, text=None, send=None, read=None):
    if alerts is None:
        alerts, work, text = modules()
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
    if client.get('chat_id'):  # already linked -> nothing is sent
        value.update(sent=False, linked=True, already_linked=True)
        return value
    if not work.connected():
        value.update(status='FAIL', error='WORK_TG_OFF', sent=False)
        return value
    title = text.title(client['name'])
    code = alerts.link_code(client['id'])
    value['code_ok'] = bool(re.fullmatch(r'[A-Za-z0-9_-]{16}', str(code or '')))
    linked_ids = {abs(int(c['chat_id'])) for c in alerts.contacts() if c.get('chat_id')}
    value.update((send or _send_code)(work, title, code, linked_ids))
    if not value.get('sent'):
        value['linked'] = False
        return value
    for _ in range(12):  # the client bot links the group by the code within seconds
        time.sleep(5)
        if alerts.contact(client['id']).get('chat_id'):
            break
    chat_id = alerts.contact(client['id']).get('chat_id')
    value['linked'] = bool(chat_id)
    value['linked_is_target'] = bool(chat_id) and abs(int(chat_id)) == value.get('target_id')
    if chat_id:
        try:
            value['verify'] = (read or _read_back)(work, text, value.get('target_id'))
        except Exception as error:
            value['verify'] = {'error': type(error).__name__}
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
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:80]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=1 if value.get('sent') else 0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
