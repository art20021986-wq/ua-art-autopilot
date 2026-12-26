"""Build the CRM-SITEBTN-001 candidate from the installed files.

Owner 26.12 (session chat): in the owner CRM cabinet the top bar had «‹ Мой кабинет · Главная · 🏠», and after the
OWNERLAND redirect the «‹ Мой кабинет» button only bounced back here (kabinet.html re-redirects staff). The owner
asked for one clear button to leave for the public site. Fix: at the home screen the top-left button becomes
«← На сайт» and goes to the site root «/» instead of the dead «‹ Мой кабинет»→kabinet.html bounce. The in-CRM «🏠»
and the screen title stay. Only the one static page video/logistika_work.html is rebuilt — no server module, no CRM
write, no client record changes.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {
    TARGET: '6ce2eb96db6b0235381dc6495abf1d4fb69d09d9bf3202d3e87a6cffaa002118',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)

# Two surgical points. (1) the home-state label of the #back button in draw(); (2) the #back handler's else branch
# that used to send the owner to kabinet.html (which now bounces). The marker /*sitebtn-v1*/ makes the change
# detectable. Sub-screen back ("‹ Назад") and the 🏠 button are untouched.
EDITS = (
    ('"‹ Назад":"‹ Мой кабинет"', '"‹ Назад":"← На сайт"'),
    ('else location.href="/video/kabinet.html"', 'else location.href="/"/*sitebtn-v1*/'),
)
MARK = 'sitebtn-v1'


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """The owner cabinet with one «← На сайт» button at home instead of the dead «‹ Мой кабинет» bounce."""
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d:%s' % (n, old[:24]))
        out = out.replace(old, new, 1)
    if out.count(MARK) != 1 or '"← На сайт"' not in out or 'location.href="/video/kabinet.html"' in out:
        raise ValueError('PATCH_FAILED')
    return out


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[TARGET] = page(source[TARGET].decode('utf-8')).encode('utf-8')
    return candidate
