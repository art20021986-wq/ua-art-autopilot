"""«🪪 Моя картка» клиента (AUTOSEARCH-009, владелец 29.11, макеты 59 и 60 «да»).

Одна ответственность — анкета человека, на которого заводится поиск: сам клиент или его покупатель. Прізвище, ім'я,
по батькові, дата народження, пошта, місто, телефон, Telegram. ІПН не собирается и не хранится (владелец 29.11:
«убирай этот ИНН… со всех позиций»).
Строго (владелец 29.11: «пока идентификацию не сделает… поиск… не может зафиксировать… Telegram не создаст… обойти
нельзя»): картку можно сохранить только клиенту, подтверждённому входом через Google или Apple — identity приходит
от сервера входа (сессия 53), не из формы. ready() — единственная проверка перед созданием поиска и группы.
База — /home/Carix/auction_clients/cards.db, файл 600, не в репозитории.
"""
from contextlib import closing
import datetime
import os
from pathlib import Path
import re
import sqlite3

DB = Path('/home/Carix/auction_clients/cards.db')
TEXT = {'surname': 60, 'name': 60, 'patronymic': 60, 'email': 120, 'city': 60, 'phone': 20, 'telegram': 40}
PROVIDERS = ('google', 'apple')
ADULT = 18


class CardError(ValueError):
    pass


def identified(identity):
    """identity = {'provider': 'google'|'apple', 'subject': id аккаунта} от сервера входа, иначе CardError."""
    if not isinstance(identity, dict) or identity.get('provider') not in PROVIDERS or not str(identity.get('subject') or ''):
        raise CardError('identity')
    return identity['provider'], str(identity['subject'])[:255]


def clean(data, today=None):
    """Проверенная картка: все поля обязательны; 18+."""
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
    today = today or datetime.date.today()
    if (today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))) < ADULT:
        raise CardError('adult')
    value['birth'] = birth.isoformat()
    return value


def _connect(db=None):
    path = Path(db or DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute('CREATE TABLE IF NOT EXISTS cards (id INTEGER PRIMARY KEY, owner TEXT NOT NULL, provider TEXT NOT NULL, '
                       'subject TEXT NOT NULL, surname TEXT NOT NULL, name TEXT NOT NULL, patronymic TEXT NOT NULL, '
                       'birth TEXT NOT NULL, email TEXT NOT NULL, city TEXT NOT NULL, phone TEXT NOT NULL, '
                       'telegram TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE (owner, phone))')
    os.chmod(path, 0o600)
    return connection


def save(owner, identity, data, db=None, today=None):
    """owner — телефон клиента (логин); identity — его вход Google/Apple. Картка его самого или его покупателя."""
    provider, subject = identified(identity)
    value = clean(data, today)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    with closing(_connect(db)) as connection, connection:
        connection.execute(
            'INSERT INTO cards (owner, provider, subject, surname, name, patronymic, birth, email, city, phone, telegram, '
            'created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(owner, phone) DO UPDATE SET '
            'provider = excluded.provider, subject = excluded.subject, surname = excluded.surname, name = excluded.name, '
            'patronymic = excluded.patronymic, birth = excluded.birth, email = excluded.email, city = excluded.city, '
            'telegram = excluded.telegram',
            (owner, provider, subject, value['surname'], value['name'], value['patronymic'], value['birth'],
             value['email'], value['city'], value['phone'], value['telegram'], now))
        row = connection.execute('SELECT * FROM cards WHERE owner = ? AND phone = ?', (owner, value['phone'])).fetchone()
    return public(row)


def public(row):
    return {'id': row['id'], 'owner': row['owner'], 'surname': row['surname'], 'name': row['name'],
            'patronymic': row['patronymic'], 'city': row['city'], 'phone': row['phone'], 'telegram': row['telegram'],
            'email': row['email'], 'provider': row['provider'], 'self': row['phone'] == row['owner']}


def of_owner(owner, db=None):
    with closing(_connect(db)) as connection:
        return [public(r) for r in connection.execute('SELECT * FROM cards WHERE owner = ? ORDER BY id', (owner,))]


def every(db=None):
    with closing(_connect(db)) as connection:
        return [public(r) for r in connection.execute('SELECT * FROM cards ORDER BY id')]


def ready(owner, identity, phone, db=None):
    """Можно ли создать поиск (и группу) на этот телефон: клиент вошёл через Google/Apple тем же аккаунтом, что
    сохранил картку, и картка есть. Иначе CardError — обойти через форму нельзя."""
    provider, subject = identified(identity)
    with closing(_connect(db)) as connection:
        row = connection.execute('SELECT provider, subject FROM cards WHERE owner = ? AND phone = ?', (owner, phone)).fetchone()
    if not row:
        raise CardError('card')
    if (row['provider'], row['subject']) != (provider, subject):
        raise CardError('identity')
    return True
