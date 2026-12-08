"""Build the GROUP-LINK-FIX-003 candidate from the installed client bot file (GROUP-LINK-FIX-002, 08.12).

GROUPDIAG-20261208-R2 (live ground truth) showed a valid «/start <код>» in the client group is answered by the
storefront (client_ui.start_screen), and start_link never runs. The storefront's CommandHandler('start') has no filter,
so it matches /start in groups; start_link sits in a lower group BUT its CommandHandler carries an extra
filters.Regex(START) with START requiring exactly 16 [A-Za-z0-9_-] — the real deep-link payload does not match it, so
start_link's CommandHandler is skipped and the next group (storefront) answers. This candidate changes ua_lot_alerts_bot.py
only, in two places: START becomes `^/start(@\\w+)? \\S` (match any group /start WITH a payload; the code is validated
inside link_group, bad_code preserved), and start_link wraps its body so any error still ends in ApplicationHandlerStop —
so a group bind is always owned by start_link and never falls through to the storefront. The registration line
(ChatType.GROUPS, group=min(handlers)-1) is unchanged.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPLACED = ('ua_lot_alerts_bot.py',)
NEW = ()
SOURCE_SHA256 = {
    # the currently installed file = GROUP-LINK-FIX-002 (verified live on disk by BOTSCHED3/BOTRT, sha 6a19200c)
    'ua_lot_alerts_bot.py': '6a19200c6ddd2eeb611bebb64334ae892108ae131e663e28a279771950989173',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    return {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
