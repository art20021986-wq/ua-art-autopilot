"""Снять с «Мій кабінет» менеджерскую часть ua-manager-v13 побайтно (CRM-REMOVE-MANAGER-001, 26.12; manager_previous =
invite_autofill_001/cabinet_manager.py — v13); ничего не ставится обратно. Остальные слои (клиентський кабінет, форма
«Оформити доставку», mirror-v4, search/Автопідбір, join, ref, newstyle-client) остаются. Каждое место — ровно один раз.
Только при сборке."""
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
