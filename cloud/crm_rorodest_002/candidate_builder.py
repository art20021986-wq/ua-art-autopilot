"""Build the CRM-RORODEST-FIX candidate (owner 2027-01-01): make the client-text destination lookup safe.

Bug found from the owner's live test: pressing «Сообщить» on an order whose «Куда · Украина» (dest) is not set returned
«Не получилось». Cause: text_uk / _route_line read the city label with a hard index `DEST_UK[dest]`, which raises
KeyError when dest is empty/None → order_stage_notify (and route/created notifications) crash.

Fix: three surgical edits on the live web module (ua_logistics_web.py, already rorodest-v1) replacing the hard index
with a safe `DEST_UK.get(dest, '—')`, so a not-yet-chosen destination shows «—» instead of crashing the notification.

  1. text_uk 'created':   DEST_UK[args['dest']]  -> DEST_UK.get(args['dest'], '—')
  2. text_uk 'rorostage':  DEST_UK[args['dest']]  -> DEST_UK.get(args['dest'], '—')
  3. _route_line:          DEST_UK[order['dest']] -> DEST_UK.get(order['dest'], '—')

Web module only. The store (ua_logistics.py) is NOT touched (protected). No DB/money/schema change. Marker rorodest-v2.
"""
import hashlib

STORE = 'ua_logistics.py'   # kept for protection reference only — NOT a target here
WEB = 'ua_logistics_web.py'
TARGETS = (WEB,)
# unique marker proving the patched web module is present after the patch (count == 1 after, absent before); it also
# serves as the idempotency sentinel (_apply refuses to re-patch a module that already contains it). rorodest-v2.
WEB_MARKER = "DEST_UK.get(order['dest'], '—')"
MARK = WEB_MARKER


class CandidateError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


# ── web edits (each old text must occur exactly once in the live rorodest-v1 module) ──────────────────────────────────
_W_EDITS = (
    # 1. created: city label for the client's order-created message
    ("args['origin_uk'], DEST_UK[args['dest']]))",
     "args['origin_uk'], DEST_UK.get(args['dest'], '—')))"),
    # 2. rorostage («Сообщить»): city label in the stage-done message
    ("args['origin_uk'], DEST_UK[args['dest']], _nm.get(args['stage'], 'етап')",
     "args['origin_uk'], DEST_UK.get(args['dest'], '—'), _nm.get(args['stage'], 'етап')"),
    # 3. _route_line: city label in the assembled route string
    ("DEST_UK[order['dest']]",
     "DEST_UK.get(order['dest'], '—')"),
)

_WEB_CHECKS = {
    'safe_get_args_dest': ("DEST_UK.get(args['dest'], '—')", 2),
    'safe_get_order_dest': ("DEST_UK.get(order['dest'], '—')", 1),
    'no_hard_index_args': ("DEST_UK[args['dest']]", 0),
    'no_hard_index_order': ("DEST_UK[order['dest']]", 0),
    # rorodest-v1 features must stay intact — this fix is additive on top of them
    'dest_uk_terminal_odesa': ("'terminal_odesa': 'Митний термінал Одеса'", 1),
    'route_text_who': ("Змінив: %s, %s.", 1),
    'stage_text_who': ("Повідомив: %s.", 1),
    'notify_kept': ("if action == 'order_stage_notify':  # roro-say-v1", 1),
}


def _apply(name, text, edits):
    if MARK in text:
        raise CandidateError('ALREADY_PATCHED:' + name)
    for i, (old, new) in enumerate(edits):
        c = text.count(old)
        if c != 1:
            raise CandidateError('ANCHOR:%s#%d=%d' % (name, i, c))
        text = text.replace(old, new, 1)
    return text


def _verify(name, out, checks):
    bad = [k for k, (s, n) in checks.items() if out.count(s) != n]
    if bad:
        raise CandidateError('PATCH_FAILED:%s:%s' % (name, ','.join(bad)))


def transform(name, text):
    if name == WEB:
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
