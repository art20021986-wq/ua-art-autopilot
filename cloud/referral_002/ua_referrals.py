"""Реферальная программа (REFERRAL-001, владелец 01.12 через координатора, макет 93 «да»): $100 за первое авто друга.

Одна ответственность — связь «кто кого пригласил»: клиент приглашает друга (прізвище, ім'я, телефон, @нік) — это обычное
приглашение ua_client_invite (Роздріб, 1 автопідбір, 7 днів, вход через Google) с меткой реферера; здесь — запись
реферер → друг. Защита: у телефона друга один реферер (тот, кто пригласил первым), себя пригласить нельзя, уже клиента
сайта — нельзя. Статус друга считается при чтении: «запрошено» → «зареєструвався» (приглашение использовано) →
«перше авто» (этап 2: первый договор в CRM) → выплата «чекає» / «виплачено» (этап 2).
Этап 2 (владелец: «первое авто» = первый договор в CRM): раз в час — только чтение crm.db (crm_orders по телефону
друга, crm_pay_car — модель и аукцион): первый договор -> выплата «чекає» (due), уведомление владельцу один раз;
«Позначити виплаченим» -> paid. Учёт для владельца — owner_summary().
База /home/Carix/auction_clients/referrals.db (SQLite, файл 600). Только стандартная библиотека.
"""
from contextlib import closing
import datetime
import os
from pathlib import Path
import sqlite3

DB = Path('/home/Carix/auction_clients/referrals.db')
CRM = Path('/home/Carix/crm.db')
# страна договора — по ссылке на лот (crm_pay_car.lot_url) или словам темы договора
COUNTRY = (('🇰🇷 Корея', ('encar', 'glovis', 'kcar', 'k-car', 'autohub', 'lotte', 'kolon', 'korea', 'корея')),
           ('🇯🇵 Японія', ('japan', 'uss', 'taa', 'aucnet', 'япон')), ('🇺🇸 США', ('copart', 'iaai', 'usa', 'сша', 'америк')))
REWARD_USD = 100
SCHEMA = '''
CREATE TABLE IF NOT EXISTS referrals (id INTEGER PRIMARY KEY, referrer_phone TEXT NOT NULL, surname TEXT NOT NULL,
    name TEXT NOT NULL, phone TEXT NOT NULL UNIQUE, nick TEXT NOT NULL DEFAULT '', invite_code TEXT NOT NULL,
    created_at TEXT NOT NULL, first_order_at TEXT NOT NULL DEFAULT '', order_country TEXT NOT NULL DEFAULT '',
    order_model TEXT NOT NULL DEFAULT '', payout TEXT NOT NULL DEFAULT '', paid_at TEXT NOT NULL DEFAULT '',
    paid_by TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS notices (referral_id INTEGER PRIMARY KEY, at TEXT NOT NULL);
'''


class ReferralError(ValueError):
    """Короткий ключ для кабинета: self, client_exists, referred, …"""


def _now():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def _connect(db=None):
    path = Path(db or DB)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fresh = not path.exists()
    connection = sqlite3.connect(str(path), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.executescript(SCHEMA)
    if fresh:
        os.chmod(path, 0o600)
    return connection


def invite(referrer_phone, data, db=None):
    """Пригласить друга -> код приглашения (ссылка kabinet.html?i=<код>). Ошибки — ReferralError / InviteError."""
    import ua_auction_clients as clients
    import ua_client_invite as invites
    import ua_lot_alerts as alerts
    try:
        number, handle = alerts.phone(data.get('phone')), alerts.nick(data.get('nick'))
    except alerts.AlertError as error:
        raise ReferralError(str(error)) from None
    if not number:
        raise ReferralError('phone')
    if number == referrer_phone:
        raise ReferralError('self')
    if clients.get(number) is not None:
        raise ReferralError('client_exists')
    with closing(_connect(db)) as connection:
        if connection.execute('SELECT 1 FROM referrals WHERE phone = ?', (number,)).fetchone():
            raise ReferralError('referred')
    code = invites.create({'surname': data.get('surname'), 'name': data.get('name'), 'phone': number,
                           'nick': handle or '', 'kind': 'retail', 'search_limit': 1}, 'ref:' + referrer_phone)
    with closing(_connect(db)) as connection, connection:
        connection.execute('INSERT INTO referrals (referrer_phone, surname, name, phone, nick, invite_code, created_at) '
                           'VALUES (?,?,?,?,?,?,?)',
                           (referrer_phone, ' '.join(str(data.get('surname')).split())[:60],
                            ' '.join(str(data.get('name')).split())[:60], number, handle or '', code, _now()))
    return code


def _status(row, joined):
    if row['payout'] == 'paid':
        return 'paid'
    if row['payout'] == 'due':
        return 'due'
    return 'joined' if joined else 'invited'


def of_client(referrer_phone, db=None):
    """Только своё: {'invited': N, 'earned_usd': $, 'reward_usd': 100, 'friends': [{name, at, status}]}."""
    import ua_auction_clients as clients
    with closing(_connect(db)) as connection:
        rows = [dict(r) for r in connection.execute('SELECT * FROM referrals WHERE referrer_phone = ? ORDER BY id DESC',
                                                    (referrer_phone,))]
    friends = [{'name': '%s %s' % (r['name'], r['surname']), 'at': r['created_at'][:10],
                'order_at': r['first_order_at'][:10],
                'status': _status(r, clients.get(r['phone']) is not None)} for r in rows]
    earned = sum(REWARD_USD for f in friends if f['status'] in ('due', 'paid'))
    return {'invited': len(rows), 'earned_usd': earned, 'reward_usd': REWARD_USD, 'friends': friends}


def _digits(value):
    """Последние 9 цифр телефона: «+380 99 111 22 33», «0991112233» и «380991112233» — один номер."""
    digits = ''.join(ch for ch in str(value or '') if ch.isdigit())
    return digits[-9:] if len(digits) >= 9 else ''


def _country(*texts):
    words = ' '.join(str(t or '') for t in texts).lower()
    return next((name for name, keys in COUNTRY if any(k in words for k in keys)), '')


def crm_first_orders(crm=None):
    """{последние 9 цифр телефона: (created_at, страна, модель)} — первый договор каждого телефона; только чтение."""
    connection = sqlite3.connect(Path(crm or CRM).as_uri() + '?mode=ro', uri=True, timeout=5)
    try:
        rows = connection.execute(
            'SELECT o.id, o.phone, o.created_at, o.subject, c.title, c.lot_url FROM crm_orders o '
            'LEFT JOIN crm_pay_car c ON c.order_id = o.id ORDER BY o.created_at, o.id').fetchall()
    finally:
        connection.close()
    first = {}
    for _, phone, created, subject, title, url in rows:
        key = _digits(phone)
        if key and key not in first:
            first[key] = (str(created or ''), _country(url, subject), str(title or subject or '')[:80])
    return first


def check_orders(crm=None, db=None):
    """Отметить первый договор приглашённых друзей -> сколько новых «чекає виплати»."""
    orders = crm_first_orders(crm)
    marked = 0
    with closing(_connect(db)) as connection, connection:
        for row in connection.execute("SELECT id, phone FROM referrals WHERE first_order_at = ''").fetchall():
            found = orders.get(_digits(row['phone']))
            if found:
                connection.execute("UPDATE referrals SET first_order_at = ?, order_country = ?, order_model = ?, "
                                   "payout = 'due' WHERE id = ? AND first_order_at = ''", (found[0] or _now(), found[1],
                                                                                          found[2], row['id']))
                marked += 1
    return marked


def _name(phone):
    import ua_auction_clients as clients
    client = clients.get(phone)
    return '%s %s' % (client['surname'], client['name']) if client else phone


def unnotified(db=None):
    """Новые «чекає виплати» без уведомления владельцу — с именами друга и рекомендующего."""
    with closing(_connect(db)) as connection:
        rows = [dict(r) for r in connection.execute(
            "SELECT * FROM referrals WHERE payout = 'due' AND id NOT IN (SELECT referral_id FROM notices) ORDER BY id")]
    for row in rows:
        row['friend'], row['referrer'] = '%s %s' % (row['name'], row['surname']), _name(row['referrer_phone'])
    return rows


def notified(referral_id, db=None):
    with closing(_connect(db)) as connection, connection:
        connection.execute('INSERT OR IGNORE INTO notices VALUES (?, ?)', (int(referral_id), _now()))


def mark_paid(referral_id, by, db=None):
    """«Позначити виплаченим» -> True, если отмечено сейчас (было «чекає»)."""
    with closing(_connect(db)) as connection, connection:
        return connection.execute("UPDATE referrals SET payout = 'paid', paid_at = ?, paid_by = ? WHERE id = ? AND "
                                  "payout = 'due'", (_now(), str(by)[:80], int(referral_id))).rowcount == 1


def owner_summary(db=None):
    """Учёт для владельца: итоги и рекомендующие (запросив, замовили, зароблено, долги по каждому другу)."""
    import ua_auction_clients as clients
    with closing(_connect(db)) as connection:
        rows = [dict(r) for r in connection.execute('SELECT * FROM referrals ORDER BY id')]
    people = {}
    for row in rows:
        one = people.setdefault(row['referrer_phone'], {'name': _name(row['referrer_phone']), 'invited': 0, 'ordered': 0,
                                                        'earned_usd': 0, 'due': [], 'paid_at': ''})
        one['invited'] += 1
        if row['payout'] in ('due', 'paid'):
            one['ordered'] += 1
            one['earned_usd'] += REWARD_USD
        if row['payout'] == 'due':
            one['due'].append({'id': row['id'], 'friend': '%s %s' % (row['name'], row['surname']),
                               'order': ' · '.join(x for x in (row['order_country'], row['order_model']) if x)})
        if row['payout'] == 'paid':
            one['paid_at'] = max(one['paid_at'], row['paid_at'][:10])
    return {'invited': len(rows), 'joined': sum(1 for r in rows if clients.get(r['phone']) is not None),
            'ordered': sum(1 for r in rows if r['payout'] in ('due', 'paid')),
            'due_usd': REWARD_USD * sum(1 for r in rows if r['payout'] == 'due'),
            'people': sorted(people.values(), key=lambda p: (-len(p['due']), -p['earned_usd'], p['name']))}
