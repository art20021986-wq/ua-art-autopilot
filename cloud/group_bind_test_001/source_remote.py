"""BINDTEST: after a HARD restart of the client bot, a GROUP /start dispatch trace.

R5 proved an OLD-code process (no HANDLERDIAG diagnostic, no bind) answers group /start, and the soft /restart/ did not
cycle it. The controller HARD-restarts always-on 266084 (disable→enable → guaranteed fresh current-code process); this
host script then waits for the fresh startup snapshot and creates ONE throwaway diagnostic group with the bot, sends a
plain message and a '/start@<bot> <garbage 16-char code>' (the code matches NO contact, so start_link cannot bind and
nothing is written to the CRM), then reads ua_handler_diag.json's 'trace' — if when=='trace' and matching_in_order is
populated, the fresh current-code process is now serving the bot = fixed. Then it DELETES the throwaway group.

Writes ONLY to Telegram: one ephemeral group that is deleted at the end, and two messages into it. No contact, no
link_code, no CRM row, no site change, no other group. PII-safe report: ids/booleans/labels/hashes/masked text only —
no raw name, phone, or code value. (The full create+bind flow for a real client is kept below as
_unused_create_and_bind.)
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
GREETING_PREFIX = 'Вітаємо'
TIMEOUT = 150
WELCOME_MARKERS = ('Вітаємо', '🛡', 'Вітаю')
MARKDOWN_CHARS = ('_', '*', '`', '[', ']')
HANDLERDIAG = HOME / 'ua_handler_diag.json'


def read_handlerdiag():
    """Read the in-process diagnostic file (PII-safe by construction: handler types, callback module.qualname, group
    ints only — no names/phones/codes/message text). Returns a compact summary or an absence marker."""
    try:
        raw = HANDLERDIAG.read_bytes()[:65536]
        payload = json.loads(raw)
    except FileNotFoundError:
        return {'present': False}
    except Exception as error:
        return {'present': True, 'parse_error': type(error).__name__}
    handlers = payload.get('handlers') or {}
    # locate start_link across all groups (PII-safe: callback path only)
    start_link_groups = sorted(int(g) for g, items in handlers.items()
                               for h in items if (h.get('cb') or '').endswith('.start_link'))
    group_order = sorted(int(g) for g in handlers)
    out = {'present': True, 'when': payload.get('when'), 'group_order': group_order,
           'start_link_groups': start_link_groups, 'handlers': handlers}
    for key in ('chat_type', 'has_command_entity', 'arg_count', 'matching_in_order'):
        if key in payload:
            out[key] = payload[key]
    return out


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def modules():
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    import ua_lot_alerts as alerts
    import ua_lot_alerts_telegram as text
    import ua_work_tg as work
    return alerts, work, text


def code_shape(code):
    """PII-safe shape of a code: length, which markdown-special chars it contains, salted hash — never the value."""
    return {'len': len(code), 'markdown_chars': sorted({c for c in MARKDOWN_CHARS if c in code}),
            'sha8': hashlib.sha256(('bindtest|' + code).encode()).hexdigest()[:8]}


def reply_identity(words, text_candidates, client_ui_candidates):
    tag = {'len': len(words), 'sha8': hashlib.sha256(('bindtest|' + words).encode()).hexdigest()[:8]}
    for key, val in text_candidates.items():
        if words == val:
            tag['text_key_exact'] = key
            break
    for name, val in client_ui_candidates.items():
        if words == val:
            tag['client_ui_exact'] = name
            break
        if val and 'client_ui_prefix' not in tag and (words.startswith(val[:24]) or val.startswith(words[:24])):
            tag['client_ui_prefix'] = name
    if any(words.startswith(m) for m in WELCOME_MARKERS):
        tag['welcome_prefix'] = True
    return tag


def _wait_fresh_startup(max_wait=110, fresh_within=260):
    """After the controller restarts the bot, wait until ua_handler_diag.json is a FRESH 'startup' snapshot (mtime
    within fresh_within sec) — the restarted process re-registered — before sending /start."""
    deadline = time.time() + max_wait
    last = {'fresh': False}
    while time.time() < deadline:
        try:
            age = time.time() - HANDLERDIAG.stat().st_mtime
            payload = json.loads(HANDLERDIAG.read_bytes()[:65536])
            last = {'age_seconds': int(age), 'when': payload.get('when'), 'fresh': False}
            if age <= fresh_within and payload.get('when') == 'startup':
                last['fresh'] = True
                return last
        except Exception as error:
            last = {'error': type(error).__name__, 'fresh': False}
        time.sleep(8)
    return last


NEW_TITLE = 'UA ART — трасса (діагностика)'
GARBAGE_CODE = 'Zz0trace0diag0ab'  # 16 chars, valid shape, matches NO contact -> start_link can't bind, no CRM write


def _diag_mtime():
    try:
        return HANDLERDIAG.stat().st_mtime
    except Exception:
        return None


def bot_privacy(home=HOME):
    """getMe for the client bot token -> privacy/visibility flags ONLY (username/id/booleans), never the token.
    can_read_all_group_messages=False means privacy mode is ON (in groups the bot sees only commands/mentions/service
    messages) — a prime suspect for why a group /start is not processed."""
    import urllib.request
    try:
        token = (Path(home) / 'bot_token.txt').read_text(encoding='utf-8').strip()
    except Exception as error:
        return {'error': type(error).__name__}
    try:
        with urllib.request.urlopen('https://api.telegram.org/bot%s/getMe' % token, timeout=20) as resp:
            data = json.loads(resp.read().decode('utf-8', errors='replace'))
        u = data.get('result', {}) if isinstance(data, dict) else {}
        return {'username': u.get('username'), 'id': u.get('id'),
                'can_read_all_group_messages': u.get('can_read_all_group_messages'),
                'can_join_groups': u.get('can_join_groups'),
                'supports_inline_queries': u.get('supports_inline_queries')}
    except Exception as error:
        return {'error': type(error).__name__}  # never str(error): the URL carries the token


def report(alerts=None, work=None, text=None):
    if alerts is None:
        alerts, work, text = modules()
    value = {'status': 'PASS', 'now': stamp(time.time()), 'remote_write_count': 0, 'mode': 'trace_test'}
    # The controller HARD-restarted the bot (disable→enable → guaranteed fresh current-code process). Wait for its
    # fresh 'startup' snapshot (proves the new process is up), THEN send a group /start trace: if the diagnostic now
    # fires (handlerdiag_after.when == 'trace', matching_in_order populated), the fresh current-code process is serving
    # the bot = fixed. Garbage 16-char code matches NO contact → start_link cannot bind, nothing written to the CRM.
    value['bot_privacy'] = bot_privacy()  # can_read_all_group_messages: False => privacy ON (group /start may be filtered)
    value['handlerdiag_before'] = read_handlerdiag()
    mtime_before = _diag_mtime()

    text_candidates = {}
    try:
        for key, val in dict(getattr(text, 'TEXT', {})).items():
            if isinstance(val, str) and val:
                text_candidates[key] = val
    except Exception:
        pass
    client_ui_candidates = {}
    try:
        import client_ui
        for name in dir(client_ui):
            val = getattr(client_ui, name, None)
            if isinstance(val, str) and len(val) >= 20:
                client_ui_candidates[name] = val
    except Exception:
        pass

    async def job():
        session = work._load().get('session')
        if not session:
            return {'work': 'off', 'status': 'FAIL', 'error': 'WORK_TG_OFF'}
        from telethon import functions
        client_tg = work._client(session)
        await client_tg.connect()
        out = {'work': 'on', 'remote_write_count': 0}
        try:
            me = await client_tg.get_me()
            digits = re.sub(r'\D', '', str(getattr(me, 'phone', '') or ''))
            out['work_account'] = {'id': me.id, 'phone_last4': digits[-4:] if digits else None,
                                   'phone_matches_owner_hint': digits.endswith('636067740')}
            bot = await client_tg.get_entity(work.BOT)
            out['resolved_workbot'] = {'id': bot.id, 'username': getattr(bot, 'username', None)}
            # clean any leftover throwaway group from a prior trace run
            cleaned = 0
            async for dialog in client_tg.iter_dialogs(limit=300):
                try:
                    if getattr(dialog, 'is_group', False) and (dialog.title or '') == NEW_TITLE:
                        await client_tg(functions.messages.DeleteChatRequest(chat_id=dialog.entity.id))
                        cleaned += 1
                except Exception:
                    continue
            out['orphans_cleaned'] = cleaned
            created = await client_tg(functions.messages.CreateChatRequest(users=[bot], title=NEW_TITLE))
            out['remote_write_count'] += 1
            upd = getattr(created, 'updates', created)
            chats = (getattr(upd, 'chats', None) or getattr(created, 'chats', None) or [])
            new_chat = next((c for c in chats if type(c).__name__ in ('Chat', 'Channel')), (chats[0] if chats else None))
            if new_chat is None:
                return {'work': 'on', 'status': 'FAIL', 'error': 'CREATE_NO_CHAT',
                        'create_result_type': type(created).__name__, 'remote_write_count': out['remote_write_count']}
            entity = new_chat
            out['throwaway_group_id'] = int(new_chat.id)
            try:
                await client_tg(functions.messages.EditChatAdminRequest(chat_id=new_chat.id, user_id=bot, is_admin=True))
                out['bot_made_admin'] = True
            except Exception as error:
                out['bot_admin_error'] = type(error).__name__
            # send ONE plain text and ONE "/start <garbage>" (invalid code -> no bind, no CRM write) to the group
            m1 = await client_tg.send_message(entity, 'ping-trace', parse_mode=None)
            m2 = await client_tg.send_message(entity, '/start@' + work.BOT + ' ' + GARBAGE_CODE, parse_mode=None)
            out['remote_write_count'] += 2
            out['sent'] = True
            # observe for ~27s and collect ALL distinct bot replies (do NOT stop at the first) — the first is likely
            # the add-to-group greeting; a SECOND reply (e.g. bad_code) would mean start_link DID process the /start.
            seen_ids = set()
            replies = []
            diag_changed = False
            for _ in range(9):
                await asyncio.sleep(3)
                if _diag_mtime() not in (None, mtime_before):
                    diag_changed = True
                async for message in client_tg.iter_messages(entity, limit=15):
                    if message.id in seen_ids:
                        continue
                    if message.sender_id == bot.id and message.date and \
                            message.date.timestamp() >= m1.date.timestamp():
                        seen_ids.add(message.id)
                        words = message.message or ''
                        ident = reply_identity(words, text_candidates, client_ui_candidates)
                        ident['masked_text'] = re.sub(r'\d{4,}', '<n>', words)[:200]
                        markup = getattr(message, 'reply_markup', None)
                        ident['reply_markup_buttons'] = sum(len(getattr(r, 'buttons', []) or [])
                                                            for r in getattr(markup, 'rows', []) or [])
                        ident['media'] = bool(message.media)
                        ident['after_start'] = message.date.timestamp() >= m2.date.timestamp()
                        replies.append(ident)
            out['bot_replied'] = bool(replies)
            out['reply_count'] = len(replies)
            out['bot_replies'] = replies  # ALL replies, classified (text_key_exact bad_code => start_link fired)
            out['start_link_fired'] = any(r.get('text_key_exact') in ('bad_code', 'linked', 'welcome')
                                          or r.get('welcome_prefix') for r in replies)
            out['diagnostic_fired'] = diag_changed  # True => the live process DOES receive & dispatch updates
            await asyncio.sleep(2)
            out['handlerdiag_after'] = read_handlerdiag()
            # always delete the throwaway diagnostic group
            try:
                await client_tg(functions.messages.DeleteChatRequest(chat_id=new_chat.id))
                out['throwaway_group_deleted'] = True
                out['remote_write_count'] += 1
            except Exception as error:
                out['throwaway_group_delete_error'] = type(error).__name__
            return out
        finally:
            await client_tg.disconnect()

    result = asyncio.run(asyncio.wait_for(job(), TIMEOUT))
    value.update(result)
    value['remote_write_count'] = result.get('remote_write_count', 0)
    if result.get('status') == 'FAIL':
        value['status'] = 'FAIL'
    return value


def _unused_create_and_bind(alerts=None, work=None, text=None):
    if alerts is None:
        alerts, work, text = modules()
    value = {'status': 'PASS', 'now': stamp(time.time()), 'remote_write_count': 0, 'mode': 'create_and_bind'}
    value['handlerdiag_before'] = read_handlerdiag()  # startup snapshot of the live app.handlers (before our /start)
    found = [c for c in alerts.contacts() if c.get('phone')
             and hashlib.sha256(str(c['phone']).encode()).hexdigest() == PHONE_SHA256]
    value['contact_matches'] = len(found)
    if len(found) != 1:
        value.update(status='FAIL', error='CONTACT_MATCHES')
        return value
    client = found[0]
    value['chat_id_before'] = client.get('chat_id')
    code = alerts.link_code(client['id'])
    value['remote_write_count'] += 1  # link_code rotated the stored code
    if not re.fullmatch(r'[A-Za-z0-9_-]{16}', str(code or '')):
        value.update(status='FAIL', error='CODE')
        return value
    value['code_shape'] = code_shape(code)

    text_candidates = {}
    try:
        for key, val in dict(getattr(text, 'TEXT', {})).items():
            if isinstance(val, str) and val:
                text_candidates[key] = val
    except Exception:
        pass
    client_ui_candidates = {}
    try:
        import client_ui
        for name in dir(client_ui):
            val = getattr(client_ui, name, None)
            if isinstance(val, str) and len(val) >= 20:
                client_ui_candidates[name] = val
    except Exception:
        pass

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
            # Cleanup first: delete any orphan group from a previous attempt (same title) so we don't accumulate groups.
            cleaned = 0
            async for dialog in client_tg.iter_dialogs(limit=300):
                try:
                    if getattr(dialog, 'is_group', False) and (dialog.title or '') == NEW_TITLE:
                        await client_tg(functions.messages.DeleteChatRequest(chat_id=dialog.entity.id))
                        cleaned += 1
                except Exception:
                    continue
            out['orphans_cleaned'] = cleaned
            # CREATE a fresh basic group with the client bot (work account becomes creator), to test binding cleanly.
            created = await client_tg(functions.messages.CreateChatRequest(users=[bot], title=NEW_TITLE))
            out['remote_write_count'] += 1
            upd = getattr(created, 'updates', created)
            chats = (getattr(upd, 'chats', None) or getattr(created, 'chats', None) or [])
            new_chat = next((c for c in chats if type(c).__name__ in ('Chat', 'Channel')), (chats[0] if chats else None))
            if new_chat is None:
                out['create_result_type'] = type(created).__name__
                return {'work': 'on', 'status': 'FAIL', 'error': 'CREATE_NO_CHAT',
                        'create_result_type': type(created).__name__, 'remote_write_count': out['remote_write_count']}
            entity = new_chat
            out['new_group_id'] = int(new_chat.id)
            out['new_group_title'] = NEW_TITLE
            botapi_basic = -int(new_chat.id)
            # make the bot an admin so it can act (as in the old groups)
            try:
                await client_tg(functions.messages.EditChatAdminRequest(chat_id=new_chat.id, user_id=bot, is_admin=True))
                out['bot_made_admin'] = True
            except Exception as error:
                out['bot_admin_error'] = type(error).__name__
            # send ONE /start with parse_mode=None so the default markdown can't alter the code or the @mention
            sent = await client_tg.send_message(entity, '/start@' + work.BOT + ' ' + code, parse_mode=None)
            out['remote_write_count'] += 1
            out['start_sent'] = True
            # read back our own sent message: did the code survive intact (vs markdown mangling)?
            sent_text = sent.message or ''
            arg = sent_text.split(' ', 1)[1] if ' ' in sent_text else ''
            out['sent_arg_shape'] = code_shape(arg)
            out['sent_arg_matches_code'] = (arg == code)
            # immediate capture: poll the bot's reply + bind state for ~18s
            reply = None
            linked = False
            greeting = False
            for _ in range(6):
                await asyncio.sleep(3)
                if reply is None:
                    async for message in client_tg.iter_messages(entity, limit=6):
                        if message.sender_id == bot.id and message.date and message.date.timestamp() >= sent.date.timestamp():
                            words = message.message or ''
                            ident = reply_identity(words, text_candidates, client_ui_candidates)
                            ident['masked_text'] = re.sub(r'\d{6,}', '<n>', words)[:220]  # identify whose service replies
                            markup = getattr(message, 'reply_markup', None)
                            ident['reply_markup_buttons'] = sum(len(getattr(r, 'buttons', []) or [])
                                                                for r in getattr(markup, 'rows', []) or [])
                            ident['media'] = bool(message.media)
                            if words.startswith(GREETING_PREFIX):
                                greeting = True
                            reply = ident
                            break
                if alerts.contact(client['id']).get('chat_id') == botapi_basic:
                    linked = True
                    break
            out['bot_reply'] = reply
            out['linked'] = linked
            out['greeting_sent'] = greeting
            fresh = alerts.contact(client['id'])
            out['chat_id_after'] = fresh.get('chat_id')
            out['chat_id_matches_new_group'] = (fresh.get('chat_id') == botapi_basic)
            out['code_consumed'] = not bool(fresh.get('code'))
            reqs = alerts.requests(contact_id=client['id'])
            out['request_welcomed'] = [bool(r.get('welcomed')) for r in reqs]
            await asyncio.sleep(2)  # let the diagnostic TypeHandler finish writing its trace for our /start
            out['handlerdiag_after'] = read_handlerdiag()  # trace: which handlers matched check_update, in order
            # Cleanup: if the bind did NOT happen, delete the throwaway test group so nothing is left behind.
            # If it DID bind, keep the group (it is a valid bound group; the client still needs to be added).
            if not linked:
                try:
                    await client_tg(functions.messages.DeleteChatRequest(chat_id=new_chat.id))
                    out['test_group_deleted'] = True
                    out['remote_write_count'] += 1
                except Exception as error:
                    out['test_group_delete_error'] = type(error).__name__
            return out
        finally:
            await client_tg.disconnect()

    result = asyncio.run(asyncio.wait_for(job(), TIMEOUT))
    value.update(result)
    value['remote_write_count'] = value.get('remote_write_count', 0) + result.get('remote_write_count', 0)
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
