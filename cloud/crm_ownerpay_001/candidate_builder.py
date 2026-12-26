"""Build the CRM-OWNERPAY candidate: one surgical patch to the live ua_logistics_web.py so that confirming a payment
(`action == 'pay'`) is allowed ONLY for the owner, not for every manager/admin who can see the board.

Today every staff member who passes the staff gate reaches `staff_action(action, data, (real or client))` for ANY
action in STAFF_POST — including `'pay'` (store.confirm_payment). The owner asked that a payment be confirmed by the
OWNER only. The live module already distinguishes the owner from an ordinary manager/admin through the existing
owner-managed registry `ua_site_roles.is_owner(phone)` (site_owners.json, written by the CRM bot; separate from the
site_admins.json list that merely grants the cabinet). `_roles` (`import ua_site_roles as _roles`) is already in scope
in `handle()` from the CRM-LOGISTAFF patch. This patch inserts one owner-only guard right before the STAFF_POST
dispatch:

        if action in STAFF_POST:
            if not staff:
                return '403 Forbidden', {'error': 'staff'}
    +       if action == 'pay' and not _roles.is_owner((real or client)['phone']):
    +           return '403 Forbidden', {'error': 'owner_only'}
            return '200 OK', staff_action(action, data, (real or client))

NOTHING else is touched: the staff gate, the actor widening and the NOTIF-SPLIT `_chat` patch stay byte-for-byte.

The transform is anchor-based and refuses to patch unless the EXACT current anchors are present (a drifted or
un-LOGISTAFF-patched live file aborts the build instead of mis-patching). The preview re-reads the live bytes and
records the before-sha AND whether the owner is actually in site_owners.json (so the gate cannot lock everyone out);
the install verifies that before-sha again at the write boundary.
"""
import hashlib

TARGET = 'ua_logistics_web.py'            # server module path (mounted into the webapp, like ua_auction_web)
TARGETS = (TARGET,)

# The MARKER proving THIS patch is present (used to detect an already-patched file). Appears EXACTLY once after patch.
MARKER = "_roles.is_owner((real or client)['phone'])"

# Precondition anchor — the CRM-LOGISTAFF lazy import, proving `_roles` is in scope in handle(). Must be present
# (>=1); its absence means the live module is NOT the expected owner-aware version → abort rather than mis-patch.
_IMPORT_REQUIRED = "import ua_site_roles as _roles"

# Anchor — the STAFF_POST dispatch line (handle(), post-LOGISTAFF actor form). Unique: the owner guard goes right
# before it, at the same indentation.
_ACTION_OLD = "            return '200 OK', staff_action(action, data, (real or client))\n"
_ACTION_NEW = ("            if action == 'pay' and not _roles.is_owner((real or client)['phone']):\n"
               "                return '403 Forbidden', {'error': 'owner_only'}\n"
               "            return '200 OK', staff_action(action, data, (real or client))\n")

# The NOTIF-SPLIT line that MUST survive unchanged (proof the _chat patch is left intact on a live run).
_CHAT_KEEP = "return (contact.get('logistics_group') or contact.get('chat_id')) if contact else None"


class CandidateError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def transform(source_text):
    """Return the patched module text, or raise CandidateError if an anchor is absent / ambiguous / already patched."""
    if MARKER in source_text:
        raise CandidateError('ALREADY_PATCHED')
    if _IMPORT_REQUIRED not in source_text:
        raise CandidateError('LOGISTAFF_IMPORT_MISSING')
    action = source_text.count(_ACTION_OLD)
    if action == 0:
        raise CandidateError('ACTION_ANCHOR_NOT_FOUND')
    if action != 1:
        raise CandidateError('ACTION_ANCHOR_COUNT:%d' % action)
    out = source_text.replace(_ACTION_OLD, _ACTION_NEW, 1)
    if out.count(MARKER) != 1:
        raise CandidateError('MARKER_COUNT:%d' % out.count(MARKER))
    return out


def targets(root):
    """Existing server files the candidate replaces in place (read for the before-sha)."""
    return {TARGET: str((root / TARGET))}


def build(source):
    """{server path: new bytes}. `source` holds the CURRENT server bytes of the target (before-sha check upstream).
    The new bytes differ from `source` only by the two-line owner-only guard before the STAFF_POST dispatch."""
    current = source[TARGET].decode('utf-8')
    patched = transform(current)
    if patched == current:
        raise CandidateError('NO_CHANGE')
    return {TARGET: patched.encode('utf-8')}
