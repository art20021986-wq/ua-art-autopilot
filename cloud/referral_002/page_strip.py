"""Снять с «Мій кабінет» менеджерскую часть ua-manager-v10 побайтно (REFERRAL-001 этап 2, 01.12; manager_previous =
client_search_001/cabinet_manager.py); затем ставится v11 с вкладкой «🎁 Рекомендації». Остальные слои (mirror-v4,
join-v2, search-v1, ref-v1) остаются. Каждое место — ровно один раз. Только при сборке."""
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
