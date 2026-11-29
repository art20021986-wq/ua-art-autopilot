"""Build the AUTOSEARCH-008 candidate from the installed files (AUTOSEARCH-006-R2, AUTOSEARCH-007, WHOLESALE-PROBE).

Owner 29.11 (tasks/AUTOSEARCH-008.md): mockup 53-MANAGER-CABINET-MOCKUP.png «да» — the owner and Oleg («Управляющий»)
see «👥 Команда» and «🔑 Хто кому видав вхід» in the cabinet, the others do not; mockup 54-WHOLESALE-RENAME-MOCKUP.png
«да» — the CRM bot says «🤝 Оптовые клиенты» instead of «🔨 Клиенты аукциона».
- new: ua_site_roles.py (who is «Управляющий», the login journal);
- replaced: ua_lot_alerts_web.py («admin» for managers), ua_site_managers_bot.py and ua_site_managers_join.py (journal);
- video/kabinet.html: the installed v4 cabinet removed byte for byte, v5 added;
- renamed in place (every text counted exactly): ua_menu_extra.py, ua_auction_clients_view.py, ua_lot_alerts_view.py,
  ua_site_managers_view.py.
Nothing else changes.
"""
import hashlib
from pathlib import Path

import cabinet_manager
import cabinet_previous

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ('ua_lot_alerts_web.py', 'ua_site_managers_bot.py', 'ua_site_managers_join.py')
NEW = ('ua_site_roles.py',)
WHOLESALE = '🤝 Оптовые клиенты'
# file -> [(old, new, how many times)] — the live lines read by WHOLESALE-PROBE-20261129
RENAMES = {
    'ua_menu_extra.py': [('🔨 Клиенты аукциона', WHOLESALE, 3)],
    'ua_auction_clients_view.py': [('🔨 Клиенты аукциона', WHOLESALE, 5), ('← Клиенты аукциона', '← Оптовые клиенты', 2),
                                   ('Новый клиент аукционов', 'Новый оптовый клиент', 1),
                                   ('Клиенты аукционов онлайн', 'Оптовые клиенты', 1)],
    'ua_lot_alerts_view.py': [('🔨 Клиенты аукциона', WHOLESALE, 1), ('← Клиенты аукциона', '← Оптовые клиенты', 1)],
    'ua_site_managers_view.py': [('🔨 Клиенты аукциона', WHOLESALE, 2), ('← Клиенты аукциона', '← Оптовые клиенты', 1)],
}
SOURCE_SHA256 = {
    'ua_lot_alerts_web.py': 'a59eceb5388001b66554975f904326e53df729e780b255a4ae4a2003eebf866e',
    'ua_site_managers_bot.py': '2d62808dc41306d88be29f058834096d00170a5510a4d8d378a682425ec939b6',
    'ua_site_managers_join.py': 'd94d43cf68629a9500bb4706e3ba3d23208e381ebf684a04fe1b7e48fe710f25',
    CABINET: '4c3a4c0318b4e9f3027344f29cfd22c319f98bfac05c0ea5b0d3f73df3e734dc',
    'ua_menu_extra.py': '3672fef09b6e37aaf5b5e0005c6ccede0fd0a7191b936398dd3d09c36d6c9e41',
    'ua_auction_clients_view.py': 'f3f1f04fc26d8bcdaba8e9e98a35d6572acb4bbfd2faaf76c57b577288cafb0c',
    'ua_lot_alerts_view.py': 'e7535e63d280efcb9cb0f9673389e86504a7a95f49ea02574319a10e06dbc10a',
    'ua_site_managers_view.py': '0db7d76a82cfa5d41b89413f0d6650c21d2613ef2524ef8cb5463ffa31799b26',
}
DEPENDENCY_SHA256 = {
    'ua_lot_alerts.py': '002ff1b6979db26e05d9396d4256409a5c114a15cd91b53c43e910f6c505af91',
    'ua_site_managers.py': 'bf4e7b675b82380bcc40c5265566ca69a4d47be2ad2689b71802c4a25ad5662f',
    'ua_site_login_note.py': '112548ef63e3877dded0f510ce8c6c2adb177c392d8c609f68c41fc5dcbebfb9',
    'ua_work_tg.py': 'e33711c36ad3dac5f885c85beedf76caf57e0ce633c6fc5570ba25910a8866e0',
    'ua_full_access.py': 'b90f88cacc7193beb0757f0b1236f2daad4b28ac88eb0f20cc3c9b5580b1e781',
}
# The page without any manager section (as AUTOSEARCH-004 built it): removing v4 must give it back.
CABINET_BEFORE = 'b74c5ba586b6071c930eb3bd53f502ca2ff23c708ac6cff7912c6243d63fb212'
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def cabinet(page):
    """«Мій кабінет» without the installed v4 cabinet, then with the v5 one."""
    for part in (cabinet_previous.SECTION, cabinet_previous.STYLE, cabinet_previous.SCRIPT):
        if page.count(part) != 1:
            raise ValueError('CABINET_V4_UNEXPECTED')
        page = page.replace(part, '')
    return page, cabinet_manager.cabinet(page)


def rename(name, text):
    for old, new, times in RENAMES[name]:
        if text.count(old) != times:
            raise ValueError('RENAME_UNEXPECTED:%s:%s' % (name, old))
        text = text.replace(old, new)
    if 'Клиенты аукциона' in text:
        raise ValueError('RENAME_LEFT:' + name)
    return text


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if _sha(dependencies[name]) != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    for name in RENAMES:
        candidate[name] = rename(name, source[name].decode('utf-8')).encode('utf-8')
    restored, page = cabinet(source[CABINET].decode('utf-8'))
    if _sha(restored.encode('utf-8')) != CABINET_BEFORE:
        raise ValueError('CABINET_NOT_RESTORED')
    candidate[CABINET] = page.encode('utf-8')
    return candidate
