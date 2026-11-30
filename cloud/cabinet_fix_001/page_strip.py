"""Снять с «Мій кабінет» прежние слои управляющих побайтно (CABINET-FIX-001): ua-manager-v5 (manager_previous =
autosearch_008/cabinet_manager.py) и ua-cab-mirror-v1 (mirror_previous = cabinet_mirror_001/cabinet_mirror.py).
Каждое место должно встретиться ровно один раз, иначе страница не та — сборка останавливается. Используется только при
сборке пакета."""
import manager_previous as manager
import mirror_previous as mirror


def _cut(page, part, code):
    if page.count(part) != 1:
        raise ValueError('STRIP_UNEXPECTED:' + code)
    return page.replace(part, '')


def strip(page):
    """Страница без v5 и mirror-v1 — та, что была до AUTOSEARCH-008/CABINET-MIRROR (без прочих правок не трогаем)."""
    for part, code in ((mirror.SCRIPT, 'MIRROR_JS'), (mirror.STYLE, 'MIRROR_CSS'), (mirror.FUTURE, 'MIRROR_SLOT'),
                       ('window.uaCabShow=function(d){data=d;render();};', 'MIRROR_SHOW'),
                       ('document.dispatchEvent(new CustomEvent("ua-cab-data",{detail:data}));', 'MIRROR_EVENT'),
                       (manager.SCRIPT, 'MANAGER_JS'), (manager.STYLE, 'MANAGER_CSS'), (manager.SECTION, 'MANAGER_HTML')):
        page = _cut(page, part, code)
    if 'ua-manager-v' in page or 'ua-cab-mirror' in page or 'uaCabShow' in page:
        raise ValueError('STRIP_LEFTOVER')
    return page
