"""Build the CRM-LOGISTAFF candidate: one surgical patch to the live ua_logistics_web.py staff gate.

Today the logistics staff gate recognises a manager ONLY when the request is a ua_site_managers login
(`real.role == 'manager'`). The owner and site managers who sign in with their ordinary CLIENT account therefore
never get the management cabinet. This patch makes the gate ALSO honour the existing owner-managed admin registry
(`ua_site_roles.is_admin`, i.e. site_admins.json written by the CRM bot) keyed on the logged-in client's phone:

    -        staff = real is not None and real.get('role') == 'manager'
    +        import ua_site_roles as _roles
    +        staff = (real is not None and real.get('role') == 'manager') or (client is not None and _roles.is_admin(client['phone']))

The exact same staff line appears in BOTH `handle()` (API gate) and `file()` (media gate); both are patched, so an
admin sees the board AND the media. The actor passed to `save_upload` / `staff_action` is widened `real -> (real or
client)` so an admin acting through a client login is attributed by their own phone (the `(real or client)['phone']`
pattern already exists in `create_order`). NOTHING else is touched — in particular the NOTIF-SPLIT `_chat` patch
(`logistics_group or chat_id`) is left byte-for-byte intact.

The transform is anchor-based and refuses to patch unless the EXACT current anchors are present (a drifted live file
aborts the build instead of mis-patching); the preview re-reads the live bytes and records the before-sha, the install
verifies that before-sha again at the write boundary.
"""
import hashlib

TARGET = 'ua_logistics_web.py'            # server module path (mounted into the webapp, like ua_auction_web)
TARGETS = (TARGET,)

# The MARKER proving the patch is present (used to detect an already-patched file).
MARKER = "_roles.is_admin(client['phone'])"

# Anchor 1 — the staff gate line. It appears EXACTLY twice (handle() and file()); both are replaced identically.
_STAFF_OLD = "        staff = real is not None and real.get('role') == 'manager'\n"
_STAFF_NEW = ("        import ua_site_roles as _roles\n"
              "        staff = (real is not None and real.get('role') == 'manager')"
              " or (client is not None and _roles.is_admin(client['phone']))\n")

# Anchor 2 — the upload actor (handle(), staff branch). Unique.
_UPLOAD_OLD = "            return '200 OK', save_upload(environ['wsgi.input'], length, query, real)\n"
_UPLOAD_NEW = "            return '200 OK', save_upload(environ['wsgi.input'], length, query, (real or client))\n"

# Anchor 3 — the staff_action actor (handle(), STAFF_POST branch). Unique.
_ACTION_OLD = "            return '200 OK', staff_action(action, data, real)\n"
_ACTION_NEW = "            return '200 OK', staff_action(action, data, (real or client))\n"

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
    staff = source_text.count(_STAFF_OLD)
    if staff == 0:
        raise CandidateError('STAFF_ANCHOR_NOT_FOUND')
    if staff != 2:
        raise CandidateError('STAFF_ANCHOR_COUNT:%d' % staff)
    if source_text.count(_UPLOAD_OLD) != 1:
        raise CandidateError('UPLOAD_ANCHOR:%d' % source_text.count(_UPLOAD_OLD))
    if source_text.count(_ACTION_OLD) != 1:
        raise CandidateError('ACTION_ANCHOR:%d' % source_text.count(_ACTION_OLD))
    out = source_text.replace(_STAFF_OLD, _STAFF_NEW)
    out = out.replace(_UPLOAD_OLD, _UPLOAD_NEW, 1)
    out = out.replace(_ACTION_OLD, _ACTION_NEW, 1)
    if out.count(MARKER) != 2:
        raise CandidateError('MARKER_COUNT:%d' % out.count(MARKER))
    return out


def targets(root):
    """Existing server files the candidate replaces in place (read for the before-sha)."""
    return {TARGET: str((root / TARGET))}


def build(source):
    """{server path: new bytes}. `source` holds the CURRENT server bytes of the target (before-sha check upstream).
    The new bytes differ from `source` only in the two staff-gate lines and the two actor arguments."""
    current = source[TARGET].decode('utf-8')
    patched = transform(current)
    if patched == current:
        raise CandidateError('NO_CHANGE')
    return {TARGET: patched.encode('utf-8')}
