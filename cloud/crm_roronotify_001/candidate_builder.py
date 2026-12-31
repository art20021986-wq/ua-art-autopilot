"""Build the CRM-RORONOTIFY-001 candidate (owner 2026-12-31): an ADDITIVE backend patch to ua_logistics_web.py only, so
the owner can PUBLISH a Ro-Ro route stage to the client on demand.

  ua_logistics_web.py (web):
    1. NEW action 'order_stage_notify': sets the order stage date (publishes it, via the existing
       store.order_stage_set_date) and sends the client the stage message + that stage's photos/videos through the
       existing _event/telegram path. Owner/manager only (staff_action). Nothing is sent until the owner presses.
    2. NEW text_uk kind 'rorostage': the Ukrainian client message for a Ro-Ro route stage (owner-approved wording).

Nothing else changes: ua_logistics.py (store) is untouched and byte-protected; container stages, money, documents and the
client cabinet stay as before. The module is patched against the CURRENT live bytes (preview computes before/after sha);
the marker guards re-patching.
"""
import hashlib

WEB = 'ua_logistics_web.py'
TARGETS = (WEB,)
MARK = 'roro-say-v1'
# unique marker proving the patched module is present after the patch (count == 1 after, absent before)
WEB_MARKER = "if action == 'order_stage_notify':  # roro-say-v1"


class CandidateError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


# ── web edits (each old text must occur exactly once in the live module) ──────────────────────────────────────────────
_W_EDITS = (
    # 1. new staff action: publish the stage date + notify the client with the stage media
    ("    if action == 'order_stage_date':  # roro-server-v1",
     "    if action == 'order_stage_notify':  # roro-say-v1\n"
     "        stage = int(data['stage'])\n"
     "        at = store.order_stage_set_date(data['id'], stage, by, at=data.get('at'))\n"
     "        order = store.order(data['id'])\n"
     "        _event(order, 'rorostage', {'stage': stage}, _stage_media(order=order['id'], stage=stage), send=send)\n"
     "        return {'at': at}\n"
     "    if action == 'order_stage_date':  # roro-server-v1"),
    # 2. new client text for a Ro-Ro route stage (owner-approved wording)
    ("    if kind == 'ready':\n"
     "        if args['dest'] == 'kyiv':",
     "    if kind == 'rorostage':  # roro-say-v1\n"
     "        _nm = {2: '\u0417\u0430\u0432\u0430\u043d\u0442\u0430\u0436\u0435\u043d\u043d\u044f \u043d\u0430 \u043f\u043e\u0440\u043e\u043c', "
     "3: '\u041f\u0440\u0438\u0431\u0443\u0442\u0442\u044f \u0432 \u043f\u043e\u0440\u0442', "
     "4: '\u0420\u043e\u0437\u043c\u0438\u0442\u043d\u0435\u043d\u043d\u044f', "
     "5: '\u0412\u0438\u0434\u0430\u0447\u0430'}\n"
     "        return '\u26f4 %s \u00b7 %s \u2192 %s \u2014 \u0435\u0442\u0430\u043f \u00ab%s\u00bb \u0432\u0438\u043a\u043e\u043d\u0430\u043d\u043e. "
     "\u0424\u043e\u0442\u043e \u0456 \u0432\u0456\u0434\u0435\u043e \u2014 \u043d\u0438\u0436\u0447\u0435 \u0442\u0430 \u0432 \u043a\u0430\u0431\u0456\u043d\u0435\u0442\u0456.' "
     "% (args['car'], args['origin_uk'], DEST_UK[args['dest']], _nm.get(args['stage'], '\u0435\u0442\u0430\u043f'))\n"
     "    if kind == 'ready':\n"
     "        if args['dest'] == 'kyiv':"),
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


# kept-intact markers that must still be present exactly once after patching
_WEB_CHECKS = {
    'notify_action': ("if action == 'order_stage_notify':  # roro-say-v1", 1),
    'rorostage_text': ("if kind == 'rorostage':  # roro-say-v1", 1),
    'order_date_kept': ("if action == 'order_stage_date':  # roro-server-v1", 1),
    'ready_kept': ("    if action == 'ready':", 1),
    'stage_action_kept': ("    if action == 'stage':", 1),
    'ready_text_kept': ("    if kind == 'ready':", 1),
}


def _verify(name, out, checks):
    bad = [k for k, (s, n) in checks.items() if out.count(s) != n]
    if bad:
        raise CandidateError('PATCH_FAILED:%s:%s' % (name, ','.join(bad)))


def transform(name, text):
    out = _apply(WEB, text, _W_EDITS)
    _verify(WEB, out, _WEB_CHECKS)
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
