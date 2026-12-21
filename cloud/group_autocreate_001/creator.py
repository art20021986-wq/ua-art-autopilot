"""UA ART auto group creator (host-side, work account) — makes every new client's Telegram group by itself.

Runs on the PythonAnywhere host as an hourly scheduled task. For every real client that has at least one auto-search
request but no bound Telegram group yet, the work account (…7740) creates ONE group «{Name} · UA ART», makes the client
bot an admin, adds the client (resolved by CRM phone, else by @nick), and binds the group DIRECTLY via
alerts.link_group — the exact CRM call start_link makes, invoked here so group creation never depends on the broken
group-/start dispatch. After the bind the live bot's own job delivers the approved greeting + the client's request echo
+ matching cars (outgoing Bot API, unaffected by the /start fault).

Fully idempotent and safe:
- a client already bound (chat_id set) is skipped forever;
- a client not on Telegram, or whose privacy blocks being added, is skipped this run and retried next hour (any
  half-made group is deleted — nothing is left behind);
- owner purchase groups (no phone and no nick) are never touched;
- at most MAX_PER_RUN groups per run (flood-safe); the rest wait for the next hourly run;
- --mode dryrun creates NOTHING — it only reports who is eligible.

PII-safe report: contact ids / booleans / counts / exception type names only — never a raw name, phone, nick, code or
message text.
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

HOME = Path('/home/Carix')
MANAGER_USERNAME = 'Beetle204'   # Oleg (manager): added when his Telegram privacy allows (owner 10.12)
MAX_PER_RUN = 2                  # gentle: at most 2 group creations per run; the rest wait for the next run
PAUSE = 4                        # seconds between Telegram operations (flood-safety)
RETRY_BACKOFF = 6 * 3600         # do not re-attempt a client that just failed to create for this long (anti-flood)
LOG = HOME / 'uaart_autocreate_log.json'   # last runs' PII-safe reports (host-only, not committed)
LOG_KEEP = 20
STATE = HOME / 'uaart_autocreate_state.json'  # {flood_until: epoch, attempts: {id: epoch}} — anti-flood memory


def _load_state():
    try:
        return json.loads(STATE.read_text(encoding='utf-8'))
    except Exception:
        return {'flood_until': 0, 'attempts': {}}


def _save_state(state):
    try:
        tmp = STATE.with_suffix('.tmp')
        tmp.write_text(json.dumps(state), encoding='utf-8')
        os.chmod(tmp, 0o600)
        os.replace(tmp, STATE)
    except Exception:
        pass


def _flood_from_log():
    """If the loop's log shows a recent FloodWait we have not yet recorded in state, derive flood_until from it so the
    creator waits it out instead of making another CreateChat attempt during an active ban. Returns an epoch or 0."""
    try:
        history = json.loads(LOG.read_text(encoding='utf-8')) if LOG.exists() else []
    except Exception:
        return 0
    best = 0
    for entry in history[-12:]:
        err = str(entry.get('error') or '')
        match = re.search(r'wait of (\d+) seconds', err)
        at = entry.get('at')
        if match and at:
            try:
                base = datetime.datetime.strptime(at, '%Y-%m-%dT%H:%M:%SZ').replace(
                    tzinfo=datetime.timezone.utc).timestamp()
                best = max(best, base + int(match.group(1)))
            except Exception:
                continue
    return best


def _modules():
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    import ua_lot_alerts as alerts
    import ua_lot_alerts_telegram as text
    import ua_work_tg as work
    return alerts, work, text


def title_for(client):
    """Approved group title for ALL groups (owner 10.12): «{Name Surname} · UA ART» — company, not a service."""
    return (' '.join(str(client.get('name') or '').split()) + ' · UA ART').strip(' ·')[:128]


def eligible(alerts):
    """Real clients with >=1 request and no bound group yet. Pure, so it is easy to test.

    Skips: already-bound clients (chat_id set), owner purchase groups (no phone and no nick), and clients with no
    request yet (nothing to create a group for). Ordered by contact id for a stable, fair run order."""
    out = []
    for client in alerts.contacts():
        if client.get('chat_id'):
            continue
        if not (client.get('phone') or client.get('nick')):
            continue
        if alerts.requests(contact_id=client['id']):
            out.append(client)
    return sorted(out, key=lambda c: c['id'])


async def _resolve(client_tg, functions, types, client, out):
    """Resolve the client's Telegram user by CRM phone, else by @nick. Returns the user or None (never raises)."""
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


async def _members(client_tg, functions, chat_id):
    full = await client_tg(functions.messages.GetFullChatRequest(chat_id))
    return {p.user_id for p in full.full_chat.participants.participants}


async def lock_group(client_tg, functions, types, chat_entity, out):
    """Make the group read-only for members (owner 11.12): they can't send messages/media/etc. and can't start calls
    (voice chats stay admin-only). Admins (work account, bot, manager) are unaffected. Best-effort — never fatal."""
    try:
        banned = types.ChatBannedRights(
            until_date=0, send_messages=True, send_media=True, send_stickers=True, send_gifs=True,
            send_games=True, send_inline=True, embed_links=True, send_polls=True, change_info=True,
            invite_users=True, pin_messages=True)
        await client_tg(functions.messages.EditChatDefaultBannedRightsRequest(peer=chat_entity, banned_rights=banned))
        out['locked'] = True
    except Exception as error:
        out['lock_error'] = type(error).__name__


def send_welcome(alerts, text, client, out):
    """Send the approved welcome (UA-TEXTS greeting + the client's request echo) once via the client bot's Bot API, then
    mark the request welcomed so the bot's own job will not re-send. Immediate — not gated by quiet hours."""
    reqs = alerts.requests(contact_id=client['id'])
    req = next((r for r in reqs if not r.get('welcomed')), None)
    if req is None:
        out['welcome_sent'] = False
        return
    try:
        import ua_lot_alerts_bot as alerts_bot
        name = alerts_bot._greet(client)
    except Exception:
        name = (str(client.get('name') or '').split() or [''])[0]
    try:
        import urllib.request as _u
        import urllib.parse as _up
        token = (HOME / 'bot_token.txt').read_text(encoding='utf-8').strip()
        body = text.welcome(name, req['criteria'], True, alerts.is_purchase(client), False)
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


async def create_one(client_tg, functions, types, bot, client, alerts, text=None):
    """Create + bind ONE client's group. Returns (report, bound_bool). Never raises; leaves no partial group behind."""
    out = {'id': client['id']}
    title = title_for(client)
    user = await _resolve(client_tg, functions, types, client, out)
    out['resolved'] = user is not None
    if user is None:
        out['skipped'] = 'NOT_ON_TELEGRAM'
        return out, False
    # drop a leftover same-title group from a previous failed attempt (keep exactly one group per client)
    async for dialog in client_tg.iter_dialogs(limit=300):
        try:
            if getattr(dialog, 'is_group', False) and (dialog.title or '') == title:
                await client_tg(functions.messages.DeleteChatRequest(chat_id=dialog.entity.id))
        except Exception:
            continue
    created = await client_tg(functions.messages.CreateChatRequest(users=[bot, user], title=title))
    upd = getattr(created, 'updates', created)
    chats = getattr(upd, 'chats', None) or getattr(created, 'chats', None) or []
    new_chat = next((c for c in chats if type(c).__name__ in ('Chat', 'Channel')), (chats[0] if chats else None))
    if new_chat is None:
        out['skipped'] = 'CREATE_NO_CHAT'
        return out, False
    out['group_id'] = int(new_chat.id)
    botapi = -int(new_chat.id)
    try:
        await client_tg(functions.messages.EditChatAdminRequest(chat_id=new_chat.id, user_id=bot, is_admin=True))
        out['bot_admin'] = True
    except Exception as error:
        out['bot_admin_error'] = type(error).__name__
    # CreateChat can silently skip a user whose privacy blocks being added — confirm the client actually landed
    try:
        out['client_in_group'] = user.id in await _members(client_tg, functions, new_chat.id)
    except Exception as error:
        out['members_error'] = type(error).__name__
        out['client_in_group'] = False
    invite = None
    if not out['client_in_group']:
        # The client's privacy blocks a direct add (Telegram won't let anyone add them). Don't give up: keep the group
        # and make a one-tap invite link the client can use to join — the most automatic path Telegram allows here.
        try:
            res = await client_tg(functions.messages.ExportChatInviteRequest(peer=new_chat))
            invite = getattr(res, 'link', None)
        except Exception as error:
            out['invite_error'] = type(error).__name__
        if not invite:
            # cannot even create an invite link -> nothing usable; clean up and skip (retried later / button path)
            try:
                await client_tg(functions.messages.DeleteChatRequest(chat_id=new_chat.id))
            except Exception:
                pass
            out['skipped'] = 'CLIENT_PRIVACY_BLOCKS_ADD'
            return out, False
        out['invite_fallback'] = True
    # best-effort: add the manager (Oleg); his privacy may block it — that never fails the client's group
    try:
        oleg = await client_tg.get_entity(MANAGER_USERNAME)
        await client_tg(functions.messages.AddChatUserRequest(chat_id=new_chat.id, user_id=oleg, fwd_limit=0))
        out['manager_added'] = oleg.id in await _members(client_tg, functions, new_chat.id)
    except Exception as error:
        out['manager_added'] = False
        out['manager_error'] = type(error).__name__
    # make the group read-only for members (no writing, no calls) — owner 11.12
    await lock_group(client_tg, functions, types, new_chat, out)
    # BIND directly through the proper CRM path (exactly what start_link does): rotate a fresh code, link the group
    code = alerts.link_code(client['id'])
    alerts.link_group(code, botapi, title)
    fresh = alerts.contact(client['id'])
    out['bound'] = (fresh.get('chat_id') == botapi)
    # store the invite link so the client can be given a one-tap join (invite-fallback case)
    if out['bound'] and invite:
        try:
            alerts.set_group(client['id'], invite_link=invite)
            out['invite_stored'] = True
        except Exception as error:
            out['invite_store_error'] = type(error).__name__
    # send the approved welcome (greeting + request echo) immediately, not gated by quiet hours — only when the client is
    # actually in the group (in the invite-fallback case they join later and see it then)
    if out['bound'] and out.get('client_in_group') and text is not None:
        send_welcome(alerts, text, fresh, out)
    # tidy: drop the temporary imported contact (the client stays in the group regardless)
    try:
        await client_tg(functions.contacts.DeleteContactsRequest(id=[user]))
    except Exception:
        pass
    return out, bool(out['bound'])


async def maintain_one(client_tg, functions, types, bot, oleg_id, client, alerts, text, entity):
    """Bring one EXISTING linked group (work account is a member) to the approved state, acting only where needed so it
    is a no-op in steady state: add the manager Oleg if missing, lock the group read-only if not locked, fix the title,
    and send the approved welcome if a request is still un-welcomed. Returns a PII-safe per-group report."""
    out = {'id': client['id']}
    try:
        full = await client_tg(functions.messages.GetFullChatRequest(entity.id))
        members = {p.user_id for p in full.full_chat.participants.participants}
        banned = getattr(full.full_chat, 'default_banned_rights', None)
    except Exception as error:
        return {**out, 'maintain_error': type(error).__name__}
    # 1) manager Oleg
    if oleg_id and oleg_id not in members:
        try:
            await client_tg(functions.messages.AddChatUserRequest(chat_id=entity.id,
                            user_id=await client_tg.get_entity(MANAGER_USERNAME), fwd_limit=0))
            out['oleg_added'] = oleg_id in await _members(client_tg, functions, entity.id)
        except Exception as error:
            out['oleg_error'] = type(error).__name__
    # 2) read-only lock (only if not already locked)
    if not (banned and getattr(banned, 'send_messages', False)):
        await lock_group(client_tg, functions, types, entity, out)
    # 3) title
    desired = title_for(client)
    if (getattr(entity, 'title', '') or '') != desired:
        try:
            await client_tg(functions.messages.EditChatTitleRequest(chat_id=entity.id, title=desired))
            alerts.set_group(client['id'], title=desired)
            out['renamed'] = True
        except Exception as error:
            out['rename_error'] = type(error).__name__
    # 4) welcome if still un-welcomed
    if any(not r.get('welcomed') for r in alerts.requests(contact_id=client['id'])):
        send_welcome(alerts, text, client, out)
    return out


def _base_report(alerts, dry_run, limit):
    targets = eligible(alerts)
    return {'now': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'dry_run': bool(dry_run), 'limit': limit, 'linked_count': len(alerts.linked()),
            'eligible_count': len(targets), 'eligible_ids': [c['id'] for c in targets]}, targets


async def run(alerts=None, work=None, text=None, dry_run=True, limit=MAX_PER_RUN):
    """Scan eligible clients and, unless dry_run, create + bind a group for up to `limit` of them. Anti-flood: honour a
    standing Telegram FloodWait, back off a client that just failed to create, and stop the cycle the moment a
    FloodWait is raised (never hammer CreateChat)."""
    if alerts is None:
        alerts, work, text = _modules()
    report, targets = _base_report(alerts, dry_run, limit)
    if dry_run:
        report['status'] = 'PASS'
        return report
    now = time.time()
    state = _load_state()
    flood_until = max(float(state.get('flood_until', 0) or 0), _flood_from_log())
    if flood_until > float(state.get('flood_until', 0) or 0):
        state['flood_until'] = flood_until
        _save_state(state)
    creation_blocked = flood_until > now
    report['flood_wait_active'] = creation_blocked
    if creation_blocked:
        report['flood_seconds_left'] = int(flood_until - now)
    attempts = state.get('attempts', {})
    # skip clients attempted (and not yet bound) within the back-off window — prevents repeated CreateChat for a client
    # Telegram keeps refusing (privacy / not reachable)
    targets = [c for c in targets if (now - float(attempts.get(str(c['id']), 0) or 0)) >= RETRY_BACKOFF]
    report['targets_after_backoff'] = len(targets)
    session = work._load().get('session')
    if not session:
        return {**report, 'work': 'off', 'status': 'FAIL', 'error': 'WORK_TG_OFF'}
    from telethon import functions
    from telethon.tl import types
    from telethon.errors import FloodWaitError
    client_tg = work._client(session)
    await client_tg.connect()
    results = []
    try:
        bot = await client_tg.get_entity(work.BOT)
        # creation is skipped while a Telegram FloodWait is active (maintenance below still runs — it never uses CreateChat)
        for client in ([] if creation_blocked else targets[:limit]):
            if alerts.contact(client['id']).get('chat_id'):   # re-check: bound since the scan -> skip
                continue
            try:
                res, ok = await create_one(client_tg, functions, types, bot, client, alerts, text)
            except FloodWaitError as error:
                state['flood_until'] = time.time() + int(getattr(error, 'seconds', 3600))
                report['flood_wait_hit'] = int(getattr(error, 'seconds', 3600))
                break    # stop the cycle immediately — do not try another CreateChat
            attempts[str(client['id'])] = time.time()   # remember the attempt (cleared on success below)
            if ok:
                attempts.pop(str(client['id']), None)
            results.append(res)
            await asyncio.sleep(PAUSE)
        # maintenance: bring EXISTING linked groups (work account is a member) to the approved state (Oleg / read-only /
        # title / welcome), acting only where needed. CreateChat is never used here, so the flood never blocks it.
        maintenance = []
        try:
            oleg_id = (await client_tg.get_entity(MANAGER_USERNAME)).id
        except Exception:
            oleg_id = None
        seen = {}
        async for dialog in client_tg.iter_dialogs(limit=400):
            try:
                if getattr(dialog, 'is_group', False):
                    eid = int(dialog.entity.id)
                    seen[-eid] = dialog.entity
                    seen[-(10 ** 12 + eid)] = dialog.entity
            except Exception:
                continue
        for client in alerts.linked():
            entity = seen.get(client.get('chat_id'))
            if entity is None:
                continue
            maintenance.append(await maintain_one(client_tg, functions, types, bot, oleg_id, client, alerts, text, entity))
            await asyncio.sleep(PAUSE)
        report['maintenance'] = maintenance
    finally:
        await client_tg.disconnect()
    state['attempts'] = attempts
    _save_state(state)
    report['work'] = 'on'
    report['results'] = results
    report['created_count'] = sum(1 for r in results if r.get('bound'))
    report['status'] = 'PASS'
    return report


async def _member_ids(client_tg, entity):
    """Member user-ids of a group OR supergroup (works for both Chat and Channel)."""
    ids = set()
    async for p in client_tg.iter_participants(entity, limit=500):
        ids.add(p.id)
    return ids


def _botapi_chat_id(entity):
    """Bot API chat_id for a group entity: -id for a basic group, -100<id> for a supergroup/channel."""
    if type(entity).__name__ == 'Channel':
        return int('-100' + str(entity.id))
    return -int(entity.id)


async def adopt_run(alerts=None, work=None, text=None):
    """Bind EXISTING groups, NEVER create. For each eligible (unbound) client, if the work account is now a member of a
    group that also holds the client and the bot, bind THAT group directly (link_group) + lock read-only + welcome. Used
    for the live test / for client-made groups: the owner adds the work account to his existing group → this adopts and
    binds it with his people intact, no new group. Safe: acts only where such a group is found; otherwise skips."""
    if alerts is None:
        alerts, work, text = _modules()
    targets = eligible(alerts)
    report = {'now': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'mode': 'adopt',
              'eligible_count': len(targets), 'eligible_ids': [c['id'] for c in targets]}
    session = work._load().get('session')
    if not session:
        return {**report, 'work': 'off', 'status': 'FAIL', 'error': 'WORK_TG_OFF'}
    from telethon import functions
    from telethon.tl import types
    client_tg = work._client(session)
    await client_tg.connect()
    results = []
    try:
        bot = await client_tg.get_entity(work.BOT)
        groups = []
        async for dialog in client_tg.iter_dialogs(limit=400):
            try:
                if getattr(dialog, 'is_group', False) or type(dialog.entity).__name__ == 'Channel':
                    groups.append(dialog.entity)
            except Exception:
                continue
        for client in targets:
            out = {'id': client['id']}
            if alerts.contact(client['id']).get('chat_id'):
                out['skipped'] = 'ALREADY_BOUND'
                results.append(out)
                continue
            user = await _resolve(client_tg, functions, types, client, out)
            if user is None:
                out['skipped'] = 'NOT_ON_TELEGRAM'
                results.append(out)
                continue
            found = None
            for entity in groups:
                try:
                    ids = await _member_ids(client_tg, entity)
                except Exception:
                    continue
                if user.id in ids and bot.id in ids:
                    found = entity
                    break
            if found is None:
                out['skipped'] = 'NO_EXISTING_GROUP'
            else:
                out['group_id'] = int(found.id)
                botapi = _botapi_chat_id(found)
                await lock_group(client_tg, functions, types, found, out)
                code = alerts.link_code(client['id'])
                alerts.link_group(code, botapi, title_for(client))
                fresh = alerts.contact(client['id'])
                out['bound'] = (fresh.get('chat_id') == botapi)
                out['request_count'] = len(alerts.requests(contact_id=client['id']))
                if out['bound'] and text is not None:
                    send_welcome(alerts, text, fresh, out)
            try:
                await client_tg(functions.contacts.DeleteContactsRequest(id=[user]))
            except Exception:
                pass
            results.append(out)
            await asyncio.sleep(PAUSE)
    finally:
        await client_tg.disconnect()
    report['results'] = results
    report['bound_count'] = sum(1 for r in results if r.get('bound'))
    report['status'] = 'PASS'
    return report


def _token_flags():
    """PII/secret-safe flags for the bot token files (for the root diagnosis: empty team_token -> storefront leaks onto
    the client bot). Reports ONLY exists/nonempty/looks_like_token/bytes — NEVER the token value or its hash."""
    pat = re.compile(r'^\d{5,}:[A-Za-z0-9_-]{30,}$')
    out = {}
    for name in ('team_token.txt', 'bot_token.txt'):
        info = {'exists': False, 'nonempty': False, 'looks_like_token': False, 'bytes': 0}
        try:
            path = HOME / name
            if path.is_file():
                info['exists'] = True
                raw = path.read_text(encoding='utf-8', errors='replace')[:4096]
                info['bytes'] = len(raw.encode())
                first = (raw.strip().splitlines() or [''])[0].strip()
                info['nonempty'] = bool(first)
                info['looks_like_token'] = bool(pat.match(first))
        except Exception as error:
            info['error'] = type(error).__name__
        out[name] = info
    team = out.get('team_token.txt', {})
    out['team_token_missing_or_empty'] = not (team.get('exists') and team.get('nonempty'))
    # Root check (owner 20.12, group-fix hypothesis): is team_token.txt the SAME token as bot_token.txt? If so the
    # storefront patch (if not team_token or token == team_token) binds to the client bot. Boolean ONLY — never the
    # values or their hashes.
    try:
        import hashlib
        tp, bp = HOME / 'team_token.txt', HOME / 'bot_token.txt'
        if tp.is_file() and bp.is_file():
            th = hashlib.sha256(tp.read_text(encoding='utf-8', errors='replace').strip().encode()).hexdigest()
            bh = hashlib.sha256(bp.read_text(encoding='utf-8', errors='replace').strip().encode()).hexdigest()
            out['tokens_identical'] = (th == bh)
    except Exception as error:
        out['tokens_identical_error'] = type(error).__name__
    return out


async def diagnose(alerts=None, work=None, text=None):
    """Read-only, PII-safe per-linked-client state: title suffix correctness, request/welcome state, and (where the work
    account is a member) group membership. No writes. Lets us see exactly why welcome/title/Oleg differ, without leaking
    names/phones/titles — booleans/counts/ids only."""
    if alerts is None:
        alerts, work, text = _modules()
    linked = alerts.linked()
    rows = []
    for client in linked:
        reqs = alerts.requests(contact_id=client['id'])
        title = str(client.get('chat_title') or '')
        rows.append({'id': client['id'], 'is_purchase': alerts.is_purchase(client),
                     'request_count': len(reqs), 'unwelcomed': sum(1 for r in reqs if not r.get('welcomed')),
                     'title_ok': title.endswith('· UA ART'),
                     'title_old': ('Автоподбор' in title) or ('Автопідбір' in title),
                     'chat_id': client.get('chat_id')})
    out = {'now': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
           'linked_count': len(linked), 'eligible_count': len(eligible(alerts)),
           'eligible_ids': [c['id'] for c in eligible(alerts)],
           'quiet_now': bool(text.quiet()) if hasattr(text, 'quiet') else None, 'clients': rows,
           'token_files': _token_flags(), 'status': 'PASS'}
    # tail of the always-on loop's own log (PII-safe: ids / counts / skip-reasons only), to see what it did each cycle
    try:
        history = json.loads(LOG.read_text(encoding='utf-8')) if LOG.exists() else []
        out['loop_log_tail'] = [{k: e.get(k) for k in ('at', 'mode', 'status', 'eligible_count', 'created_count',
                                 'error', 'work', 'results')} for e in history[-6:]]
    except Exception as error:
        out['loop_log_error'] = type(error).__name__
    # membership (only for groups the work account is actually in)
    session = work._load().get('session')
    if session:
        from telethon import functions
        client_tg = work._client(session)
        await client_tg.connect()
        try:
            bot = await client_tg.get_entity(work.BOT)
            try:
                oleg = await client_tg.get_entity(MANAGER_USERNAME)
                oleg_id = oleg.id
            except Exception:
                oleg_id = None
            seen = {}
            async for dialog in client_tg.iter_dialogs(limit=400):
                try:
                    eid = int(dialog.entity.id)
                    if getattr(dialog, 'is_group', False):
                        seen[-eid] = dialog.entity
                        seen[-(10 ** 12 + eid)] = dialog.entity
                except Exception:
                    continue
            for row in rows:
                entity = seen.get(row['chat_id'])
                row['work_in_group'] = entity is not None
                if entity is not None:
                    try:
                        ids = await _members(client_tg, functions, entity.id)
                        row['member_count'] = len(ids)
                        row['bot_in'] = bot.id in ids
                        row['oleg_in'] = (oleg_id in ids) if oleg_id else None
                    except Exception as error:
                        row['members_error'] = type(error).__name__
        finally:
            await client_tg.disconnect()
    return out


def _write_log(report):
    try:
        history = json.loads(LOG.read_text(encoding='utf-8')) if LOG.exists() else []
    except Exception:
        history = []
    history = (history + [report])[-LOG_KEEP:]
    tmp = LOG.with_suffix('.tmp')
    tmp.write_text(json.dumps(history, ensure_ascii=False), encoding='utf-8')
    os.chmod(tmp, 0o600)
    os.replace(tmp, LOG)


WAKE_FLAG = HOME / 'uaart_autocreate_wake'   # add_client touches this (empty file) → worker scans at once (immediacy)
POLL = 15                                     # how often to check the wake flag (cheap: a stat, no Telegram)


def _loop(seconds):
    """Always-on mode. A new registration gets its group almost at once: the web layer's add_client touches WAKE_FLAG,
    and this loop checks that flag every POLL seconds and scans immediately when it is set; otherwise it scans on a
    `seconds` heartbeat. The frequent check is just a file stat — Telegram work (a full scan/create) runs only on a wake
    or the heartbeat, so the gentle, flood-safe cadence is kept. Resilient; never sets a CPU cap (it runs for days)."""
    last = 0.0
    while True:
        try:
            woke = WAKE_FLAG.exists()
        except Exception:
            woke = False
        if woke or (time.time() - last) >= max(20, seconds):
            if woke:
                try:
                    WAKE_FLAG.unlink()
                except Exception:
                    pass
            try:
                report = asyncio.run(asyncio.wait_for(run(dry_run=False, limit=MAX_PER_RUN), 230))
            except Exception as error:
                report = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:80]}
            try:
                _write_log({**report, 'mode': 'loop', 'woke': bool(woke),
                            'at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')})
            except Exception:
                pass
            last = time.time()
        time.sleep(POLL)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=('dryrun', 'real', 'diag', 'adopt'), default='real')
    parser.add_argument('--run', default='')          # set by the autopilot one-shot probe (writes a receipt)
    parser.add_argument('--limit', type=int, default=MAX_PER_RUN)
    parser.add_argument('--loop', type=int, default=0)   # >0: run forever every N sec (always-on). No CPU cap.
    args = parser.parse_args()
    if args.loop > 0:
        _loop(args.loop)
        return 0
    resource.setrlimit(resource.RLIMIT_CPU, (170, 180))
    try:
        if args.mode == 'diag':
            report = asyncio.run(asyncio.wait_for(diagnose(), 230))
        elif args.mode == 'adopt':
            report = asyncio.run(asyncio.wait_for(adopt_run(), 230))
        else:
            report = asyncio.run(asyncio.wait_for(run(dry_run=(args.mode == 'dryrun'), limit=max(1, args.limit)), 230))
    except Exception as error:
        report = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:80]}
    report.setdefault('mode', args.mode)
    try:
        _write_log({**report, 'at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')})
    except Exception:
        pass
    # autopilot one-shot: also drop a receipt the transport reads back
    if re.fullmatch(r'[0-9]+', args.run or ''):
        here = Path(__file__).resolve().parent
        work_dir = here / 'runs' / args.run
        work_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        receipt = work_dir / 'receipt-probe.json'
        if not receipt.exists():
            value = {**report, 'run_id': args.run, 'mode': 'probe', 'safe_to_stop': True}
            tmp = work_dir / '.receipt-probe.tmp'
            tmp.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
            os.chmod(tmp, 0o600)
            os.replace(tmp, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
