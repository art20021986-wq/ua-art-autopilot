"""Автопоиск лотов — записи и сверка (AUTOSEARCH-004, владелец 29.11), без Telegram и веба.

Владелец 29.11: «объедини нашу систему менеджментства в одну систему»; «клиентов давай с чистого листа»; «человеку нужны
определённые параметры автомобиля, определённые аукционы, чтобы ему в группу… приходила по нему информация. В Telegram».
- contacts: общая база клиентов всех менеджеров сайта (кто добавил, имя, телефон и/или @ник Telegram) и группа Telegram
  клиента (chat_id, название, ссылка-приглашение, одноразовый код привязки);
- requests: запрос на поиск клиента: критерии как фильтры korea.html + аукционы (korea, japan, usa);
- posted: какие лоты по запросу бот уже прислал в группу (каждый лот — один раз, ключ «страна:id»); приветствие —
  requests.welcomed;
- отзыв (владелец 29.11): после 15 авто с прошлой просьбы (редкий запрос — раз в 30 дней, если пришло хотя бы 3 авто)
  бот просит отзыв в Google, пока клиент не
  нажмёт «⭐ Оставить отзыв в Google» (ссылка через сайт, contacts.review_*); авто присылаются в любом случае;
- likes: какие авто клиент отметил «👍 Интересно» в группе (владелец 29.11: «да»);
- questions: вопросы клиентов «💬 Спросить менеджера» и ответ — первое сообщение в группе другого человека после
  вопроса (владелец 29.11: «считать количество вопросов и ответов»);
- views: какие лоты открывали на korea.html вошедшие клиенты (как раньше).
Одна база /home/Carix/auction_clients/alerts.db (SQLite, без WAL — сетевой диск). Сверка — чистая функция matches().
CABINET-FIX-001 (владелец 30.11, картинки 2, 77, 78): группа автопокупки владельца — контакт без телефона и ника с
участниками (members: до 5 @ников), в неё добавляются ещё авто (запросы); оценка состояния в условиях — по странам:
Корея — две буквы (1-я — аварии A–F, 2-я — кузов A,B,C,D,F; у K-Car вторая — цифра, по ней пока не отсекаем), Япония —
6, 5, 4.5, 4, 3.5, 3, R, США — на ходу (Run & Drive) и основное повреждение IAAI. Лот без оценки при выбранной оценке не подходит.
Версия схемы 4: прежние клиенты, запросы и отправки (AUTOSEARCH-003, WhatsApp) удаляются — владелец 29.11: «удаляя
старых клиентов, они не нужны». Просмотры (views) остаются.
"""
from contextlib import closing
import datetime
import json
from pathlib import Path
import re
import secrets
import sqlite3

DB = Path('/home/Carix/auction_clients/alerts.db')
LOTS = Path('/home/Carix/video/korea/lots.json')  # учёт просмотров korea.html (read_lots)
MAX_REQUESTS = 10  # на одного клиента (владелец 17.11: «До 10 сохраненных поисков»)
AUCTIONS = ('korea', 'japan', 'usa')
FUELS = ('gasoline', 'diesel', 'hybrid', 'lpg', 'electric', 'hydrogen')
COLORS = ('white', 'black', 'gray', 'silver', 'blue', 'red', 'brown', 'beige', 'green', 'yellow', 'orange', 'other')
NUMBERS = ('year_from', 'year_to', 'km_max', 'usd_max')
# CLIENT-SEARCH-001 (владелец 01.12, макет 91 / палитра 61 «да»): «Усі кольори» / «Усі кольори, крім…» / «Тільки обрані»
COLOR_MODES = ('all', 'except', 'only')
GENITIVE = {'white': ('білого', 'белого'), 'black': ('чорного', 'черного'), 'gray': ('сірого', 'серого'),
            'silver': ('сріблястого', 'серебристого'), 'blue': ('синього', 'синего'), 'red': ('червоного', 'красного'),
            'brown': ('коричневого', 'коричневого'), 'beige': ('бежевого', 'бежевого'), 'green': ('зеленого', 'зеленого'),
            'yellow': ('жовтого', 'желтого'), 'orange': ('помаранчевого', 'оранжевого'),
            'other': ('іншого кольору', 'другого цвета')}
MEMBERS = 6  # @ников в группе автопокупки (владелец 30.11: «до 5 ников», затем «шестой уже добавь»)
KOREA_FIRST, KOREA_SECOND = ('A', 'B', 'C', 'D', 'E', 'F'), ('A', 'B', 'C', 'D', 'F')
JAPAN = ('6', '5', '4.5', '4', '3.5', '3', 'R')
# США (IAAI «Primary Damage»): ключ отметки -> слова в описании повреждения (по части слова, без регистра)
USA_DAMAGE = (('minor', ('normal wear', 'minor dent', 'scratch')), ('hail', ('hail',)), ('front', ('front',)),
              ('rear', ('rear',)), ('side', ('side',)), ('mechanical', ('mechanical',)),
              ('water', ('water', 'flood')), ('fire', ('burn', 'fire')))
NICK = re.compile(r'^@?([A-Za-z][A-Za-z0-9_]{4,31})$')  # имя пользователя Telegram: 5–32 знака
CODE_DAYS = 2  # код привязки группы действует 2 дня и один раз
SCHEMA_VERSION = 4
OLD_TABLES = ('searches', 'links', 'codes', 'sent', 'managers', 'contacts', 'requests', 'posted')  # 001–003
SCHEMA = '''
CREATE TABLE IF NOT EXISTS contacts (id INTEGER PRIMARY KEY, manager_phone TEXT NOT NULL, name TEXT NOT NULL,
                                     phone TEXT UNIQUE, nick TEXT UNIQUE, created_at TEXT NOT NULL, chat_id INTEGER UNIQUE,
                                     chat_title TEXT NOT NULL DEFAULT '', invite_link TEXT NOT NULL DEFAULT '',
                                     code TEXT UNIQUE, code_until TEXT NOT NULL DEFAULT '',
                                     review_token TEXT UNIQUE, review_asks INTEGER NOT NULL DEFAULT 0,
                                     review_asked_at TEXT NOT NULL DEFAULT '', review_sent_at_ask INTEGER NOT NULL DEFAULT 0,
                                     review_clicked_at TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS requests (id INTEGER PRIMARY KEY, manager_phone TEXT NOT NULL, contact_id INTEGER NOT NULL,
                                     criteria TEXT NOT NULL, created_at TEXT NOT NULL,
                                     welcomed INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS requests_contact ON requests(contact_id);
CREATE TABLE IF NOT EXISTS posted (request_id INTEGER NOT NULL, lot_id TEXT NOT NULL, posted_at TEXT NOT NULL,
                                   PRIMARY KEY (request_id, lot_id));
CREATE TABLE IF NOT EXISTS likes (request_id INTEGER NOT NULL, lot_id TEXT NOT NULL, title TEXT NOT NULL,
                                  liked_at TEXT NOT NULL, PRIMARY KEY (request_id, lot_id));
CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY, contact_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
                                      asked_at TEXT NOT NULL, answered_at TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS members (contact_id INTEGER NOT NULL, nick TEXT NOT NULL, PRIMARY KEY (contact_id, nick));
CREATE TABLE IF NOT EXISTS views (phone TEXT NOT NULL, lot_id TEXT NOT NULL, title TEXT NOT NULL, count INTEGER NOT NULL,
                                  last_at TEXT NOT NULL, PRIMARY KEY (phone, lot_id));
CREATE TABLE IF NOT EXISTS notifications (contact_id INTEGER NOT NULL, lot_key TEXT NOT NULL, lot TEXT NOT NULL,
                                          created_at TEXT NOT NULL, PRIMARY KEY (contact_id, lot_key));
CREATE INDEX IF NOT EXISTS notifications_contact ON notifications(contact_id, created_at);
CREATE TABLE IF NOT EXISTS notify_seen (contact_id INTEGER PRIMARY KEY, seen_at TEXT NOT NULL);
'''
# CABINET-NOTIFICATIONS-001 (владелец 14.12): поля лота, которые показывает графа «Сповіщення» в кабинете.
# Снимок берётся в момент отправки авто в Telegram-группу — те же данные, что в карточке группы (ua_lot_alerts_telegram).
NOTIFY_FIELDS = ('key', 'title', 'year', 'country', 'house', 'day', 'mileage_km', 'fuel', 'transmission',
                 'start_usd', 'photo', 'url')


class AlertError(ValueError):
    pass


def _now(delta=None):
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    return (now + delta if delta else now).isoformat()


def _connect(db=None):
    path = Path(db or DB)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=10)
    connection.row_factory = sqlite3.Row
    if connection.execute('PRAGMA user_version').fetchone()[0] < SCHEMA_VERSION:
        connection.executescript(''.join('DROP TABLE IF EXISTS %s;' % table for table in OLD_TABLES)
                                 + 'PRAGMA user_version = %d;' % SCHEMA_VERSION)
    connection.executescript(SCHEMA)
    return connection


def _text(value, limit=60):
    value = ' '.join(str(value or '').split())
    if len(value) > limit:
        raise AlertError('criteria')
    return value


def criteria(data):
    """Проверенные условия поиска; пустое поле — «любой». Хотя бы марка или модель и хотя бы один аукцион."""
    if not isinstance(data, dict):
        raise AlertError('criteria')
    value = {'maker': _text(data.get('maker')), 'title': _text(data.get('title'))}
    for key in NUMBERS:
        raw = data.get(key)
        if raw in (None, '', 0, '0'):
            value[key] = 0
            continue
        try:
            number = int(raw)
        except (TypeError, ValueError):
            raise AlertError('criteria')
        if not 0 < number <= 10**7:
            raise AlertError('criteria')
        value[key] = number
    value['fuel'] = data.get('fuel') or ''
    value['color'] = data.get('color') or ''
    if value['fuel'] not in FUELS + ('',) or value['color'] not in COLORS + ('',):
        raise AlertError('criteria')
    mode, colors = data.get('color_mode') or 'all', data.get('colors') or []
    if mode not in COLOR_MODES or not isinstance(colors, list) or set(colors) - set(COLORS):
        raise AlertError('criteria')
    colors = [c for c in COLORS if c in colors]
    value['color_mode'], value['colors'] = (mode, colors) if colors and mode != 'all' else ('all', [])
    auctions = data.get('auctions')
    if not isinstance(auctions, list) or not auctions or any(a not in AUCTIONS for a in auctions):
        raise AlertError('auctions')
    value['auctions'] = [a for a in AUCTIONS if a in auctions]
    value['grades'] = grades(data.get('grades'))
    value['wish'] = _text(data.get('wish'), 500)  # «🤖 ИИ-пошук»: пожелание клиента своими словами (может быть пустым)
    if not (value['maker'] or value['title']):
        raise AlertError('maker')
    if value['year_from'] and value['year_to'] and value['year_from'] > value['year_to']:
        value['year_from'], value['year_to'] = value['year_to'], value['year_from']
    return value


def grades(data):
    """Выбранные оценки по странам: {'korea': {'first': [...], 'second': [...]}, 'japan': [...]}; пусто — любые."""
    if data in (None, '', {}):
        return {}
    if not isinstance(data, dict):
        raise AlertError('grades')
    pick = lambda values, allowed: [x for x in allowed if x in values]  # noqa: E731
    value, korea, japan, usa = {}, data.get('korea') or {}, data.get('japan') or [], data.get('usa') or {}
    if (not isinstance(korea, dict) or not isinstance(japan, list) or not isinstance(usa, dict)
            or set(data) - {'korea', 'japan', 'usa'}):
        raise AlertError('grades')
    damage, keys = usa.get('damage') or [], [k for k, _ in USA_DAMAGE]
    if not isinstance(damage, list) or set(damage) - set(keys) or usa.get('runs') not in (None, True, False):
        raise AlertError('grades')
    if damage or usa.get('runs'):
        value['usa'] = {'runs': bool(usa.get('runs')), 'damage': pick(damage, keys)}
    first, second = korea.get('first') or [], korea.get('second') or []
    if (not isinstance(first, list) or not isinstance(second, list) or set(first) - set(KOREA_FIRST)
            or set(second) - set(KOREA_SECOND) or set(japan) - set(JAPAN)):
        raise AlertError('grades')
    if first or second:
        value['korea'] = {'first': pick(first, KOREA_FIRST), 'second': pick(second, KOREA_SECOND)}
    if japan:
        value['japan'] = pick(japan, JAPAN)
    return value


def grade_ok(rule, lot):
    """Оценка лота подходит под выбранные (у страны без выбора — любая)."""
    chosen = (rule.get('grades') or {}).get(lot.get('country'))
    if not chosen:
        return True
    if lot.get('country') == 'usa':
        text = str(lot.get('damage') or '').lower()
        words = [w for k, found in USA_DAMAGE if k in chosen['damage'] for w in found]
        return (not chosen['runs'] or lot.get('runs') is True) and (not words or any(w in text for w in words))
    score = str(lot.get('score') or '').strip().upper()
    if lot.get('country') == 'japan':
        return score in chosen
    if not score:
        return False
    if chosen['first'] and score[0] not in chosen['first']:
        return False
    second = score[1:2]
    return not chosen['second'] or second.isdigit() or second in chosen['second']


def matches(rule, lot):
    """Подходит ли лот (ua_lot_sources.lot) под поиск — те же правила, что фильтр korea.html, плюс аукцион; лот без
    стартовой цены подходит и при «цена до» (в сообщении — «цена уточняется»), чтобы клиент его не пропустил."""
    usd = lot.get('start_usd') or 0
    return (lot.get('country') in rule['auctions']
            and (not rule['maker'] or lot.get('maker') == rule['maker'])
            and (not rule['title'] or lot.get('title') == rule['title'])
            and (not rule['year_from'] or (lot.get('year') or 0) >= rule['year_from'])
            and (not rule['year_to'] or (lot.get('year') or 0) <= rule['year_to'])
            and (not rule['km_max'] or (lot.get('mileage_km') or 0) <= rule['km_max'])
            and (not rule['usd_max'] or not usd or usd <= rule['usd_max'])
            and (not rule['fuel'] or lot.get('fuel') == rule['fuel'])
            and (not rule['color'] or lot.get('color') == rule['color'])
            and color_ok(rule, lot)
            and grade_ok(rule, lot))


def color_ok(rule, lot):
    """Палитра 61: «крім» — цвет лота не из отмеченных; «тільки» — из отмеченных (у старых запросов — любой)."""
    mode, colors = rule.get('color_mode') or 'all', rule.get('colors') or []
    if mode == 'except':
        return lot.get('color') not in colors
    if mode == 'only':
        return lot.get('color') in colors
    return True


def phone(value):
    """Телефон клиента в одном виде (+380…) или None, если поле пустое."""
    value = str(value or '').strip()
    if not value:
        return None
    import ua_auction_clients as clients
    try:
        return clients.phone(value)
    except clients.ClientError:
        raise AlertError('phone')


def nick(value):
    """@ник Telegram (5–32 знака) или None, если поле пустое."""
    value = str(value or '').strip()
    if not value:
        return None
    found = NICK.match(value)
    if not found:
        raise AlertError('nick')
    return '@' + found.group(1)


# --- клиенты (общая база менеджеров сайта) ---

def add_client(manager_phone, name, phone_number, nick_name, data, db=None):
    """Новый клиент (телефон и/или @ник — хотя бы одно) и его первый запрос одним действием -> (id клиента, id запроса)."""
    name = _text(name, 80)
    if not name:
        raise AlertError('name')
    number, handle, rule = phone(phone_number), nick(nick_name), criteria(data)
    if not (number or handle):
        raise AlertError('contact')
    with closing(_connect(db)) as connection, connection:
        connection.execute('BEGIN IMMEDIATE')
        if connection.execute('SELECT 1 FROM contacts WHERE phone = ? OR nick = ?', (number, handle)).fetchone():
            raise AlertError('client_exists')
        now = _now()
        client = connection.execute(
            'INSERT INTO contacts (manager_phone, name, phone, nick, created_at) VALUES (?, ?, ?, ?, ?)',
            (manager_phone, name, number, handle, now)).lastrowid
        request = connection.execute(
            'INSERT INTO requests (manager_phone, contact_id, criteria, created_at) VALUES (?, ?, ?, ?)',
            (manager_phone, client, json.dumps(rule, ensure_ascii=False, sort_keys=True), now)).lastrowid
    return client, request


def add_contact(manager_phone, name, phone_number, nick_name, db=None):
    """Клиент по приглашению (этап 3) без запроса — id; уже есть с этим телефоном — его id."""
    name, number, handle = _text(name, 80), phone(phone_number), nick(nick_name)
    if not name or not number:
        raise AlertError('contact')
    with closing(_connect(db)) as connection, connection:
        connection.execute('BEGIN IMMEDIATE')
        row = connection.execute('SELECT id FROM contacts WHERE phone = ?', (number,)).fetchone()
        if row:
            return row['id']
        if handle and connection.execute('SELECT 1 FROM contacts WHERE nick = ?', (handle,)).fetchone():
            handle = None  # ник уже у другого клиента — группа найдёт клиента по телефону
        return connection.execute('INSERT INTO contacts (manager_phone, name, phone, nick, created_at) VALUES (?,?,?,?,?)',
                                  (manager_phone, name, number, handle, _now())).lastrowid


def add_group(manager_phone, title, nicks, data, db=None):
    """Группа автопокупки владельца: название, до MEMBERS @ников участников и первое авто -> (id группы, id запроса)."""
    title = _text(title, 120)
    if not title:
        raise AlertError('name')
    handles = []
    for item in nicks or []:
        handle = nick(item)
        if handle and handle.lower() not in [h.lower() for h in handles]:
            handles.append(handle)
    if len(handles) > MEMBERS:
        raise AlertError('members')
    rule = criteria(data)
    with closing(_connect(db)) as connection, connection:
        connection.execute('BEGIN IMMEDIATE')
        now = _now()
        group = connection.execute('INSERT INTO contacts (manager_phone, name, created_at) VALUES (?, ?, ?)',
                                   (manager_phone, title, now)).lastrowid
        connection.executemany('INSERT INTO members VALUES (?, ?)', [(group, h) for h in handles])
        request = connection.execute(
            'INSERT INTO requests (manager_phone, contact_id, criteria, created_at) VALUES (?, ?, ?, ?)',
            (manager_phone, group, json.dumps(rule, ensure_ascii=False, sort_keys=True), now)).lastrowid
    return group, request


def members(contact_id, db=None):
    """@ники участников группы автопокупки ([] — обычный клиент)."""
    with closing(_connect(db)) as connection:
        return [row[0] for row in connection.execute('SELECT nick FROM members WHERE contact_id = ? ORDER BY rowid',
                                                     (int(contact_id),))]


def is_purchase(contact):
    """Группа автопокупки владельца: без телефона и ника клиента."""
    return not contact.get('phone') and not contact.get('nick')


def contacts(manager_phone=None, db=None):
    """Клиенты, добавленные этим менеджером, или все (общая база), по имени."""
    sql, args = 'SELECT * FROM contacts', ()
    if manager_phone is not None:
        sql, args = sql + ' WHERE manager_phone = ?', (manager_phone,)
    with closing(_connect(db)) as connection:
        return [dict(row) for row in connection.execute(sql + ' ORDER BY name, id', args)]


def contact(contact_id, db=None):
    with closing(_connect(db)) as connection:
        row = connection.execute('SELECT * FROM contacts WHERE id = ?', (int(contact_id),)).fetchone()
    return dict(row) if row else None


# --- запросы на поиск ---

def _request(row):
    value = dict(row)
    value['criteria'] = json.loads(value['criteria'])
    return value


def requests(manager_phone=None, contact_id=None, db=None):
    sql, args = 'SELECT * FROM requests WHERE 1 = 1', []
    if manager_phone is not None:
        sql, args = sql + ' AND manager_phone = ?', args + [manager_phone]
    if contact_id is not None:
        sql, args = sql + ' AND contact_id = ?', args + [int(contact_id)]
    with closing(_connect(db)) as connection:
        return [_request(row) for row in connection.execute(sql + ' ORDER BY id', args)]


def add_request(manager_phone, contact_id, data, db=None):
    """Ещё один запрос для клиента общей базы (до MAX_REQUESTS) или ещё одно авто в группу автопокупки (без предела)."""
    rule = criteria(data)
    with closing(_connect(db)) as connection, connection:
        connection.execute('BEGIN IMMEDIATE')
        row = connection.execute('SELECT phone, nick FROM contacts WHERE id = ?', (int(contact_id),)).fetchone()
        if not row:
            raise AlertError('client')
        if row['phone'] or row['nick']:  # у группы автопокупки владельца авто без ограничения (владелец 30.11)
            if connection.execute('SELECT COUNT(*) FROM requests WHERE contact_id = ?',
                                  (int(contact_id),)).fetchone()[0] >= MAX_REQUESTS:
                raise AlertError('limit')
        cursor = connection.execute(
            'INSERT INTO requests (manager_phone, contact_id, criteria, created_at) VALUES (?, ?, ?, ?)',
            (manager_phone, int(contact_id), json.dumps(rule, ensure_ascii=False, sort_keys=True), _now()))
    return cursor.lastrowid


def delete_request(request_id, db=None):
    with closing(_connect(db)) as connection, connection:
        connection.execute('DELETE FROM posted WHERE request_id = ?', (int(request_id),))
        connection.execute('DELETE FROM likes WHERE request_id = ?', (int(request_id),))
        return connection.execute('DELETE FROM requests WHERE id = ?', (int(request_id),)).rowcount


def update_request(request_id, data, db=None):
    """CABINET-SEARCH-V2: изменить условия существующего запроса; id, история posted/likes и «надіслано» сохраняются
    (новые подходящие авто придут дальше, ранее присланные не задваиваются)."""
    rule = criteria(data)
    with closing(_connect(db)) as connection, connection:
        connection.execute('BEGIN IMMEDIATE')
        if not connection.execute('SELECT 1 FROM requests WHERE id = ?', (int(request_id),)).fetchone():
            raise AlertError('request')
        connection.execute('UPDATE requests SET criteria = ? WHERE id = ?',
                           (json.dumps(rule, ensure_ascii=False, sort_keys=True), int(request_id)))
    return int(request_id)


def mark_welcomed(request_id, db=None):
    with closing(_connect(db)) as connection, connection:
        connection.execute('UPDATE requests SET welcomed = 1 WHERE id = ?', (request_id,))


def unposted(request_id, lot_ids, db=None):
    """Лоты из списка, которые по этому запросу ещё не присылали в группу, в том же порядке."""
    with closing(_connect(db)) as connection:
        done = {row[0] for row in connection.execute('SELECT lot_id FROM posted WHERE request_id = ?', (request_id,))}
    return [lot_id for lot_id in lot_ids if lot_id not in done]


def record_posted(request_id, lot_ids, db=None):
    stamp = _now()
    with closing(_connect(db)) as connection, connection:
        connection.executemany('INSERT OR IGNORE INTO posted VALUES (?, ?, ?)',
                               [(request_id, lot_id, stamp) for lot_id in lot_ids])


def posted_counts(db=None):
    """{id запроса: сколько лотов по нему прислано в группу}."""
    with closing(_connect(db)) as connection:
        return {row[0]: row[1] for row in connection.execute(
            'SELECT request_id, COUNT(*) FROM posted GROUP BY request_id')}


def record_notification(contact_id, lot, db=None):
    """CABINET-NOTIFICATIONS-001: записать авто в графу «Сповіщення» кабинета клиента (не дублировать по lot_key).
    Вызывается из бота в тот же момент, что и record_posted — то же авто, что ушло в Telegram-группу."""
    snapshot = {field: lot.get(field) for field in NOTIFY_FIELDS}
    with closing(_connect(db)) as connection, connection:
        connection.execute('INSERT OR IGNORE INTO notifications VALUES (?, ?, ?, ?)',
                           (int(contact_id), _text(lot.get('key'), 120),
                            json.dumps(snapshot, ensure_ascii=False), _now()))


def notifications(contact_id, limit=30, db=None):
    """Лента графы «Сповіщення» клиента: новые сверху. Каждый элемент — снимок лота + created_at (ISO, UTC)."""
    with closing(_connect(db)) as connection:
        rows = connection.execute(
            'SELECT lot, created_at FROM notifications WHERE contact_id = ? ORDER BY created_at DESC, rowid DESC LIMIT ?',
            (int(contact_id), int(limit))).fetchall()
    feed = []
    for row in rows:
        try:
            item = json.loads(row['lot'])
        except (ValueError, TypeError):
            continue
        item['created_at'] = row['created_at']
        feed.append(item)
    return feed


def notify_seen_at(contact_id, db=None):
    """Когда клиент последний раз открывал графу «Сповіщення» (ISO, UTC) или '' — для счётчика «нові»."""
    with closing(_connect(db)) as connection:
        row = connection.execute('SELECT seen_at FROM notify_seen WHERE contact_id = ?', (int(contact_id),)).fetchone()
    return row['seen_at'] if row else ''


def mark_notify_seen(contact_id, when=None, db=None):
    """Клиент открыл графу «Сповіщення»: пометить ленту прочитанной (по умолчанию — сейчас). -> отметка."""
    stamp = when or _now()
    with closing(_connect(db)) as connection, connection:
        connection.execute('INSERT INTO notify_seen VALUES (?, ?) '
                           'ON CONFLICT(contact_id) DO UPDATE SET seen_at = excluded.seen_at',
                           (int(contact_id), stamp))
    return stamp


def record_like(request_id, lot_id, title, db=None):
    """Клиент отметил авто «👍 Интересно»: True, если впервые."""
    with closing(_connect(db)) as connection, connection:
        if not connection.execute('SELECT 1 FROM requests WHERE id = ?', (int(request_id),)).fetchone():
            return False
        return connection.execute('INSERT OR IGNORE INTO likes VALUES (?, ?, ?, ?)',
                                  (int(request_id), _text(lot_id, 60), _text(title, 120), _now())).rowcount == 1


# владелец 29.11: «при условии, что 15 отправлено. Если сложный заказ, то раз в месяц… как минимум 1, 2, 3 автомобилей»
REVIEW_CARS, REVIEW_DAYS, REVIEW_MIN = 15, 30, 3


def review_due(contact_id, now=None, db=None):
    """Пора ли просить отзыв: клиент ещё не переходил по ссылке и с прошлой просьбы (или с первого авто) пришло 15 авто,
    либо прошло 30 дней и пришло хотя бы 3 авто. -> сколько авто отправлено всего или None."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    with closing(_connect(db)) as connection:
        row = connection.execute('SELECT review_asked_at, review_sent_at_ask, review_clicked_at FROM contacts WHERE id = ?',
                                 (int(contact_id),)).fetchone()
        sent, first = connection.execute(
            'SELECT COUNT(*), MIN(p.posted_at) FROM posted p JOIN requests r ON r.id = p.request_id WHERE r.contact_id = ?',
            (int(contact_id),)).fetchone()
    if row is None or row['review_clicked_at'] or not sent:
        return None
    new = sent - row['review_sent_at_ask']
    days = (now - datetime.datetime.fromisoformat(row['review_asked_at'] or first)).days
    return sent if new >= REVIEW_CARS or (days >= REVIEW_DAYS and new >= REVIEW_MIN) else None


def review_asked(contact_id, sent, db=None):
    """Просьба отправлена -> токен ссылки «⭐ Оставить отзыв в Google» (один на клиента)."""
    with closing(_connect(db)) as connection, connection:
        token = connection.execute('SELECT review_token FROM contacts WHERE id = ?', (int(contact_id),)).fetchone()[0]
        token = token or secrets.token_urlsafe(12)
        connection.execute('UPDATE contacts SET review_token = ?, review_asks = review_asks + 1, review_asked_at = ?, '
                           'review_sent_at_ask = ? WHERE id = ?', (token, _now(), int(sent), int(contact_id)))
    return token


def review_clicked(token, db=None):
    """Клиент перешёл по ссылке на отзыв: больше не просим. -> True, если такой токен есть."""
    if not re.fullmatch(r'[A-Za-z0-9_-]{16}', str(token or '')):
        return False
    with closing(_connect(db)) as connection, connection:
        found = connection.execute('SELECT 1 FROM contacts WHERE review_token = ?', (token,)).fetchone()
        connection.execute("UPDATE contacts SET review_clicked_at = ? WHERE review_token = ? AND review_clicked_at = ''",
                           (_now(), token))
    return bool(found)


def ask(chat_id, user_id, db=None):
    """Вопрос клиента в группе («💬 Спросить менеджера»); группа не подключена — ничего."""
    with closing(_connect(db)) as connection, connection:
        row = connection.execute('SELECT id FROM contacts WHERE chat_id = ?', (int(chat_id),)).fetchone()
        if row:
            connection.execute('INSERT INTO questions (contact_id, user_id, asked_at) VALUES (?, ?, ?)',
                               (row[0], int(user_id), _now()))


def answer(chat_id, user_id, db=None):
    """Сообщение в группе: открытые вопросы других людей в ней считаются отвеченными. -> сколько закрыто."""
    with closing(_connect(db)) as connection, connection:
        return connection.execute(
            "UPDATE questions SET answered_at = ? WHERE answered_at = '' AND user_id != ? AND contact_id = "
            "(SELECT id FROM contacts WHERE chat_id = ?)", (_now(), int(user_id), int(chat_id))).rowcount


def likes(db=None):
    """{id запроса: [названия отмеченных авто, по времени]}."""
    value = {}
    with closing(_connect(db)) as connection:
        for row in connection.execute('SELECT request_id, title FROM likes ORDER BY liked_at, lot_id'):
            value.setdefault(row[0], []).append(row[1])
    return value


# --- группа Telegram клиента ---

def link_code(contact_id, db=None):
    """Одноразовый код привязки группы (для ссылки t.me/<бот>?startgroup=<код>): A-Z a-z 0-9 _ -, 16 знаков."""
    code = secrets.token_urlsafe(12)
    with closing(_connect(db)) as connection, connection:
        if not connection.execute('UPDATE contacts SET code = ?, code_until = ? WHERE id = ?',
                                  (code, _now(datetime.timedelta(days=CODE_DAYS)), int(contact_id))).rowcount:
            raise AlertError('client')
    return code


def link_group(code, chat_id, title, db=None):
    """Привязать группу по коду: клиент или None (код неверный, использован или истёк). Код сгорает."""
    with closing(_connect(db)) as connection, connection:
        connection.execute('BEGIN IMMEDIATE')
        row = connection.execute('SELECT * FROM contacts WHERE code = ? AND code_until > ?',
                                 (str(code), _now())).fetchone()
        if row is None:
            return None
        connection.execute('UPDATE contacts SET chat_id = NULL WHERE chat_id = ?', (int(chat_id),))
        connection.execute("UPDATE contacts SET chat_id = ?, chat_title = ?, code = NULL, code_until = '' WHERE id = ?",
                           (int(chat_id), _text(title, 128), row['id']))
    return contact(row['id'], db)


def set_group(contact_id, title=None, invite_link=None, db=None):
    with closing(_connect(db)) as connection, connection:
        if title is not None:
            connection.execute('UPDATE contacts SET chat_title = ? WHERE id = ?', (_text(title, 128), int(contact_id)))
        if invite_link is not None:
            connection.execute('UPDATE contacts SET invite_link = ? WHERE id = ?', (str(invite_link)[:200], int(contact_id)))


def move_group(old_chat_id, new_chat_id, db=None):
    """Группа стала супергруппой — у неё новый chat_id."""
    with closing(_connect(db)) as connection, connection:
        connection.execute('UPDATE contacts SET chat_id = ? WHERE chat_id = ?', (int(new_chat_id), int(old_chat_id)))


def unlink_group(chat_id, db=None):
    """Бота убрали из группы: группа клиента больше не подключена."""
    with closing(_connect(db)) as connection, connection:
        return connection.execute("UPDATE contacts SET chat_id = NULL, invite_link = '' WHERE chat_id = ?",
                                  (int(chat_id),)).rowcount


def linked(db=None):
    """Клиенты с подключённой группой."""
    return [c for c in contacts(db=db) if c['chat_id'] is not None]


# --- просмотры ---

def record_view(phone, lot_id, title, db=None):
    lot_id, title = _text(lot_id, 40), _text(title, 80)
    if not lot_id:
        raise AlertError('lot')
    with closing(_connect(db)) as connection, connection:
        connection.execute('INSERT INTO views VALUES (?, ?, ?, 1, ?) ON CONFLICT(phone, lot_id) DO UPDATE SET '
                           'count = count + 1, title = excluded.title, last_at = excluded.last_at',
                           (phone, lot_id, title, _now()))


def views(phone, limit=10, db=None):
    with closing(_connect(db)) as connection:
        rows = connection.execute('SELECT * FROM views WHERE phone = ? ORDER BY last_at DESC LIMIT ?',
                                  (phone, limit)).fetchall()
    return [dict(row) for row in rows]


def cabinet_stats(db=None, now=None):
    """Цифры кабинета менеджера (владелец 29.11): по клиенту — отправлено авто, последнее, 👍, вопросы (без ответа);
    итоги — то же всего и за 7 дней; запросы без единого авто дольше 14 дней."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    week = (now - datetime.timedelta(days=7)).replace(microsecond=0).isoformat()
    quiet = (now - datetime.timedelta(days=14)).replace(microsecond=0).isoformat()
    with closing(_connect(db)) as connection:
        def per_client(sql, *args):
            return {row[0]: tuple(row[1:]) for row in connection.execute(sql, args)}
        sent = per_client('SELECT r.contact_id, COUNT(*), MAX(p.posted_at), SUM(p.posted_at >= ?) FROM posted p '
                          'JOIN requests r ON r.id = p.request_id GROUP BY r.contact_id', week)
        liked = per_client('SELECT r.contact_id, COUNT(*), SUM(l.liked_at >= ?) FROM likes l '
                           'JOIN requests r ON r.id = l.request_id GROUP BY r.contact_id', week)
        asked = per_client("SELECT contact_id, COUNT(*), SUM(answered_at = '') FROM questions GROUP BY contact_id")
        idle = [row[0] for row in connection.execute(
            'SELECT id FROM requests WHERE created_at < ? AND id NOT IN (SELECT request_id FROM posted)', (quiet,))]
    clients = {}
    for key in set(sent) | set(liked) | set(asked):
        s, l, q = sent.get(key, (0, '', 0)), liked.get(key, (0, 0)), asked.get(key, (0, 0))
        clients[key] = {'sent': s[0], 'last': s[1] or '', 'likes': l[0], 'questions': q[0], 'open': q[1] or 0}
    total = lambda table, i: sum((table[k][i] or 0) for k in table)
    return {'clients': clients, 'idle_requests': idle,
            'sent': total(sent, 0), 'sent_week': total(sent, 2), 'likes': total(liked, 0), 'likes_week': total(liked, 1),
            'questions': total(asked, 0), 'open': total(asked, 1)}


def summary(db=None, now=None):
    """Цифры для CRM (владелец и сотрудники видят одинаково): все запросы менеджеров сайта."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    week = (now - datetime.timedelta(days=7)).replace(microsecond=0).isoformat()
    own = requests(db=db)
    with closing(_connect(db)) as connection:
        posted_week = connection.execute('SELECT COUNT(*) FROM posted WHERE posted_at >= ?', (week,)).fetchone()[0]
        top_viewed = [dict(row) for row in connection.execute(
            'SELECT title, SUM(count) AS views, COUNT(DISTINCT phone) AS clients FROM views '
            'GROUP BY title ORDER BY clients DESC, views DESC LIMIT 10')]
        viewers = connection.execute('SELECT COUNT(DISTINCT phone) FROM views').fetchone()[0]
        clients = connection.execute('SELECT COUNT(*) FROM contacts').fetchone()[0]
    wanted = {}
    for request in own:
        rule = request['criteria']
        wanted.setdefault(rule['title'] or rule['maker'], set()).add(request['contact_id'])
    return {'requests': own, 'clients': clients, 'posted_week': posted_week, 'viewers': viewers,
            'top_viewed': top_viewed,
            'top_wanted': sorted(((n, len(p)) for n, p in wanted.items()), key=lambda x: (-x[1], x[0]))[:10]}


# слова топлива, цвета и аукционов: как в окне лота korea.html (uk, ru)
WORDS = {'gasoline': ('бензин', 'бензин'), 'diesel': ('дизель', 'дизель'), 'hybrid': ('гібрид', 'гибрид'),
         'lpg': ('газ (LPG)', 'газ (LPG)'), 'electric': ('електро', 'электро'), 'hydrogen': ('водень', 'водород'),
         'white': ('білий', 'белый'), 'black': ('чорний', 'черный'), 'gray': ('сірий', 'серый'),
         'silver': ('сріблястий', 'серебристый'), 'blue': ('синій', 'синий'), 'red': ('червоний', 'красный'),
         'brown': ('коричневий', 'коричневый'), 'beige': ('бежевий', 'бежевый'), 'green': ('зелений', 'зеленый'),
         'yellow': ('жовтий', 'желтый'), 'orange': ('помаранчевий', 'оранжевый'), 'other': ('інший колір', 'другой цвет'),
         'korea': ('Корея', 'Корея'), 'japan': ('Японія', 'Япония'), 'usa': ('США', 'США')}


def _n(number):
    return '{:,}'.format(int(number)).replace(',', ' ')


def describe(rule, lang=1):
    """Одна строка условий: «Kia K5 · 2020–2023 · до 100 000 км · до 15 000 $ · бензин»; lang 0 — uk, 1 — ru."""
    since, until, upto = ('від', 'до', 'до') if lang == 0 else ('от', 'до', 'до')
    parts = [rule['title'] or rule['maker']]
    if rule['year_from'] and rule['year_to']:
        parts.append('%d–%d' % (rule['year_from'], rule['year_to']) if rule['year_from'] != rule['year_to']
                     else str(rule['year_from']))
    elif rule['year_from']:
        parts.append('%s %d' % (since, rule['year_from']))
    elif rule['year_to']:
        parts.append('%s %d' % (until, rule['year_to']))
    if rule['km_max']:
        parts.append('%s %s км' % (upto, _n(rule['km_max'])))
    if rule['usd_max']:
        parts.append('%s %s $' % (upto, _n(rule['usd_max'])))
    for key in ('fuel', 'color'):
        if rule[key]:
            parts.append(WORDS[rule[key]][lang])
    colors = rule.get('colors') or []
    if colors and rule.get('color_mode') == 'except':
        names = [GENITIVE[c][lang] for c in colors]
        parts.append(('крім ' if lang == 0 else 'кроме ') + _join(names, lang))
    elif colors and rule.get('color_mode') == 'only':
        parts.append(_join([WORDS[c][lang] for c in colors], lang, ('або', 'или')))
    chosen = rule.get('grades') or {}
    if chosen.get('korea'):
        parts.append(('оцінка' if lang == 0 else 'оценка') + ' 🇰🇷 ' + '/'.join(
            ','.join(chosen['korea'][k]) or '*' for k in ('first', 'second')))
    if chosen.get('japan'):
        parts.append(('оцінка' if lang == 0 else 'оценка') + ' 🇯🇵 ' + ', '.join(chosen['japan']))
    if chosen.get('usa', {}).get('runs'):
        parts.append('🇺🇸 ' + ('на ходу' if lang else 'на ходу'))
    return ' · '.join(parts)


def _join(names, lang, word=('та', 'и')):
    """«красного и желтого», «красного, синего и желтого»."""
    return names[0] if len(names) == 1 else '%s %s %s' % (', '.join(names[:-1]), word[lang], names[-1])


def contact_of(phone_number, db=None):
    """Клиент общей базы с этим телефоном (вход клиента на сайте) или None (CLIENT-SEARCH-001)."""
    rows = [c for c in contacts(db=db) if c['phone'] == phone_number]
    return rows[0] if rows else None


def auctions_text(rule, lang=1):
    """«Корея · Япония · США»."""
    return ' · '.join(WORDS[a][lang] for a in rule.get('auctions', ()))


def read_lots(path=None):
    """(generated_at, лоты) опубликованного списка korea.html; (None, []) если файла нет или он не читается."""
    try:
        value = json.loads(Path(path or LOTS).read_bytes())
        return value['generated_at'], value['lots']
    except (OSError, ValueError, KeyError, TypeError):
        return None, []
