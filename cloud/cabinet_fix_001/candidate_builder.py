"""Build the CABINET-FIX-001 stage 1 candidate from the installed files (CABINET-MIRROR-001, AUTOSEARCH-008, SITE-EMAIL).

Owner 30.11 (tasks/CABINET-FIX-001.md, picture 1 = mockup 75 «да»): «Мій кабінет» with the sections «👥 Люди ·
🔎 Автопідбір · 🗂 Клієнти та групи»; a managing user enters anyone's cabinet as that person sees it (journal); labels
«👑 Владелец» / «Управляющий»; Oleg without autosearch; «📱 Робочий Telegram» and «📊 Статистика» removed.
- new: ua_cab_people.py («👥 Люди», the act-as journal);
- replaced: ua_auction_web.py (act-as cookie, POST as / as/end), ua_lot_alerts_web.py (rights, people, no stats or work
  Telegram in the answer, alerts/mirror replaced), ua_site_roles.py (owners file, labels);
- video/kabinet.html: the v5 manager section and the mirror-v1 layer taken off byte for byte (page_strip), then the
  v6 section (cabinet_manager) and the mirror-v2 layer (cabinet_mirror), each place exactly once.
Nothing else changes.
"""
import hashlib
from pathlib import Path

import cabinet_manager
import cabinet_mirror
import page_strip

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ('ua_auction_web.py', 'ua_lot_alerts_web.py', 'ua_site_roles.py')
NEW = ('ua_cab_people.py',)
SOURCE_SHA256 = {
    'ua_auction_web.py': '4d0e0408b262809da07dbab57877f4feb1487c94220c8bca670ab4bde3bb80a9',
    'ua_lot_alerts_web.py': 'b9fe096096c23841358a7c5007cf7e6231b5b7844c33b242f77b69285027f948',
    'ua_site_roles.py': '13ff282999eaf9e44ac5e31fbedfe459e36289ae5c2b06b2d611f6d0d176a784',
    CABINET: '5de362c5d1d1e5361f1eb203d7262d35e2151c0792a87b4e3b7efe0e59281f57',
}
DEPENDENCY_SHA256 = {
    'ua_auction_clients.py': 'b11af703b02c2b078db7e4bea55e95643f0c0d5a8232e259582664dbf312a797',
    'ua_lot_alerts.py': '002ff1b6979db26e05d9396d4256409a5c114a15cd91b53c43e910f6c505af91',
    'ua_lot_sources.py': '4da2a4f7cba3d55efbf8af5040425e251e0bc9c6977ad86e6a383ad661b8f3d0',
    'ua_site_managers.py': 'bf4e7b675b82380bcc40c5265566ca69a4d47be2ad2689b71802c4a25ad5662f',
    'ua_client_future.py': 'c485bdffe65830c3fbe3fcd06941d39049e7263b905b002ad48605496a8b7de9',
}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """The new «Мій кабінет» from the live one."""
    return cabinet_mirror.apply(cabinet_manager.cabinet(page_strip.strip(live)))


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if _sha(dependencies[name]) != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[CABINET] = page(source[CABINET].decode('utf-8')).encode('utf-8')
    return candidate
