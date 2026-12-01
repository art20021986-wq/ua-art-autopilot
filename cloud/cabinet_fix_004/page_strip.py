"""Снять с «Мій кабінет» прежние слои побайтно (CABINET-FIX-001, роздріб слева, 01.12): менеджерскую часть ua-manager-v8
(manager_previous = cabinet_fix_003/cabinet_manager.py) и слой ua-cab-mirror-v3 (mirror_previous =
cabinet_fix_003/cabinet_mirror.py); затем ставятся v9 и mirror-v4; вход через Google (join-v1) остаётся. Каждое место —
ровно один раз, иначе сборка останавливается. Используется только при сборке пакета."""
import manager_previous as manager
import mirror_previous as mirror


def _cut(page, part, code):
    if page.count(part) != 1:
        raise ValueError('STRIP_UNEXPECTED:' + code)
    return page.replace(part, '')


def strip(page):
    for part, code in ((mirror.SCRIPT, 'MIRROR_JS'), (mirror.STYLE, 'MIRROR_CSS'), (mirror.FUTURE, 'MIRROR_SLOT'),
                       ('window.uaCabShow=function(d){data=d;render();};', 'MIRROR_SHOW'),
                       ('document.dispatchEvent(new CustomEvent("ua-cab-data",{detail:data}));', 'MIRROR_EVENT'),
                       (manager.SCRIPT, 'MANAGER_JS'), (manager.STYLE, 'MANAGER_CSS'), (manager.SECTION, 'MANAGER_HTML')):
        page = _cut(page, part, code)
    if 'ua-manager-v' in page or 'ua-cab-mirror' in page or 'uaCabShow' in page:
        raise ValueError('STRIP_LEFTOVER')
    return page
