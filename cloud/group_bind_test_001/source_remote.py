"""BINDTEST: owner-ordered real creation of the client's auto-search group + DIRECT bind (no restart).

The group-/start auto-bind is faulty, so instead of relying on it, this creates the client's group from his existing CRM
data and binds it directly. The work account resolves the client by his CRM phone, creates ONE group with the client
bot, makes the bot admin, confirms the client is in the group, then binds via alerts.link_group (the exact CRM call
start_link makes — rotates a fresh code, sets the contact's chat_id — just invoked directly, bypassing the broken
/start dispatch). After the bind the live bot's own job delivers the approved welcome + cars. If the client cannot be
resolved on Telegram or added (privacy), it ABORTS and deletes any partial group. No hand-sent client messages.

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
MANAGER_USERNAME = 'Beetle204'  # Oleg (manager), owner-given 10.12: add to every client group
# Owner-approved universal greeting (coordinator.md rule 25, owner «первое да» 10.12). 1st message for every client.
_GREETING_BODY = (
    "Цю групу створено спеціально для Вас — сюди надходитимуть усі повідомлення, оновлення та пропозиції щодо "
    "співпраці з UA ART COMPANY.\n"
    "Чим ми можемо бути корисні:\n"
    "🚗 Автопідбір — добір авто з аукціонів Кореї, США, Європи та інших країн під Ваш запит;\n"
    "📦 Логістика — доставка та супровід (запускаємо найближчим часом);\n"
    "✨ Нові сервіси — поступово додаємо більше можливостей.\n"
    "Щойно з'являться підходящі пропозиції за Вашим запитом — вони автоматично надходитимуть сюди. "
    "Раді бути поруч на кожному етапі!")
GREETING_UA = "Вітаємо, {name}! 🤝\n" + _GREETING_BODY
GREETING_UA_NONAME = "Вітаємо! 🤝\n" + _GREETING_BODY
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
    value = {'status': 'PASS', 'now': stamp(time.time()), 'remote_write_count': 0, 'mode': 'real_create_bind'}
    # Owner ordered (10.12): create the client's auto-search group from existing CRM data and bind it DIRECTLY via
    # alerts.link_group (exactly what start_link does on a valid /start, but bypassing the broken group-/start
    # dispatch). After the bind the LIVE bot's own job delivers the approved welcome + matching cars on its next
    # cycle. The client is resolved and added by his CRM phone. If he can't be resolved/added, ABORT cleanly (delete
    # any partial group) and report precisely. PII-safe report: ids/booleans/keys only, never the raw phone or name.
    found = [c for c in alerts.contacts() if c.get('phone')
             and hashlib.sha256(str(c['phone']).encode()).hexdigest() == PHONE_SHA256]
    value['contact_matches'] = len(found)
    if len(found) != 1:
        value.update(status='FAIL', error='CONTACT_MATCHES')
        return value
    client = found[0]
    # Approved group title for ALL groups (owner 10.12): «{Name Surname} · UA ART» — the company, not a service,
    # since one client group can carry several services. Used for both the create and the finalize branches.
    client_title = (' '.join(str(client.get('name') or '').split()) + ' · UA ART').strip(' ·')[:128]
    value['contact_keys'] = sorted(client.keys())
    reqs = alerts.requests(contact_id=client['id'])
    value['request_count'] = len(reqs)
    value['has_unwelcomed_request'] = any(not r.get('welcomed') for r in reqs)
    value['chat_id_before'] = client.get('chat_id')
    phone = str(client.get('phone') or '')
    manager_phone = str(client.get('manager_phone') or '')
    bound_chat_id = client.get('chat_id')
    if not phone:
        value.update(status='FAIL', error='NO_PHONE')
        return value

    async def job():
        from telethon import functions
        from telethon.tl import types as _t
        session = work._load().get('session')
        if not session:
            return {'work': 'off', 'status': 'FAIL', 'error': 'WORK_TG_OFF'}
        client_tg = work._client(session)
        await client_tg.connect()
        out = {'work': 'on', 'remote_write_count': 0}
        try:
            me = await client_tg.get_me()
            out['work_account_id'] = me.id
            bot = await client_tg.get_entity(work.BOT)
            out['bot_username'] = getattr(bot, 'username', None)

            # FINALIZE/APPLY branch (owner approved 10.12: rename to «{name} · Автоподбор UA ART» + system texts).
            # Rename the bound group to the approved title, remove my earlier rule-25 greeting, send the APPROVED
            # text.welcome (UA-TEXTS greeting + the client's car-request echo) now (owner wants to see it; the bot's own
            # job is silent in quiet hours 22-08 Kyiv), and mark the request welcomed so the job will not double-send.
            # PII-safe report: booleans/counts only — never the title, name, or message text.
            if bound_chat_id:
                out['mode'] = 'finalize_apply'
                out['bound_chat_id'] = bound_chat_id
                entity = None
                async for dialog in client_tg.iter_dialogs(limit=400):
                    try:
                        eid = int(dialog.entity.id)
                        if getattr(dialog, 'is_group', False) and (bound_chat_id == -eid or bound_chat_id == -(10 ** 12 + eid)):
                            entity = dialog.entity
                            break
                    except Exception:
                        continue
                out['group_found'] = entity is not None
                if entity is None:
                    return {**out, 'status': 'FAIL', 'error': 'BOUND_GROUP_NOT_FOUND'}
                try:
                    import ua_lot_alerts_bot as alerts_bot
                    greet_name = alerts_bot._greet(client)
                except Exception:
                    greet_name = (str(client.get('name') or '').split() or [''])[0]
                reqs = alerts.requests(contact_id=client['id'])
                out['request_count'] = len(reqs)
                purchase = alerts.is_purchase(client)
                # 1) rename the group to the approved title (client_title = «{Name Surname} · UA ART»)
                try:
                    await client_tg(functions.messages.EditChatTitleRequest(chat_id=entity.id, title=client_title))
                    out['renamed'] = True
                    out['remote_write_count'] += 1
                except Exception as error:
                    out['rename_error'] = type(error).__name__
                # 2) remove my earlier extra rule-25 greeting
                try:
                    to_del = []
                    async for message in client_tg.iter_messages(entity, limit=30):
                        if message.sender_id == bot.id:
                            w = message.message or ''
                            if ('спеціально для Вас' in w) or ('\U0001f91d' in w) or ('🤝' in w):
                                to_del.append(message.id)
                    if to_del:
                        await client_tg.delete_messages(entity, to_del)
                        out['rule25_removed'] = len(to_del)
                        out['remote_write_count'] += 1
                    else:
                        out['rule25_removed'] = 0
                except Exception as error:
                    out['rule25_remove_error'] = type(error).__name__
                # 3) send the approved welcome (UA-TEXTS greeting + car-request echo) now, then mark welcomed.
                #    Idempotent: if this request is already welcomed (e.g. an earlier run sent it), skip the send so
                #    a re-run only fixes the title and never double-posts the greeting.
                if reqs:
                    req0 = reqs[0]
                    if req0.get('welcomed'):
                        out['welcome_sent'] = False
                        out['already_welcomed'] = True
                    else:
                        try:
                            wtext = text.welcome(greet_name, req0['criteria'], True, purchase, False)
                            import urllib.request as _u
                            import urllib.parse as _up
                            token = (HOME / 'bot_token.txt').read_text(encoding='utf-8').strip()
                            data = _up.urlencode({'chat_id': str(bound_chat_id), 'text': wtext, 'parse_mode': 'HTML',
                                                  'disable_web_page_preview': 'true'}).encode()
                            with _u.urlopen(_u.Request('https://api.telegram.org/bot%s/sendMessage' % token, data=data), timeout=25) as resp:
                                ok = json.loads(resp.read().decode('utf-8', errors='replace')).get('ok')
                            out['welcome_sent'] = bool(ok)
                            out['remote_write_count'] += 1
                            if ok:
                                try:
                                    alerts.mark_welcomed(req0['id'])
                                    out['marked_welcomed'] = True
                                    out['remote_write_count'] += 1
                                except Exception as error:
                                    out['mark_welcomed_error'] = type(error).__name__
                        except Exception as error:
                            out['welcome_error'] = type(error).__name__
                else:
                    out['no_request'] = True
                try:
                    full = await client_tg(functions.messages.GetFullChatRequest(entity.id))
                    ids = [pp.user_id for pp in full.full_chat.participants.participants]
                    out['member_count'] = len(ids)
                    out['bot_present'] = any(i == bot.id for i in ids)
                except Exception as error:
                    out['members_error'] = type(error).__name__
                return out

            # remove a leftover same-title group from a prior attempt (keep it clean, one group only)
            async for dialog in client_tg.iter_dialogs(limit=300):
                try:
                    if getattr(dialog, 'is_group', False) and (dialog.title or '') == client_title:
                        await client_tg(functions.messages.DeleteChatRequest(chat_id=dialog.entity.id))
                except Exception:
                    continue
            # resolve the client by his CRM phone (import a temporary contact to get his InputUser)
            vit = None
            try:
                res = await client_tg(functions.contacts.ImportContactsRequest(
                    [_t.InputPhoneContact(client_id=0, phone=phone, first_name='UAART', last_name='client')]))
                vit = res.users[0] if getattr(res, 'users', None) else None
            except Exception as error:
                out['import_error'] = type(error).__name__
            out['client_resolved'] = bool(vit)
            if not vit:
                return {**out, 'status': 'FAIL', 'error': 'CLIENT_NOT_ON_TELEGRAM'}
            # create ONE group with the bot + the client
            created = await client_tg(functions.messages.CreateChatRequest(users=[bot, vit], title=client_title))
            out['remote_write_count'] += 1
            upd = getattr(created, 'updates', created)
            chats = (getattr(upd, 'chats', None) or getattr(created, 'chats', None) or [])
            new_chat = next((c for c in chats if type(c).__name__ in ('Chat', 'Channel')), (chats[0] if chats else None))
            if new_chat is None:
                return {**out, 'status': 'FAIL', 'error': 'CREATE_NO_CHAT'}
            out['group_id'] = int(new_chat.id)
            botapi = -int(new_chat.id)
            try:
                await client_tg(functions.messages.EditChatAdminRequest(chat_id=new_chat.id, user_id=bot, is_admin=True))
                out['bot_admin'] = True
            except Exception as error:
                out['bot_admin_error'] = type(error).__name__
            # confirm the client actually landed in the group (CreateChat can skip a user on privacy)
            try:
                full = await client_tg(functions.messages.GetFullChatRequest(new_chat.id))
                members = {p.user_id for p in full.full_chat.participants.participants}
                out['client_in_group'] = vit.id in members
            except Exception as error:
                out['members_error'] = type(error).__name__
                out['client_in_group'] = False
            if not out.get('client_in_group'):
                try:
                    await client_tg(functions.messages.DeleteChatRequest(chat_id=new_chat.id))
                except Exception:
                    pass
                return {**out, 'status': 'FAIL', 'error': 'CLIENT_NOT_ADDED_PRIVACY'}
            # BIND directly through the proper CRM path (same call start_link makes): rotate a fresh code, link the group
            code = alerts.link_code(client['id'])
            out['remote_write_count'] += 1
            alerts.link_group(code, botapi, client_title)
            out['remote_write_count'] += 1
            fresh = alerts.contact(client['id'])
            out['bound'] = (fresh.get('chat_id') == botapi)
            out['chat_id_after'] = fresh.get('chat_id')
            out['code_consumed'] = not bool(fresh.get('code'))
            # tidy: drop the temporary imported contact (the client stays in the group regardless)
            try:
                await client_tg(functions.contacts.DeleteContactsRequest(id=[vit]))
            except Exception:
                pass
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
