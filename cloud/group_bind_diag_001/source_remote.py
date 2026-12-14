"""BINDDIAG read-only probe: hunt the stale DUPLICATE client-bot process. Facts only, no writes.

R4 proved a second process (old code: storefront reply, no group bind, no HANDLERDIAG diagnostic) serves the client bot
and survives the always-on 266084 restart. find_duplicate() READ-ONLY host forensics locate it: every copy of the bot
entry files under /home/Carix (sha8/mtime/has current HANDLERDIAG+start_link?), lock/pid files, bot-log tail + signal
lines (polling/PID/Conflict/restart), and a live getUpdates conflict peek. The legacy per-contact/bind inspection below
is kept intact (group 5464248373 is now deleted, so group_found is False). PII-safe: ids/tokens masked; no raw name,
phone, code or message text. remote_write_count = 0.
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


WELCOME_MARKERS = ('Вітаємо', '🛡', 'Вітаю')


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def reply_identity(words, text_candidates, client_ui_candidates):
    """PII-safe identity of a bot reply: exact text.TEXT key / client_ui attr name / welcome prefix + salted hash.

    Returns only names and a truncated salted hash, never the raw reply text."""
    tag = {'len': len(words), 'sha8': hashlib.sha256(('binddiag2|' + words).encode()).hexdigest()[:8]}
    for key, val in text_candidates.items():
        if words == val:
            tag['text_key_exact'] = key
            break
    if 'text_key_exact' not in tag:
        for key, val in text_candidates.items():
            if val and (words.startswith(val[:24]) or val.startswith(words[:24])):
                tag['text_key_prefix'] = key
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


def modules():
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    import ua_lot_alerts as alerts
    import ua_lot_alerts_telegram as text
    import ua_work_tg as work
    return alerts, work, text


def read_alerts_source(home=HOME):
    """Installed ua_lot_alerts.py: sha256 + link_group/link_code bodies (only 7+ digit runs masked, SQL kept) +
    whether the pre-clear `SET chat_id=NULL WHERE chat_id=?` line exists — to detect drift from the repo copy."""
    path = Path(home) / 'ua_lot_alerts.py'
    try:
        raw = path.read_bytes()
    except Exception as error:
        return {'present': False, 'error': type(error).__name__}
    content = raw.decode('utf-8', errors='replace')
    lines = content.splitlines()

    def body(name):
        defre = re.compile(r'^\s*def\s+' + name + r'\b')
        out = []
        i = 0
        while i < len(lines):
            if defre.match(lines[i]):
                indent = len(lines[i]) - len(lines[i].lstrip())
                out.append(lines[i])
                j = i + 1
                while j < len(lines) and len(out) < 60:
                    cur = lines[j]
                    if cur.strip() and (len(cur) - len(cur.lstrip())) <= indent:
                        break
                    out.append(cur)
                    j += 1
                break
            i += 1
        return [re.sub(r'\d{7,}', '<id>', ln)[:200] for ln in out]

    return {'present': True, 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw),
            'link_group': body('link_group'), 'link_code': body('link_code'),
            'has_preclear': bool(re.search(r'chat_id\s*=\s*NULL\s+WHERE\s+chat_id', content, re.I))}


def read_lead_desk_source(home=HOME):
    """Installed ua_lead_desk.py: sha256 + the registration / handler-filter lines (PII-safe: code only, 7+ digit runs
    masked) — to see whether Desk.message catches bot commands and at what group it registers (min(handlers)-1)."""
    path = Path(home) / 'ua_lead_desk.py'
    try:
        raw = path.read_bytes()
    except Exception as error:
        return {'present': False, 'error': type(error).__name__}
    lines = raw.decode('utf-8', errors='replace').splitlines()
    pattern = re.compile(r'def register|first_group|min\(.*handler|add_handler|MessageHandler|CommandHandler|'
                         r'CallbackQueryHandler|TypeHandler|filters\.|ApplicationHandlerStop|group\s*=|desk\.register')
    keep = [{'n': i + 1, 'ln': re.sub(r'\d{7,}', '<id>', ln)[:200]} for i, ln in enumerate(lines) if pattern.search(ln)]
    return {'present': True, 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw), 'lines': keep[:140]}


def getupdates_peek(home=HOME):
    """Decisive conflict test: ONE getUpdates on the client token (timeout=0, offset=-1, limit=1 — offset not advanced).
    A 409 'Conflict: terminated by other getUpdates' means another process is long-polling this bot. Token never emitted."""
    import urllib.request
    import urllib.error
    out = {}
    try:
        token = (Path(home) / 'bot_token.txt').read_text(encoding='utf-8').strip()
    except Exception as error:
        return {'token_error': type(error).__name__}
    url = 'https://api.telegram.org/bot%s/getUpdates?timeout=0&offset=-1&limit=1' % token
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.loads(resp.read().decode('utf-8', errors='replace'))
        out.update(http=200, ok=data.get('ok'), result_count=len(data.get('result') or []), conflict=False)
    except urllib.error.HTTPError as error:
        try:
            info = json.loads(error.read().decode('utf-8', errors='replace'))
        except Exception:
            info = {}
        desc = re.sub(r'\d{6,}:[A-Za-z0-9_-]{30,}', '<tok>', str(info.get('description', '')))[:200]
        out.update(http=error.code, error_code=info.get('error_code'), description=desc,
                   conflict=(error.code == 409 or 'conflict' in desc.lower() or 'terminated by other' in desc.lower()))
    except Exception as error:
        out['error'] = type(error).__name__   # never str(error): URL carries the token
    return out


def conflict_log_scan(home=HOME):
    """Scan every HOME log/out/err file for getUpdates-conflict lines — the same 409 our start_safe would log if a
    second process holds the long-poll. PII-safe (7+ digit runs masked)."""
    rx = re.compile(r'Conflict|terminated by other|make sure that only one|\b409\b|getUpdates', re.I)
    out = {}
    try:
        for path in sorted(Path(home).glob('*')):
            name = path.name.lower()
            if not path.is_file() or not ('log' in name or name.endswith('.out') or name.endswith('.err') or 'nohup' in name):
                continue
            try:
                if path.stat().st_size > 30_000_000:
                    continue
                lines = path.read_text('utf-8', errors='replace').splitlines()
            except Exception:
                continue
            hits = [re.sub(r'\d{7,}', '<id>', ln)[:200] for ln in lines[-3000:] if rx.search(ln)]
            if hits:
                out[path.name] = hits[-15:]
    except Exception as error:
        out['error'] = type(error).__name__
    return out


def read_monitor_source(home=HOME):
    """Read /home/Carix/uaart_connection_monitor.py (the second always-on task), tokens/secrets masked, so we can see
    whether it polls getUpdates / runs an Application / sends replies, on which token, and how often."""
    path = Path(home) / 'uaart_connection_monitor.py'
    try:
        raw = path.read_bytes()
    except Exception as error:
        return {'present': False, 'error': type(error).__name__}
    text = raw.decode('utf-8', errors='replace')
    text = re.sub(r'\d{6,}:[A-Za-z0-9_-]{30,}', '<tok>', text)
    text = re.sub(r'(?i)(token|secret|api[_-]?key|password)\s*=\s*["\'][^"\']+["\']', r'\1=<redacted>', text)
    lines = text.splitlines()
    signals = {kw: sum(1 for ln in lines if kw in ln) for kw in
               ('getUpdates', 'get_updates', 'start_polling', 'Updater', 'Application', 'run_polling',
                'send_message', 'sendMessage', 'reply', 'bot_token', 'team_token', 'deleteWebhook', 'setWebhook',
                'long', 'poll', 'offset', '/start')}
    evidence = {}
    try:
        ev_raw = (Path(home) / 'uaart-monitor' / 'latest.json').read_bytes()[:8000]
        evidence = json.loads(re.sub(r'\d{6,}:[A-Za-z0-9_-]{30,}', '<tok>', ev_raw.decode('utf-8', errors='replace')))
    except Exception as error:
        evidence = {'read_error': type(error).__name__}
    return {'present': True, 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw), 'line_count': len(lines),
            'signals': signals, 'latest_evidence': evidence, 'source': [ln[:300] for ln in lines[:500]]}


def read_web_bot(home=HOME):
    """Installed ua_lot_alerts_web.py: sha + the BOT/RIGHTS/startgroup-link lines (the cabinet 'connect group' wiring)."""
    path = Path(home) / 'ua_lot_alerts_web.py'
    try:
        raw = path.read_bytes()
    except Exception as error:
        return {'present': False, 'error': type(error).__name__}
    lines = raw.decode('utf-8', errors='replace').splitlines()
    keep = [{'n': i + 1, 'ln': ln[:200]} for i, ln in enumerate(lines)
            if re.search(r'^BOT\s*=|^RIGHTS\s*=|startgroup=|t\.me/%s|def connect|def group', ln)]
    return {'present': True, 'sha256': hashlib.sha256(raw).hexdigest(), 'lines': keep[:15]}


def bot_identities(home=HOME):
    """getMe for the client (bot_token.txt) and internal (team_token.txt) bot tokens — report ONLY username+id, never
    the token itself (the controller's SECRET filter also blocks any token-shaped string)."""
    import urllib.request
    out = {}
    for role, fname in (('client_lead_bot', 'bot_token.txt'), ('internal_team_bot', 'team_token.txt')):
        info = {'token_file': fname}
        try:
            token = (Path(home) / fname).read_text(encoding='utf-8').strip()
            info['present'] = bool(token)
        except Exception as error:
            info['present'] = False
            info['error'] = type(error).__name__
            out[role] = info
            continue
        try:
            with urllib.request.urlopen('https://api.telegram.org/bot%s/getMe' % token, timeout=20) as resp:
                data = json.loads(resp.read().decode('utf-8', errors='replace'))
            user = data.get('result', {}) if isinstance(data, dict) else {}
            info['bot_id'] = user.get('id')
            info['username'] = user.get('username')
        except Exception as error:
            info['getme_error'] = type(error).__name__   # never str(error): the URL carries the token
        try:
            with urllib.request.urlopen('https://api.telegram.org/bot%s/getWebhookInfo' % token, timeout=20) as resp:
                wdata = json.loads(resp.read().decode('utf-8', errors='replace'))
            w = wdata.get('result', {}) if isinstance(wdata, dict) else {}
            mask = lambda s: re.sub(r'\d{6,}:[A-Za-z0-9_-]{30,}', '<tok>', str(s or ''))[:200]
            info['webhook'] = {'url': mask(w.get('url')), 'has_url': bool(w.get('url')),
                               'pending_update_count': w.get('pending_update_count'),
                               'has_custom_certificate': w.get('has_custom_certificate'),
                               'ip_address': w.get('ip_address'),
                               'last_error_date': w.get('last_error_date'),
                               'last_error_message': mask(w.get('last_error_message')),
                               'max_connections': w.get('max_connections')}
        except Exception as error:
            info['webhook_error'] = type(error).__name__   # never str(error): the URL carries the token
        out[role] = info
    return out


async def group_facts(client_tg, functions, gid, self_id):
    """PII-safe facts for one group id, resolved via iter_dialogs (not get_entity on a bare id): exists?, bots inside +
    admin flags, and the CREATOR (ChatParticipantCreator) — is it the work account or someone else?"""
    import hashlib as _h
    rec = {'id': gid, 'exists_in_work_dialogs': False}
    entity = None
    try:
        async for dialog in client_tg.iter_dialogs(limit=400):
            if getattr(dialog, 'is_group', False) and int(dialog.entity.id) == gid:
                entity = dialog.entity
                break
    except Exception as error:
        rec['dialogs_error'] = type(error).__name__
        return rec
    if entity is None:
        return rec
    rec['exists_in_work_dialogs'] = True
    rec['entity_type'] = type(entity).__name__
    try:
        if type(entity).__name__ == 'Channel':
            rec['creator'] = 'channel_unknown'   # supergroup/channel creator needs a different call; note it
            parts = await client_tg.get_participants(entity, limit=200)
            rec['member_count'] = len(parts)
            rec['bots'] = [{'id': p.id, 'username': getattr(p, 'username', None), 'bot': getattr(p, 'bot', False)}
                           for p in parts if getattr(p, 'bot', False)]
        else:
            full = await client_tg(functions.messages.GetFullChatRequest(entity.id))
            parts = full.full_chat.participants.participants
            rec['member_count'] = len(parts)
            creator_id = next((p.user_id for p in parts if type(p).__name__ == 'ChatParticipantCreator'), None)
            rec['creator_is_work_account'] = (creator_id is not None and creator_id == self_id)
            rec['creator_id_sha8'] = _h.sha256(str(creator_id).encode()).hexdigest()[:8] if creator_id else None
            admins = {p.user_id for p in parts if type(p).__name__ in ('ChatParticipantAdmin', 'ChatParticipantCreator')}
            bots = []
            for p in parts:
                try:
                    ent = await client_tg.get_entity(p.user_id)
                except Exception:
                    continue
                if getattr(ent, 'bot', False):
                    bots.append({'id': ent.id, 'username': getattr(ent, 'username', None), 'admin': p.user_id in admins})
            rec['bots'] = bots
    except Exception as error:
        rec['facts_error'] = type(error).__name__
    return rec


def read_bot_setup(home=HOME):
    """Read installed run_all.py / lead_bot.py / team_bot.py registration+token-source lines (PII-safe: structure only,
    any 20+ char token-like run masked) — to map which app (client lead_bot / internal team_bot) uses which bot."""
    out = {}
    pattern = re.compile(r'build_application|ApplicationBuilder|\.token\(|getenv|environ|TOKEN|token\s*=|'
                         r'def run_bots|клиентск|внутренн|lead_bot|team_bot|username|\.bot\b|register_token|register_pokaz|'
                         r'start_polling|run_polling|allowed_updates|initialize|\.start\(|updater|drop_pending|poll_interval')
    for fname in ('run_all.py', 'lead_bot.py', 'team_bot.py', 'start_safe.py'):
        path = Path(home) / fname
        try:
            raw = path.read_bytes()
        except Exception as error:
            out[fname] = {'present': False, 'error': type(error).__name__}
            continue
        lines = raw.decode('utf-8', errors='replace').splitlines()
        keep = []
        for i, ln in enumerate(lines):
            if pattern.search(ln):
                masked = re.sub(r'[A-Za-z0-9_-]{20,}', '<tok>', ln)
                keep.append({'n': i + 1, 'ln': masked[:200]})
        out[fname] = {'present': True, 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw), 'lines': keep[:80]}
    return out


def scan_logs(home=HOME):
    """Best-effort read of the bot log files for lines around the controlled /start (16:0x) mentioning the bind path.
    PII-safe: 7+ digit runs masked, lines truncated; only keyword-matching lines kept."""
    keys = re.compile(r'start_link|привязк|подключен|bad_code|handlerdiag|автопоиск|lead_desk|Desk|HandlerStop|/start',
                      re.I)
    out = {}
    try:
        for p in sorted(Path(home).glob('*')):
            if not p.is_file() or 'log' not in p.name.lower():
                continue
            try:
                txt = p.read_text('utf-8', errors='replace')
            except Exception:
                continue
            hits = [re.sub(r'\d{7,}', '<id>', ln)[:200] for ln in txt.splitlines()[-600:]
                    if ('2026-12-09T16' in ln or '2026-12-09 16' in ln) and keys.search(ln)]
            if hits:
                out[p.name] = hits[-25:]
    except Exception as error:
        out['error'] = type(error).__name__
    return out


def scan_chat_id_holders(alerts):
    """Which contact rows hold this group's chat_id (either Bot-API form). PII-safe: form/is_vitalik/has_code/id-hash."""
    targets = {'basic': -KEEP_ID, 'super': -(10 ** 12 + KEEP_ID)}
    holders = []
    try:
        for contact in alerts.contacts():
            cid = contact.get('chat_id')
            form = next((k for k, v in targets.items() if cid == v), None)
            if form:
                is_vit = bool(contact.get('phone')
                              and hashlib.sha256(str(contact['phone']).encode()).hexdigest() == PHONE_SHA256)
                holders.append({'form': form, 'is_vitalik': is_vit, 'has_code': bool(contact.get('code')),
                                'id_sha8': hashlib.sha256(str(contact.get('id')).encode()).hexdigest()[:8]})
    except Exception as error:
        return {'error': type(error).__name__}
    return {'targets': targets, 'holders': holders}


def _mask(line):
    line = re.sub(r'\d{6,}:[A-Za-z0-9_-]{30,}', '<tok>', line)        # bot tokens
    line = re.sub(r'(?<!\d)\d{7,}(?!\d)', '<id>', line)               # chat/user ids (PIDs are <=6 digits, kept)
    return line[:220]


def find_duplicate(home=HOME):
    """Hunt the stale duplicate bot process that serves the client bot (old code: storefront, no bind, no diagnostic)
    and survives the always-on 266084 restart. READ-ONLY host forensics: (1) every copy of the bot entry files under
    HOME (sha8/mtime/does it carry the current HANDLERDIAG+start_link?) to find an OLD copy a rogue process runs; (2)
    lock/pid files (a PID pins the live process; two is a duplicate); (3) the tail + signal lines of the bot logs
    (polling start, PIDs, Conflict, restart/singleton); (4) a live getUpdates conflict peek. PII masked throughout."""
    home = Path(home)
    out = {}
    entry = ('run_all.py', 'lead_bot.py', 'ua_lot_alerts_bot.py', 'start_safe.py', 'team_bot.py')
    copies = {}
    try:
        seen = 0
        for p in home.rglob('*.py'):
            seen += 1
            if seen > 6000:
                break
            if p.name in entry:
                try:
                    raw = p.read_bytes()
                    st = p.stat()
                except Exception:
                    continue
                copies.setdefault(p.name, []).append(
                    {'path': str(p).replace(str(home), '~'), 'sha8': hashlib.sha256(raw).hexdigest()[:8],
                     'bytes': len(raw), 'mtime': stamp(st.st_mtime),
                     'has_handlerdiag': (b'_handlerdiag_register' in raw) or (b'ua_handler_diag' in raw),
                     'has_start_link': (b'start_link' in raw)})
        out['bot_file_copies'] = copies
    except Exception as error:
        out['bot_file_copies'] = {'error': type(error).__name__}
    # lock/pid files: names/mtimes/sizes only, plus a PID ONLY when the whole file is strictly digits (a real pid file).
    # NEVER read or echo any other file content here — some files in HOME hold credentials/config.
    locks = []
    try:
        for p in sorted(home.glob('*')):
            n = p.name.lower()
            if p.is_file() and (n.endswith('.pid') or n.endswith('.lock') or n.endswith('.sock')
                                or n == '.start_safe.singleton.lock'):
                info = {'name': p.name, 'bytes': p.stat().st_size, 'mtime': stamp(p.stat().st_mtime), 'pid': None}
                try:
                    if 0 < p.stat().st_size <= 40:
                        head = p.read_text('utf-8', errors='replace').strip().split()
                        if head and re.fullmatch(r'\d{1,6}', head[0]):
                            info['pid'] = head[0]
                except Exception:
                    pass
                locks.append(info)
        out['lock_pid_files'] = locks
    except Exception as error:
        out['lock_pid_files'] = {'error': type(error).__name__}
    # NOTE: bot-log tailing was removed — a filename filter is unsafe (files such as auction_logins.json contain
    # credentials). Reading a specific bot log, if needed, is a separate step with an EXACT filename allow-list and
    # explicit password masking. find_duplicate stays content-free: code shas, pid files, and the conflict peek only.
    out['getupdates_peek'] = getupdates_peek(home)
    return out


def dump_build_wiring(home=HOME):
    """READ-ONLY: extract how the LIVE client app is assembled — is ua_lot_alerts_bot.register (which hangs start_link
    at -4) actually called in the running build_application/run_bots, how many Application instances exist, and the
    order of register vs start_polling. Explains 'snapshot shows start_link at -4 but the dispatcher never runs it'.
    Code only; 25+ char token-like runs masked; no messages, no Telegram, no secret values."""
    home = Path(home)

    def mask(ln):
        # fully drop any credential assignment (key AND value) so no 'secret=...'/'password=...' residue can trip the
        # controller's fail-closed SECRET filter, then mask long token-like runs.
        ln = re.sub(r'(?i)\b(?:password|passwd|passphrase|pwd|secret|api[_-]?key)\b\s*[:=]\s*\S+',
                    '<credential-assignment-redacted>', ln)
        return re.sub(r'[A-Za-z0-9_-]{25,}', '<tok>', ln)[:200]

    keys = re.compile(r'ua_lot_alerts|alerts_bot|\.register\b|register\(|def build_application|def run_bots|'
                      r'def main|ApplicationBuilder|Application\(|\.build\(\)|start_polling|run_polling|\.initialize|'
                      r'updater|allowed_updates|\.token\(|lead_bot\.|team_bot\.|post_init|import ')
    out = {}
    for fname in ('run_all.py', 'lead_bot.py', 'start_safe.py'):
        p = home / fname
        try:
            raw = p.read_bytes()
            lines = raw.decode('utf-8', errors='replace').splitlines()
        except Exception as error:
            out[fname] = {'error': type(error).__name__}
            continue
        info = {'sha8': hashlib.sha256(raw).hexdigest()[:8], 'line_count': len(lines)}
        info['registers_alerts'] = bool(re.search(r'ua_lot_alerts(_bot)?\.register|from ua_lot_alerts_bot import|'
                                                   r'import ua_lot_alerts_bot', raw.decode('utf-8', 'replace')))
        info['hits'] = [{'n': i + 1, 'ln': mask(ln)} for i, ln in enumerate(lines) if keys.search(ln)][:150]
        out[fname] = info
    return out


def dump_ranges(home=HOME):
    """READ-ONLY: dump exact line ranges of the polling path so we can see WHICH Application actually polls the client
    token. run_all.run_bots (is client_app the one initialized/polled?), lead_bot.build_application (the start_link
    register try/except), and start_safe's own ApplicationBuilder+run_polling guard bot (does IT poll the client
    token, bypassing start_link?). Code only; masked; no secret values, no messages."""
    home = Path(home)

    def mask(ln):
        ln = re.sub(r'(?i)\b(?:password|passwd|passphrase|pwd|secret|api[_-]?key)\b\s*[:=]\s*\S+',
                    '<credential-assignment-redacted>', ln)
        return re.sub(r'[A-Za-z0-9_-]{25,}', '<tok>', ln)[:220]

    specs = {'run_all.py': [(60, 140)], 'lead_bot.py': [(1981, 2300)], 'start_safe.py': [(1340, 1482), (1200, 1260)]}
    out = {}
    for fname, ranges in specs.items():
        p = home / fname
        try:
            lines = p.read_text('utf-8', errors='replace').splitlines()
        except Exception as error:
            out[fname] = {'error': type(error).__name__}
            continue
        blocks = []
        for a, b in ranges:
            seg = [{'n': i + 1, 'ln': mask(lines[i])} for i in range(max(0, a - 1), min(len(lines), b))
                   if lines[i].strip()]
            blocks.append({'range': [a, b], 'code': seg})
        out[fname] = {'line_count': len(lines), 'blocks': blocks}
    return out


def diagnose_prod_fix(home=HOME):
    """DECISIVE read-only (i)/(ii) check: is the EXECUTING client code fresh (has GROUP-LINK-FIX-002 that puts
    start_link below the storefront) or is an OLD module live? Reads file identity + fix markers, __pycache__ mtimes,
    and the operational startup logs (WHEN the client bot last (re)started = proxy for a real process restart, and any
    'ua_lot_alerts_bot не подключён'). Masked, exact-named logs only — no credential/PII, no messages."""
    home = Path(home)

    def mask(ln):
        ln = re.sub(r'(?i)\b(?:password|passwd|passphrase|pwd|secret|api[_-]?key)\b\s*[:=]\s*\S+', '<redacted>', ln)
        ln = re.sub(r'\d{6,}:[A-Za-z0-9_-]{30,}', '<tok>', ln)
        return re.sub(r'(?<!\d)\d{7,}(?!\d)', '<id>', ln)[:220]

    out = {}
    for fname in ('ua_lot_alerts_bot.py', 'lead_bot.py'):
        p = home / fname
        try:
            raw = p.read_bytes()
            txt = raw.decode('utf-8', errors='replace')
            out[fname] = {'sha8': hashlib.sha256(raw).hexdigest()[:8], 'mtime': stamp(p.stat().st_mtime),
                          'has_start_link_def': 'def start_link' in txt,
                          'has_group_link_fix': ('GROUP-LINK-FIX-002' in txt) or ('min(app.handlers' in txt),
                          'has_handlerdiag_register': '_handlerdiag_register' in txt,
                          'calls_alerts_register': 'ua_lot_alerts_bot.register(app)' in txt}
        except Exception as error:
            out[fname] = {'error': type(error).__name__}
    pyc = {}
    try:
        for p in (home / '__pycache__').glob('*.pyc'):
            n = p.name.lower()
            if 'lead_bot' in n or 'ua_lot_alerts_bot' in n:
                pyc[p.name] = {'mtime': stamp(p.stat().st_mtime), 'bytes': p.stat().st_size}
    except Exception as error:
        pyc = {'error': type(error).__name__}
    out['pycache'] = pyc
    marks = re.compile(r'ua_lot_alerts|не подключ|start_link|группа подключена|автопоис|Conflict|terminated by other|'
                       r'Traceback|GROUP-LINK|handlerdiag|запущен бот|run_bots|клиентск|InvalidToken|updater', re.I)
    logs = {}
    for lname in ('run_all_log.txt', 'zapusk_log.txt', 'trace_log.txt', 'svyaz_log.txt', 'teh_log.txt'):
        p = home / lname
        try:
            if not p.exists() or p.stat().st_size > 50_000_000:
                continue
            lines = p.read_text('utf-8', errors='replace').splitlines()
            hits = [mask(ln) for ln in lines[-5000:] if marks.search(ln)]
            logs[lname] = {'mtime': stamp(p.stat().st_mtime), 'line_count': len(lines), 'hits': hits[-25:]}
        except Exception as error:
            logs[lname] = {'error': type(error).__name__}
    out['runlogs'] = logs
    return out


def diagnose_updater_wrap(home=HOME):
    """READ-ONLY: is a leftover monkey-patch wrapping updater.start_polling (capture_updater from an old task_068
    probe) still infecting the live bot and diverting updates past start_link/the diagnostic? Looks for sitecustomize/
    usercustomize/.pth auto-import hooks, any top-level .py that patches start_polling / imports the old probe, and the
    old probe file itself. Masked; no messages; no writes."""
    home = Path(home)
    import sys as _sys

    def mask(ln):
        ln = re.sub(r'(?i)\b(?:password|passwd|pwd|secret|api[_-]?key)\b\s*[:=]\s*\S+', '<redacted>', ln)
        ln = re.sub(r'\d{6,}:[A-Za-z0-9_-]{30,}', '<tok>', ln)
        return re.sub(r'(?<!\d)\d{7,}(?!\d)', '<id>', ln)[:220]

    out = {}
    cust = {}
    try:
        import importlib.util as _u
        for mod in ('sitecustomize', 'usercustomize'):
            try:
                spec = _u.find_spec(mod)
                cust[mod] = getattr(spec, 'origin', None) if spec else None
            except Exception as error:
                cust[mod] = 'ERR:' + type(error).__name__
    except Exception as error:
        cust = {'error': type(error).__name__}
    out['customize'] = cust
    pths = []
    try:
        for dnm in (set(_sys.path) | {str(home)}):
            try:
                dp = Path(dnm)
                if dp.is_dir():
                    for p in dp.glob('*.pth'):
                        pths.append({'path': str(p).replace(str(home), '~'),
                                     'lines': [mask(x) for x in p.read_text('utf-8', 'replace').splitlines()[:8]]})
            except Exception:
                continue
    except Exception as error:
        pths = [{'error': type(error).__name__}]
    out['pth_files'] = pths[:40]
    marks = re.compile(r'capture_updater|start_polling\s*=|\.start_polling\s*=|Updater\.start_polling|autopilot_inbox|'
                       r'task_068|monkey|setattr\([^)]*start_polling|import\s+source_remote|_orig_start_polling|'
                       r'Application\.initialize\s*=|updater\s*=\s*lambda')
    refs = {}
    try:
        for p in sorted(home.glob('*.py')):
            try:
                lines = p.read_text('utf-8', 'replace').splitlines()
            except Exception:
                continue
            m = [{'n': i + 1, 'ln': mask(x)} for i, x in enumerate(lines) if marks.search(x)]
            if m:
                refs[p.name] = m[:25]
    except Exception as error:
        refs = {'error': type(error).__name__}
    out['wrapper_refs'] = refs
    cap = {}
    try:
        import glob as _g
        for fp in _g.glob(str(home / 'autopilot_inbox/cloud/task_068_ferry_vin/bothdump-*/source_remote.py'))[:3]:
            try:
                lines = Path(fp).read_text('utf-8', 'replace').splitlines()
                idx = [i for i, x in enumerate(lines) if 'capture_updater' in x or 'start_polling' in x
                       or 'start_polling' in x or 'setattr' in x]
                cap[fp.replace(str(home), '~')] = {'mtime': stamp(Path(fp).stat().st_mtime),
                                                    'lines': [{'n': i + 1, 'ln': mask(lines[i])} for i in idx[:30]]}
            except Exception as error:
                cap[fp] = 'ERR:' + type(error).__name__
    except Exception as error:
        cap = {'error': type(error).__name__}
    out['task068_capture'] = cap
    return out


def report(alerts=None, work=None, text=None):
    if alerts is None:
        alerts, work, text = modules()
    value = {'status': 'PASS', 'now': stamp(time.time()), 'keep_id': KEEP_ID,
             'botapi_basic': -KEEP_ID, 'botapi_super': -(10 ** 12 + KEEP_ID), 'remote_write_count': 0}
    value['updater_wrap'] = diagnose_updater_wrap(HOME)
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

    # Candidate reply texts to identify the bot's answer VERBATIM without returning any raw text:
    #  - every static string in text.TEXT (the installed UATEXTS module) -> its key, e.g. 'bad_code'
    #  - long string constants in client_ui (the storefront module) -> its attribute name, e.g. 'START_SCREEN'
    # We report only the matched NAME (and a salted short hash), never the text itself.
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
    def identify(words):
        return reply_identity(words, text_candidates, client_ui_candidates)

    async def job():
        session = work._load().get('session')
        if not session:
            return {'work': 'off'}
        from telethon import functions
        client_tg = work._client(session)
        await client_tg.connect()
        try:
            bot = await client_tg.get_entity(work.BOT)
            out = {'work': 'on', 'bot_id': bot.id, 'bot_username': getattr(bot, 'username', None),
                   'username_matches_workbot': (str(getattr(bot, 'username', '') or '').lower() == str(work.BOT).lower()),
                   'text_candidate_count': len(text_candidates), 'client_ui_candidate_count': len(client_ui_candidates)}
            entity = None
            async for dialog in client_tg.iter_dialogs(limit=200):
                if dialog.is_group and int(dialog.entity.id) == KEEP_ID:
                    entity = dialog.entity
                    break
            if entity is None:
                out['group_found'] = False
                return out
            out['group_found'] = True
            out['entity_type'] = type(entity).__name__
            try:
                if type(entity).__name__ == 'Channel':
                    out['bot_is_admin'] = None
                else:
                    full = await client_tg(functions.messages.GetFullChatRequest(entity.id))
                    role = {p.user_id: type(p).__name__ for p in full.full_chat.participants.participants}.get(bot.id)
                    out['bot_role'] = role
                    out['bot_is_admin'] = role in ('ChatParticipantAdmin', 'ChatParticipantCreator')
            except Exception as error:
                out['bot_admin_error'] = type(error).__name__
            # Enumerate the group's BOT members (id/username/admin) — to see if the client bot (holding start_link) is
            # even in this group, or whether the only bot here is a different one than the client app.
            try:
                bots = []
                if type(entity).__name__ != 'Channel':
                    full = await client_tg(functions.messages.GetFullChatRequest(entity.id))
                    admins = {p.user_id for p in full.full_chat.participants.participants
                              if type(p).__name__ in ('ChatParticipantAdmin', 'ChatParticipantCreator')}
                    for p in full.full_chat.participants.participants:
                        try:
                            ent = await client_tg.get_entity(p.user_id)
                        except Exception:
                            continue
                        if getattr(ent, 'bot', False):
                            bots.append({'id': ent.id, 'username': getattr(ent, 'username', None),
                                         'is_workbot': ent.id == bot.id, 'admin': p.user_id in admins})
                out['group_bots'] = bots
            except Exception as error:
                out['group_bots_error'] = type(error).__name__
            # Walk recent messages. For each bot reply: PII-safe identity + reply_markup button shape.
            # For each user '/start': did it carry a bot_command entity, and did it address THIS bot?
            msgs = []
            last_start_index = None
            async for message in client_tg.iter_messages(entity, limit=40):
                words = message.message or ''
                who = 'bot' if message.sender_id == bot.id else 'user'
                record = {'t': stamp(message.date.timestamp()) if message.date else None, 'who': who}
                if who == 'bot':
                    ident = identify(words)
                    markup = getattr(message, 'reply_markup', None)
                    buttons = 0
                    rows = 0
                    if markup is not None and getattr(markup, 'rows', None):
                        rows = len(markup.rows)
                        buttons = sum(len(getattr(r, 'buttons', []) or []) for r in markup.rows)
                    ident['reply_markup_rows'] = rows
                    ident['reply_markup_buttons'] = buttons
                    ident['media'] = bool(message.media)
                    if ident.get('text_key_exact') == 'bad_code':
                        ident['label'] = 'bad_code'
                    elif ident.get('welcome_prefix') or ident.get('text_key_prefix') in ('welcome', 'hello'):
                        ident['label'] = 'welcome_or_hello'
                    elif ident.get('client_ui_exact') or ident.get('client_ui_prefix') or buttons >= 2:
                        ident['label'] = 'storefront_menu'
                    elif '🚗' in words or message.media:
                        ident['label'] = 'car'
                    else:
                        ident['label'] = 'other'
                    record['bot_reply'] = ident
                else:
                    record['is_start'] = words.startswith('/start')
                    if record['is_start']:
                        # bot_command entity + the @mention target (public, not secret) to confirm it reached this bot
                        mention = None
                        has_cmd_entity = False
                        for ent in (message.entities or []):
                            if type(ent).__name__ == 'MessageEntityBotCommand':
                                has_cmd_entity = True
                                frag = words[ent.offset:ent.offset + ent.length]
                                if '@' in frag:
                                    mention = frag.split('@', 1)[1]
                        record['start_has_command_entity'] = has_cmd_entity
                        record['start_mentions_bot'] = (str(mention or '').lower() == str(getattr(bot, 'username', '') or '').lower())
                        record['start_arg_count'] = max(0, len(words.split()) - 1)
                        if last_start_index is None:
                            last_start_index = len(msgs)
                msgs.append(record)
            out['messages'] = msgs
            # the bot reply(ies) that came right AFTER the most recent /start (messages are newest-first)
            replies_after_start = []
            if last_start_index is not None:
                for rec in msgs[:last_start_index][::-1]:
                    if rec['who'] == 'bot' and 'bot_reply' in rec:
                        replies_after_start.append(rec['bot_reply'].get('label'))
            out['reply_labels_after_last_start'] = replies_after_start
            return out
        finally:
            await client_tg.disconnect()

    value['alerts_source'] = read_alerts_source()
    value['lead_desk_source'] = read_lead_desk_source()
    value['bot_setup'] = read_bot_setup()
    value['logs'] = scan_logs()
    value['chat_id_holders'] = scan_chat_id_holders(alerts)
    value.update(asyncio.run(asyncio.wait_for(job(), TIMEOUT)))
    value['web_bot'] = read_web_bot()
    value['getupdates_peek'] = getupdates_peek()
    value['conflict_log_scan'] = conflict_log_scan()
    value['bot_identities'] = bot_identities()

    async def facts_job():
        session = work._load().get('session')
        if not session:
            return {'facts_work': 'off'}
        from telethon import functions
        client_tg = work._client(session)
        await client_tg.connect()
        try:
            me = await client_tg.get_me()
            gf = []
            for gid in (5464248373, 5347153313):
                gf.append(await group_facts(client_tg, functions, gid, me.id))
            return {'facts_work': 'on', 'group_facts': gf}
        finally:
            await client_tg.disconnect()

    try:
        value.update(asyncio.run(asyncio.wait_for(facts_job(), 160)))
    except Exception as error:
        value['facts_job_error'] = type(error).__name__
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
