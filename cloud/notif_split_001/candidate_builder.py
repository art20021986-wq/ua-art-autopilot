"""Build the NOTIF-SPLIT candidate: one surgical patch to the live ua_logistics_web.py.

`_chat(phone)` currently returns the contact's single group (`chat_id`). After the patch it prefers the logistics
group when one is set, else falls back to chat_id — so a contact WITHOUT logistics_group is unchanged:

    -     return contact.get('chat_id') if contact else None
    +     return (contact.get('logistics_group') or contact.get('chat_id')) if contact else None

Nothing else in the module (or any other module) is touched. The transform is anchor-based and refuses to patch
unless the EXACT current `_chat` body is present (so a drifted live file aborts the build instead of mis-patching);
the preview re-reads the live bytes and records the before-sha, the install verifies that before-sha again at the
write boundary.
"""
import hashlib

TARGET = 'ua_logistics_web.py'            # server module path (mounted into the webapp, like ua_auction_web)
TARGETS = (TARGET,)

# The EXACT current function block (anchor). Build aborts unless this appears exactly once.
_OLD_CHAT = (
    "def _chat(phone):\n"
    "    try:\n"
    "        import ua_lot_alerts as alerts\n"
    "        contact = alerts.contact_of(phone)\n"
    "    except Exception:\n"
    "        return None\n"
    "    return contact.get('chat_id') if contact else None\n"
)
_NEW_CHAT = (
    "def _chat(phone):\n"
    "    try:\n"
    "        import ua_lot_alerts as alerts\n"
    "        contact = alerts.contact_of(phone)\n"
    "    except Exception:\n"
    "        return None\n"
    "    return (contact.get('logistics_group') or contact.get('chat_id')) if contact else None\n"
)


class CandidateError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def transform(source_text):
    """Return the patched module text, or raise CandidateError if the anchor is absent / ambiguous / already patched."""
    count = source_text.count(_OLD_CHAT)
    if count == 0:
        if _NEW_CHAT in source_text:
            raise CandidateError('ALREADY_PATCHED')
        raise CandidateError('ANCHOR_NOT_FOUND')
    if count != 1:
        raise CandidateError('ANCHOR_AMBIGUOUS:%d' % count)
    return source_text.replace(_OLD_CHAT, _NEW_CHAT, 1)


def targets(root):
    """Existing server files the candidate replaces in place (read for the before-sha)."""
    return {TARGET: str((root / TARGET))}


def build(source):
    """{server path: new bytes}. `source` holds the CURRENT server bytes of the target (before-sha check upstream).
    The new bytes differ from `source` by exactly the one return line in `_chat`."""
    current = source[TARGET].decode('utf-8')
    patched = transform(current)
    if patched == current:
        raise CandidateError('NO_CHANGE')
    return {TARGET: patched.encode('utf-8')}
