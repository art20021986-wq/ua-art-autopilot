"""Группа клиента в Telegram — тексты и кнопки (AUTOSEARCH-004, владелец 29.11, макет 51-AUTOSEARCH4-GROUP.png, «да»).

Одна ответственность — что пишет бот в группе клиента: название и описание группы, брендированное приветствие,
карточка подходящего авто (фото, авто, год, пробег, топливо, цена, страна, аукцион, день торгов) с кнопками
«🔎 Подробнее на сайте» и «💬 Спросить менеджера». Тексты по-русски (как приветствие владельца 17.11), разметка HTML
(core.telegram.org/bots/api#html-style). Чистые функции, без ввода-вывода.
"""
import datetime
from html import escape

import ua_lot_alerts as alerts

TITLE = 'Автоподбор авто · UA ART · %s'
DESCRIPTION = ('UA ART company — подбор и доставка автомобилей с аукционов Кореи, Японии и США под ключ. '
               'Здесь появляются авто по вашему запросу. uaart.com.ua')
FLAGS = {'korea': '🇰🇷 Корея', 'japan': '🇯🇵 Япония', 'usa': '🇺🇸 США'}
DAYS = ('пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс')
ASK = 'la:ask'
CAPTION = 1024  # предел подписи к фото
TEXT = {
    'bad_code': ('Ссылка для подключения группы устарела или уже использована. Откройте кабинет менеджера на сайте и '
                 'нажмите «📲 Підключити Telegram-групу» ещё раз.'),
    'ask': '❓ %s спрашивает об этом авто — менеджер ответит здесь.',
}


def title(name):
    """Название группы (до 128 знаков)."""
    return (TITLE % ' '.join(str(name).split()))[:128]


def welcome(name, rule, first=True):
    """Приветствие в группе (HTML). `first` — первый запрос клиента (группа только подключена)."""
    lines = ['<b>🛡 UA ART company · Автоподбор авто</b>', '']
    if first:
        lines += ['Здравствуйте, %s!' % escape(name), 'Мы создали эту группу, чтобы подобрать ваш автомобиль.', '']
    else:
        lines += ['%s, добавили ещё один запрос.' % escape(name), '']
    lines += ['🔍 <b>Ваш запрос:</b> %s' % escape(alerts.describe(rule)),
              '🌏 <b>Аукционы:</b> %s' % escape(alerts.auctions_text(rule)), '',
              'Как только подходящий автомобиль появится на торгах, мы сразу пришлём его сюда — с фото, пробегом, '
              'ценой и днём торгов.']
    if first:
        lines += ['', '👨‍💼 Ваши менеджеры — в этой группе, пишите в любое время.', '', 'С уважением,',
                  '<b>команда UA ART company</b>', 'uaart.com.ua']
    return '\n'.join(lines)


def found(count):
    return '🔥 <b>Сейчас на торгах — %d %s.</b> Ближайшие:' % (count, _cars(count))


def _cars(count):
    if count % 10 == 1 and count % 100 != 11:
        return 'подходящее авто'
    return 'подходящих авто'


def _day(day):
    """«2026-12-03» -> «чт 03.12»."""
    try:
        date = datetime.date.fromisoformat(day)
    except (TypeError, ValueError):
        return ''
    return '%s %02d.%02d' % (DAYS[date.weekday()], date.day, date.month)


def caption(lot):
    """Подпись к фото авто (HTML, до 1024 знаков)."""
    lines = ['🚗 <b>%s %s</b>' % (escape(lot['title']), lot['year'] or '')]
    place = [FLAGS[lot['country']]] + ([escape(lot['house'])] if lot.get('house') else [])
    day = _day(lot.get('day'))
    lines.append(' · '.join(place) + (' · торги <b>%s</b>' % day if day else ''))
    specs = ['🛣 %s км' % alerts._n(lot.get('mileage_km') or 0)]
    if lot.get('fuel'):
        specs.append('⛽ ' + alerts.WORDS[lot['fuel']][1])
    if lot.get('transmission') in ('AT', 'CVT'):
        specs.append('АКПП')
    lines.append(' · '.join(specs))
    lines.append('💵 старт ≈ <b>%s $</b>' % alerts._n(lot['start_usd']) if lot.get('start_usd') else '💵 цена уточняется')
    return '\n'.join(lines)[:CAPTION]


def buttons(lot):
    """Кнопки под авто: [(подпись, ссылка или None, callback или None)] одной строкой."""
    return [('🔎 Подробнее на сайте', lot['url'], None), ('💬 Спросить менеджера', None, ASK)]


def ask(first_name):
    return TEXT['ask'] % escape(first_name or 'Клиент')
