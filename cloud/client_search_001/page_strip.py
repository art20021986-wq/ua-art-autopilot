"""Снять с «Мій кабінет» прежнюю менеджерскую часть ua-manager-v9 побайтно (CLIENT-SEARCH-001, 01.12;
manager_previous = cabinet_fix_004/cabinet_manager.py); затем ставится v10 с палитрой. Слой клиента ua-cab-mirror-v4 и
вход через Google (join-v1) остаются. Каждое место — ровно один раз, иначе сборка останавливается. Только при сборке."""
import manager_previous as manager


def _cut(page, part, code):
    if page.count(part) != 1:
        raise ValueError('STRIP_UNEXPECTED:' + code)
    return page.replace(part, '')


def strip(page):
    for part, code in ((manager.SCRIPT, 'MANAGER_JS'), (manager.STYLE, 'MANAGER_CSS'), (manager.SECTION, 'MANAGER_HTML')):
        page = _cut(page, part, code)
    if 'ua-manager-v' in page or 'ua-cab-search-v' in page:
        raise ValueError('STRIP_LEFTOVER')
    return page
