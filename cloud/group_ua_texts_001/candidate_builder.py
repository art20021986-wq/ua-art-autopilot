"""Build the UA-TEXTS-001 candidate from the installed client-bot files (09.12).

Two files change, both client-group text only:
- ua_lot_alerts_telegram.py: hello(), welcome() (client path → Ukrainian, variant A: owner's привітання + request echo),
  WAIT, ACCIDENT/EXTERIOR and grade_lines → Ukrainian per Картинка 1. The owner auto-buy `purchase` branch of welcome()
  is kept BYTE-FOR-BYTE (Russian). TITLE/DESCRIPTION/found/caption/review/ask/like/bad_code/REVIEW_* are unchanged.
- ua_lot_alerts_bot.py: _greet() gives the greeting name a vocative override keyed by the SHA-256 of the phone (so the
  owner-approved «Віталію» is used for that one client; everyone else gets the nominative first name); deliver() repeats
  the «поки не знайдено» WAIT once every 7 days until a car is found, with a self-managed JSON state file; a soft seed on
  first run (state file absent) marks already-welcomed requests as just-reminded so no batch of WAIT goes out at deploy.
No other files change. The link-handler registration (ChatType.GROUPS, group=min(handlers)-1) is unchanged.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPLACED = ('ua_lot_alerts_bot.py', 'ua_lot_alerts_telegram.py')
NEW = ()
SOURCE_SHA256 = {
    # the currently installed files, verified live: bot = GROUP-LINK-FIX-003 (d04ebfb4), text module = GROUP-HELLO-001 (deca6f7e)
    'ua_lot_alerts_bot.py': 'd04ebfb4be3a00af76d6e9f60232e36b0cde0321a28a6069c981fc9a8200b2de',
    'ua_lot_alerts_telegram.py': 'deca6f7ec2679e86b53914c769126813c6399672c76109dbfa815f62aced019d',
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
