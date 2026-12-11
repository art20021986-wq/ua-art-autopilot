"""Снять с «Мій кабінет» прежний слой поиска клиента ua-cab-search-v1 побайтно (CABINET-SEARCH-V2, владелец 11.12;
search_previous = client_search_001/cabinet_search.py); затем ставится ua-cab-search-v2 (сворачиваемые «Новий пошук» и
збережені запити, точний пробіг, редагування). Остальные слои (join-v4, mirror-v4, manager-v12, ref-v1) остаются.
Каждое место — ровно один раз, иначе сборка останавливается. Только при сборке."""
import search_previous as search


def _cut(page, part, code):
    if page.count(part) != 1:
        raise ValueError('STRIP_UNEXPECTED:' + code)
    return page.replace(part, '')


def strip(page):
    for part, code in ((search.STYLE, 'SEARCH_CSS'), (search.SCRIPT, 'SEARCH_JS')):
        page = _cut(page, part, code)
    if 'ua-cab-search-v' in page:
        raise ValueError('STRIP_LEFTOVER')
    return page
