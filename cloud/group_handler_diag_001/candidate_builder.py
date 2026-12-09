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
REPLACED = ('ua_lot_alerts_bot.py',)
NEW = ()
SOURCE_SHA256 = {
    # the currently installed file, verified live after UA-TEXTS-001 install (sha 48d49d2a). Only this one file changes:
    # a read-only diagnostic (startup app.handlers dump + a /start dispatch tracer). No text-module change.
    'ua_lot_alerts_bot.py': '48d49d2abdb4fe60f5dd34e87ce174597b811a86d77dd700f0e5198f3ab6a672',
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
