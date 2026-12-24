"""The notification-split operation itself (host-side), scoped to ONE CRM contact resolved by phone hash.

Routes the owner's LOGISTICS notifications to a SECOND Telegram group without touching auto-search routing.
Mechanism (minimal, reversible):
  1. idempotent `ALTER TABLE contacts ADD COLUMN logistics_group INTEGER`  (SQLite keeps it NULL for every row;
     ua_lot_alerts' `contacts()` does `SELECT *`, so the column surfaces with no module edit);
  2. resolve the NEW group's Bot-API chat_id via the work account (ua_work_tg), disambiguated from the existing
     (auto-search) group by `botapi_chat_id != contacts.chat_id`;
  3. `UPDATE contacts SET logistics_group = ? WHERE id = ?`  for the ONE resolved contact only.

The code side (ua_logistics_web._chat preferring logistics_group) is a separate surgical patch — see candidate_builder.

Only READS the live host modules (ua_lot_alerts for contacts(), ua_work_tg for the Telethon session) — never edits
them. Direct SQL is used only for the new column + the single UPDATE, under the bot-paused / writer-excluded window the
deployment framework holds. PII-safe: reports ids / booleans / counts / exception type names only — never a raw name,
phone, nick, title or chat_id (chat_id is masked).
"""
import hashlib
import re

LOGISTICS_COLUMN = 'logistics_group'


# ── contact resolution (mirror of group_bind_owner_001; same hash) ────────────────────────────────────────────────
def normalize_phone(value):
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


def botapi_chat_id(entity):
    """Bot API chat_id for a group entity: -id for a basic group (Chat), -100<id> for a supergroup/channel."""
    if type(entity).__name__ == 'Channel':
        return int('-100' + str(entity.id))
    return -int(entity.id)


def mask_chat_id(chat_id):
    """PII-safe display of a chat_id: keep the sign and the last 4 digits only."""
    if chat_id is None:
        return None
    digits = str(abs(int(chat_id)))
    tail = digits[-4:] if len(digits) >= 4 else digits
    return ('-' if int(chat_id) < 0 else '') + '…' + tail


# ── new-group disambiguation (pure) ───────────────────────────────────────────────────────────────────────────────
def pick_new_group(entities, existing_chat_id):
    """From every group that holds BOTH the owner and the bot, choose the ONE that is NOT the existing (auto-search)
    group. Returns (entity, chat_id) or raises ScopeError. 'existing_chat_id' is the contact's current chat_id
    (the auto-search group); the new logistics group is any candidate whose Bot-API chat_id differs from it."""
    candidates = []
    for entity in entities:
        cid = botapi_chat_id(entity)
        if existing_chat_id is None or cid != existing_chat_id:
            candidates.append((entity, cid))
    if len(candidates) != 1:
        raise ScopeError('GROUP_NOT_EXACTLY_ONE', found=len(candidates), total=len(entities))
    return candidates[0]


class ScopeError(RuntimeError):
    def __init__(self, scope, **info):
        super().__init__(scope)
        self.scope = scope
        self.info = info


# ── alerts.db column + value (direct SQL; reversible) ─────────────────────────────────────────────────────────────
def has_logistics_column(connection):
    cols = [r[1] for r in connection.execute('PRAGMA table_info(contacts)').fetchall()]
    return LOGISTICS_COLUMN in cols


def ensure_logistics_column(connection):
    """Add the nullable column once. Idempotent: a second call is a no-op. Returns True if it added it now."""
    if has_logistics_column(connection):
        return False
    connection.execute('ALTER TABLE contacts ADD COLUMN %s INTEGER' % LOGISTICS_COLUMN)
    return True


def read_logistics_group(connection, contact_id):
    row = connection.execute('SELECT %s FROM contacts WHERE id = ?' % LOGISTICS_COLUMN, (int(contact_id),)).fetchone()
    return row[0] if row else None


def set_logistics_group(connection, contact_id, chat_id):
    """Point ONE contact's logistics group at chat_id (None clears it → back to single-group behaviour)."""
    value = None if chat_id is None else int(chat_id)
    connection.execute('UPDATE contacts SET %s = ? WHERE id = ?' % LOGISTICS_COLUMN, (value, int(contact_id)))


def split_ok(connection, contact_id, chat_id):
    """Verify: this contact's logistics_group is exactly chat_id, and NO OTHER contact was changed to hold it."""
    if read_logistics_group(connection, contact_id) != chat_id:
        return False
    holders = [r[0] for r in connection.execute(
        'SELECT id FROM contacts WHERE %s = ?' % LOGISTICS_COLUMN, (int(chat_id),)).fetchall()]
    return holders == [int(contact_id)]


def apply_split(connection, contact_id, chat_id):
    """The pure DATA step (reversible): ensure the column, set logistics_group for the ONE contact, return verify."""
    ensure_logistics_column(connection)
    set_logistics_group(connection, contact_id, chat_id)
    return split_ok(connection, contact_id, chat_id)


# ── Telethon resolve (live; mirrors group_bind_owner_001) ─────────────────────────────────────────────────────────
async def _resolve_user(client_tg, functions, types, client, out):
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
    ids = set()
    async for p in client_tg.iter_participants(entity, limit=500):
        ids.add(p.id)
    return ids


async def resolve_groups(client_tg, user_id, bot_id):
    """EVERY dialog group that holds BOTH the owner and the bot. For the split we expect up to TWO
    (existing auto-search group + the new logistics group); pick_new_group selects the new one."""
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


async def work_identity(work):
    """PII-safe identity of the work account, so the coordinator can tell the owner WHOM to add to the new group.
    Returns {'connected': bool, 'name': str, 'username': '@…'|''}. Never writes, never raises fatally."""
    out = {'connected': False, 'name': '', 'username': ''}
    try:
        session = work._load().get('session')
    except Exception as error:
        out['error'] = type(error).__name__
        return out
    if not session:
        return out
    out['connected'] = True
    try:
        client_tg = work._client(session)
        await client_tg.connect()
        try:
            me = await client_tg.get_me()
            out['name'] = ' '.join(x for x in (getattr(me, 'first_name', ''), getattr(me, 'last_name', '')) if x)
            out['username'] = ('@' + me.username) if getattr(me, 'username', None) else ''
        finally:
            await client_tg.disconnect()
    except Exception as error:
        out['error'] = type(error).__name__
    return out


async def probe_new_group(alerts, work, target_sha):
    """Read-only preview signal: resolve the ONE contact; report work-account identity; and, if the work account is a
    member of the new group, resolve the masked new chat_id (disambiguated from the existing auto-search group).
    Never writes, never messages. 'work_off' / 'work_not_in_new_group' are informational, not failures."""
    out = {}
    matches = resolve_contacts(alerts, target_sha)
    out['contact_matches'] = len(matches)
    if len(matches) != 1:
        out['scope'] = 'CONTACT_NOT_EXACTLY_ONE'
        return out
    client = matches[0]
    out['contact_id'] = client['id']
    out['already_bound_autosearch'] = bool(client.get('chat_id'))
    out['work'] = await work_identity(work)
    if not out['work'].get('connected'):
        out['work_off'] = True
        return out
    from telethon import functions
    from telethon.tl import types
    client_tg = work._client(work._load().get('session'))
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
        try:
            entity, chat_id = pick_new_group(groups, client.get('chat_id'))
            out['new_group_found'] = True
            out['new_chat_id_masked'] = mask_chat_id(chat_id)
        except ScopeError as error:
            out['new_group_found'] = False
            out['work_not_in_new_group'] = (error.info.get('total', 0) <= 1)
            out['scope'] = error.scope
        try:
            await client_tg(functions.contacts.DeleteContactsRequest(id=[user]))
        except Exception:
            pass
    finally:
        await client_tg.disconnect()
    return out


async def resolve_new_chat_id(alerts, work, target_sha):
    """Live resolve (reads Telegram; writes nothing): the ONE contact and the NEW group's REAL Bot-API chat_id.
    Returns {'contact_id': int, 'chat_id': int} on success, or {'scope': ...} with no chat_id otherwise. The raw
    chat_id is for the internal alerts.db write only — callers log it masked (mask_chat_id). Deletes the temporary
    imported contact. Mirrors probe_new_group but returns the UNMASKED chat_id so the deployment can write it."""
    matches = resolve_contacts(alerts, target_sha)
    if len(matches) != 1:
        return {'scope': 'CONTACT_NOT_EXACTLY_ONE', 'matches': len(matches)}
    client = matches[0]
    if not work._load().get('session'):
        return {'scope': 'WORK_OFF', 'contact_id': int(client['id'])}
    from telethon import functions
    from telethon.tl import types
    client_tg = work._client(work._load().get('session'))
    await client_tg.connect()
    try:
        bot = await client_tg.get_entity(work.BOT)
        out = {}
        user = await _resolve_user(client_tg, functions, types, client, out)
        if user is None:
            return {'scope': 'NOT_ON_TELEGRAM', 'contact_id': int(client['id'])}
        groups = await resolve_groups(client_tg, user.id, bot.id)
        try:
            _entity, chat_id = pick_new_group(groups, client.get('chat_id'))
        except ScopeError as error:
            return {'scope': error.scope, 'contact_id': int(client['id']),
                    'work_not_in_new_group': (error.info.get('total', 0) <= 1)}
        try:
            await client_tg(functions.contacts.DeleteContactsRequest(id=[user]))
        except Exception:
            pass
        return {'contact_id': int(client['id']), 'chat_id': int(chat_id)}
    finally:
        await client_tg.disconnect()
