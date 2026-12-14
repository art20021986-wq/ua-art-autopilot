"""GRPRECON read-only probe: enumerate one client's Telegram groups (duplicates), report PII-safe metadata only.

The owner has duplicate groups (old brand() traces) for one client and wants to keep one and remove the rest. To plan the
cleanup we list, READ-ONLY with the work account, every group whose title matches that client — found via the SHA-256 of
the phone (same one-way key as GROUPREBIND) → the client's name is read from CRM at runtime on the server and used only to
match dialog titles; it is NEVER written out. Per matching group the report carries ONLY non-personal facts: chat_id,
created_at, participant_count, whether the work account is the group creator / an admin / could delete it, whether the
group is linked in the CRM (+ the internal contact id), whether its title matches the client, whether it still carries the
old Russian brand description, and the SHA-256 of the title and description. No raw title, description, name, phone or
member is returned. NOTHING is sent and NOTHING is deleted — iter_dialogs + GetFull reads only. remote_write_count = 0.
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
TARGET_ID = 5464248373  # известная группа Виталика (GROUPREBIND) — всегда включаем в отчёт, даже если название не совпало
TIMEOUT = 110


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _sha(value):
    return hashlib.sha256(str(value).encode('utf-8')).hexdigest()


def modules():
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    import ua_lot_alerts as alerts
    import ua_lot_alerts_telegram as text
    import ua_work_tg as work
    return alerts, work, text


def _tokens(name):
    return [t for t in str(name).split() if len(t) >= 3]


def _old_brand(about, description):
    about = about or ''
    return bool(about) and (about == description or 'UA ART' in about or 'Корея' in about or 'Автоподбор' in about)


def report(alerts=None, work=None, text=None):
    if alerts is None:
        alerts, work, text = modules()
    value = {'status': 'PASS', 'now': stamp(time.time()), 'target_id': TARGET_ID}
    found = [c for c in alerts.contacts() if c.get('phone')
             and hashlib.sha256(str(c['phone']).encode()).hexdigest() == PHONE_SHA256]
    value['contact_matches'] = len(found)
    if len(found) != 1:
        value.update(status='FAIL', error='CONTACT_MATCHES')
        return value
    client = found[0]
    name = client.get('name') or ''
    tokens = _tokens(name)
    linked = {}
    for contact in alerts.contacts():
        if contact.get('chat_id') is not None:
            linked[int(contact['chat_id'])] = contact['id']
    description = getattr(text, 'DESCRIPTION', '')

    async def job():
        session = work._load().get('session')
        if not session:
            return {'work': 'off'}
        from telethon import functions
        client_tg = work._client(session)
        await client_tg.connect()
        try:
            me = await client_tg.get_me()
            groups = []
            async for dialog in client_tg.iter_dialogs(limit=200):
                if not dialog.is_group:
                    continue
                entity = dialog.entity
                title = dialog.name or ''
                title_match = bool(tokens) and all(tok in title for tok in tokens)
                if not title_match and int(entity.id) != TARGET_ID:
                    continue
                item = {'chat_id': int(entity.id),
                        'created_at': stamp(entity.date.timestamp()) if getattr(entity, 'date', None) else None,
                        'is_target': int(entity.id) == TARGET_ID, 'title_matches_vitalik': title_match,
                        'title_sha256': _sha(title)}
                is_channel = type(entity).__name__ == 'Channel'
                try:
                    if is_channel:
                        full = await client_tg(functions.channels.GetFullChannelRequest(entity))
                        about = full.full_chat.about
                        item['participant_count'] = getattr(full.full_chat, 'participants_count', None)
                        item['work_account_is_creator'] = bool(getattr(entity, 'creator', False))
                        item['work_account_is_admin'] = bool(getattr(entity, 'admin_rights', None)) or item['work_account_is_creator']
                    else:
                        full = await client_tg(functions.messages.GetFullChatRequest(int(entity.id)))
                        about = full.full_chat.about
                        people = full.full_chat.participants.participants
                        item['participant_count'] = len(people)
                        roles = {p.user_id: type(p).__name__ for p in people}
                        item['work_account_is_creator'] = roles.get(me.id) == 'ChatParticipantCreator'
                        item['work_account_is_admin'] = roles.get(me.id) in ('ChatParticipantCreator', 'ChatParticipantAdmin')
                    item['description_sha256'] = _sha(about or '')
                    item['old_brand_description'] = _old_brand(about, description)
                except Exception as error:
                    item['detail_error'] = type(error).__name__
                item['can_delete'] = bool(item.get('work_account_is_creator'))
                item['linked_in_crm'] = int(entity.id) in linked
                item['linked_contact_id'] = linked.get(int(entity.id))
                groups.append(item)
            groups.sort(key=lambda g: (g['created_at'] or ''))
            return {'work': 'on', 'me_is_bot': bool(getattr(me, 'bot', False)), 'groups': groups,
                    'group_count': len(groups), 'target_found': any(g['is_target'] for g in groups)}
        finally:
            await client_tg.disconnect()

    value.update(asyncio.run(asyncio.wait_for(job(), TIMEOUT)))
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (120, 130))
    work_dir = HERE / 'runs' / args.run
    work_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work_dir / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:80]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work_dir / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
