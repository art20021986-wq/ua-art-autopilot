"""Build the CRM-RORODEST-STAFFPOST fix (owner 2027-01-02, from the owner's live test): «Сообщить» returned
«Не получилось» and Ro-Ro per-order stage dates would not save.

Root cause (found by a read-only server probe): the web handler only dispatches a POST action when it is in the
STAFF_POST whitelist — otherwise it returns 404, which the frontend shows as «Не получилось». The Ro-Ro per-order stage
actions `order_stage_notify` (roro-say-v1 «Сообщить»), `order_stage_date` (roro-server-v1) and `stage_date`
(srv-stageupd-v1) were added to staff_action but NEVER added to STAFF_POST, so every press 404s before reaching the
logic. That is why the stage date never persisted and «Сообщить» never delivered.

Fix: one edit adding those three actions to STAFF_POST. Web module only. The store (ua_logistics.py) is NOT touched
(protected). No DB/money/schema change. Marker roro-staffpost-v1.
"""
import hashlib

STORE = 'ua_logistics.py'   # protection reference only — NOT a target here
WEB = 'ua_logistics_web.py'
TARGETS = (WEB,)
# marker proving the patched web module is present after the patch (count == 1 after, absent before); also the
# idempotency sentinel. roro-staffpost-v1.
WEB_MARKER = "'order_stage_notify', 'order_stage_date', 'stage_date')"
MARK = WEB_MARKER


class CandidateError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


_OLD_STAFF_POST = ("STAFF_POST = ('pay', 'accept', 'form', 'gps', 'stage', 'ready', 'close', 'cancel', 'media_delete', "
                   "'route', 'doc_delete', 'price', 'declare', 'declare_delete')")
_NEW_STAFF_POST = ("STAFF_POST = ('pay', 'accept', 'form', 'gps', 'stage', 'ready', 'close', 'cancel', 'media_delete', "
                   "'route', 'doc_delete', 'price', 'declare', 'declare_delete', "
                   "'order_stage_notify', 'order_stage_date', 'stage_date')  # roro-staffpost-v1")

_W_EDITS = (
    (_OLD_STAFF_POST, _NEW_STAFF_POST),
)

_WEB_CHECKS = {
    'staffpost_has_notify': ("'order_stage_notify', 'order_stage_date', 'stage_date')", 1),
    'old_staffpost_gone': (_OLD_STAFF_POST, 0),
    # the three actions already have staff_action branches — the fix only whitelists them
    'notify_branch_kept': ("if action == 'order_stage_notify':  # roro-say-v1", 1),
    'date_branch_kept': ("if action == 'order_stage_date':  # roro-server-v1", 1),
    # the earlier DEST_UK.get safety fix must stay intact
    'dest_get_kept': ("DEST_UK.get(args['dest'], '—')", 2),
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
    if name != WEB:
        raise CandidateError('UNKNOWN_TARGET:' + name)
    out = _apply(WEB, text, _W_EDITS)
    _verify(WEB, out, _WEB_CHECKS)
    return out


def targets(root):
    return {name: str((root / name)) for name in TARGETS}


def build(source):
    out = {}
    for name in TARGETS:
        current = source[name].decode('utf-8')
        patched = transform(name, current)
        if patched == current:
            raise CandidateError('NO_CHANGE:' + name)
        out[name] = patched.encode('utf-8')
    return out
