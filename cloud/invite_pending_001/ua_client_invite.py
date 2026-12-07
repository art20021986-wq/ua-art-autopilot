"""«➕ Новий клієнт»: приглашение клиента и вход через Google (CABINET-FIX-001 этап 3, владелец 30.11, картинки 3 и 4).

Владелец: «где добавить клиента, оптового или розничного… у Олега, у меня»; «Фамилия, имя, номер телефона… Telegram…
дальше он уже сам»; «сколько возможностей он может создавать… по рекомендации 1»; вход только через Google или Apple,
обойти нельзя.
Одна ответственность — приглашения и привязка Google:
- управляющий создаёт приглашение: прізвище, ім'я, телефон, @нік (можно пусто), опт/роздріб, сколько автопідборів
  (1–10, по умолчанию 1) -> одноразовый код ссылки на CODE_DAYS дней;
- клиент входит через Google по ссылке: ID-токен Google проверен (ua_google_id), приглашение закрыто, Google-аккаунт
  привязан к телефону; повторный вход — по привязке;
- база /home/Carix/auction_clients/invites.db (SQLite, файл 600). Паролей и токенов Google не хранит.
Создание входа сайта, лимита и клиента в общей базе — в ua_lot_alerts_web (там же права). Только стандартная библиотека.
"""
from contextlib import closing
import datetime
import os
from pathlib import Path
import secrets
import sqlite3

DB = Path('/home/Carix/auction_clients/invites.db')
CODE_DAYS = 7
KINDS = ('wholesale', 'retail')  # опт, роздріб
LIMIT_MAX = 10
SCHEMA = '''
CREATE TABLE IF NOT EXISTS invites (code TEXT PRIMARY KEY, surname TEXT NOT NULL, name TEXT NOT NULL, phone TEXT NOT NULL,
                                    nick TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL, search_limit INTEGER NOT NULL,
                                    created_by TEXT NOT NULL, created_at TEXT NOT NULL, until TEXT NOT NULL,
                                    used_at TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS kinds (phone TEXT PRIMARY KEY, kind TEXT NOT NULL, at TEXT NOT NULL, by TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS identities (provider TEXT NOT NULL, subject TEXT NOT NULL, phone TEXT NOT NULL UNIQUE,
                                       email TEXT NOT NULL, at TEXT NOT NULL, PRIMARY KEY (provider, subject));
'''


class InviteError(ValueError):
    """Поле или код не подходят (сообщение — короткий ключ для кабинета)."""


def _now(delta=None):
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    return (now + delta if delta else now).isoformat()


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


def _text(value, field, limit=60):
    value = ' '.join(str(value or '').split())
    if not 1 <= len(value) <= limit:
        raise InviteError(field)
    return value


def create(data, created_by, db=None):
    """Новое приглашение -> код. Телефон и @нік проверяет вызывающий (ua_lot_alerts.phone/nick)."""
    kind = data.get('kind')
    if kind not in KINDS:
        raise InviteError('kind')
    try:
        limit = int(data.get('search_limit') or 1)
    except (TypeError, ValueError):
        raise InviteError('search_limit') from None
    if not 1 <= limit <= LIMIT_MAX:
        raise InviteError('search_limit')
    code = secrets.token_urlsafe(12)
    with closing(_connect(db)) as connection, connection:
        connection.execute(
            'INSERT INTO invites (code, surname, name, phone, nick, kind, search_limit, created_by, created_at, until) '
            'VALUES (?,?,?,?,?,?,?,?,?,?)',
            (code, _text(data.get('surname'), 'surname'), _text(data.get('name'), 'name'), data['phone'],
             data.get('nick') or '', kind, limit, created_by, _now(), _now(datetime.timedelta(days=CODE_DAYS))))
    return code


def get(code, db=None):
    """Действующее (не использованное, не просроченное) приглашение или None."""
    with closing(_connect(db)) as connection:
        row = connection.execute("SELECT * FROM invites WHERE code = ? AND used_at = '' AND until > ?",
                                 (str(code or ''), _now())).fetchone()
    return dict(row) if row else None


def use(code, provider, subject, email, db=None):
    """Закрыть приглашение и привязать аккаунт Google к телефону -> приглашение. Код один раз; один аккаунт — один
    телефон."""
    with closing(_connect(db)) as connection, connection:
        connection.execute('BEGIN IMMEDIATE')
        row = connection.execute("SELECT * FROM invites WHERE code = ? AND used_at = '' AND until > ?",
                                 (str(code or ''), _now())).fetchone()
        if row is None:
            raise InviteError('invite')
        bound = connection.execute('SELECT phone FROM identities WHERE provider = ? AND subject = ?',
                                   (provider, subject)).fetchone()
        if bound and bound['phone'] != row['phone']:
            raise InviteError('identity_taken')
        connection.execute("UPDATE invites SET used_at = ? WHERE code = ?", (_now(), row['code']))
        connection.execute('INSERT OR REPLACE INTO identities VALUES (?,?,?,?,?)',
                           (provider, subject, row['phone'], str(email or '')[:120], _now()))
    return dict(row)


def phone_of(provider, subject, db=None):
    """Телефон клиента, привязанный к аккаунту, или None (повторный вход)."""
    with closing(_connect(db)) as connection:
        row = connection.execute('SELECT phone FROM identities WHERE provider = ? AND subject = ?',
                                 (provider, subject)).fetchone()
    return row['phone'] if row else None


def kinds(db=None):
    """{телефон: 'wholesale'|'retail'}: изменённое управляющим, иначе из последнего приглашения."""
    with closing(_connect(db)) as connection:
        rows = connection.execute('SELECT phone, kind FROM invites ORDER BY created_at').fetchall()
        changed = connection.execute('SELECT phone, kind FROM kinds').fetchall()
    value = {row['phone']: row['kind'] for row in rows}
    value.update({row['phone']: row['kind'] for row in changed})
    return value


def set_kind(phone, kind, by, db=None):
    """Опт/Роздріб клиента (владелец 30.11, макет 83: переключатель в «🗂 Клієнти та групи»)."""
    if kind not in KINDS:
        raise InviteError('kind')
    with closing(_connect(db)) as connection, connection:
        connection.execute('INSERT OR REPLACE INTO kinds VALUES (?,?,?,?)', (phone, kind, _now(), str(by)[:80]))


def pending(db=None):
    """Приглашённые, которые ещё не вошли (для «🗂 Клієнти та групи»). INVITE-PENDING-001 (владелец 07.12, «да» 7a2a892d):
    по одному на телефон (последнее приглашение); кто уже клиент сайта (вошёл любым способом) — не здесь."""
    import ua_auction_clients as clients
    with closing(_connect(db)) as connection:
        rows = connection.execute("SELECT surname, name, phone, kind, until, created_by FROM invites WHERE used_at = '' "
                                  "AND until > ? ORDER BY created_at DESC, rowid DESC", (_now(),)).fetchall()
    seen, waiting = set(), []
    for row in rows:
        if row['phone'] in seen:
            continue
        seen.add(row['phone'])
        if clients.get(row['phone']) is None:
            waiting.append(dict(row))
    return waiting
