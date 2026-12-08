"""TURBO-POST on the server (owner 02.12: «Размести правильно объявление … в эту группу», «Только Варна»).

One bounded run with the work Telegram account: posts the owner-approved ad (ad.py, part of this package) to the group
Turbo-ИМПОРТ. Idempotent per UTC day (owner 08.12 wants one post per day across a multi-day series): if the account
already posted this exact text there earlier today, nothing is sent again; the same text on another day posts anew.
The account is already a member (TURBO-WATCH-20261202-R2: import_join already). The report holds only the message id,
date and a t.me/c link — no session, phone or api keys. No site, CRM or bot change.
"""
import argparse
import asyncio
import datetime
import json
import os
from pathlib import Path
import re
import resource
import sys
import time

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
IMPORT_HASH = 'H4HjjRJVbWQd6KDq2VKS0g'  # t.me/+H4HjjRJVbWQd6KDq2VKS0g — «Turbo-ИМПОРТ»
TIMEOUT = 120


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def ad():
    sys.path.insert(0, str(HERE))
    from ad import TEXT
    text = TEXT.strip()
    if not text or len(text) > 4096:
        raise RuntimeError('AD_TEXT')
    return text


def credentials():
    value = json.loads((HOME / 'auction_clients' / 'work_telegram.json').read_text(encoding='utf-8'))
    lines = [x.strip() for x in (HOME / 'telegram_api.txt').read_text(encoding='utf-8').splitlines() if x.strip()]
    if not value.get('session') or len(lines) != 2 or not lines[0].isdigit():
        raise RuntimeError('NO_SESSION')
    return value['session'], int(lines[0]), lines[1]


def posted(chat_id, message):
    return {'message_id': message.id, 'date': message.date.strftime('%Y-%m-%d %H:%M'),
            'link': 'https://t.me/c/%d/%d' % (chat_id, message.id)}


def same_utc_day(message_date, now):
    """True when message_date and now fall on the same UTC calendar day."""
    return message_date.astimezone(datetime.timezone.utc).date() == now.astimezone(datetime.timezone.utc).date()


async def work(session, api_id, api_hash, text):
    sys.path.insert(0, str(HOME / 'vendor' / 'telethon'))
    from telethon import TelegramClient, functions, types
    from telethon.sessions import StringSession
    client = TelegramClient(StringSession(session), api_id, api_hash, receive_updates=False)
    await client.connect()
    try:
        if not await client.is_user_authorized():
            return {'status': 'FAIL', 'error': 'NOT_AUTHORIZED'}
        check = await client(functions.messages.CheckChatInviteRequest(IMPORT_HASH))
        if not isinstance(check, types.ChatInviteAlready):
            return {'status': 'FAIL', 'error': 'NOT_A_MEMBER'}
        chat = check.chat
        # Idempotent per UTC day: one post of this text per day. A re-run on the
        # same day finds today's post and skips; the same text on a later day
        # (the owner's daily series) is not today's, so it posts again.
        now = datetime.datetime.now(datetime.timezone.utc)
        async for message in client.iter_messages(chat, from_user='me', limit=50):
            if (getattr(message, 'message', None) or '').strip() == text and same_utc_day(message.date, now):
                return {'status': 'PASS', 'state': 'already_posted', 'title': chat.title, **posted(chat.id, message)}
        message = await client.send_message(chat, text, link_preview=False)
        return {'status': 'PASS', 'state': 'posted', 'title': chat.title, **posted(chat.id, message)}
    finally:
        await client.disconnect()


def report():
    try:
        text = ad()
        session, api_id, api_hash = credentials()
        return asyncio.run(asyncio.wait_for(work(session, api_id, api_hash, text), TIMEOUT))
    except Exception as error:
        return {'status': 'FAIL', 'error': type(error).__name__}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (60, 70))
    work_dir = HERE / 'runs' / args.run
    work_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work_dir / 'receipt-probe.json'
    if receipt.exists():
        return 0
    value = report()
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0, now=stamp(time.time()))
    temporary = work_dir / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
