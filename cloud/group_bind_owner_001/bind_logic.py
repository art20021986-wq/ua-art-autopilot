"""The bind operation itself (host-side), scoped to ONE CRM contact resolved by phone hash.

Wraps the sibling's proven bind logic (cloud/group_autocreate_001/creator.py — the exact CRM path a client's /start
would take) with a strict single-contact / single-group scope guard, so it can be driven by the CRITICAL deployment
framework (backup / bot-pause + writer-exclusion / verify / rollback).

Only imports and CALLS the live host modules (ua_lot_alerts == module of session 51, ua_work_tg, ua_lot_alerts_telegram,
ua_lot_alerts_bot) — never edits them. PII-safe: reports ids / booleans / counts / exception type names only — never a
raw name, phone, nick, code or message text.
"""
import hashlib
import json
import re
from pathlib import Path

HOME = Path('/home/Carix')
TITLE_SUFFIX = ' · UA ART'  # owner 10.12, for ALL groups: «Имя Фамилия · UA ART» (company, not a service)


def normalize_phone(value):
    """Mirror of ua_auction_clients.phone: '+38 (099) 111-22-33' -> '+380991112233'. Returns '' when there is no
    usable phone (the contact is then simply not a match — never an exception)."""
    digits = re.sub(r'[\s()\-]', '', str(value or ''))
    if not digits:
        return ''
    return digits if digits.startswith('+') else '+' + digits


def phone_sha256(value):
    norm = normalize_phone(value)
    return hashlib.sha256(norm.encode()).hexdigest() if norm else ''


def resolve_contacts(alerts, target_sha, db=None):
    """EVERY contact whose normalised phone hashes to target_sha. The caller requires EXACTLY ONE."""
    return [c for c in alerts.contacts(db=db) if c.get('phone') and phone_sha256(c['phone']) == target_sha]


def title_for(client):
    """Approved group title for ALL groups (owner 10.12): «{Name Surname} · UA ART»."""
    return (' '.join(str(client.get('name') or '').split()) + TITLE_SUFFIX).strip(' ·')[:128]


def botapi_chat_id(entity):
    """Bot API chat_id for a group entity: -id for a basic group (Chat), -100<id> for a supergroup/channel."""
    if type(entity).__name__ == 'Channel':
        return int('-100' + str(entity.id))
    return -int(entity.id)


def db_bind(alerts, contact_id, chat_id, title, db=None):
    """The pure CRM bind sequence (reversible, atomic): rotate a fresh one-time code, link the group by that code
    (BEGIN IMMEDIATE inside link_group), set the approved title. Returns the fresh contact row. Used on the live db for
    the install and on a throwaway copy for the preview dry-run."""
    code = alerts.link_code(contact_id, db=db)
    alerts.link_group(code, chat_id, title, db=db)
    alerts.set_group(contact_id, title=title, db=db)
    return alerts.contact(contact_id, db=db)


def bound_ok(alerts, contact_id, chat_id, db=None):
    """Verify: the contact is bound to exactly this chat_id, its one-time code is spent (empty), and no OTHER contact
    holds this chat_id."""
    fresh = alerts.contact(contact_id, db=db)
    if not fresh or fresh.get('chat_id') != chat_id or fresh.get('code'):
        return False
    holders = [c['id'] for c in alerts.contacts(db=db) if c.get('chat_id') == chat_id]
    return holders == [contact_id]


def _greet_name(client):
    """The vocative greeting name the live bot uses, falling back to the first word of the CRM name."""
    try:
        import ua_lot_alerts_bot as alerts_bot
        return alerts_bot._greet(client)
    except Exception:
        return (str(client.get('name') or '').split() or [''])[0]


def send_welcome(alerts, text, client, out):
    """Send the approved «group just connected» welcome (greeting + request echo) once via the client bot's Bot API,
    then mark that request welcomed so the bot's own job will not re-send. Bot API is an outgoing REST call — it works
    while the always-on bot process is paused. Tied to the client's FIRST request (reqs[0], as the live deliver job
    does); first=True is the connect greeting, so if that first request is already welcomed we send nothing (never
    double-greet). welcome_sent is always set (best-effort post-step; coordinator rule, variant (a))."""
    out['welcome_sent'] = False
    reqs = alerts.requests(contact_id=client['id'])
    req = reqs[0] if reqs else None
    if req is None or req.get('welcomed'):
        return
    try:
        import urllib.request as _u
        import urllib.parse as _up
        token = (HOME / 'bot_token.txt').read_text(encoding='utf-8').strip()
        body = text.welcome(_greet_name(client), req['criteria'], True, alerts.is_purchase(client), False)
        data = _up.urlencode({'chat_id': str(client['chat_id']), 'text': body, 'parse_mode': 'HTML',
                              'disable_web_page_preview': 'true'}).encode()
        with _u.urlopen(_u.Request('https://api.telegram.org/bot%s/sendMessage' % token, data=data), timeout=25) as r:
            ok = json.loads(r.read().decode('utf-8', errors='replace')).get('ok')
        out['welcome_sent'] = bool(ok)
        if ok:
            alerts.mark_welcomed(req['id'])
            out['marked_welcomed'] = True
    except Exception as error:
        out['welcome_error'] = type(error).__name__


async def _resolve_user(client_tg, functions, types, client, out):
    """Resolve the client's Telegram user by CRM phone (ImportContacts), else by @nick. None on failure (never raises)."""
    phone = str(client.get('phone') or '')
    nick = str(client.get('nick') or '').lstrip('@')
    if phone:
        try:
            res = await client_tg(functions.contacts.ImportContactsRequest(
                [types.InputPhoneContact(client_id=0, phone=phone, first_name='UAART', last_name='client')]))
            if getattr(res, 'users', None):
                return res.users[0]
        except Exception as error:
            out['import_error'] = type(error).__name__
    if nick:
        try:
            return await client_tg.get_entity(nick)
        except Exception as error:
            out['nick_error'] = type(error).__name__
    return None


async def _member_ids(client_tg, entity):
    """Member user-ids of a group OR supergroup (works for Chat and Channel)."""
    ids = set()
    async for p in client_tg.iter_participants(entity, limit=500):
        ids.add(p.id)
    return ids


async def resolve_groups(client_tg, user_id, bot_id):
    """EVERY dialog group that holds BOTH the client and the bot. The caller requires EXACTLY ONE."""
    found = []
    async for dialog in client_tg.iter_dialogs(limit=400):
        try:
            if not (getattr(dialog, 'is_group', False) or type(dialog.entity).__name__ == 'Channel'):
                continue
            ids = await _member_ids(client_tg, dialog.entity)
        except Exception:
            continue
        if user_id in ids and bot_id in ids:
            found.append(dialog.entity)
    return found


async def lock_group(client_tg, functions, types, entity, out):
    """Make the group read-only for members (owner 11.12): they can't send/call; admins (work account, bot, manager)
    are unaffected. Best-effort — never fatal."""
    try:
        banned = types.ChatBannedRights(
            until_date=0, send_messages=True, send_media=True, send_stickers=True, send_gifs=True,
            send_games=True, send_inline=True, embed_links=True, send_polls=True, change_info=True,
            invite_users=True, pin_messages=True)
        await client_tg(functions.messages.EditChatDefaultBannedRightsRequest(peer=entity, banned_rights=banned))
        out['lock_applied'] = True
    except Exception as error:
        out['lock_applied'] = False
        out['lock_error'] = type(error).__name__


async def probe_group(alerts, work, target_sha):
    """Read-only early signal (used by the preview): resolve the ONE contact and, if the work account session is on,
    confirm EXACTLY ONE candidate group holds both the contact and the bot. Never writes, never locks, never messages.
    Returns a PII-safe report; work_off is informational, not a failure."""
    out = {}
    matches = resolve_contacts(alerts, target_sha)
    out['contact_matches'] = len(matches)
    if len(matches) != 1:
        out['scope'] = 'CONTACT_NOT_EXACTLY_ONE'
        return out
    client = matches[0]
    out['contact_id'] = client['id']
    out['already_bound'] = bool(client.get('chat_id'))
    session = work._load().get('session')
    if not session:
        out['work_off'] = True
        return out
    from telethon import functions
    from telethon.tl import types
    client_tg = work._client(session)
    await client_tg.connect()
    try:
        bot = await client_tg.get_entity(work.BOT)
        user = await _resolve_user(client_tg, functions, types, client, out)
        out['resolved'] = user is not None
        if user is None:
            out['scope'] = 'NOT_ON_TELEGRAM'
            return out
        groups = await resolve_groups(client_tg, user.id, bot.id)
        out['group_matches'] = len(groups)
        if len(groups) == 1:
            out['botapi_chat_id'] = botapi_chat_id(groups[0])
        else:
            out['scope'] = 'GROUP_NOT_EXACTLY_ONE'
        try:
            await client_tg(functions.contacts.DeleteContactsRequest(id=[user]))
        except Exception:
            pass
    finally:
        await client_tg.disconnect()
    return out


async def live_bind(alerts, work, text, target_sha, db=None):
    """Perform the real bind on the live alerts.db. STRICT scope: EXACTLY ONE contact by hash and EXACTLY ONE candidate
    group, else {'scope': ...} and NOTHING written. Order is chosen so no Telegram side effect happens until the
    reversible DB bind has verified: resolve → db_bind → verify → lock read-only → welcome. Returns a PII-safe report;
    the caller (remote.lifecycle) restores the db copy + unlink on any failure. lock_applied and welcome_sent are
    ALWAYS present (coordinator rule, variant (a)): they start False and become True only when each best-effort post-step
    actually succeeds, so the receipt always says whether a runtime re-delivery / re-lock is still needed."""
    out = {'bound': False, 'lock_applied': False, 'welcome_sent': False}
    matches = resolve_contacts(alerts, target_sha, db=db)
    out['contact_matches'] = len(matches)
    if len(matches) != 1:
        out['scope'] = 'CONTACT_NOT_EXACTLY_ONE'
        return out
    client = matches[0]
    out['contact_id'] = client['id']
    session = work._load().get('session')
    if not session:
        out['scope'] = 'WORK_TG_OFF'
        return out
    from telethon import functions
    from telethon.tl import types
    client_tg = work._client(session)
    await client_tg.connect()
    try:
        bot = await client_tg.get_entity(work.BOT)
        user = await _resolve_user(client_tg, functions, types, client, out)
        out['resolved'] = user is not None
        if user is None:
            out['scope'] = 'NOT_ON_TELEGRAM'
            return out
        groups = await resolve_groups(client_tg, user.id, bot.id)
        out['group_matches'] = len(groups)
        if len(groups) != 1:
            out['scope'] = 'GROUP_NOT_EXACTLY_ONE'
            return out
        entity = groups[0]
        out['group_id'] = int(entity.id)
        chat_id = botapi_chat_id(entity)
        out['botapi_chat_id'] = chat_id
        existing = client.get('chat_id')
        if existing is not None and existing != chat_id:
            out['scope'] = 'ALREADY_BOUND_ELSEWHERE'
            return out
        title = title_for(client)
        # reversible DB bind first (atomic; link_group uses BEGIN IMMEDIATE), then verify before any side effect
        db_bind(alerts, client['id'], chat_id, title, db=db)
        out['bound'] = bound_ok(alerts, client['id'], chat_id, db=db)
        if not out['bound']:
            out['error'] = 'BIND_VERIFY_FAILED'
            return out
        fresh = alerts.contact(client['id'], db=db)
        # side effects only after the DB bind verified
        await lock_group(client_tg, functions, types, entity, out)
        send_welcome(alerts, text, fresh, out)
        try:
            await client_tg(functions.contacts.DeleteContactsRequest(id=[user]))
        except Exception:
            pass
    finally:
        await client_tg.disconnect()
    return out
