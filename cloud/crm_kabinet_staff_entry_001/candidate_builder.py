"""Срез CRM-KBSTAFF-001: вход управляющего в CRM из личного кабинета.

На живой странице video/kabinet.html кнопка «Кабінет власника ›» → CRM
(logistika_work.html) показывается только при staff И отсутствии своих авто
(`D.staff&&!(D.cars||[]).length`). Владелец/управляющий, у которого заведено
своё авто, из-за второго условия видит клиентскую кнопку и НЕ видит CRM.

Хирургически и ОБРАТИМО снимаем условие «нет авто» у staff: каждое из трёх
вхождений `D.staff&&!(D.cars||[]).length` → `D.staff/*kbstaff-v1*/`. Комментарий
в JS инертен (выражение по-прежнему = D.staff) и служит уникальным маркером и
точкой обратного патча. Клиентов (staff=false) это не трогает; режим «зайти от
лица» (acting→d.staff=false) сохраняется. inverse() возвращает прежние байты 1-в-1.
Бэкенд, /api/logistics, другие страницы, данные и бот не трогаются.
"""

TARGET = 'video/kabinet.html'
TARGETS = (TARGET,)
NEW = ()
DEPENDENCY_SHA256 = {}
MARKER = '/*kbstaff-v1*/'

# Точное живое условие «staff и нет авто» — якорь (встречается ровно 3 раза:
# href кнопки, текст кнопки, ранний return перед клиентской плиткой).
OLD = 'D.staff&&!(D.cars||[]).length'
# Снимаем условие «нет авто»; маркер делает замену уникальной и обратимой.
NEW_FN = 'D.staff' + MARKER
COUNT = 3


def targets(root):
    return TARGETS


def is_page(name):
    return name.endswith('.html')


def transform(html):
    if MARKER in html:
        raise ValueError('KBSTAFF_ALREADY_APPLIED')
    if 'var API="/api/logistics/my"' not in html:
        raise ValueError('KBSTAFF_PREREQ_MISSING')
    if html.count(OLD) != COUNT:
        raise ValueError('KBSTAFF_ANCHOR:%d' % html.count(OLD))
    out = html.replace(OLD, NEW_FN)
    if out.count(NEW_FN) != COUNT or OLD in out:
        raise ValueError('KBSTAFF_POSTSTATE')
    return out


def inverse(html):
    return html.replace(NEW_FN, OLD)


def build(source, dependencies):
    return {TARGET: transform(source[TARGET].decode('utf-8')).encode('utf-8')}
