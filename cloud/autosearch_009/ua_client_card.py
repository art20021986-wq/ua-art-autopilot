"""«🪪 Моя картка» клиента (AUTOSEARCH-009, владелец 29.11, макеты 59 и 60 «да»).

Одна ответственность — анкета человека, на которого заводится поиск: сам клиент или его покупатель. Прізвище, ім'я,
дата народження, ІПН, пошта, місто, телефон, Telegram. Без подтверждённой картки поиск клиента не активируется.
ІПН (РНОКПП) проверяется сразу: контрольная цифра и дата рождения, зашитая в первые 5 цифр (дни от 31.12.1899).
ІПН и дату рождения не видит никто (владелец 29.11: «их даже я видеть не буду») — наружу отдаётся только public():
имя, город, отметки «ІПН ✅ · дата ✅» и «перевірено» (фамилию и имя подтверждает владелец или Олег).
База — /home/Carix/auction_clients/cards.db, файл 600, не в репозитории.
"""
from contextlib import closing
import datetime
import os
from pathlib import Path
import re
import sqlite3

DB = Path('/home/Carix/auction_clients/cards.db')
WEIGHTS = (-1, 5, 7, 9, 4, 6, 10, 5, 7)
EPOCH = datetime.date(1899, 12, 31)
TEXT = {'surname': 60, 'name': 60, 'email': 120, 'city': 60, 'phone': 20, 'telegram': 40}
ADULT = 18


class CardError(ValueError):
    pass


def inn_birth(inn):
    """Дата рождения из ІПН или CardError('inn'), если номер не настоящий."""
    if not re.fullmatch(r'\d{10}', inn or ''):
        raise CardError('inn')
    digits = [int(x) for x in inn]
    if sum(d * w for d, w in zip(digits, WEIGHTS)) % 11 % 10 != digits[9]:
        raise CardError('inn')
    return EPOCH + datetime.timedelta(days=int(inn[:5]))


def clean(data, today=None):
    """Проверенная картка: все поля обязательны; дата рождения совпадает с ІПН; 18+."""
    data = data or {}
    value = {}
    for key, limit in TEXT.items():
        raw = ' '.join(str(data.get(key) or '').split())[:limit]
        if not raw:
            raise CardError(key)
        value[key] = raw
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', value['email']):
        raise CardError('email')
    phone = re.sub(r'[^\d+]', '', value['phone'])
    if not re.fullmatch(r'\+?\d{10,15}', phone):
        raise CardError('phone')
    value['phone'] = '+' + phone.lstrip('+')
    try:
        birth = datetime.date.fromisoformat(str(data.get('birth') or ''))
    except ValueError:
        raise CardError('birth')
    inn = re.sub(r'\D', '', str(data.get('inn') or ''))
    if inn_birth(inn) != birth:
        raise CardError('birth_inn')
    today = today or datetime.date.today()
    if (today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))) < ADULT:
        raise CardError('adult')
    value.update(birth=birth.isoformat(), inn=inn)
    return value


def _connect(db=None):
    path = Path(db or DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute('CREATE TABLE IF NOT EXISTS cards (id INTEGER PRIMARY KEY, owner TEXT NOT NULL, inn TEXT NOT NULL, '
                       'surname TEXT NOT NULL, name TEXT NOT NULL, birth TEXT NOT NULL, email TEXT NOT NULL, '
                       'city TEXT NOT NULL, phone TEXT NOT NULL, telegram TEXT NOT NULL, created_at TEXT NOT NULL, '
                       'checked_by TEXT, checked_at TEXT, UNIQUE (owner, inn))')
    os.chmod(path, 0o600)
    return connection


def save(owner, data, db=None, today=None):
    """owner — телефон клиента (логин); картка его самого или его покупателя. -> public()."""
    value = clean(data, today)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    with closing(_connect(db)) as connection, connection:
        connection.execute(
            'INSERT INTO cards (owner, inn, surname, name, birth, email, city, phone, telegram, created_at) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(owner, inn) DO UPDATE SET surname = excluded.surname, '
            'name = excluded.name, email = excluded.email, city = excluded.city, phone = excluded.phone, '
            'telegram = excluded.telegram, checked_by = NULL, checked_at = NULL',
            (owner, value['inn'], value['surname'], value['name'], value['birth'], value['email'], value['city'],
             value['phone'], value['telegram'], now))
        row = connection.execute('SELECT * FROM cards WHERE owner = ? AND inn = ?', (owner, value['inn'])).fetchone()
    return public(row)


def public(row):
    """То, что можно показать: без ІПН и даты рождения."""
    return {'id': row['id'], 'owner': row['owner'], 'surname': row['surname'], 'name': row['name'], 'city': row['city'],
            'phone': row['phone'], 'telegram': row['telegram'], 'email': row['email'], 'inn_ok': True, 'birth_ok': True,
            'self': row['phone'] == row['owner'], 'checked': bool(row['checked_by']), 'checked_by': row['checked_by'] or ''}


def of_owner(owner, db=None):
    with closing(_connect(db)) as connection:
        return [public(r) for r in connection.execute('SELECT * FROM cards WHERE owner = ? ORDER BY id', (owner,))]


def every(db=None):
    with closing(_connect(db)) as connection:
        return [public(r) for r in connection.execute('SELECT * FROM cards ORDER BY id')]


def check(card_id, by, db=None):
    """«✅ Дані перевірено» — владелец или Олег подтвердили фамилию и имя. -> True, если такая картка есть."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    with closing(_connect(db)) as connection, connection:
        return connection.execute('UPDATE cards SET checked_by = ?, checked_at = ? WHERE id = ?',
                                  (str(by)[:80], now, card_id)).rowcount == 1
