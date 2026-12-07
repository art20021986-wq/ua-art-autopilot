"""Build the GROUP-LINK-FIX-001 candidate from the installed client bot file (GROUP-HELLO-001, 07.12).

GROUPDIAG-20261207-R3: in a client group made by the work Telegram account, the bot answered «/start@бот <код>» with
the storefront start text (ua_vitrina, registered in lead_bot.py before ua_lot_alerts_bot in the same handler group),
so the group was never linked and got no greeting. The link handler now runs in group -10000, before every other one.
Replaced ua_lot_alerts_bot.py only (one registration line).
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPLACED = ('ua_lot_alerts_bot.py',)
NEW = ()
SOURCE_SHA256 = {
    'ua_lot_alerts_bot.py': '85d708c7dfe0d716f3f9ce0d57536b82cbe7dee48478171da03d8883862bb7b2',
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
