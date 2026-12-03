"""TURBO-REPLIES on the server: read-only — who answered the UA ART ad in Turbo-ИМПОРТ (posted 02.12.2026 10:30 UTC).

With the work Telegram account (the same session ua_work_tg uses) one bounded run reads:
1. private chats with users who are not in the account's contacts (contacts = managers and clients) and not bots,
   incoming messages after the post;
2. replies to the post inside the group, and the post's view count.
Nothing is sent and nothing is marked read. The report goes to a public repository, so it holds no names, ids,
phones, e-mails, @handles or links: only a chat number, the date and the redacted text.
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
POST_ID = 246348  # TURBO-POST-20261202-R2
POSTED = datetime.datetime(2026, 12, 2, 10, 30, tzinfo=datetime.timezone.utc)
TIMEOUT = 240
MAX_DIALOGS = 300
MAX_MESSAGES = 60  # per chat
REDACT = [
    (re.compile(r'(?:https?://)?t(?:elegram)?\.me/\S+'), '[ссылка]'),
    (re.compile(r'https?://\S+'), '[ссылка]'),
    (re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+'), '[почта]'),
    (re.compile(r'@[A-Za-z0-9_]{4,}'), '[ник]'),
    (re.compile(r'(?<![\w$€])\+?\d[\d ()\-]{8,}\d'), '[телефон]'),
]


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def redact(text):
    for pattern, mark in REDACT:
        text = pattern.sub(mark, text)
    return text.strip()[:1500]


def item(message):
    text = getattr(message, 'message', None) or ''
    media = type(getattr(message, 'media', None)).__name__ if getattr(message, 'media', None) else None
    value = {'date': message.date.strftime('%Y-%m-%d %H:%M'), 'text': redact(text)}
    if media:
        value['media'] = media
    return value


def responder(entity):
    """A private chat with a stranger: a user, not a bot, not self, not in contacts."""
    return (type(entity).__name__ == 'User' and not getattr(entity, 'bot', False)
            and not getattr(entity, 'is_self', False) and not getattr(entity, 'contact', False))


def credentials():
    value = json.loads((HOME / 'auction_clients' / 'work_telegram.json').read_text(encoding='utf-8'))
    lines = [x.strip() for x in (HOME / 'telegram_api.txt').read_text(encoding='utf-8').splitlines() if x.strip()]
    if not value.get('session') or len(lines) != 2 or not lines[0].isdigit():
        raise RuntimeError('NO_SESSION')
    return value['session'], int(lines[0]), lines[1]


async def work(session, api_id, api_hash):
    sys.path.insert(0, str(HOME / 'vendor' / 'telethon'))
    from telethon import TelegramClient, functions, types
    from telethon.sessions import StringSession
    client = TelegramClient(StringSession(session), api_id, api_hash, receive_updates=False)
    await client.connect()
    try:
        if not await client.is_user_authorized():
            return {'status': 'FAIL', 'error': 'NOT_AUTHORIZED'}
        chats, skipped = [], 0
        async for dialog in client.iter_dialogs(limit=MAX_DIALOGS):
            if dialog.date and dialog.date < POSTED:
                if dialog.pinned:
                    continue  # pinned dialogs come first whatever their date
                break  # the rest come newest first
            if not responder(dialog.entity):
                skipped += 1
                continue
            incoming = []
            async for message in client.iter_messages(dialog.entity, limit=MAX_MESSAGES):
                if message.date < POSTED:
                    break
                if not message.out:
                    incoming.append(item(message))
            if incoming:
                chats.append({'chat': len(chats) + 1, 'messages': list(reversed(incoming))})
        report = {'status': 'PASS', 'private_chats': chats, 'other_recent_dialogs': skipped}
        check = await client(functions.messages.CheckChatInviteRequest(IMPORT_HASH))
        if isinstance(check, types.ChatInviteAlready):
            post = await client.get_messages(check.chat, ids=POST_ID)
            report['post'] = {'exists': post is not None, 'views': getattr(post, 'views', None)}
            replies = []
            async for message in client.iter_messages(check.chat, reply_to=POST_ID, limit=100):
                replies.append(item(message))
            report['group_replies'] = list(reversed(replies))
        return report
    finally:
        await client.disconnect()


def report():
    try:
        session, api_id, api_hash = credentials()
        return asyncio.run(asyncio.wait_for(work(session, api_id, api_hash), TIMEOUT))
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
