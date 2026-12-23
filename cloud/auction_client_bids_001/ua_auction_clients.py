"""Auction clients (JPAUTO-KOREA-001, owner 2026-11-10): people with a contract who may bid online.

Created by a manager in the CRM bot after the contract; the login is the phone number, the password is generated
here and shown once. Only a salted scrypt hash of the password is stored (hashlib, standard library).
Deposit: at least 1 000 $; there is no bid limit (owner 2026-11-12).
One responsibility: the client records. No Telegram, no web code here.
"""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import hmac
from pathlib import Path
import re
import secrets
import sqlite3
import unicodedata

DB = Path('/home/Carix/auction_clients/clients.db')
ALPHABET = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'  # no 0/O, 1/l/I look-alikes
PASSWORD_LENGTH = 8
DEPOSIT_MIN = 1000
_SCRYPT = {'n': 2 ** 14, 'r': 8, 'p': 1, 'dklen': 32}
_PHONE = re.compile(r'\+?[0-9]{10,15}')
BID_LIMIT_MAX = 1000  # a per-client daily cap on bids; 0 = no own cap (only the account's day limit applies)
SCHEMA = '''CREATE TABLE IF NOT EXISTS clients (
    phone TEXT PRIMARY KEY, surname TEXT NOT NULL, name TEXT NOT NULL, email TEXT NOT NULL, city TEXT NOT NULL,
    deposit_usd INTEGER NOT NULL, salt BLOB NOT NULL, password_hash BLOB NOT NULL, blocked INTEGER NOT NULL DEFAULT 0,
    bids_blocked INTEGER NOT NULL DEFAULT 1, bid_limit INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL, created_by INTEGER NOT NULL, updated_at TEXT NOT NULL)'''
# Columns added after the first clients.db (AUCTION-CLIENT-BIDS-001, owner 2026-12-19): «может ставить / не может»
# (bids_blocked, separate from the full block) and a per-client day limit on bids (bid_limit). Additive.
# Owner rule (2026-12-23): bids are CLOSED for every client by default (bids_blocked DEFAULT 1); the owner opens
# them per client through the Telegram card («✅ Разрешить ставки»). Existing clients migrate to closed as well.
ADDED = (('bids_blocked', 'INTEGER NOT NULL DEFAULT 1'), ('bid_limit', 'INTEGER NOT NULL DEFAULT 0'))
PUBLIC = ('phone', 'surname', 'name', 'email', 'city', 'deposit_usd', 'blocked', 'bids_blocked', 'bid_limit',
          'created_at', 'created_by')


class ClientError(ValueError):
    """A manager's input the bot should ask for again (the message is the field name)."""


def phone(value):
    """'+38 (099) 111-22-33' -> '+380991112233'. Невидимые знаки направления текста, которые iPhone и Telegram
    добавляют при копировании номера (INVITE-PHONE-001, владелец 06.12), убираются вместе с пробелами."""
    text = ''.join(ch for ch in str(value) if unicodedata.category(ch) != 'Cf')
    digits = re.sub(r'[\s()\-]', '', text)
    if not _PHONE.fullmatch(digits):
        raise ClientError('phone')
    return digits if digits.startswith('+') else '+' + digits


def new_password():
    return ''.join(secrets.choice(ALPHABET) for _ in range(PASSWORD_LENGTH))


def _hash(password, salt):
    return hashlib.scrypt(password.encode('utf-8'), salt=salt, **_SCRYPT)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _connect(db=None):
    db = db or DB
    db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    connection = sqlite3.connect(db, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute(SCHEMA)
    columns = {row[1] for row in connection.execute('PRAGMA table_info(clients)')}
    for name, definition in ADDED:
        if name not in columns:
            connection.execute('ALTER TABLE clients ADD COLUMN %s %s' % (name, definition))
    return connection


def _text(value, field, maximum=80):
    value = ' '.join(str(value).split())
    if not 1 <= len(value) <= maximum:
        raise ClientError(field)
    return value


def deposit(value):
    """Deposit in whole dollars, at least 1 000 $."""
    try:
        amount = int(str(value).replace(' ', '').replace('$', ''))
    except ValueError:
        raise ClientError('deposit') from None
    if amount < DEPOSIT_MIN or amount > 10 ** 7:
        raise ClientError('deposit')
    return amount


def create(surname, name, phone_number, email, city, manager_id, db=None):
    """New client -> (client dict, password shown once). A phone already registered is refused."""
    record = {'phone': phone(phone_number), 'surname': _text(surname, 'surname'), 'name': _text(name, 'name'),
              'email': _text(email, 'email', 120), 'city': _text(city, 'city'), 'deposit_usd': 0}  # not asked (owner 2026-11-17); set later by «💵 Депозит»
    if '@' not in record['email']:
        raise ClientError('email')
    password, salt = new_password(), secrets.token_bytes(16)
    now = _now()
    with closing(_connect(db)) as connection, connection:
        try:
            connection.execute(
                'INSERT INTO clients (phone, surname, name, email, city, deposit_usd, salt, password_hash, blocked, '
                'created_at, created_by, updated_at) VALUES (?,?,?,?,?,?,?,?,0,?,?,?)',
                (record['phone'], record['surname'], record['name'], record['email'], record['city'],
                 record['deposit_usd'], salt, _hash(password, salt), now, int(manager_id), now))
        except sqlite3.IntegrityError:
            raise ClientError('phone_exists') from None
    return get(record['phone'], db), password


def get(phone_number, db=None):
    with closing(_connect(db)) as connection:
        row = connection.execute('SELECT * FROM clients WHERE phone = ?', (phone(phone_number),)).fetchone()
    return None if row is None else {key: row[key] for key in PUBLIC}


def all_clients(db=None):
    with closing(_connect(db)) as connection:
        rows = connection.execute('SELECT * FROM clients ORDER BY created_at DESC').fetchall()
    return [{key: row[key] for key in PUBLIC} for row in rows]


def _update(phone_number, db, **fields):
    fields['updated_at'] = _now()
    with closing(_connect(db)) as connection, connection:
        changed = connection.execute(
            'UPDATE clients SET %s WHERE phone = ?' % ', '.join('%s = ?' % key for key in fields),
            (*fields.values(), phone(phone_number))).rowcount
    if changed != 1:
        raise ClientError('not_found')
    return get(phone_number, db)


def reset_password(phone_number, db=None):
    """New password (shown once); the old one stops working at once."""
    password, salt = new_password(), secrets.token_bytes(16)
    _update(phone_number, db, salt=salt, password_hash=_hash(password, salt))
    return password


def set_blocked(phone_number, blocked, db=None):
    return _update(phone_number, db, blocked=1 if blocked else 0)


def set_bids_blocked(phone_number, bids_blocked, db=None):
    """«Запретить / разрешить ставки» for one client, separate from the full block (AUCTION-CLIENT-BIDS-001).

    A bids-blocked client still logs in and sees «Мій кабінет»; only placing a bid is refused (on the server).
    """
    return _update(phone_number, db, bids_blocked=1 if bids_blocked else 0)


def bid_limit_value(value):
    """A per-client daily bid limit: a whole number 0..BID_LIMIT_MAX (0 = no own limit)."""
    try:
        amount = int(str(value).replace(' ', ''))
    except ValueError:
        raise ClientError('bid_limit') from None
    if not 0 <= amount <= BID_LIMIT_MAX:
        raise ClientError('bid_limit')
    return amount


def set_bid_limit(phone_number, bid_limit, db=None):
    return _update(phone_number, db, bid_limit=bid_limit_value(bid_limit))


def set_deposit(phone_number, deposit_usd, db=None):
    return _update(phone_number, db, deposit_usd=deposit(deposit_usd))


def verify(phone_number, password, db=None):
    """The client for a correct login of an active client, else None (same work either way)."""
    try:
        key = phone(phone_number)
    except ClientError:
        key = ''
    with closing(_connect(db)) as connection:
        row = connection.execute('SELECT * FROM clients WHERE phone = ?', (key,)).fetchone()
    salt = row['salt'] if row else b'\0' * 16
    ok = hmac.compare_digest(_hash(str(password), salt), row['password_hash'] if row else b'\0' * 32)
    if not row or not ok or row['blocked']:
        return None
    return {key: row[key] for key in PUBLIC}


def session_key(phone_number, db=None):
    """A short fingerprint of the current password of an active client, or None.

    Signed into the site's login cookie: a new password or a block ends every open session at once.
    """
    try:
        key = phone(phone_number)
    except ClientError:
        return None
    with closing(_connect(db)) as connection:
        row = connection.execute('SELECT password_hash, blocked FROM clients WHERE phone = ?', (key,)).fetchone()
    if row is None or row['blocked']:
        return None
    return hashlib.sha256(row['password_hash']).hexdigest()[:16]
