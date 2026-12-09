"""GRPDEL (OP-B): delete ONLY the older duplicate group 5347153313, with a hard set-compare safety first.

Runs after OP-A (the kept group 5464248373 is renamed, bound and greeting-confirmed) and the owner's visual «да». Before
deleting, the work account (creator of both) checks, READ-ONLY, that (1) the kept group 5464248373 is linked to the client
in CRM and (2) every member of the delete group 5347153313 is also in the kept group — so no one is lost. If the kept
group is not linked, or the delete group has any member the kept group lacks, it ABORTS and deletes nothing. Only when both
hold does it delete 5347153313 (messages.DeleteChat / channels.DeleteChannel — creator right). It can NEVER touch the kept
group. The report is PII-safe: counts and booleans only (kept_linked, delete_subset_of_keep, extra_in_delete, deleted).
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
KEEP_ID = 5464248373      # оставляем — НИКОГДА не удаляем
DELETE_ID = 5347153313    # удаляем — только эту, и только если проверки прошли
TIMEOUT = 120


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def modules():
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    import ua_lot_alerts as alerts
    import ua_work_tg as work
    return alerts, work


async def _members(client_tg, functions, chat_id):
    entity = await client_tg.get_entity(chat_id)
    if type(entity).__name__ == 'Channel':
        parts = await client_tg.get_participants(entity, limit=200)
        return entity, {p.id for p in parts}, True
    full = await client_tg(functions.messages.GetFullChatRequest(chat_id))
    return entity, {p.user_id for p in full.full_chat.participants.participants}, False


def report(alerts=None, work=None):
    if alerts is None:
        alerts, work = modules()
    value = {'status': 'PASS', 'now': stamp(time.time()), 'keep_id': KEEP_ID, 'delete_id': DELETE_ID,
             'remote_write_count': 0, 'deleted': False}
    if KEEP_ID == DELETE_ID:
        value.update(status='FAIL', error='KEEP_EQUALS_DELETE')
        return value
    found = [c for c in alerts.contacts() if c.get('phone')
             and hashlib.sha256(str(c['phone']).encode()).hexdigest() == PHONE_SHA256]
    value['contact_matches'] = len(found)
    if len(found) != 1:
        value.update(status='FAIL', error='CONTACT_MATCHES')
        return value
    client = found[0]
    value['kept_linked'] = (alerts.contact(client['id']).get('chat_id') == KEEP_ID)
    if not value['kept_linked']:
        value.update(status='ABORT', error='KEEP_NOT_LINKED')  # OP-A must have bound the kept group first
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
            _, keep_members, _ = await _members(client_tg, functions, KEEP_ID)
            del_entity, del_members, del_is_channel = await _members(client_tg, functions, DELETE_ID)
            extra = del_members - keep_members
            out['keep_count'] = len(keep_members)
            out['delete_count'] = len(del_members)
            out['delete_subset_of_keep'] = not extra
            out['extra_in_delete'] = len(extra)
            if extra:
                out.update(status='ABORT', error='DELETE_HAS_UNIQUE_MEMBERS', deleted=False)
                return out
            # safe: delete ONLY the duplicate
            if del_is_channel:
                await client_tg(functions.channels.DeleteChannelRequest(channel=del_entity))
            else:
                await client_tg(functions.messages.DeleteChatRequest(chat_id=DELETE_ID))
            out['remote_write_count'] += 1
            gone = False
            try:
                await client_tg.get_entity(DELETE_ID)
            except Exception:
                gone = True
            out['deleted'] = True
            out['delete_verified_gone'] = gone
            return out
        finally:
            await client_tg.disconnect()

    result = asyncio.run(asyncio.wait_for(job(), TIMEOUT))
    value.update(result)
    if result.get('status') in ('FAIL', 'ABORT'):
        value['status'] = result['status']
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
    value.update(run_id=args.run, mode='probe', safe_to_stop=True)
    value.setdefault('remote_write_count', 0)
    temporary = work_dir / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
