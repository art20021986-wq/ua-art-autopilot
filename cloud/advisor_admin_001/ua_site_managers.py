"""Менеджеры сайта (AUTOSEARCH-003, владелец 17.11): отдельные логины, создаются в CRM-боте как клиенты аукционов.

Владелец: «Менеджера я добавляю по такому же принципу, как клиента… номер телефона, email — всё то же, что вводим
клиенту»; «Работа менеджера — не в боте CRM, а на сайте». Одна ответственность — записи менеджеров. Те же поля, тот же
пароль (scrypt с солью, показывается один раз), та же проверка входа, что у клиентов (ua_auction_clients), — но своя
база /home/Carix/auction_clients/managers.db: менеджер не клиент и в списках клиентов не появляется.
Телефон, уже занятый клиентом, менеджеру не дают (один логин — один человек).

ADVISOR-ADMIN-001 (владелец 10.12): логином менеджера может быть не только номер, но и имя-логин (латиница), чтобы завести
отдельный вход без привязки к телефону. Клиентские логины остаются строго по номеру — здесь только база менеджеров.
Проверка входа и хранения та же (scrypt-хэш, показ пароля один раз); ключ (номер или имя-логин) хранится в поле phone.
"""
from contextlib import closing
import re

import ua_auction_clients as clients

DB = clients.DB.with_name('managers.db')
ManagerError = clients.ClientError
phone = clients.phone
# Имя-логин: латиница, начинается с буквы, 3–32 знака, без пробелов и номерного вида (номер идёт через clients.phone).
_LOGIN = re.compile(r'[a-z][a-z0-9._-]{2,31}')


def login_key(value):
    """Ключ записи: номер (как у клиента) либо имя-логин (латиница). Иначе ManagerError('login')."""
    try:
        return clients.phone(value)
    except clients.ClientError:
        slug = ''.join(str(value).split()).lower()
        if _LOGIN.fullmatch(slug):
            return slug
        raise ManagerError('login') from None


def _row(key, db=None):
    with closing(clients._connect(db or DB)) as connection:
        return connection.execute('SELECT * FROM clients WHERE phone = ?', (key,)).fetchone()


def _update(key, db=None, **fields):
    fields['updated_at'] = clients._now()
    with closing(clients._connect(db or DB)) as connection, connection:
        changed = connection.execute(
            'UPDATE clients SET %s WHERE phone = ?' % ', '.join('%s = ?' % name for name in fields),
            (*fields.values(), key)).rowcount
    if changed != 1:
        raise ManagerError('not_found')
    return get(key, db)


def create(surname, name, phone_number, email, city, staff_id, db=None):
    """Новый менеджер по номеру -> (запись, пароль показывается один раз). `staff_id` — кто из CRM создал."""
    if clients.get(phone_number) is not None:
        raise ManagerError('phone_exists')
    return clients.create(surname, name, phone_number, email, city, staff_id, db or DB)


def create_login(login, surname, name, staff_id=0, db=None):
    """Вход менеджера по имени-логину (без номера, ADVISOR-ADMIN-001) -> (запись, пароль показывается один раз)."""
    import secrets
    key = login_key(login)
    if _LOGIN.fullmatch(key) is None:
        raise ManagerError('login')  # create_login только для имени-логина; номер идёт через create()
    if _row(key, db) is not None:
        raise ManagerError('phone_exists')
    password, salt = clients.new_password(), secrets.token_bytes(16)
    now = clients._now()
    with closing(clients._connect(db or DB)) as connection, connection:
        connection.execute(
            'INSERT INTO clients (phone, surname, name, email, city, deposit_usd, salt, password_hash, blocked, '
            'created_at, created_by, updated_at) VALUES (?,?,?,?,?,0,?,?,0,?,?,?)',
            (key, (surname or '').strip() or 'UA ART', (name or '').strip() or login, '—@—', '',
             salt, clients._hash(password, salt), now, int(staff_id), now))
    return get(key, db), password


def get(phone_number, db=None):
    row = _row(login_key(phone_number), db)
    return None if row is None else {name: row[name] for name in clients.PUBLIC}


def all_managers(db=None):
    return clients.all_clients(db or DB)


def reset_password(phone_number, db=None):
    import secrets
    password, salt = clients.new_password(), secrets.token_bytes(16)
    _update(login_key(phone_number), db, salt=salt, password_hash=clients._hash(password, salt))
    return password


def set_password_hash(phone_number, salt, password_hash, db=None):
    """Пароль, заданный заранее: соль и scrypt-хэш."""
    _update(login_key(phone_number), db, salt=salt, password_hash=password_hash)


def set_blocked(phone_number, blocked, db=None):
    return _update(login_key(phone_number), db, blocked=1 if blocked else 0)


def verify(phone_number, password, db=None):
    """Запись активного менеджера при верном входе, иначе None (работа одинакова при любом исходе)."""
    import hmac
    try:
        key = login_key(phone_number)
    except ManagerError:
        key = ''
    row = _row(key, db)
    salt = row['salt'] if row else b'\0' * 16
    ok = hmac.compare_digest(clients._hash(str(password), salt), row['password_hash'] if row else b'\0' * 32)
    if not row or not ok or row['blocked']:
        return None
    return {name: row[name] for name in clients.PUBLIC}


def session_key(phone_number, db=None):
    import hashlib
    try:
        key = login_key(phone_number)
    except ManagerError:
        return None
    row = _row(key, db)
    if row is None or row['blocked']:
        return None
    return hashlib.sha256(row['password_hash']).hexdigest()[:16]
