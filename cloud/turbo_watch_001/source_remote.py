"""TURBO-WATCH on the server (owner 02.12: «Добавь группы … 40-футовые контейнеры до Одессы … за последние месяцы»).

One bounded run with the work Telegram account (auction_clients/work_telegram.json, the same session ua_work_tg uses):
1. joins Turbo-ИМПОРТ by its public invite link (already a member — nothing changes);
2. looks for the Turbo-ЭКСПОРТ invite inside Turbo-ИМПОРТ (description, pinned, messages) and joins it if found;
3. reads both groups from SINCE to now and keeps messages naming both a Danube/Black Sea port abroad (Varna, Constanta,
   Burgas) and Odesa ports (owner: «С Варны до Одессы»).
The report never holds the session, phone, api keys, sender names, phone numbers, e-mails or @handles (public repo):
only the date, a t.me/c link to the original (opens for group members) and the redacted text.
No site, CRM, bot or file change; the only Telegram change is the account joining the two groups.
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
IMPORT_HASH = 'H4HjjRJVbWQd6KDq2VKS0g'  # t.me/+H4HjjRJVbWQd6KDq2VKS0g — «Turbo-ИМПОРТ», 2 730 members (checked 02.12)
SINCE = datetime.datetime(2026, 8, 1, tzinfo=datetime.timezone.utc)
BUDGET = 280  # seconds of reading per group
MAX_SCAN = 60000  # messages per group
MAX_KEEP = 1500  # matches per group
ODESA = re.compile(r'одес|одеc|odes|одэс|ліск|лиск|чорноморськ|черноморск|южн|південн|pivden|yuzhn|ilyich|ілліч|ильич', re.I)
PORTS = re.compile(r'варн|varn|констан|constan|бургас|burgas', re.I)  # owner 02.12: «С Варны до Одессы» (по суше)
INVITE = re.compile(r't(?:elegram)?\.me/(?:\+|joinchat/)([A-Za-z0-9_-]{16,})')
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
    return text.strip()[:900]


def credentials():
    value = json.loads((HOME / 'auction_clients' / 'work_telegram.json').read_text(encoding='utf-8'))
    lines = [x.strip() for x in (HOME / 'telegram_api.txt').read_text(encoding='utf-8').splitlines() if x.strip()]
    if not value.get('session') or len(lines) != 2 or not lines[0].isdigit():
        raise RuntimeError('NO_SESSION')
    return value['session'], int(lines[0]), lines[1]


async def join(client, functions, types, errors, invite_hash):
    """Join by invite hash; returns (entity or None, state)."""
    check = await client(functions.messages.CheckChatInviteRequest(invite_hash))
    if isinstance(check, types.ChatInviteAlready):
        return check.chat, 'already'
    try:
        updates = await client(functions.messages.ImportChatInviteRequest(invite_hash))
    except errors.InviteRequestSentError:
        return None, 'request_sent'
    except errors.UserAlreadyParticipantError:
        return None, 'already_unresolved'
    return updates.chats[0], 'joined'


def matches_of(chat_id, message):
    text = getattr(message, 'message', None) or ''
    if not (ODESA.search(text) and PORTS.search(text)):
        return None
    return {'date': message.date.strftime('%Y-%m-%d %H:%M'), 'link': 'https://t.me/c/%d/%d' % (chat_id, message.id),
            'text': redact(text)}


async def scan(client, entity, deadline, invites):
    found, scanned, oldest = [], 0, None
    async for message in client.iter_messages(entity, wait_time=0.5):
        if message.date < SINCE or scanned >= MAX_SCAN or time.monotonic() > deadline:
            break
        scanned += 1
        oldest = message.date
        invites.update(INVITE.findall(getattr(message, 'message', None) or ''))
        item = matches_of(entity.id, message)
        if item and len(found) < MAX_KEEP:
            found.append(item)
    return {'title': entity.title, 'scanned': scanned, 'oldest': oldest.strftime('%Y-%m-%d') if oldest else None,
            'complete': bool(oldest) and scanned < MAX_SCAN and time.monotonic() <= deadline,
            'matches': found}


async def work(session, api_id, api_hash):
    vendor = HOME / 'vendor' / 'telethon'
    sys.path.insert(0, str(vendor))
    from telethon import TelegramClient, errors, functions, types
    from telethon.sessions import StringSession
    deadline = time.monotonic() + BUDGET
    client = TelegramClient(StringSession(session), api_id, api_hash, receive_updates=False)
    await client.connect()
    try:
        if not await client.is_user_authorized():
            return {'status': 'FAIL', 'error': 'NOT_AUTHORIZED'}
        report = {'status': 'PASS', 'groups': {}}
        STAGE['at'] = 'join_import'
        entity, state = await join(client, functions, types, errors, IMPORT_HASH)
        report['import_join'] = state
        if entity is None:
            return report
        invites = set()
        STAGE['at'] = 'about_import'
        full = await client(functions.channels.GetFullChannelRequest(entity))
        invites.update(INVITE.findall(full.full_chat.about or ''))
        STAGE['at'] = 'scan_import'
        report['groups']['import'] = await scan(client, entity, deadline, invites)
        export = None
        STAGE['at'] = 'find_export'
        for invite in sorted(invites - {IMPORT_HASH})[:40]:
            check = await client(functions.messages.CheckChatInviteRequest(invite))
            title = getattr(check, 'title', None) or getattr(getattr(check, 'chat', None), 'title', '')
            if re.search(r'turbo.*(экспорт|export)', title or '', re.I):
                export = invite
                break
        report['export_invite_found'] = bool(export)
        if export:
            STAGE['at'] = 'join_export'
            entity, state = await join(client, functions, types, errors, export)
            report['export_join'] = state
            if entity is not None:
                report['groups']['export'] = await scan(client, entity, time.monotonic() + BUDGET, set())
        return report
    finally:
        await client.disconnect()


STAGE = {'at': 'start'}


def report():
    try:
        session, api_id, api_hash = credentials()
        return asyncio.run(asyncio.wait_for(work(session, api_id, api_hash), 2 * BUDGET + 120))
    except Exception as error:
        return {'status': 'FAIL', 'error': type(error).__name__, 'stage': STAGE['at'],
                'detail': redact(str(error))[:200], 'line': error.__traceback__ and _last_line(error)}


def _last_line(error):
    import traceback
    frames = traceback.extract_tb(error.__traceback__)
    own = ['source_remote.py:%d' % f.lineno for f in frames if Path(f.filename).name == 'source_remote.py']
    return own[-2:] + ['%s:%d' % (Path(f.filename).name, f.lineno) for f in frames[-2:]]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (300, 320))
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
