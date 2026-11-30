"""Снять с «Мій кабінет» прежнюю менеджерскую часть ua-manager-v7 побайтно (CABINET-FIX-001 этап 3; manager_previous =
cabinet_fix_002/cabinet_manager.py). Слой ua-cab-mirror-v2 остаётся; затем — v8 и вход через Google (cabinet_join). Каждое место — ровно один раз, иначе сборка
останавливается. Используется только при сборке пакета."""
import manager_previous as manager


def _cut(page, part, code):
    if page.count(part) != 1:
        raise ValueError('STRIP_UNEXPECTED:' + code)
    return page.replace(part, '')


def strip(page):
    for part, code in ((manager.SCRIPT, 'MANAGER_JS'), (manager.STYLE, 'MANAGER_CSS'), (manager.SECTION, 'MANAGER_HTML')):
        page = _cut(page, part, code)
    if 'ua-manager-v' in page:
        raise ValueError('STRIP_LEFTOVER')
    return page
