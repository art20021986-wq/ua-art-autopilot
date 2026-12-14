"""GRPDEL (reset): delete BOTH of Vitalik's auto-search groups (5464248373 and 5347153313), owner-approved (09.12).

The owner asked to wipe both groups and rebuild the connection from scratch. The work account is the creator of both, so
it can delete them fully (messages.DeleteChat for a basic group, channels.DeleteChannel for a supergroup). Safety: it only
ever touches the two hard-coded ids, and it ABORTS the delete of any group that unexpectedly has more than MAX_MEMBERS
members (so a mistyped/re-used id that resolves to some large chat is never destroyed). A group that is already gone is
reported as such. The bot accounts are NOT touched. PII-safe report: per-group type, member count, deleted/verified_gone
booleans only — never names, phones, codes or message text. No CRM or site change.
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
TARGETS = [5464248373, 5347153313]   # обе группы Виталика — удалить (владелец подтвердил обе)
MAX_MEMBERS = 6                       # предохранитель: группу с бОльшим числом участников НЕ удаляем (не та группа)
TIMEOUT = 150


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def modules():
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    import ua_lot_alerts as alerts
    import ua_work_tg as work
    return alerts, work


async def _members(client_tg, functions, entity):
    if type(entity).__name__ == 'Channel':
        parts = await client_tg.get_participants(entity, limit=200)
        return {p.id for p in parts}, True
    full = await client_tg(functions.messages.GetFullChatRequest(entity.id))
    return {p.user_id for p in full.full_chat.participants.participants}, False


def report(work=None):
    if work is None:
        _, work = modules()
    value = {'status': 'PASS', 'now': stamp(time.time()), 'targets': list(TARGETS), 'remote_write_count': 0}

    async def job():
        session = work._load().get('session')
        if not session:
            return {'work': 'off', 'status': 'FAIL', 'error': 'WORK_TG_OFF'}
        from telethon import functions
        client_tg = work._client(session)
        await client_tg.connect()
        out = {'work': 'on', 'remote_write_count': 0, 'groups': []}
        try:
            # Resolve each target via iter_dialogs (a bare id is not a usable InputPeer for a basic group).
            found = {}
            async for dialog in client_tg.iter_dialogs(limit=400):
                try:
                    if getattr(dialog, 'is_group', False) and int(dialog.entity.id) in TARGETS:
                        found[int(dialog.entity.id)] = dialog.entity
                except Exception:
                    continue
            for gid in TARGETS:
                rec = {'id': gid}
                entity = found.get(gid)
                if entity is None:
                    rec['present'] = False
                    rec['deleted'] = False
                    out['groups'].append(rec)
                    continue
                rec['present'] = True
                rec['entity_type'] = type(entity).__name__
                try:
                    members, is_channel = await _members(client_tg, functions, entity)
                    rec['member_count'] = len(members)
                except Exception as error:
                    rec['members_error'] = type(error).__name__
                    rec['deleted'] = False
                    out['groups'].append(rec)
                    continue
                if len(members) > MAX_MEMBERS:
                    rec['deleted'] = False
                    rec['abort'] = 'TOO_MANY_MEMBERS'
                    out.setdefault('aborted', []).append(gid)
                    out['groups'].append(rec)
                    continue
                try:
                    if is_channel:
                        await client_tg(functions.channels.DeleteChannelRequest(channel=entity))
                    else:
                        await client_tg(functions.messages.DeleteChatRequest(chat_id=entity.id))
                    out['remote_write_count'] += 1
                    rec['deleted'] = True
                    gone = True
                    async for dialog in client_tg.iter_dialogs(limit=400):
                        try:
                            if getattr(dialog, 'is_group', False) and int(dialog.entity.id) == gid:
                                gone = False
                                break
                        except Exception:
                            continue
                    rec['verified_gone'] = gone
                except Exception as error:
                    rec['deleted'] = False
                    rec['delete_error'] = type(error).__name__
                out['groups'].append(rec)
            return out
        finally:
            await client_tg.disconnect()

    result = asyncio.run(asyncio.wait_for(job(), TIMEOUT))
    value.update(result)
    value['remote_write_count'] = result.get('remote_write_count', 0)
    if result.get('status') == 'FAIL':
        value['status'] = 'FAIL'
    elif result.get('aborted'):
        value['status'] = 'PARTIAL'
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
