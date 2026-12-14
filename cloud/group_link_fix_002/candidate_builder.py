"""Build the GROUP-LINK-FIX-002 candidate from the installed client bot file (GROUP-LINK-FIX-001, 08.12).

BOTSRC-20261208 confirmed: GROUP-LINK-FIX-001 put start_link in a FIXED group -10000, but the storefront (vitrina) and
the order adapter register in lead_bot.py BEFORE ua_lot_alerts via first_group = min(handlers) - 1, so they land below
-10000 and still intercept «/start@бот <код>». The candidate registers start_link with the same idiom — a group strictly
below every handler already registered (so, below the storefront and the orders), then ApplicationHandlerStop. Replaced
ua_lot_alerts_bot.py only (the handler group line; the LINK_GROUP constant is dropped).
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPLACED = ('ua_lot_alerts_bot.py',)
NEW = ()
SOURCE_SHA256 = {
    # the currently installed file = GROUP-LINK-FIX-001 (verified live by GROUPLINK-INSTALL-20261207 and BOTSRC-20261208)
    'ua_lot_alerts_bot.py': '68c41791f098ce5cd9de21301603c240c913db4d9b20757d4b4d4475b11370db',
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
