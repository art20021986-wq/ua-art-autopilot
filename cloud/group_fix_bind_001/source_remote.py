"""GRPFIX (OP-A): fix the kept client group in place, then bind it so the bot sends the Ukrainian greeting.

On group 5464248373 (the kept group) the work account (its creator/admin) renames it to «<client name> · Автопідбір UA ART»
(the name is read from CRM at runtime by the SHA-256 of the phone — never written out — and only the brand suffix is a
literal), clears the old Russian description, then sends «/start@<bot> <fresh code>» into that exact chat so the client bot
(already on the UA-TEXTS-001 code) links the group and posts «Вітаємо, Віталію!». brand-skip keeps our new title/description.
The report is PII-safe: booleans and counts only (title_set, about_cleared, linked, greeting_sent, participant_count,
remote_write_count) — no raw name/title/description/phone/member. It writes ONLY to this one group (rename + clear about +
one /start). No deletion, no site/CRM page change. The destructive duplicate removal is a separate operation (OP-B).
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
PHONE_SHA256 = '94a00c6e25f3beecbf1c34cf1a044a9efdf939a23aca3de65a24ff1ee2a0747f'  # Виталик (одностороннее, уже в репо)
KEEP_ID = 5464248373          # группа, которую оставляем и исправляем
TITLE_SUFFIX = ' · Автопідбір UA ART'   # бренд-суффикс (не PII); имя берём из CRM в рантайме
GREETING_PREFIX = 'Вітаємо'   # первая строка укр. welcome/hello — «Вітаємо, …»
TIMEOUT = 150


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
    value = {'status': 'PASS', 'now': stamp(time.time()), 'keep_id': KEEP_ID, 'remote_write_count': 0}
    found = [c for c in alerts.contacts() if c.get('phone')
             and hashlib.sha256(str(c['phone']).encode()).hexdigest() == PHONE_SHA256]
    value['contact_matches'] = len(found)
    if len(found) != 1:
        value.update(status='FAIL', error='CONTACT_MATCHES')
        return value
    client = found[0]
    title = (str(client.get('name') or '').strip() + TITLE_SUFFIX).strip()
    value['title_sha256'] = hashlib.sha256(title.encode('utf-8')).hexdigest()
    code = alerts.link_code(client['id'])
    if not re.fullmatch(r'[A-Za-z0-9_-]{16}', str(code or '')):
        value.update(status='FAIL', error='CODE')
        return value

    async def job():
        session = work._load().get('session')
        if not session:
            return {'work': 'off', 'status': 'FAIL', 'error': 'WORK_TG_OFF'}
        from telethon import functions
        client_tg = work._client(session)
        await client_tg.connect()
        out = {'work': 'on', 'remote_write_count': 0}
        try:
            bot = await client_tg.get_entity(work.BOT)
            # resolve the kept group by iterating dialogs (a bare id is NOT a usable InputPeer) — get the real entity
            entity = None
            async for dialog in client_tg.iter_dialogs(limit=200):
                if dialog.is_group and int(dialog.entity.id) == KEEP_ID:
                    entity = dialog.entity
                    break
            if entity is None:
                return {'work': 'on', 'status': 'FAIL', 'error': 'KEEP_GROUP_NOT_FOUND', 'remote_write_count': 0}
            is_channel = type(entity).__name__ == 'Channel'

            async def _full():
                return await (client_tg(functions.channels.GetFullChannelRequest(entity)) if is_channel
                              else client_tg(functions.messages.GetFullChatRequest(entity.id)))

            def _title_of(full):
                for chat in getattr(full, 'chats', []):
                    if int(chat.id) == int(entity.id):
                        return getattr(chat, 'title', None)
                return None

            def _not_modified(error):
                # Telegram returns e.g. ChatNotModifiedError / ChatAboutNotModifiedError — benign «already so».
                # Match by the exception CLASS NAME (robust: the human message reads "wasn't modified", not "NOT_MODIFIED").
                blob = (type(error).__name__ + ' ' + str(getattr(error, 'message', '') or '') + ' ' + str(error)).upper()
                return 'NOTMODIFIED' in blob or 'NOT_MODIFIED' in blob or "WASN'T MODIFIED" in blob or 'NOT MODIFIED' in blob

            # 1) rename (idempotent: a repeat with the same title is «not modified» — benign)
            try:
                if is_channel:
                    await client_tg(functions.channels.EditTitleRequest(channel=entity, title=title))
                else:
                    await client_tg(functions.messages.EditChatTitleRequest(chat_id=entity.id, title=title))
                out['remote_write_count'] += 1
            except Exception as error:
                if not _not_modified(error):
                    raise
                out['title_already'] = True
            # 2) clear description (idempotent: already-empty is «not modified» — benign)
            try:
                await client_tg(functions.messages.EditChatAboutRequest(peer=entity, about=''))
                out['remote_write_count'] += 1
            except Exception as error:
                if not _not_modified(error):
                    raise
                out['about_already'] = True
            # verify rename / about from the ACTUAL state (not from whether a write was needed)
            full = await _full()
            about = full.full_chat.about or ''
            if is_channel:
                people_ids = set()
                out['participant_count'] = getattr(full.full_chat, 'participants_count', None)
            else:
                people_ids = {p.user_id for p in full.full_chat.participants.participants}
                out['participant_count'] = len(people_ids)
            out['title_set'] = (_title_of(full) == title)
            out['about_cleared'] = (about == '')
            out['bot_in_group'] = (bot.id in people_ids) if not is_channel else None
            # 3) bind: one /start with a fresh code into this exact chat
            await client_tg.send_message(entity, '/start@' + work.BOT + ' ' + code)
            out['remote_write_count'] += 1
            out['start_sent'] = True
            # 4) wait for the client bot to link the group
            linked = False
            for _ in range(18):
                await asyncio.sleep(5)
                if alerts.contact(client['id']).get('chat_id') == KEEP_ID:
                    linked = True
                    break
            out['linked'] = linked
            # 5) verify the Ukrainian greeting landed from the bot
            greeting = False
            async for message in client_tg.iter_messages(entity, limit=10):
                if message.sender_id == bot.id and (message.message or '').startswith(GREETING_PREFIX):
                    greeting = True
                    break
            out['greeting_sent'] = greeting
            return out
        finally:
            await client_tg.disconnect()

    result = asyncio.run(asyncio.wait_for(job(), TIMEOUT))
    value.update(result)
    if result.get('status') == 'FAIL':
        value['status'] = 'FAIL'
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (150, 160))
    work_dir = HERE / 'runs' / args.run
    work_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work_dir / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:80]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True)
    value.setdefault('remote_write_count', 0)
    temporary = work_dir / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
