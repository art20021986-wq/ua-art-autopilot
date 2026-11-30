"""Delivery days to Kyiv by the car's country (JAPAN-TERMS-001, owner 2026-11-30: «зафиксируй во всю структуру сайта»).

One place for the numbers of cloud/terms_by_country.md that the card pages count with:
- Korea (as before): from the ferry departure 75 days; from leaving Georgia 15 days.
- Japan: ferry 2 months (60) + in Georgia 1 month (30) + Georgia → Ukraine 3 weeks (21) = 111 from the ferry departure;
  from leaving Georgia 21 days.
The country comes from ua_country_site (the CRM car_country table); anything unknown counts as Korea, so Korean cards
keep every number they had. short_texts() gives a Japanese stage-3 text the same short form the cards already use.
"""
import re

KOREA, JAPAN = 'korea', 'japan'
SEA_TO_KYIV = {KOREA: 75, JAPAN: 60 + 30 + 21}
GEORGIA_TO_KYIV = {KOREA: 15, JAPAN: 21}


def country(row):
    try:
        import ua_country_site
        value = ua_country_site.country(row or {})
    except Exception:
        return KOREA
    return value if value in SEA_TO_KYIV else KOREA


def sea_days(row):
    return SEA_TO_KYIV[country(row)]


def georgia_days(row):
    return GEORGIA_TO_KYIV[country(row)]


def _one(number):
    return number % 10 == 1 and number % 100 != 11


def _few(number):
    return number % 10 in (2, 3, 4) and number % 100 not in (12, 13, 14)


def calendar_days(number, lang):
    """«15 календарных дней» / «21 календарного дня» (after «в течение», «до»; uk: «протягом», «до»)."""
    if lang == 'uk':
        return '%d %s' % (number, 'календарного дня' if _one(number) else 'календарних днів')
    return '%d %s' % (number, 'календарного дня' if _one(number) else 'календарных дней')


def days(number, lang):
    """«15 дней» / «21 день» / «22 дня» (uk: днів / день / дні)."""
    words = ('день', 'дні', 'днів') if lang == 'uk' else ('день', 'дня', 'дней')
    return '%d %s' % (number, words[0] if _one(number) else words[1] if _few(number) else words[2])


_SHORT = (
    (re.compile(r'После внесения предоплаты 500 \$ автомобиль прибудет в Киев в течение (\d+ календарн\w+ д\w+)\. '
                r'Точная дата появится после внесения предоплаты\.'),
     r'До Киева — до \1 после бронирования за 500 $. Точную дату укажем после отправки.'),
    (re.compile(r'Після внесення передоплати 500 \$ автомобіль прибуде до Києва протягом (\d+ календарн\w+ д\w+)\. '
                r'Точна дата з’явиться після внесення передоплати\.'),
     r'До Києва — до \1 після бронювання за 500 $. Точну дату вкажемо після відправлення.'),
)


def short_texts(block):
    """The long stage-3 texts with any number of days -> the short form (Korean 15-day texts are already short)."""
    for pattern, short in _SHORT:
        block = pattern.sub(short, block)
    return block
