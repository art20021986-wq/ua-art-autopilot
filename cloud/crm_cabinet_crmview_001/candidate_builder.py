"""Срез C1 кабinета управления: вход «Управление CRM / логистики» (CRM-CRMVIEW-001).

Правит ОДИН живой файл video/logistika_work.html хирургически и ОБРАТИМО:
  • добавляет в <style> класс .crmhero;
  • вставляет в начало экрана «Мой кабинет» (S.home) баннер-вход
    «👑 Управление CRM / логистики» (ведёт на список маршрутов 'arch').
Больше ничего не трогается: ни другие экраны, ни /api/logistics, ни данные, ни бот.
Защита: если правка уже применена или якорь не единственный — отказ (fail-closed).
inverse() возвращает ТОЧНО исходную живую страницу (проверяется в smoke).
"""

TARGET = 'video/logistika_work.html'
TARGETS = (TARGET,)
NEW = ()
DEPENDENCY_SHA256 = {}
MARKER = 'crmhero'

CSS = ('.crmhero{display:block;width:100%;text-align:left;'
       'background:linear-gradient(100deg,#7a1f3d,#5e1230);color:#fff;border:0;'
       'border-radius:16px;padding:15px;margin:12px 0 4px;cursor:pointer}'
       '.crmhero .t{font-size:16px;font-weight:800}'
       '.crmhero .d{font-size:12px;opacity:.9;margin-top:4px}')
CSS_ANCHOR = '</style>'

# Вставляется как отдельный JS-строковый литерал в конкатенацию S.home,
# прямо перед блоком сводки '<div class="sum">'. HTML-атрибуты в двойных кавычках
# (строка JS — в одинарных), внутри нет одинарных кавычек — конкатенация корректна.
HERO = ('\'<div class="crmhero" data-go="arch">'
        '<div class="t">\U0001F451 Управление CRM / логистики</div>'
        '<div class="d">UA ART \u00b7 общая база \u00b7 все заявки, доставки и клиенты</div>'
        '</div>\'+')
HOME_ANCHOR = '\'<div class="sum">'


def targets(root):
    return TARGETS


def is_page(name):
    return name.endswith('.html')


def transform(html):
    if MARKER in html:
        raise ValueError('CRMVIEW_ALREADY_APPLIED')
    if html.count(CSS_ANCHOR) != 1:
        raise ValueError('CRMVIEW_STYLE_ANCHOR:%d' % html.count(CSS_ANCHOR))
    if html.count(HOME_ANCHOR) != 1:
        raise ValueError('CRMVIEW_HOME_ANCHOR:%d' % html.count(HOME_ANCHOR))
    html = html.replace(CSS_ANCHOR, CSS + CSS_ANCHOR, 1)
    html = html.replace(HOME_ANCHOR, HERO + HOME_ANCHOR, 1)
    return html


def inverse(html):
    return html.replace(CSS, '', 1).replace(HERO, '', 1)


def build(source, dependencies):
    return {TARGET: transform(source[TARGET].decode('utf-8')).encode('utf-8')}
