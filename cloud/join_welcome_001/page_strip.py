"""Снять с «Мій кабінет» слой входа ua-cab-join-v3 побайтно (JOIN-WELCOME-001, 07.12; join_previous =
join_text_001/cabinet_join.py); затем ставится ua-cab-join-v4 (сразу в кабинет, приветствие, группа открывается сама).
Остальные слои (manager-v12, mirror-v4, search-v1, ref-v1) остаются. Каждое место — ровно один раз. Только при сборке."""
import join_previous as join


def _cut(page, part, code):
    if page.count(part) != 1:
        raise ValueError('STRIP_UNEXPECTED:' + code)
    return page.replace(part, '')


def strip(page):
    for part, code in ((join.SCRIPT, 'JOIN_JS'), (join.STYLE, 'JOIN_CSS'), (join.SLOT, 'JOIN_SLOT')):
        page = _cut(page, part, code)
    if 'ua-cab-join-v' in page:
        raise ValueError('STRIP_LEFTOVER')
    return page
