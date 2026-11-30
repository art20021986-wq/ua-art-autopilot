"""Build the CABINET-FIX-001 stage 2 candidate from the installed files (stage 1, AUTOSEARCH-004/006).

Owner 30.11 (tasks/CABINET-FIX-001.md, picture 2 = mockup 76, 77, 78 «да»; answers «Да, Олег тоже, да, может»):
«🔎 Автопідбір» is the owner's purchase: a group with his title and up to 5 Telegram @nicks, made by itself, more cars into
the same group, «➕ Створити ще групу»; countries on top, condition grade per chosen country; Lotte lots in the search;
in «👥 Люди» nobody sees himself and the staff are not among the clients.
- replaced: ua_lot_alerts.py (members, add_group, grades), ua_lot_sources.py (score, damage, runs, Lotte),
  ua_lot_alerts_bot.py and ua_lot_alerts_telegram.py (the purchase group keeps its title, no review ask),
  ua_work_tg.py (members' nicks), ua_lot_alerts_web.py (alerts/buy, rights), ua_cab_people.py (no self);
- video/kabinet.html: the v6 manager section taken off byte for byte (page_strip), the v7 section put in.
Nothing else changes.
"""
import hashlib
from pathlib import Path

import cabinet_manager
import page_strip

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ('ua_lot_alerts.py', 'ua_lot_sources.py', 'ua_lot_alerts_bot.py', 'ua_lot_alerts_telegram.py', 'ua_work_tg.py',
            'ua_lot_alerts_web.py', 'ua_cab_people.py')
NEW = ()
SOURCE_SHA256 = {
    'ua_lot_alerts.py': '002ff1b6979db26e05d9396d4256409a5c114a15cd91b53c43e910f6c505af91',
    'ua_lot_sources.py': '4da2a4f7cba3d55efbf8af5040425e251e0bc9c6977ad86e6a383ad661b8f3d0',
    'ua_lot_alerts_bot.py': 'a7b1328bf15b8e1ef25a1d05de16da0d4c44691763f2922cdb5dc419efc30783',
    'ua_lot_alerts_telegram.py': '5eb00e11b4492158c5dc21bf62795a4002c434f1ac24e6dfb996d946ae96bee6',
    'ua_work_tg.py': 'e33711c36ad3dac5f885c85beedf76caf57e0ce633c6fc5570ba25910a8866e0',
    'ua_lot_alerts_web.py': '3244ece762f6ac068205c36dd095cc90a6ed87977d99e11444f15c6341bdcae0',
    'ua_cab_people.py': '8417e68b57baaaa037b38535108e4f0c72af2221a5fcf3c9ea31339ea0e8e846',
    CABINET: '8c316d040e1b638b99305e339e85211971659409ee875428997912191c5ec78f',
}
DEPENDENCY_SHA256 = {
    'ua_auction_web.py': '64e2682122e108808df72dc3add4c3fe9cec20df2688acb653a2c4d6db5928af',
    'ua_site_roles.py': '1bd072bff2fa27e4d48ecb6273409453922298629faea2dd9db4bf7b42916488',
    'ua_auction_clients.py': 'b11af703b02c2b078db7e4bea55e95643f0c0d5a8232e259582664dbf312a797',
    'ua_site_managers.py': 'bf4e7b675b82380bcc40c5265566ca69a4d47be2ad2689b71802c4a25ad5662f',
    'ua_tg_nick.py': '5a9f98e83faf078d2a1f1575e2780343a20d3f97e3cca5ebb655b8cb354e9c4a',
}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """The new «Мій кабінет» from the live one."""
    return cabinet_manager.cabinet(page_strip.strip(live))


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
