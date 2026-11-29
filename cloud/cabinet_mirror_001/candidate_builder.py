"""Build the CABINET-MIRROR-001 candidate from the installed files (AUTOSEARCH-007 and AUTOSEARCH-008 receipts).

Owner 29.11 (tasks/CABINET-MIRROR-001.md, mockups 55-CABINET-MIRROR-PHONE/PC.png, «да» e36fc43f): the client sees «Ваш
майбутній автомобіль» and the Korea steps in «Мій кабінет»; the owner and Oleg see the same block of the same page for a
chosen client in a gold frame, with their panels around it.
- new: ua_client_future.py (the client's future car and blocks, future.db), ua_client_search.py («🔎 Автопошук авто»);
- replaced: ua_auction_web.py («Мій кабінет» answer carries «future»), ua_lot_alerts_web.py (alerts/mirror,
  alerts/future, the client list for the managing users);
- video/kabinet.html: cabinet_mirror.apply (each place exactly once).
Nothing else changes.
"""
import hashlib
from pathlib import Path

import cabinet_mirror

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ('ua_auction_web.py', 'ua_lot_alerts_web.py')
NEW = ('ua_client_future.py', 'ua_client_search.py')
SOURCE_SHA256 = {
    'ua_auction_web.py': 'f3be305bc1d4bed379dc7fe52c3feff3c1b83e7532a604b13a87999718bcf0d7',
    'ua_lot_alerts_web.py': '816d716273867f703a7608b1d6ae38526fe4231a32b7f26138e0afd18eef20b1',
    CABINET: '5d3acdf57bbaf6502e413b6132b47df8a10932771e90898a1b74fb468ec7f8ff',
}
DEPENDENCY_SHA256 = {
    'ua_site_roles.py': '13ff282999eaf9e44ac5e31fbedfe459e36289ae5c2b06b2d611f6d0d176a784',
    'ua_auction_clients.py': 'b11af703b02c2b078db7e4bea55e95643f0c0d5a8232e259582664dbf312a797',
    'ua_lot_alerts.py': '002ff1b6979db26e05d9396d4256409a5c114a15cd91b53c43e910f6c505af91',
    'ua_lot_sources.py': '4da2a4f7cba3d55efbf8af5040425e251e0bc9c6977ad86e6a383ad661b8f3d0',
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
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[CABINET] = cabinet_mirror.apply(source[CABINET].decode('utf-8')).encode('utf-8')
    return candidate
