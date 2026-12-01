"""Build the BID-CHAT-001 candidate from the installed client bot files (CABINET-FIX-001 stages 2 and 3).

Owner 01.12 (tasks/CABINET-FIX-001.md, mockups 87/88 «да», picture 90): the owner's purchase group becomes the bidding
chat — Korea only, a price cap required, «✅ Поставил» → «🏆 Выиграли / ✖ Не выиграли», next bid, daily plan, reminder.
- new: ua_bid_text.py (texts), ua_bid_store.py (auction_clients/bids.db), ua_bid_chat.py (Telegram part);
- replaced: ua_lot_alerts_bot.py (purchase group → bid cards, handlers), ua_lot_sources.py (lot_no, engine_cc).
Nothing else changes; client groups keep their messages.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPLACED = ('ua_lot_alerts_bot.py', 'ua_lot_sources.py')
NEW = ('ua_bid_text.py', 'ua_bid_store.py', 'ua_bid_chat.py')
SOURCE_SHA256 = {
    'ua_lot_alerts_bot.py': '0e552a5d876b7357d226c1c45f35d99f880f556b5a5850a4dab8d42921278e6e',
    'ua_lot_sources.py': '9a9bc6aa8312cd8e64a8980e15c5c64755ac7ee898cbf5e3a4475b1003ba729b',
}
DEPENDENCY_SHA256 = {
    'ua_lot_alerts.py': '41ee8088de712be395a5c33e67e620e2dda192016ff250655244c52e1871050c',
    'ua_lot_alerts_telegram.py': 'a94f78087f50b1cb526f125382aff7e2dd9e4acd0bc93cab9637a39560cb5ba6',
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
