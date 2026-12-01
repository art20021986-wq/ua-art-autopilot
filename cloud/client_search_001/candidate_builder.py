"""Build the CLIENT-SEARCH-001 candidate from the installed files (BID-CHAT-001, CABINET-FIX-001, CABINET-MIRROR-001).

Owner 01.12 (tasks/CLIENT-SEARCH-001.md, mockup 91 and colour palette 61 «да», event 54ba8dbb): the client sets his own
car searches in «Мій кабінет» up to the allowed number; his group gets the welcome with the grade meanings and the
matching cars at once, or «⏳ Очікуйте…» with «✏️ Змінити критерії пошуку»; the colour palette in both forms.
- replaced: ua_lot_alerts.py (colour modes, contact_of), ua_lot_alerts_web.py (alerts/my_add, alerts/my_delete),
  ua_lot_alerts_telegram.py (grade meanings, «Очікуйте…»), ua_lot_alerts_bot.py (new searches within a minute,
  «Очікуйте…»), ua_client_search.py (request ids, form lists);
- video/kabinet.html: ua-manager-v9 taken off byte for byte, v10 (palette) put in; the client layer ua-cab-search-v1 added;
  mirror-v4 and join-v1 stay.
"""
import hashlib
from pathlib import Path

import cabinet_manager
import cabinet_search
import page_strip

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ('ua_lot_alerts.py', 'ua_lot_alerts_web.py', 'ua_lot_alerts_telegram.py', 'ua_lot_alerts_bot.py',
            'ua_client_search.py')
NEW = ()
SOURCE_SHA256 = {
    'ua_lot_alerts.py': '41ee8088de712be395a5c33e67e620e2dda192016ff250655244c52e1871050c',
    'ua_lot_alerts_web.py': 'ffa3b5e31cfb83d9e99207520e4f44f462779e873bdf3b26407f1d89d6f70491',
    'ua_lot_alerts_telegram.py': 'a94f78087f50b1cb526f125382aff7e2dd9e4acd0bc93cab9637a39560cb5ba6',
    'ua_lot_alerts_bot.py': 'c210364f401422a907f1cf31d4dafc1e8b60ef62ec02f2af77a8cf90823f2f9d',
    'ua_client_search.py': 'f53cacd779caec69c068b8bcaaa011e9d849a6f0c81cd5f5685e52333261028f',
    CABINET: 'e85e08c5e5fe8493f6ed9fd02186d146f0847c2e56db69b808d3c2b2701e7255',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    return cabinet_search.apply(cabinet_manager.cabinet(page_strip.strip(live)))


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[CABINET] = page(source[CABINET].decode('utf-8')).encode('utf-8')
    return candidate
