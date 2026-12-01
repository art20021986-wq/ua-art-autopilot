"""Build the BIDCHAT-FIX candidate: ua_bid_store.py with its own database auction_clients/bid_chat.db.

BID-CHAT-001 (installed 01.12) used auction_clients/bids.db, which is the site clients' bids (ua_auction_bids, table
«bids» with other columns): the first bid card would fail. Only ua_bid_store.py changes (the file name of its database).
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPLACED = ('ua_bid_store.py',)
NEW = ()
SOURCE_SHA256 = {
    'ua_bid_store.py': 'df95aace901a67d212f689c855b0fdbaf67ebee1d428692b31d80098ad818286',
}
DEPENDENCY_SHA256 = {
    'ua_bid_chat.py': '70776f54ae6d7580b9b402780f9794c987425e9835be699afc1fd616fd965df0',
    'ua_bid_text.py': 'c3a3687d045471fbdf30842c52edb9e1d43ab2090897219f48884cdd03c0a197',
    'ua_lot_alerts_bot.py': '07b653787cc58373925f0c363966db5c63a5512070eac43511516907ffdb0996',
}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if _sha(dependencies[name]) != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    return {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
