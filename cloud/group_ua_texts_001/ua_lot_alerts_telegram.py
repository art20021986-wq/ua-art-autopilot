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
korea_auction/ticker.py); подходящих авто сейчас нет — текст WAIT с кнопкой «✏️ Змінити критерії пошуку» (кабинет).
UA-TEXTS-001 (владелец 09.12, Картинка 1, вариант A): клиентские тексты группы — hello()/welcome() (клиентская ветка),
WAIT и расшифровки оценки — на украинском, слово-в-слово по утверждённому. Ветка автопокупки владельца (purchase) и все
прочие тексты оставлены как были. Повтор WAIT раз в 7 дней — в ua_lot_alerts_bot.py.
"""
import datetime
import zoneinfo
from html import escape

import ua_lot_alerts as alerts

TITLE = '%s · UA ART'  # владелец 10.12: шапка = «Имя Фамилия · UA ART» (компания, не услуга — в группе могут быть разные услуги). Заменяет вид 30.11 «… · Автоподбор UA ART».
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
    """UA-TEXTS-001 (владелец 09.12, Картинка 1, вариант A): клиент вошёл по приглашению, группа создана, поиска ещё нет —
    украинское привітання владельца + функциональная строка «задайте параметри в кабінеті» (без неё клиент без поиска не
    знает, что делать дальше). Текст привітання — слово-в-слово владельца; `name` подаётся из бота (вокатив/номінатив)."""
    return '\n'.join(['Вітаємо, %s! 👋' % escape(name),
                      'Це ваша персональна група з підбору автомобілів від UA ART COMPANY.', '',
                      '🔍 <b>Щоб ми почали підбір</b>, задайте параметри в особистому кабінеті на сайті — марку, модель, '
                      'роки та бюджет.', '',
                      "Щойно за вашим запитом з'явиться відповідний автомобіль, він автоматично надійде сюди — з фото, "
                      "ціною під ключ та всіма деталями. Будемо на зв'язку."])


def welcome(name, rule, first=True, purchase=False, greeted=False):
    """Приветствие в группе (HTML). `first` — первый запрос клиента (группа только подключена); `purchase` — группа
    автопокупки владельца; `greeted` — группе уже пришло hello() (тогда без повторного привітання).
    UA-TEXTS-001 (владелец 09.12, Картинка 1, вариант A): клиентский путь на украинском — привітання владельца
    слово-в-слово + эхо запроса; ветка purchase (автопокупка владельца) оставлена БАЙТ-В-БАЙТ (русская)."""
    if purchase:
        lines = ['<b>🛡 UA ART company · Автоподбор авто</b>', '']
        lines += ['🔍 <b>Авто:</b> %s' % escape(alerts.describe(rule)),
                  '🌏 <b>Аукционы:</b> %s' % escape(alerts.auctions_text(rule)), '',
                  'Подходящие авто с торгов приходят сюда — с фото, пробегом, ценой и днём торгов.']
        return '\n'.join(lines)
    lines = []
    if first and not greeted:
        lines += ['Вітаємо, %s! 👋' % escape(name),
                  "Це ваша персональна група з підбору автомобілів від UA ART COMPANY. Щойно за вашим запитом "
                  "з'явиться відповідний автомобіль, він автоматично надійде сюди — з фото, ціною під ключ та всіма "
                  "деталями. Будемо на зв'язку.", '']
    elif not first:
        lines += ['%s, додали ще один запит.' % escape(name), '']
    lines += ['🔍 <b>Ваш запит:</b> %s' % escape(alerts.describe(rule)),
              '🌏 <b>Аукціони:</b> %s' % escape(alerts.auctions_text(rule))] + grade_lines(rule)
    if rule.get('wish'):
        lines.append('💬 <b>Побажання:</b> %s' % escape(rule['wish']))
    return '\n'.join(lines)


# Расшифровка букв оценки Кореи (UA-TEXTS-001: на украинском, как весь клиентский текст в группе)
ACCIDENT = {'A': 'без аварій, деталі не змінювались', 'B': 'рихтували зовнішні деталі',
            'C': 'міняли зовнішні деталі або рихтували каркас', 'D': 'міняли другорядні деталі каркаса',
            'E': 'міняли основні деталі каркаса', 'F': 'утопленик, тотал, розпил'}
EXTERIOR = {'A': 'ремонт не потрібен', 'B': '1–3 деталі під ремонт', 'C': '4–6 деталей під ремонт',
            'D': '7–9 деталей під ремонт', 'F': '10 і більше деталей під ремонт'}
# UA-TEXTS-001 (владелец 09.12, Картинка 1): «поки не знайдено» — слово-в-слово утверждённый текст.
WAIT = ('На жаль, за вашим запитом автомобіль поки не знайдено. Ми працюємо над збільшенням кількості аукціонів '
        'у всьому світі — найближчим часом ваш автомобіль буде знайдено.')
CHANGE_BUTTON = '✏️ Змінити критерії пошуку'
CHANGE_URL = 'https://www.uaart.com.ua/video/kabinet.html#cab-search'


def grade_lines(rule):
    """Строки приветствия с расшифровкой выбранных букв оценки Кореи; пусто, если оценка не выбрана (UA-TEXTS-001: укр.)."""
    korea = (rule.get('grades') or {}).get('korea') or {}
    lines = []
    for key, title, words in (('first', 'аварії', ACCIDENT), ('second', 'зовнішній вигляд зараз', EXTERIOR)):
        if korea.get(key):
            lines.append('📊 <b>Оцінка (%s):</b> %s' % (title, '; '.join('%s — %s' % (x, words[x]) for x in korea[key])))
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
