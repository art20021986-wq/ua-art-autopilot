"""Build the CRM-RORODEST-001 candidate (owner 2026-12-31): a coordinated backend patch so the owner can route cars to
four «Куда · Украина» points and so every route change is attributed to the manager who made it.

  ua_logistics.py (store):
    1. DESTS: add two codes — 'terminal_odesa' (Таможенный терминал Одесса) and 'terminal_vinnytsia' (Таможенный
       терминал Винница). DESTS is used ONLY to validate the `dest` value on create-order and set-route; `dest` is a
       plain TEXT column, so no schema migration and no change to existing orders/money/data.

  ua_logistics_web.py (web):
    2. DEST_UK: Ukrainian client labels for the two new points.
    3. action 'route': record WHO (manager full name) and WHEN (date/time) changed the route, and pass both into the
       client route-change notification. The record is persisted by the existing store.notify feed journal.
    4. text_uk 'route': append «Змінив: <manager>, <dd.mm.yyyy hh:mm>.» to the client message. args.get(...) keeps old
       feed entries renderable.

Nothing else changes. The route action already lives in staff_action (owner/manager only) — clients cannot change the
route. Both modules are patched against the CURRENT live bytes (preview computes before/after sha); the marker guards
re-patching. The money invariant (logistics.db) is untouched: this changes code, not data.
"""
import hashlib

STORE = 'ua_logistics.py'
WEB = 'ua_logistics_web.py'
TARGETS = (STORE, WEB)
MARK = 'rorodest-v1'
# unique markers proving each patched module is present after the patch (count == 1 after, absent before)
STORE_MARKER = "DESTS = ('odesa', 'terminal_odesa', 'kyiv', 'terminal_vinnytsia')  # rorodest-v1"
WEB_MARKER = "'terminal_odesa': 'Митний термінал Одеса'"


class CandidateError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


# ── store edits (each old text must occur exactly once in the live module) ────────────────────────────────────────────
_S_EDITS = (
    # DESTS: 2 → 4 codes (validation list only)
    ("DESTS = ('odesa', 'kyiv')",
     "DESTS = ('odesa', 'terminal_odesa', 'kyiv', 'terminal_vinnytsia')  # rorodest-v1"),
)

# ── web edits (each old text must occur exactly once in the live module) ──────────────────────────────────────────────
_W_EDITS = (
    # 1. Ukrainian client labels for the two new points
    ("DEST_UK = {'odesa': 'Одеса', 'kyiv': 'Київ'}",
     "DEST_UK = {'odesa': 'Одеса', 'terminal_odesa': 'Митний термінал Одеса', "
     "'kyiv': 'Київ', 'terminal_vinnytsia': 'Митний термінал Вінниця'}  # rorodest-v1"),
    # 2. route action: record who (manager name) + when (date/time), pass both into the notification
    ("    if action == 'route':\n"
     "        order = store.set_route(data['id'], data, by)\n"
     "        line = _route_line(order)\n"
     "        _event(order, 'route', {'route_line': line}, send=send)\n"
     "        return {'ok': True, 'route_line': line}",
     "    if action == 'route':  # rorodest-v1\n"
     "        order = store.set_route(data['id'], data, by)\n"
     "        line = _route_line(order)\n"
     "        _d = store.now()\n"
     "        _by = _full_name(user) or by\n"
     "        _at = '%s.%s.%s %s' % (_d[8:10], _d[5:7], _d[0:4], _d[11:16])\n"
     "        _event(order, 'route', {'route_line': line, 'by_name': _by, 'at': _at}, send=send)\n"
     "        return {'ok': True, 'route_line': line}"),
    # 3. client route-change text: append who changed it + date/time
    ("    if kind == 'route':\n"
     "        return '🧭 %s — маршрут оновлено: %s.' % (args['car'], args['route_line'])",
     "    if kind == 'route':  # rorodest-v1\n"
     "        return '🧭 %s — маршрут оновлено: %s.\\nЗмінив: %s, %s.' "
     "% (args['car'], args['route_line'], args.get('by_name', 'менеджер'), args.get('at', ''))"),
    # 4. «Сообщить» (stage notify): carry WHO notified into the stage event args
    ("        _event(order, 'rorostage', {'stage': stage}, _stage_media(order=order['id'], stage=stage), send=send)",
     "        _event(order, 'rorostage', {'stage': stage, 'by_name': (_full_name(user) or by)}, "
     "_stage_media(order=order['id'], stage=stage), send=send)  # rorodest-v1"),
    # 5. client stage text: append who notified
    ("        return '⛴ %s · %s → %s — етап «%s» виконано. Фото і відео — нижче та в кабінеті.' "
     "% (args['car'], args['origin_uk'], DEST_UK[args['dest']], _nm.get(args['stage'], 'етап'))",
     "        return '⛴ %s · %s → %s — етап «%s» виконано.\\nПовідомив: %s.\\nФото і відео — нижче та в кабінеті.' "
     "% (args['car'], args['origin_uk'], DEST_UK[args['dest']], _nm.get(args['stage'], 'етап'), "
     "args.get('by_name', 'менеджер'))"),
)


def _apply(name, text, edits):
    if MARK in text:
        raise CandidateError('ALREADY_PATCHED:' + name)
    for i, (old, new) in enumerate(edits):
        c = text.count(old)
        if c != 1:
            raise CandidateError('ANCHOR:%s#%d=%d' % (name, i, c))
        text = text.replace(old, new, 1)
    return text


# kept-intact markers that must still hold after patching (exact counts)
_STORE_CHECKS = {
    'dests_4': ("DESTS = ('odesa', 'terminal_odesa', 'kyiv', 'terminal_vinnytsia')", 1),
    'dests_old_gone': ("DESTS = ('odesa', 'kyiv')", 0),
}
_WEB_CHECKS = {
    'dest_uk_terminal_odesa': ("'terminal_odesa': 'Митний термінал Одеса'", 1),
    'dest_uk_terminal_vinnytsia': ("'terminal_vinnytsia': 'Митний термінал Вінниця'", 1),
    'route_records_who_when': ("{'route_line': line, 'by_name': _by, 'at': _at}", 1),
    'route_text_who': ("Змінив: %s, %s.", 1),
    # «Сообщить» stage notify now also carries + shows WHO notified
    'stage_notify_who': ("{'stage': stage, 'by_name': (_full_name(user) or by)}", 1),
    'stage_text_who': ("Повідомив: %s.", 1),
    # the notify feature (roro-say-v1) must stay intact — this release is additive on top of it
    'notify_kept': ("if action == 'order_stage_notify':  # roro-say-v1", 1),
    'rorostage_kept': ("if kind == 'rorostage':  # roro-say-v1", 1),
    'ready_text_kept': ("    if kind == 'ready':", 1),
}


def _verify(name, out, checks):
    bad = [k for k, (s, n) in checks.items() if out.count(s) != n]
    if bad:
        raise CandidateError('PATCH_FAILED:%s:%s' % (name, ','.join(bad)))


def transform(name, text):
    if name == STORE:
        out = _apply(STORE, text, _S_EDITS)
        _verify(STORE, out, _STORE_CHECKS)
    elif name == WEB:
        out = _apply(WEB, text, _W_EDITS)
        _verify(WEB, out, _WEB_CHECKS)
    else:
        raise CandidateError('UNKNOWN_TARGET:' + name)
    return out


def targets(root):
    return {name: str((root / name)) for name in TARGETS}


def build(source):
    """{module path: new bytes}. `source` holds the CURRENT server bytes of each target (before-sha checked upstream)."""
    out = {}
    for name in TARGETS:
        current = source[name].decode('utf-8')
        patched = transform(name, current)
        if patched == current:
            raise CandidateError('NO_CHANGE:' + name)
        out[name] = patched.encode('utf-8')
    return out
