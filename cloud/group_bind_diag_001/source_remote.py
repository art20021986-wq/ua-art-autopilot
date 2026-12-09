"""BINDDIAG read-only probe: why did OP-A not link group 5464248373 / send the greeting? Facts only, no writes.

After OP-A renamed 5464248373 and sent «/start@<bot> <code>» the verify showed linked=False, greeting_sent=False. This
reads (NO writes, NO link_code call — link_code rotates the stored code, which would be a write; NO /start, NO delete):
- the client's current chat_id in CRM (is the group bound, and in what sign — bot stores the Bot-API id, negative) and
  whether it equals the Bot-API form of 5464248373 (basic -id, or supergroup -100…id);
- whether a link code is currently stored and still valid (code present + code_until in the future) — read from the row;
- each of the client's requests' `welcomed` flag (a true explains a missing fresh greeting even when bound);
- the kinds of the last bot messages in the group (hello/welcome/bad_code/car/other) — tells us if the bot answered.
PII-safe: ids/booleans/categories only; no raw name, phone, code or message text. remote_write_count = 0.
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
KEEP_ID = 5464248373
TIMEOUT = 110


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def modules():
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    import ua_lot_alerts as alerts
    import ua_lot_alerts_telegram as text
    import ua_work_tg as work
    return alerts, work, text


def report(alerts=None, work=None, text=None):
    if alerts is None:
        alerts, work, text = modules()
    value = {'status': 'PASS', 'now': stamp(time.time()), 'keep_id': KEEP_ID,
             'botapi_basic': -KEEP_ID, 'botapi_super': -(10 ** 12 + KEEP_ID), 'remote_write_count': 0}
    found = [c for c in alerts.contacts() if c.get('phone')
             and hashlib.sha256(str(c['phone']).encode()).hexdigest() == PHONE_SHA256]
    value['contact_matches'] = len(found)
    if len(found) != 1:
        value.update(status='FAIL', error='CONTACT_MATCHES')
        return value
    client = found[0]
    chat_id = client.get('chat_id')
    value['had_group'] = chat_id is not None
    value['contact_chat_id'] = chat_id
    value['matches_target'] = chat_id in (value['botapi_basic'], value['botapi_super'])
    value['code_present'] = bool(client.get('code'))
    until = str(client.get('code_until') or '')
    value['code_until'] = until
    value['code_valid'] = bool(until) and until > stamp(time.time())
    reqs = alerts.requests(contact_id=client['id'])
    value['request_count'] = len(reqs)
    value['request_welcomed'] = [bool(r.get('welcomed')) for r in reqs]

    bad_code = ''
    try:
        bad_code = text.TEXT.get('bad_code', '')
    except Exception:
        bad_code = ''

    async def job():
        session = work._load().get('session')
        if not session:
            return {'work': 'off'}
        client_tg = work._client(session)
        await client_tg.connect()
        try:
            bot = await client_tg.get_entity(work.BOT)
            entity = None
            async for dialog in client_tg.iter_dialogs(limit=200):
                if dialog.is_group and int(dialog.entity.id) == KEEP_ID:
                    entity = dialog.entity
                    break
            if entity is None:
                return {'work': 'on', 'group_found': False}
            kinds = []
            async for message in client_tg.iter_messages(entity, limit=12):
                if message.sender_id != bot.id:
                    continue
                words = message.message or ''
                if words.startswith('Вітаємо') or words.startswith('🛡'):
                    kinds.append('welcome_or_hello')
                elif bad_code and words == bad_code:
                    kinds.append('bad_code')
                elif '🚗' in words or message.media:
                    kinds.append('car')
                else:
                    kinds.append('other')
            return {'work': 'on', 'group_found': True, 'entity_type': type(entity).__name__,
                    'bot_message_kinds': kinds}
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
    value.update(run_id=args.run, mode='probe', safe_to_stop=True)
    value.setdefault('remote_write_count', 0)
    temporary = work_dir / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
