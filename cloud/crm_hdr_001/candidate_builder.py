"""Build the CRM-HDR-001 candidate from the installed files.

Owner 26.12 (session chat): the top bar of the owner CRM cabinet must match the approved prototype one-to-one — at
the home screen it should be ONE button «← На сайт» to the public site, with no «Главная» title and no «🏠» home
button (the prototype's top is just a back button + a screen title, and on home that back button is the way out to
the site). The earlier SITEBTN pass only relabelled the back button and kept «🏠» + «Главная» — that is the mismatch
the owner is pointing at. This pass finishes it:
  (1) remove the «🏠» (#homeb) button from the top bar entirely;
  (2) hide the screen title on the home screen (show it only on sub-screens), so home shows only «← На сайт».
Sub-screens keep «‹ Назад» + their title, exactly like the prototype. Only the one static page
video/logistika_work.html is rebuilt — no server module, no CRM write, no client record changes.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {
    TARGET: 'bd40691c0679250c87ed0b48999da620e371a402aad66dc67314fe6a24ea48ff',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)

# Two surgical points. (1) remove the «🏠» home button from the top bar; (2) in draw(), show the screen title only on
# sub-screens (hist non-empty) so the home screen shows only the «← На сайт» button. The marker /*hdr-v1*/ makes the
# change detectable. The home-state «← На сайт» (hdr-v1) and the sub-screen «‹ Назад» + title are kept.
EDITS = (
    ('<button type="button" id="homeb">🏠</button>', ''),
    ('getElementById("bt").textContent=r[0];',
     'getElementById("bt").textContent=hist.length?r[0]:""/*hdr-v1*/;'),
)
MARK = 'hdr-v1'


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """The owner cabinet whose home top bar is one «← На сайт» button (no «🏠», no «Главная» title), per prototype."""
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d:%s' % (n, old[:24]))
        out = out.replace(old, new, 1)
    if (out.count(MARK) != 1 or 'id="homeb"' in out or '"← На сайт"' not in out
            or 'getElementById("bt").textContent=hist.length?r[0]:""' not in out):
        raise ValueError('PATCH_FAILED')
    return out


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[TARGET] = page(source[TARGET].decode('utf-8')).encode('utf-8')
    return candidate
