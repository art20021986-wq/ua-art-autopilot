"""Build the CRM-STAFF-NORM candidate: make the logistics staff gate recognise an admin REGARDLESS of phone format.

CRM-LOGISTAFF already made the gate honour `ua_site_roles.is_admin(client['phone'])`. But `is_admin` is an EXACT
string membership test (`phone in admins()`), and the two stores hold phones in possibly different formats:
`client['phone']` comes from the clients store (canonical `+380XXXXXXXXX`), while `admins()` keys come from
`manager_telegram.json` (written by a different path). So `client['phone'] in admins()` can be False even when the
owner IS listed — which is why the owner still sees the client view.

This slice makes the admin check robust to format by ALSO matching on the last 9 digits (the Ukrainian operator+number,
which is identical across `+380…`, `380…`, `0…` and bare forms), on top of the existing exact `is_admin` (so the
FIXED_ADMINS login and any exact match keep working). It can only ADD a match, never remove one:

    -  ... or (client is not None and _roles.is_admin(client['phone']))
    +  ... or (client is not None and (_roles.is_admin(client['phone']) or any(<last9(a)> == <last9(client phone)> for a in _roles.admins())))

The exact fragment `_roles.is_admin(client['phone'])` is the CRM-LOGISTAFF marker and appears EXACTLY twice
(handle() + file()); both are widened identically. NOTHING else changes — the NOTIF-SPLIT `_chat` patch
(`logistics_group or chat_id`) and the `(real or client)` actor widening are left byte-for-byte intact.

Anchor-based and drift-safe: refuses to patch unless the exact fragment is present exactly twice (a drifted live file
aborts the build). preview re-reads the live bytes and records the before-sha; install verifies it at the write boundary.
"""
import hashlib

TARGET = 'ua_logistics_web.py'
TARGETS = (TARGET,)

# The fragment to widen — the CRM-LOGISTAFF admin check. Appears EXACTLY twice (handle() + file()).
OLD = "_roles.is_admin(client['phone'])"
# Robust replacement: exact is_admin OR last-9-digits membership against admins() (format-insensitive).
NEW = ("(_roles.is_admin(client['phone']) or any("
       "''.join(_c for _c in str(_a) if _c.isdigit())[-9:] == "
       "''.join(_c for _c in str(client['phone']) if _c.isdigit())[-9:] for _a in _roles.admins()))")

# MARKER proving THIS slice is present (used to detect an already-patched file); 0x before, 2x after.
MARKER = 'for _a in _roles.admins()))'

# The NOTIF-SPLIT line that MUST survive unchanged (proof the _chat patch is left intact on a live run).
_CHAT_KEEP = "return (contact.get('logistics_group') or contact.get('chat_id')) if contact else None"


class CandidateError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def transform(source_text):
    """Return the patched module text, or raise CandidateError if the anchor is absent / ambiguous / already patched."""
    if MARKER in source_text:
        raise CandidateError('ALREADY_PATCHED')
    count = source_text.count(OLD)
    if count == 0:
        raise CandidateError('ADMIN_CHECK_ANCHOR_NOT_FOUND')
    if count != 2:
        raise CandidateError('ADMIN_CHECK_ANCHOR_COUNT:%d' % count)
    out = source_text.replace(OLD, NEW)
    if out.count(MARKER) != 2:
        raise CandidateError('MARKER_COUNT:%d' % out.count(MARKER))
    return out


def targets(root):
    """Existing server files the candidate replaces in place (read for the before-sha)."""
    return {TARGET: str((root / TARGET))}


def build(source):
    """{server path: new bytes}. `source` holds the CURRENT server bytes of the target (before-sha check upstream)."""
    current = source[TARGET].decode('utf-8')
    patched = transform(current)
    if patched == current:
        raise CandidateError('NO_CHANGE')
    return {TARGET: patched.encode('utf-8')}
