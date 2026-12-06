"""Build the GROUP-HELLO-001 candidate from the installed client bot files (CLIENT-SEARCH-001, 01.12).

Owner 06.12: «после верификации… создаётся группа, и прописывается там, что группа создана… мы уже это утверждали»
(picture 71, «да» 30.11). The client who came by an invite has no search yet, so the group got nothing; now the bot sends
the greeting of picture 71 without the request lines and pins it; the first search's message then skips the repeated
«Здравствуйте» and the signature. Replaced ua_lot_alerts_bot.py and ua_lot_alerts_telegram.py only.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPLACED = ('ua_lot_alerts_bot.py', 'ua_lot_alerts_telegram.py')
NEW = ()
SOURCE_SHA256 = {
    'ua_lot_alerts_bot.py': '07b653787cc58373925f0c363966db5c63a5512070eac43511516907ffdb0996',
    'ua_lot_alerts_telegram.py': 'b28cbcb68d89c98bb8a54d23d2db2ad5575e5ecd887b36819b061f1c6d706f45',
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
