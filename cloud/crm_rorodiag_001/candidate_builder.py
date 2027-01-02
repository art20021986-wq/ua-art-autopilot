"""CRM-RORODIAG — READ-ONLY diagnostic candidate. This package is NEVER installed: it exists only so a read-only preview
runs a server-side probe (in deployment_remote.smoke) that reproduces the «Сообщить» (order_stage_notify) path against
the LIVE modules WITHOUT mutating anything (store writes + Telegram are monkeypatched to no-ops) and returns the exact
exception. The candidate itself just appends one harmless comment to the web module so the preview pipeline has a
patchable shadow; that shadow is thrown away and nothing is written to production.
"""
import hashlib

STORE = 'ua_logistics.py'
WEB = 'ua_logistics_web.py'
TARGETS = (WEB,)
WEB_MARKER = '# rorodiag-v1 (read-only diagnostic — never installed)'
MARK = WEB_MARKER


class CandidateError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def _apply(name, text):
    if MARK in text:
        raise CandidateError('ALREADY_PATCHED:' + name)
    if not text.endswith('\n'):
        text += '\n'
    return text + MARK + '\n'


def transform(name, text):
    if name != WEB:
        raise CandidateError('UNKNOWN_TARGET:' + name)
    out = _apply(WEB, text)
    if out.count(MARK) != 1:
        raise CandidateError('PATCH_FAILED:' + name)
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
