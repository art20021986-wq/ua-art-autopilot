"""Снять с «Мій кабінет» установленные слои побайтно (CABINET-AS-001, владелец 11.12), чтобы затем поставить обновлённые:
менеджерскую часть ua-manager-v10 (manager_previous = client_search_001/cabinet_manager.py), слой клиента
ua-cab-mirror-v4 (mirror_previous = cabinet_fix_004/cabinet_mirror.py) и слой поиска клиента ua-cab-search-v1
(cabinet_search, содержимое не меняется). Затем ставятся mirror-v5 (один-в-один + кнопка возврата), manager-v11
(«✏ Авто та блоки» в «Люди») и тот же search-v1; вход через Google (join-v1) остаётся. Каждое место — ровно один раз,
иначе сборка останавливается. Используется только при сборке пакета."""
import cabinet_search as search
import manager_previous as manager
import mirror_previous as mirror


def _cut(page, part, code):
    if page.count(part) != 1:
        raise ValueError('STRIP_UNEXPECTED:' + code)
    return page.replace(part, '')


def strip(page):
    for part, code in ((search.SCRIPT, 'SEARCH_JS'), (search.STYLE, 'SEARCH_CSS'),
                       (mirror.SCRIPT, 'MIRROR_JS'), (mirror.STYLE, 'MIRROR_CSS'), (mirror.FUTURE, 'MIRROR_SLOT'),
                       ('window.uaCabShow=function(d){data=d;render();};', 'MIRROR_SHOW'),
                       ('document.dispatchEvent(new CustomEvent("ua-cab-data",{detail:data}));', 'MIRROR_EVENT'),
                       (manager.SCRIPT, 'MANAGER_JS'), (manager.STYLE, 'MANAGER_CSS'), (manager.SECTION, 'MANAGER_HTML')):
        page = _cut(page, part, code)
    if 'ua-manager-v' in page or 'ua-cab-mirror' in page or 'ua-cab-search' in page or 'uaCabShow' in page:
        raise ValueError('STRIP_LEFTOVER')
    return page
