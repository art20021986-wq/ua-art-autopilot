"""Мультимодальная доставка авто Грузия → Украина — записи CRM (GE-UA-CRM-001, владелец 14.12), без веба и Telegram.

Утверждено владельцем: картинки 29, 31, 32, 48, 49, 50 и макет кабинета владельца (замечания 1–7 от 11.12).
- orders: заявка клиента (машина, VIN, откуда, куда: Одесса или Киев). Номер маршрута UA-0001… ставит только система —
  при подтверждении первой оплаты, по порядку оплаты; изменить его нельзя.
- payments: подтверждённые владельцем/менеджером оплаты (50 % или 100 %, вторая половина) — с датой и временем.
- containers: мультимодальный маршрут № 001…: до 5 машин по очереди, номер GPS, этапы 2–9, «Закрыть маршрут».
- media: фото и видео по этапам (этап 1 и 9 — по машине, этапы 2–8 — по маршруту).
- feed: уведомления клиенту в кабинете (то же уходит в его Telegram-группу).
Одна база /home/Carix/logistics/logistics.db (SQLite, без WAL — сетевой диск). Только стандартная библиотека.
"""
from contextlib import closing
import datetime
from pathlib import Path
import re
import sqlite3
import zoneinfo

DB = Path('/home/Carix/logistics/logistics.db')
KYIV = zoneinfo.ZoneInfo('Europe/Kyiv')
PRICE = 1700  # стоимость маршрута до Одессы с брокером (владелец 10.12), 50/50 — 850 $
SEATS = 5  # машин в контейнере (макет: «места 1–5»)
DESTS = ('odesa', 'kyiv')
ORIGINS = ('Поти', 'Батуми', 'Рустави')
# 9 этапов (макет кабинета владельца, 11.12); этап 1 и 9 — по машине, 2–8 — по маршруту
STAGES = ('Приняли авто', 'Загрузка в контейнер, Поти', 'Поти → Батуми', 'Паром Батуми → Варна',
          'Варна: выгрузка, погрузка на контейнеровоз', 'Варна → Одесса', 'Таможня, Одесса',
          'Выгрузка на спецплощадке', 'Раскрытие контейнера')
# обязательные фото/видео (замечание 2 от 11.12): этап -> (фото, видео)
MANDATORY = {1: (True, True), 2: (True, True), 4: (True, False), 5: (True, True), 7: (True, True), 8: (True, True),
             9: (True, True)}
KINDS = ('photo', 'video')
SCHEMA = 1

# Тип маршрута (владелец 23.12, Картинка 65): мультимодальная логистика БЕЗ автовозов — два типа.
# Менеджер выбирает тип и порты на рабочей странице; клиент видит готовый маршрут в кабинете.
ROUTE_TYPES = ('container', 'roro')  # контейнеровоз | Ro-Ro (паром)
ROUTE_TYPE_LABEL = {'container': 'Контейнеровоз', 'roro': 'Ro-Ro'}
# Порты Ro-Ро: отправление — Грузия, прибытие — Европа (Картинка 65, утв. владельцем 23.12).
RORO_FROM = ('Поти', 'Батуми')
RORO_TO = ('Констанца', 'Варна')
# Порты контейнеровоза ещё НЕ утверждены владельцем (ждём список «откуда/куда») — не выдумываем (CLAUDE.md п.1).
CONTAINER_FROM = ()
CONTAINER_TO = ()
ROUTE_PORTS = {'roro': (RORO_FROM, RORO_TO), 'container': (CONTAINER_FROM, CONTAINER_TO)}


class Refused(ValueError):
    """Действие нельзя выполнить в текущем состоянии (код — в тексте)."""


def now():
    return datetime.datetime.now(KYIV).replace(microsecond=0).isoformat()


def route_label(number):
    return 'UA-%04d' % number if number else ''


def container_label(number):
    return '№ %03d' % number if number else ''


def _connect(db=None):
    path = Path(db or DB)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys = ON')
    connection.executescript('''
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS orders (
  id INTEGER PRIMARY KEY, phone TEXT NOT NULL, name TEXT NOT NULL DEFAULT '', car TEXT NOT NULL, vin TEXT NOT NULL,
  origin TEXT NOT NULL, dest TEXT NOT NULL, price INTEGER NOT NULL, note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL, created_by TEXT NOT NULL, route_no INTEGER UNIQUE, container_id INTEGER,
  accepted_at TEXT, accepted_by TEXT, ready_at TEXT, ready_by TEXT, cancelled_at TEXT);
CREATE TABLE IF NOT EXISTS payments (
  id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id), amount INTEGER NOT NULL,
  part TEXT NOT NULL, confirmed_at TEXT NOT NULL, confirmed_by TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS containers (
  id INTEGER PRIMARY KEY, formed_at TEXT NOT NULL, formed_by TEXT NOT NULL, gps TEXT NOT NULL DEFAULT '',
  gps_at TEXT, closed_at TEXT, closed_by TEXT,
  route_type TEXT, port_from TEXT, port_to TEXT);
CREATE TABLE IF NOT EXISTS stages (
  container_id INTEGER NOT NULL REFERENCES containers(id), stage INTEGER NOT NULL, done_at TEXT NOT NULL,
  done_by TEXT NOT NULL, via TEXT NOT NULL, PRIMARY KEY (container_id, stage));
CREATE TABLE IF NOT EXISTS media (
  id INTEGER PRIMARY KEY, order_id INTEGER, container_id INTEGER, stage INTEGER NOT NULL, kind TEXT NOT NULL,
  label TEXT NOT NULL DEFAULT '', file TEXT NOT NULL, size INTEGER NOT NULL, mime TEXT NOT NULL,
  at TEXT NOT NULL, by TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS feed (
  id INTEGER PRIMARY KEY, phone TEXT NOT NULL, order_id INTEGER, kind TEXT NOT NULL, args TEXT NOT NULL,
  at TEXT NOT NULL, seen INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS orders_phone ON orders(phone);
CREATE INDEX IF NOT EXISTS feed_phone ON feed(phone);
''')
    # Миграция существующей базы (поля типа маршрута у containers добавлены 23.12) — без потери данных.
    have = {row[1] for row in connection.execute('PRAGMA table_info(containers)')}
    for column in ('route_type', 'port_from', 'port_to'):
        if column not in have:
            connection.execute('ALTER TABLE containers ADD COLUMN %s TEXT' % column)
    connection.execute("INSERT OR IGNORE INTO meta VALUES ('schema', ?)", (str(SCHEMA),))
    return connection


def _text(value, limit):
    value = re.sub(r'\s+', ' ', str(value or '')).strip()
    if not value or len(value) > limit:
        raise Refused('field')
    return value


# ── заявки ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def create_order(phone, name, data, by, db=None):
    """Заявка клиента: машина, VIN (17 знаков), откуда, куда. Номер маршрута — позже, при оплате."""
    car = _text(data.get('car'), 80)
    vin = re.sub(r'\s', '', str(data.get('vin') or '')).upper()
    if not re.fullmatch(r'[A-HJ-NPR-Z0-9]{17}', vin):
        raise Refused('vin')
    origin, dest = str(data.get('origin') or ''), str(data.get('dest') or '')
    if origin not in ORIGINS or dest not in DESTS:
        raise Refused('field')
    note = re.sub(r'\s+', ' ', str(data.get('note') or '')).strip()[:300]
    with closing(_connect(db)) as connection, connection:
        if connection.execute('SELECT 1 FROM orders WHERE vin = ? AND cancelled_at IS NULL AND ready_at IS NULL',
                              (vin,)).fetchone():
            raise Refused('vin_twice')
        cursor = connection.execute(
            'INSERT INTO orders (phone, name, car, vin, origin, dest, price, note, created_at, created_by) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (str(phone), _text(name or '—', 80), car, vin, origin, dest, PRICE, note, now(), str(by)))
        return cursor.lastrowid


def cancel_order(order_id, db=None):
    """Убрать заявку, пока по ней нет оплаты."""
    with closing(_connect(db)) as connection, connection:
        row = _order_row(connection, order_id)
        if row['route_no'] is not None or row['cancelled_at']:
            raise Refused('state')
        connection.execute('UPDATE orders SET cancelled_at = ? WHERE id = ?', (now(), row['id']))


def _order_row(connection, order_id):
    row = connection.execute('SELECT * FROM orders WHERE id = ?', (int(order_id),)).fetchone()
    if row is None:
        raise Refused('not_found')
    return row


def paid(connection, order_id):
    return connection.execute('SELECT COALESCE(SUM(amount), 0) FROM payments WHERE order_id = ?',
                              (order_id,)).fetchone()[0]


def confirm_payment(order_id, part, by, db=None):
    """«✅ Подтвердить» оплату: part = half (50 %), full (100 %) или second (вторая половина).
    Первая подтверждённая оплата даёт номер маршрута по порядку. Дата и время ставятся сами."""
    with closing(_connect(db)) as connection, connection:
        row = _order_row(connection, order_id)
        if row['cancelled_at']:
            raise Refused('state')
        already = paid(connection, row['id'])
        half = row['price'] // 2
        amount = {'half': half, 'full': row['price'], 'second': row['price'] - already}.get(part)
        if amount is None or (part in ('half', 'full') and already) or (part == 'second' and not 0 < already < row['price']):
            raise Refused('payment')
        stamp = now()
        connection.execute('INSERT INTO payments (order_id, amount, part, confirmed_at, confirmed_by) VALUES (?, ?, ?, ?, ?)',
                           (row['id'], amount, part, stamp, str(by)))
        if row['route_no'] is None:
            number = connection.execute('SELECT COALESCE(MAX(route_no), 0) + 1 FROM orders').fetchone()[0]
            connection.execute('UPDATE orders SET route_no = ? WHERE id = ?', (number, row['id']))
        return {'amount': amount, 'at': stamp}


def accept_car(order_id, by, db=None):
    """Этап 1 «Приняли авто» — после фото и видео машины."""
    with closing(_connect(db)) as connection, connection:
        row = _order_row(connection, order_id)
        if row['route_no'] is None or row['accepted_at'] or row['cancelled_at']:
            raise Refused('state')
        _need_media(connection, 1, order_id=row['id'])
        connection.execute('UPDATE orders SET accepted_at = ?, accepted_by = ? WHERE id = ?', (now(), str(by), row['id']))


def _need_media(connection, stage, order_id=None, container_id=None):
    photo, video = MANDATORY.get(stage, (False, False))
    column, value = ('order_id', order_id) if order_id is not None else ('container_id', container_id)
    have = {r[0] for r in connection.execute('SELECT DISTINCT kind FROM media WHERE %s = ? AND stage = ?' % column,
                                             (value, stage))}
    if (photo and 'photo' not in have) or (video and 'video' not in have):
        raise Refused('media')


# ── маршруты (контейнеры) ───────────────────────────────────────────────────────────────────────────────────────────
def queue(db=None):
    """Принятые машины без маршрута — строго по порядку номеров."""
    with closing(_connect(db)) as connection:
        return [dict(r) for r in connection.execute(
            'SELECT * FROM orders WHERE accepted_at IS NOT NULL AND container_id IS NULL AND cancelled_at IS NULL '
            'ORDER BY route_no')]


def form_container(order_ids, by, db=None):
    """«🔓 Сформировать»: принятые машины из очереди (1–5) → маршрут № по порядку."""
    ids = [int(i) for i in order_ids]
    if not 0 < len(ids) <= SEATS or len(set(ids)) != len(ids):
        raise Refused('seats')
    with closing(_connect(db)) as connection, connection:
        waiting = [r['id'] for r in connection.execute(
            'SELECT id FROM orders WHERE accepted_at IS NOT NULL AND container_id IS NULL AND cancelled_at IS NULL '
            'ORDER BY route_no')]
        if not set(ids) <= set(waiting):
            raise Refused('queue')  # только принятые и ещё без маршрута; порядок очереди держит экран:
        # «✕ Убрать» любую машину (нет документов), «➕ Добавить» — следующую по очереди (владелец 10.12)
        cursor = connection.execute('INSERT INTO containers (formed_at, formed_by) VALUES (?, ?)', (now(), str(by)))
        for id_ in ids:
            connection.execute('UPDATE orders SET container_id = ? WHERE id = ?', (cursor.lastrowid, id_))
        return cursor.lastrowid


def attach_gps(container_id, number, db=None):
    """«📎 Прикрепить» номер GPS к маршруту."""
    number = re.sub(r'\s+', ' ', str(number or '')).strip()
    if not re.fullmatch(r'[0-9A-Za-z\- ]{4,40}', number):
        raise Refused('gps')
    with closing(_connect(db)) as connection, connection:
        row = _container_row(connection, container_id)
        if row['closed_at']:
            raise Refused('state')
        connection.execute('UPDATE containers SET gps = ?, gps_at = ? WHERE id = ?', (number, now(), row['id']))


def set_route(container_id, route_type, port_from, port_to, by, db=None):
    """Менеджер задаёт маршруту тип (контейнеровоз / Ro-Ro) и порты отправления и прибытия (Картинка 65).
    Порт отправления и прибытия берутся только из списков этого типа; контейнеровоз пока без портов (ждём владельца)."""
    if route_type not in ROUTE_TYPES:
        raise Refused('route_type')
    froms, tos = ROUTE_PORTS[route_type]
    if not froms or not tos:
        raise Refused('route_ports_unset')  # напр. контейнеровоз: списки портов ещё не утверждены владельцем
    port_from = _text(port_from, 40)
    port_to = _text(port_to, 40)
    if port_from not in froms or port_to not in tos:
        raise Refused('route_port')
    with closing(_connect(db)) as connection, connection:
        row = _container_row(connection, container_id)
        if row['closed_at']:
            raise Refused('state')
        connection.execute('UPDATE containers SET route_type = ?, port_from = ?, port_to = ? WHERE id = ?',
                           (route_type, port_from, port_to, row['id']))
        return {'route_type': route_type, 'port_from': port_from, 'port_to': port_to}


def route_summary(container):
    """Строка маршрута для показа: «Ro-Ro · Поти → Констанца». Пусто, если тип ещё не выбран."""
    route_type = (container or {}).get('route_type')
    if not route_type:
        return ''
    label = ROUTE_TYPE_LABEL.get(route_type, route_type)
    port_from = (container.get('port_from') or '').strip()
    port_to = (container.get('port_to') or '').strip()
    ports = ' · %s → %s' % (port_from, port_to) if port_from and port_to else ''
    return label + ports


def routes_meta():
    """Справочник для UI: типы, подписи и допустимые порты (для селекторов на рабочей странице)."""
    return {'types': list(ROUTE_TYPES), 'labels': dict(ROUTE_TYPE_LABEL),
            'ports': {key: {'from': list(froms), 'to': list(tos)} for key, (froms, tos) in ROUTE_PORTS.items()}}


def _container_row(connection, container_id):
    row = connection.execute('SELECT * FROM containers WHERE id = ?', (int(container_id),)).fetchone()
    if row is None:
        raise Refused('not_found')
    return row


def last_stage(connection, container_id):
    return connection.execute('SELECT COALESCE(MAX(stage), 1) FROM stages WHERE container_id = ?',
                              (container_id,)).fetchone()[0]


def stage_done(container_id, stage, by, via='hand', db=None):
    """«✅ Этап N выполнен» (2–8) — только следующий по порядку; обязательные фото/видео — при отметке вручную.
    По GPS (via='gps') этап отмечается и без фото (замечание 7)."""
    stage = int(stage)
    if not 2 <= stage <= 8 or via not in ('hand', 'gps'):
        raise Refused('stage')
    with closing(_connect(db)) as connection, connection:
        row = _container_row(connection, container_id)
        if row['closed_at'] or last_stage(connection, row['id']) != stage - 1:
            raise Refused('state')
        if via == 'hand':
            _need_media(connection, stage, container_id=row['id'])
        stamp = now()
        connection.execute('INSERT INTO stages VALUES (?, ?, ?, ?, ?)', (row['id'], stage, stamp, str(by), via))
        return stamp


def car_ready(order_id, by, db=None):
    """Этап 9 по машине: контейнер раскрыт, фото и видео есть → «Готово к выдаче» (Одесса) / «Готово к отправке в Киев»."""
    with closing(_connect(db)) as connection, connection:
        row = _order_row(connection, order_id)
        if row['container_id'] is None or row['ready_at'] or last_stage(connection, row['container_id']) < 8:
            raise Refused('state')
        _need_media(connection, 9, order_id=row['id'])
        connection.execute('UPDATE orders SET ready_at = ?, ready_by = ? WHERE id = ?', (now(), str(by), row['id']))


def close_route(container_id, by, db=None):
    """«🔒 Закрыть маршрут» — когда все машины маршрута готовы."""
    with closing(_connect(db)) as connection, connection:
        row = _container_row(connection, container_id)
        if row['closed_at']:
            raise Refused('state')
        if connection.execute('SELECT 1 FROM orders WHERE container_id = ? AND ready_at IS NULL', (row['id'],)).fetchone():
            raise Refused('not_ready')
        stamp = now()
        connection.execute('INSERT OR IGNORE INTO stages VALUES (?, 9, ?, ?, ?)', (row['id'], stamp, str(by), 'hand'))
        connection.execute('UPDATE containers SET closed_at = ?, closed_by = ? WHERE id = ?', (stamp, str(by), row['id']))


# ── фото и видео ────────────────────────────────────────────────────────────────────────────────────────────────────
def add_media(stage, kind, label, file, size, mime, by, order_id=None, container_id=None, db=None):
    stage = int(stage)
    if kind not in KINDS or not 1 <= stage <= 9 or (order_id is None) == (container_id is None):
        raise Refused('media')
    if (stage in (1, 9)) != (order_id is not None):
        raise Refused('media')
    with closing(_connect(db)) as connection, connection:
        if order_id is not None:
            _order_row(connection, order_id)
        else:
            _container_row(connection, container_id)
        cursor = connection.execute(
            'INSERT INTO media (order_id, container_id, stage, kind, label, file, size, mime, at, by) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (order_id, container_id, stage, kind, str(label or '')[:40], file, int(size), mime, now(), str(by)))
        return cursor.lastrowid


def media(media_id, db=None):
    with closing(_connect(db)) as connection:
        row = connection.execute('SELECT * FROM media WHERE id = ?', (int(media_id),)).fetchone()
        return dict(row) if row else None


def delete_media(media_id, db=None):
    """✕ убрать фото/видео (картинка 39: удалять и добавлять)."""
    with closing(_connect(db)) as connection, connection:
        row = connection.execute('SELECT * FROM media WHERE id = ?', (int(media_id),)).fetchone()
        if row is None:
            raise Refused('not_found')
        connection.execute('DELETE FROM media WHERE id = ?', (row['id'],))
        return dict(row)


def may_see_media(phone, item, db=None):
    """Клиент видит фото своей машины и фото маршрута, в котором его машина."""
    with closing(_connect(db)) as connection:
        if item['order_id'] is not None:
            row = connection.execute('SELECT phone FROM orders WHERE id = ?', (item['order_id'],)).fetchone()
            return bool(row and row['phone'] == phone)
        return connection.execute('SELECT 1 FROM orders WHERE container_id = ? AND phone = ?',
                                  (item['container_id'], phone)).fetchone() is not None


# ── уведомления ─────────────────────────────────────────────────────────────────────────────────────────────────────
def notify(phone, order_id, kind, args, db=None):
    import json
    with closing(_connect(db)) as connection, connection:
        connection.execute('INSERT INTO feed (phone, order_id, kind, args, at) VALUES (?, ?, ?, ?, ?)',
                           (phone, order_id, kind, json.dumps(args, ensure_ascii=False), now()))


def mark_seen(phone, db=None):
    with closing(_connect(db)) as connection, connection:
        connection.execute('UPDATE feed SET seen = 1 WHERE phone = ?', (phone,))


def clients_of_container(container_id, db=None):
    with closing(_connect(db)) as connection:
        return [dict(r) for r in connection.execute('SELECT * FROM orders WHERE container_id = ? ORDER BY route_no',
                                                    (int(container_id),))]


def order(order_id, db=None):
    with closing(_connect(db)) as connection:
        return dict(_order_row(connection, order_id))


# ── что показать ────────────────────────────────────────────────────────────────────────────────────────────────────
def _media_list(connection, where, args):
    return [{'id': r['id'], 'stage': r['stage'], 'kind': r['kind'], 'label': r['label'], 'at': r['at']}
            for r in connection.execute('SELECT * FROM media WHERE %s ORDER BY id' % where, args)]


def _order_view(connection, row):
    item = dict(row)
    item['route'] = route_label(row['route_no'])
    item['paid'] = paid(connection, row['id'])
    item['payments'] = [dict(p) for p in connection.execute('SELECT * FROM payments WHERE order_id = ? ORDER BY id',
                                                            (row['id'],))]
    item['media'] = _media_list(connection, 'order_id = ?', (row['id'],))
    item['container'] = None
    if row['container_id'] is not None:
        item['container'] = _container_view(connection, _container_row(connection, row['container_id']), cars=False)
    item['stage'] = _car_stage(item)
    return item


def _car_stage(item):
    """Сколько этапов пройдено машиной (0–9)."""
    if item['ready_at']:
        return 9
    if item['container']:
        return item['container']['stage']
    return 1 if item['accepted_at'] else 0


def _container_view(connection, row, cars=True):
    item = dict(row)
    item['label'] = container_label(row['id'])
    item['route_line'] = route_summary(item)  # «Ro-Ro · Поти → Констанца» или пусто
    item['stages'] = [dict(s) for s in connection.execute('SELECT * FROM stages WHERE container_id = ? ORDER BY stage',
                                                          (row['id'],))]
    item['stage'] = last_stage(connection, row['id'])
    item['media'] = _media_list(connection, 'container_id = ?', (row['id'],))
    if cars:
        item['cars'] = [_order_view_light(connection, r) for r in connection.execute(
            'SELECT * FROM orders WHERE container_id = ? ORDER BY route_no', (row['id'],))]
    return item


def _order_view_light(connection, row):
    item = dict(row)
    item['route'] = route_label(row['route_no'])
    item['paid'] = paid(connection, row['id'])
    item['media'] = _media_list(connection, 'order_id = ?', (row['id'],))
    return item


def client_view(phone, db=None):
    """«Кабинет логистики» клиента: его машины (без отменённых) и уведомления."""
    import json
    with closing(_connect(db)) as connection:
        cars = [_order_view(connection, r) for r in connection.execute(
            'SELECT * FROM orders WHERE phone = ? AND cancelled_at IS NULL ORDER BY id DESC', (phone,))]
        feed = [dict(r, args=json.loads(r['args'])) for r in connection.execute(
            'SELECT * FROM feed WHERE phone = ? ORDER BY id DESC LIMIT 50', (phone,))]
    for car in cars:  # клиенту — без служебного: кто нажимал
        for key in ('created_by', 'accepted_by', 'ready_by'):
            car.pop(key, None)
        for p in car['payments']:
            p.pop('confirmed_by', None)
        if car['container']:
            for key in ('formed_by', 'closed_by'):
                car['container'].pop(key, None)
            for s in car['container']['stages']:
                s.pop('done_by', None)
    return {'cars': cars, 'feed': feed, 'stages': STAGES, 'price': PRICE, 'routes': routes_meta()}


def staff_view(db=None):
    """Рабочий стол владельца и менеджера (одно и то же): шаги 1–6, GPS, архив, счётчики."""
    with closing(_connect(db)) as connection:
        orders = [_order_view_light(connection, r) for r in connection.execute(
            'SELECT * FROM orders WHERE cancelled_at IS NULL ORDER BY id')]
        for item in orders:
            item['payments'] = [dict(p) for p in connection.execute(
                'SELECT * FROM payments WHERE order_id = ? ORDER BY id', (item['id'],))]
        containers = [_container_view(connection, r) for r in connection.execute('SELECT * FROM containers ORDER BY id')]
    open_ = [c for c in containers if not c['closed_at']]
    todo = {
        'applications': [o['id'] for o in orders if o['route_no'] is None],
        'payments': [o['id'] for o in orders if o['route_no'] is None or 0 < o['paid'] < o['price']],
        'accept': [o['id'] for o in orders if o['route_no'] is not None and not o['accepted_at']],
        'form': [o['id'] for o in orders if o['accepted_at'] and o['container_id'] is None],
        'gps': [c['id'] for c in open_ if not c['gps']],
        'transit': [c['id'] for c in open_ if c['stage'] < 8],
        'open': [c['id'] for c in open_ if c['stage'] >= 8],
    }
    return {'orders': orders, 'containers': containers, 'todo': todo, 'stages': STAGES, 'mandatory': MANDATORY,
            'seats': SEATS, 'price': PRICE, 'routes': routes_meta()}


def stats(date_from, date_to, db=None):
    """«📊 Статистика» за период (замечание 6): маршруты всего, закрыто, не закрыто, машин, дней в среднем."""
    with closing(_connect(db)) as connection:
        rows = [dict(r) for r in connection.execute(
            'SELECT * FROM containers WHERE substr(formed_at, 1, 10) BETWEEN ? AND ? ORDER BY id', (date_from, date_to))]
        cars = 0
        for row in rows:
            row['cars'] = connection.execute('SELECT COUNT(*) FROM orders WHERE container_id = ?', (row['id'],)).fetchone()[0]
            cars += row['cars']
            row['stage'] = last_stage(connection, row['id'])
            row['days'] = None
            if row['closed_at']:
                start = datetime.datetime.fromisoformat(row['formed_at'])
                row['days'] = (datetime.datetime.fromisoformat(row['closed_at']) - start).days
    closed = [r for r in rows if r['closed_at']]
    days = [r['days'] for r in closed]
    return {'routes': rows, 'total': len(rows), 'closed': len(closed), 'open': len(rows) - len(closed), 'cars': cars,
            'avg_days': round(sum(days) / len(days), 1) if days else None}
