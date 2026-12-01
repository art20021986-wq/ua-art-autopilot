"""Чат ставок (BID-CHAT-001, владелец 01.12, макеты 87/88 «да») — тексты и кнопки.

Одна ответственность — что пишет бот в группе автопокупки владельца: карточка лота для ставки, план ставок на день,
напоминание за 15 минут до торгов, свёрнутая строка «ставку поставил», следующая ставка, результат торгов.
Только Корея; по-русски (владелец 01.12: «На русском»); Telegram не красит текст — первая строка «🔴 СТАВКА НЕ ВЫШЕ»
заглавными жирными. Время торгов в lots.json — корейское; показываем «Корея / Киев». Чистые функции, без ввода-вывода.
"""
import datetime
import zoneinfo
from html import escape

KOREA = 'Asia/Seoul'
KYIV = 'Europe/Kyiv'
DAYS = ('пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс')
COLORS = {'white': 'белый', 'black': 'черный', 'gray': 'серый', 'silver': 'серебристый', 'blue': 'синий',
          'red': 'красный', 'brown': 'коричневый', 'beige': 'бежевый', 'green': 'зеленый', 'yellow': 'желтый',
          'orange': 'оранжевый'}
FUELS = {'gasoline': 'бензин', 'diesel': 'дизель', 'hybrid': 'гибрид', 'lpg': 'газ', 'electric': 'электро',
         'hydrogen': 'водород'}
PUT, WON, LOST = 'bc:put:', 'bc:won:', 'bc:lost:'  # + id ставки
CAPTION = 1024


def zone(name):
    try:
        return zoneinfo.ZoneInfo(name)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        return datetime.timezone(datetime.timedelta(hours=9 if name == KOREA else 2))


def start(value):
    """«2026/12/03 13:00» (время Кореи) -> aware datetime или None."""
    try:
        return datetime.datetime.strptime(str(value)[:16].replace('-', '/'), '%Y/%m/%d %H:%M').replace(
            tzinfo=zone(KOREA))
    except ValueError:
        return None


def n(number):
    return '{:,}'.format(int(number)).replace(',', ' ')


def _day(moment):
    return '%s %02d.%02d' % (DAYS[moment.weekday()], moment.day, moment.month)


def kyiv(moment):
    return moment.astimezone(zone(KYIV))


def house(value):
    """Короткое имя аукциона для плана: «Kolon Auto Auction» -> «Kolon»."""
    return (str(value or '').split() or ['—'])[0]


def card(lot, cap_usd):
    """Карточка лота для ставки (HTML, макет 87)."""
    when = start(lot.get('auction_start'))
    lines = ['🔴 <b>СТАВКА НЕ ВЫШЕ: %s $</b>' % n(cap_usd),
             '<b>%s</b>' % ' · '.join(escape(str(x)) for x in (lot.get('title'), lot.get('year')) if x),
             '🇰🇷 <b>%s · Лот № %s</b>' % (escape(lot.get('house') or '—'), escape(lot.get('lot_no') or '—'))]
    if when:
        lines.append('🗓 Торги: %s · %s Корея / %s Киев' % (_day(when), when.strftime('%H:%M'),
                                                           kyiv(when).strftime('%H:%M')))
    specs = ['📊 Оценка %s' % escape(lot['score']) if lot.get('score') else '📊 Оценка —',
             '%s км' % n(lot.get('mileage_km') or 0)]
    engine = ('%.1f ' % (lot['engine_cc'] / 1000.0) if lot.get('engine_cc') else '') + FUELS.get(lot.get('fuel'), '')
    if engine.strip():
        specs.append(engine.strip())
    if lot.get('color') in COLORS:
        specs.append(COLORS[lot['color']])
    lines.append(' · '.join(specs))
    if lot.get('start_usd'):
        lines.append('💵 Старт: %s $' % n(lot['start_usd']))
    lines.append('🆔 %s' % escape(str(lot.get('id') or '')))
    return '\n'.join(lines)[:CAPTION]


def card_buttons(bid_id, url):
    return [[('🔎 Лот на сайте', url, None)], [('✅ Поставил', None, '%s%d' % (PUT, bid_id))]]


def put_buttons(bid_id):
    return [[('✅ Поставил', None, '%s%d' % (PUT, bid_id))]]


def result_buttons(bid_id):
    return [[('🏆 Выиграли', None, '%s%d' % (WON, bid_id)), ('✖ Не выиграли', None, '%s%d' % (LOST, bid_id))]]


def reminder(bid):
    """За 15 минут до торгов (макет 88, шаг 2)."""
    return '\n'.join(['⏰ <b>Через 15 мин</b> · 🇰🇷 %s · <b>Лот № %s</b>' % (escape(house(bid['house'])),
                                                                         escape(bid['lot_no'] or '—')),
                      '🔴 <b>СТАВКА НЕ ВЫШЕ: %s $</b>' % n(bid['cap_usd']), escape(bid['summary'])])


def placed(bid):
    """Свёрнутая строка после «✅ Поставил» (макет 88, шаг 3)."""
    at = datetime.datetime.fromisoformat(bid['placed_at'])
    return '\n'.join(['✅ <b>Лот № %s</b> · ставку поставил %s · %s' % (escape(bid['lot_no'] or '—'), escape(bid['by_name']),
                                                                      kyiv(at).strftime('%H:%M')),
                      'предел %s $ · 🎥 видео: ответьте на это сообщение видео (по желанию)' % n(bid['cap_usd'])])


def following(bid):
    """«➡️ Следующая ставка» (макет 88, шаг 3)."""
    when = start(bid['start'])
    return '➡️ <b>Следующая ставка:</b> 🇰🇷 %s · Лот № %s · в %s · <b>до %s $</b>' % (
        escape(house(bid['house'])), escape(bid['lot_no'] or '—'), kyiv(when).strftime('%H:%M') if when else '—',
        n(bid['cap_usd']))


def won(bid):
    head = '🏆 <b>Лот № %s — выиграли</b>' % escape(bid['lot_no'] or '—')
    if bid.get('price_usd'):
        head += ' за %s $' % n(bid['price_usd'])
    lines = [head + ' · ' + escape(bid['result_by'] or '')]
    if not bid.get('price_usd'):
        lines.append('цену напишите ответом на это сообщение — бот запомнит')
    return '\n'.join(lines)


def lost(bid):
    return '✖ <b>Лот № %s — не выиграли</b> · %s' % (escape(bid['lot_no'] or '—'), escape(bid['result_by'] or ''))


def plan(bids, today):
    """План ставок на день (закреплён, обновляется сам; макет 88, шаг 1). `bids` — ставки дня по времени и номеру."""
    lines = ['📋 <b>План ставок · %s</b> (время — Киев)' % _day(today)]
    for bid in bids:
        when = start(bid['start'])
        mark = '✅ ' if bid['status'] != 'sent' else ''
        lines.append('%s<b>%s</b> 🇰🇷 %s · Лот № %s · %s · <b>до %s $</b>' % (
            mark, kyiv(when).strftime('%H:%M') if when else '—', escape(house(bid['house'])),
            escape(bid['lot_no'] or '—'), escape(bid['title']), n(bid['cap_usd'])))
    done = sum(1 for bid in bids if bid['status'] != 'sent')
    rest = [bid for bid in bids if bid['status'] == 'sent']
    tail = 'Поставлено %d из %d' % (done, len(bids))
    if rest:
        when = start(rest[0]['start'])
        tail += ' · ⏳ следующая: 🇰🇷 Лот № %s в %s' % (escape(rest[0]['lot_no'] or '—'),
                                                       kyiv(when).strftime('%H:%M') if when else '—')
    lines.append(tail)
    return '\n'.join(lines)


def price(text):
    """«14 800», «14800$», «$14,800» -> 14800; иначе None."""
    digits = ''.join(ch for ch in str(text or '') if ch.isdigit())
    if not digits or len(digits) > 7 or any(ch.isalpha() for ch in str(text)):
        return None
    return int(digits) or None


# Расшифровка оценки (координатор 01.12 по просьбе владельца): тексты из утверждённой ленты аукционов
# korea_auction/ticker.py (legend_title, acc, acc_A…acc_F, ext, ext_A…ext_F, русские), по правилам аукционов Кореи.
LEGEND = '\n'.join([
    '<b>🇰🇷 Оценка состояния — аукционы Кореи</b>', '',
    '<b>1-я буква оценки — аварии</b>',
    'A — без аварий, детали не менялись',
    'B — рихтовали наружные детали',
    'C — меняли наружные детали или рихтовали каркас',
    'D — меняли второстепенные детали каркаса',
    'E — меняли основные детали каркаса',
    'F — утопленник, тотал, распил', '',
    '<b>2-я буква — внешний вид сейчас</b>',
    'A — ремонт не нужен',
    'B — 1–3 детали под ремонт',
    'C — 4–6 деталей под ремонт',
    'D — 7–9 деталей под ремонт',
    'F — 10 и больше деталей под ремонт'])

VIDEO_SAVED = '🎥 Видео ставки сохранено.'
PRICE_SAVED = '💾 Цена записана: %s $.'
