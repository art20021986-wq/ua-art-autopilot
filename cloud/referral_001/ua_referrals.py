"""Реферальная программа (REFERRAL-001, владелец 01.12 через координатора, макет 93 «да»): $100 за первое авто друга.

Одна ответственность — связь «кто кого пригласил»: клиент приглашает друга (прізвище, ім'я, телефон, @нік) — это обычное
приглашение ua_client_invite (Роздріб, 1 автопідбір, 7 днів, вход через Google) с меткой реферера; здесь — запись
реферер → друг. Защита: у телефона друга один реферер (тот, кто пригласил первым), себя пригласить нельзя, уже клиента
сайта — нельзя. Статус друга считается при чтении: «запрошено» → «зареєструвався» (приглашение использовано) →
«перше авто» (этап 2: первый договор в CRM) → выплата «чекає» / «виплачено» (этап 2).
База /home/Carix/auction_clients/referrals.db (SQLite, файл 600). Только стандартная библиотека.
"""
from contextlib import closing
import datetime
import os
from pathlib import Path
import sqlite3

DB = Path('/home/Carix/auction_clients/referrals.db')
REWARD_USD = 100
SCHEMA = '''
CREATE TABLE IF NOT EXISTS referrals (id INTEGER PRIMARY KEY, referrer_phone TEXT NOT NULL, surname TEXT NOT NULL,
    name TEXT NOT NULL, phone TEXT NOT NULL UNIQUE, nick TEXT NOT NULL DEFAULT '', invite_code TEXT NOT NULL,
    created_at TEXT NOT NULL, first_order_at TEXT NOT NULL DEFAULT '', order_country TEXT NOT NULL DEFAULT '',
    order_model TEXT NOT NULL DEFAULT '', payout TEXT NOT NULL DEFAULT '', paid_at TEXT NOT NULL DEFAULT '',
    paid_by TEXT NOT NULL DEFAULT '');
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
