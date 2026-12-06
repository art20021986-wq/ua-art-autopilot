"""Группа клиента в Telegram — тексты и кнопки (AUTOSEARCH-004, владелец 29.11, макет 51-AUTOSEARCH4-GROUP.png, «да»).

Одна ответственность — что пишет бот в группе клиента: название и описание группы, брендированное приветствие,
просьба об отзыве (одна кнопка «⭐ Оставить отзыв в Google»), карточка подходящего авто (фото, авто, год, пробег,
топливо, цена, страна, аукцион, день торгов) с кнопками
«🔎 Подробнее на сайте», «👍 Интересно» и «💬 Спросить менеджера»; ночью
(22:00–08:00 по Киеву) новые авто не присылаются — придут утром (владелец 29.11: «да»). Тексты по-русски (как приветствие владельца 17.11), разметка HTML
(core.telegram.org/bots/api#html-style). Чистые функции, без ввода-вывода.
CABINET-FIX-001 (владелец 30.11, картинка 2): группа автопокупки владельца — название как он написал, приветствие без
обращения к клиенту («🔍 Авто: …»), без просьбы об отзыве.
CLIENT-SEARCH-001 (владелец 01.12, макет 91 «да»): в приветствии — расшифровка выбранных букв оценки Кореи (тексты
korea_auction/ticker.py); подходящих авто сейчас нет — «⏳ Очікуйте, щойно з'явиться — надішлемо.» с кнопкой
«✏️ Змінити критерії пошуку» (кабинет) — по-украински, как сказал владелец.
"""
import datetime
import zoneinfo
from html import escape

import ua_lot_alerts as alerts

TITLE = '%s · Автоподбор UA ART'  # владелец 30.11, картинка 4: «Іван Петренко · Автоподбор UA ART»
DESCRIPTION = ('UA ART company — подбор и доставка автомобилей с аукционов Кореи, Японии и США под ключ. '
               'Здесь появляются авто по вашему запросу. uaart.com.ua')
FLAGS = {'korea': '🇰🇷 Корея', 'japan': '🇯🇵 Япония', 'usa': '🇺🇸 США'}
DAYS = ('пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс')
ASK = 'la:ask'
LIKE = 'la:like:'  # + <id запроса>:<страна:id лота> (до 64 байт)
KYIV = 'Europe/Kyiv'
QUIET = (22, 8)  # с 22:00 до 08:00 по Киеву
CAPTION = 1024  # предел подписи к фото
TEXT = {
    'bad_code': ('Ссылка для подключения группы устарела или уже использована. Откройте кабинет менеджера на сайте и '
                 'нажмите «📲 Підключити Telegram-групу» ещё раз.'),
    'ask': '❓ %s спрашивает об этом авто — менеджер ответит здесь.',
    'like': '👍 %s: интересно — %s. Менеджер свяжется с вами здесь.',
}


def title(name):
    """Название группы (до 128 знаков)."""
    return (TITLE % ' '.join(str(name).split()))[:128]


def hello(name):
    """GROUP-HELLO-001 (владелец 06.12, картинка 71 «да» 30.11, новый текст 06.12): клиент вошёл по приглашению, группа
    создана, поиска ещё нет — приветствие и что дальше: задать автоподбор в кабинете, авто будут приходить сюда."""
    return '\n'.join(['<b>🛡 UA ART company · Автоподбор авто</b>', '',
                      'Здравствуйте, %s!' % escape((str(name).split() or [''])[0]),
                      'Мы создали эту группу, чтобы подобрать ваш автомобиль.', '',
                      '🔍 <b>Что дальше:</b> задайте автоподбор в личном кабинете на сайте — марку, модель, годы и '
                      'бюджет.', '',
                      'Как только на аукционах Кореи, Японии или США появится автомобиль по вашим критериям, мы сразу '
                      'пришлём его сюда — с фото, пробегом, ценой и днём торгов.', '',
                      '👨‍💼 Ваши менеджеры — в этой группе, пишите в любое время.', '',
                      'С уважением,', '<b>команда UA ART company</b>', 'uaart.com.ua'])


def welcome(name, rule, first=True, purchase=False, greeted=False):
    """Приветствие в группе (HTML). `first` — первый запрос клиента (группа только подключена); `purchase` — группа
    автопокупки владельца; `greeted` — группе уже пришло hello() (тогда без повторного «Здравствуйте» и подписи)."""
    lines = ['<b>🛡 UA ART company · Автоподбор авто</b>', '']
    if purchase:
        lines += ['🔍 <b>Авто:</b> %s' % escape(alerts.describe(rule)),
                  '🌏 <b>Аукционы:</b> %s' % escape(alerts.auctions_text(rule)), '',
                  'Подходящие авто с торгов приходят сюда — с фото, пробегом, ценой и днём торгов.']
        return '\n'.join(lines)
    if first and not greeted:
        lines += ['Здравствуйте, %s!' % escape(name), 'Мы создали эту группу, чтобы подобрать ваш автомобиль.', '']
    elif not first:
        lines += ['%s, добавили ещё один запрос.' % escape(name), '']
    lines += ['🔍 <b>Ваш запрос:</b> %s' % escape(alerts.describe(rule)),
              '🌏 <b>Аукционы:</b> %s' % escape(alerts.auctions_text(rule))] + grade_lines(rule)
    if rule.get('wish'):
        lines.append('💬 <b>Пожелание:</b> %s' % escape(rule['wish']))
    lines += ['',
              'Как только подходящий автомобиль появится на торгах, мы сразу пришлём его сюда — с фото, пробегом, '
              'ценой и днём торгов.']
    if first and not greeted:
        lines += ['', '👨‍💼 Ваши менеджеры — в этой группе, пишите в любое время.', '', 'С уважением,',
                  '<b>команда UA ART company</b>', 'uaart.com.ua']
    return '\n'.join(lines)


# Расшифровка букв оценки Кореи — тексты утверждённой ленты аукционов (korea_auction/ticker.py, русские acc_*, ext_*)
ACCIDENT = {'A': 'без аварий, детали не менялись', 'B': 'рихтовали наружные детали',
            'C': 'меняли наружные детали или рихтовали каркас', 'D': 'меняли второстепенные детали каркаса',
            'E': 'меняли основные детали каркаса', 'F': 'утопленник, тотал, распил'}
EXTERIOR = {'A': 'ремонт не нужен', 'B': '1–3 детали под ремонт', 'C': '4–6 деталей под ремонт',
            'D': '7–9 деталей под ремонт', 'F': '10 и больше деталей под ремонт'}
WAIT = "⏳ Очікуйте, щойно з'явиться — надішлемо."
CHANGE_BUTTON = '✏️ Змінити критерії пошуку'
CHANGE_URL = 'https://www.uaart.com.ua/video/kabinet.html#cab-search'


def grade_lines(rule):
    """Строки приветствия с расшифровкой выбранных букв оценки Кореи; пусто, если оценка не выбрана."""
    korea = (rule.get('grades') or {}).get('korea') or {}
    lines = []
    for key, title, words in (('first', 'аварии', ACCIDENT), ('second', 'внешний вид сейчас', EXTERIOR)):
        if korea.get(key):
            lines.append('📊 <b>Оценка (%s):</b> %s' % (title, '; '.join('%s — %s' % (x, words[x]) for x in korea[key])))
    return lines


REVIEW_BUTTON = '⭐ Оставить отзыв в Google'
REVIEW_URL = 'https://www.uaart.com.ua/api/auction/r/%s'  # сайт отмечает переход и ведёт на отзывы Google


def review(name, sent):
    """Просьба об отзыве (макет 51-AUTOSEARCH4-REVIEW.png; владелец: одна кнопка; авто присылаются в любом случае)."""
    return ('⭐ <b>%s, нам важно ваше мнение</b>\n\n'
            'Мы уже подобрали для вас %d %s с аукционов. Если вам удобно получать подборку здесь — пожалуйста, оставьте '
            'короткий отзыв о UA ART в Google.\n\n'
            'Достаточно пары слов: как вам подбор авто, удобно ли получать предложения в Telegram, как работают '
            'менеджеры. Это займёт минуту и очень поможет нам.\n\nСпасибо, что выбираете UA ART! 🙏'
            % (escape(name), sent, _autos(sent)))


def _autos(count):
    if count % 10 == 1 and count % 100 != 11:
        return 'автомобиль'
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return 'автомобиля'
    return 'автомобилей'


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


def buttons(lot, request_id):
    """Кнопки под авто — строки [(подпись, ссылка или None, callback или None)]."""
    like = '%s%d:%s' % (LIKE, request_id, lot['key'])
    return [[('🔎 Подробнее на сайте', lot['url'], None)],
            [('👍 Интересно', None, like if len(like.encode()) <= 64 else ASK), ('💬 Спросить менеджера', None, ASK)]]


def like(first_name, title_line):
    return TEXT['like'] % (escape(first_name or 'Клиент'), escape(title_line))


def quiet(now=None):
    """Ночь по Киеву: новые авто не присылать."""
    try:
        zone = zoneinfo.ZoneInfo(KYIV)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        zone = datetime.timezone(datetime.timedelta(hours=2))
    hour = (now or datetime.datetime.now(datetime.timezone.utc)).astimezone(zone).hour
    return hour >= QUIET[0] or hour < QUIET[1]


def ask(first_name):
    return TEXT['ask'] % escape(first_name or 'Клиент')
