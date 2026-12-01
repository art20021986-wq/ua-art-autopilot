"""Чат ставок (BID-CHAT-001) — учёт ставок группы автопокупки владельца.

Одна ответственность — записи: какой лот отправлен на ставку (предел «Ціна до»), кто нажал «✅ Поставил» и когда,
результат «🏆 Выиграли / ✖ Не выиграли», цена выигрыша и видео ставки (по желанию — для TikTok), напоминание за 15 минут
закреплённый план дня и расшифровка оценки (один раз в группу). База /home/Carix/auction_clients/bid_chat.db (SQLite, файл 600). Время торгов — строка lots.json
(корейское «2026/12/03 13:00»), она же сортирует. Только стандартная библиотека.
"""
from contextlib import closing
import datetime
import os
from pathlib import Path
import sqlite3

# своя база: auction_clients/bids.db — ставки клиентов сайта (ua_auction_bids), её не трогаем (BIDCHAT-FIX, 01.12)
DB = Path('/home/Carix/auction_clients/bid_chat.db')
REMIND = datetime.timedelta(minutes=15)
SCHEMA = '''
CREATE TABLE IF NOT EXISTS bids (id INTEGER PRIMARY KEY, chat_id INTEGER NOT NULL, request_id INTEGER NOT NULL,
    lot_key TEXT NOT NULL, lot_id TEXT NOT NULL, lot_no TEXT NOT NULL, house TEXT NOT NULL, title TEXT NOT NULL,
    summary TEXT NOT NULL, start TEXT NOT NULL, cap_usd INTEGER NOT NULL, card_msg INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'sent', by_name TEXT NOT NULL DEFAULT '', by_id INTEGER NOT NULL DEFAULT 0,
    placed_at TEXT NOT NULL DEFAULT '', result_msg INTEGER NOT NULL DEFAULT 0, result_by TEXT NOT NULL DEFAULT '',
    result_at TEXT NOT NULL DEFAULT '', price_usd INTEGER NOT NULL DEFAULT 0, video TEXT NOT NULL DEFAULT '',
    reminded INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, UNIQUE (chat_id, lot_key));
CREATE TABLE IF NOT EXISTS legends (chat_id INTEGER PRIMARY KEY, message_id INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS plans (chat_id INTEGER NOT NULL, day TEXT NOT NULL, message_id INTEGER NOT NULL,
    PRIMARY KEY (chat_id, day));
'''
ORDER = 'ORDER BY start, CAST(lot_no AS INTEGER), id'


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


def _rows(sql, args=(), db=None):
    with closing(_connect(db)) as connection:
        return [dict(row) for row in connection.execute(sql, args).fetchall()]


def _write(sql, args=(), db=None):
    with closing(_connect(db)) as connection, connection:
        return connection.execute(sql, args).rowcount


def add(chat_id, request_id, lot, cap_usd, summary, db=None):
    """Лот отправлен на ставку -> id или None (этот лот в этой группе уже был)."""
    with closing(_connect(db)) as connection, connection:
        cursor = connection.execute(
            'INSERT OR IGNORE INTO bids (chat_id, request_id, lot_key, lot_id, lot_no, house, title, summary, start, '
            'cap_usd, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
            (chat_id, request_id, lot['key'], str(lot['id']), str(lot.get('lot_no') or ''), lot.get('house') or '',
             str(lot.get('title') or ''), summary, lot.get('auction_start') or '', int(cap_usd), _now()))
        return cursor.lastrowid if cursor.rowcount else None


def set_card(bid_id, message_id, db=None):
    _write('UPDATE bids SET card_msg = ? WHERE id = ?', (message_id, bid_id), db)


def get(bid_id, db=None):
    rows = _rows('SELECT * FROM bids WHERE id = ?', (bid_id,), db)
    return rows[0] if rows else None


def place(bid_id, by_name, by_id, db=None):
    """«✅ Поставил» -> ставка или None (уже отмечена)."""
    if not _write("UPDATE bids SET status = 'placed', by_name = ?, by_id = ?, placed_at = ? WHERE id = ? AND "
                  "status = 'sent'", (str(by_name)[:64], int(by_id), _now(), bid_id), db):
        return None
    return get(bid_id, db)


def set_result_msg(bid_id, message_id, db=None):
    _write('UPDATE bids SET result_msg = ? WHERE id = ?', (message_id, bid_id), db)


def result(bid_id, won, by_name, db=None):
    """«🏆 Выиграли» / «✖ Не выиграли» -> ставка или None (результат уже есть или ставка не поставлена)."""
    if not _write("UPDATE bids SET status = ?, result_by = ?, result_at = ? WHERE id = ? AND status = 'placed'",
                  ('won' if won else 'lost', str(by_name)[:64], _now(), bid_id), db):
        return None
    return get(bid_id, db)


def by_message(chat_id, message_id, db=None):
    """Ставка, на свёрнутую строку которой ответили (видео, цена)."""
    rows = _rows('SELECT * FROM bids WHERE chat_id = ? AND result_msg = ?', (chat_id, message_id), db)
    return rows[0] if rows else None


def set_price(bid_id, usd, db=None):
    return _write("UPDATE bids SET price_usd = ? WHERE id = ? AND status = 'won'", (int(usd), bid_id), db)


def set_video(bid_id, file_id, db=None):
    return _write("UPDATE bids SET video = ? WHERE id = ? AND status != 'sent'", (str(file_id)[:200], bid_id), db)


def upcoming(chat_id, now_start, db=None):
    """Неотмеченные ставки группы с торгами не раньше `now_start` (строка времени Кореи), по порядку."""
    return _rows("SELECT * FROM bids WHERE chat_id = ? AND status = 'sent' AND start >= ? " + ORDER,
                 (chat_id, now_start), db)


def day(chat_id, korea_day, db=None):
    """Ставки группы на день Кореи «2026/12/03»."""
    return _rows('SELECT * FROM bids WHERE chat_id = ? AND substr(start, 1, 10) = ? ' + ORDER,
                 (chat_id, korea_day), db)


def chats(korea_day, db=None):
    return [row['chat_id'] for row in _rows('SELECT DISTINCT chat_id FROM bids WHERE substr(start, 1, 10) = ?',
                                            (korea_day,), db)]


def due(now_start, soon_start, db=None):
    """Первые неотмеченные ставки каждого аукциона, торги которого начнутся в [now_start, soon_start]."""
    rows = _rows("SELECT * FROM bids WHERE status = 'sent' AND reminded = 0 AND start >= ? AND start <= ? " + ORDER,
                 (now_start, soon_start), db)
    first = {}
    for row in rows:
        first.setdefault((row['chat_id'], row['house'], row['start']), row)
    return list(first.values())


def reminded(chat_id, house, start, db=None):
    _write('UPDATE bids SET reminded = 1 WHERE chat_id = ? AND house = ? AND start = ?', (chat_id, house, start), db)


def plan_message(chat_id, korea_day, db=None):
    rows = _rows('SELECT message_id FROM plans WHERE chat_id = ? AND day = ?', (chat_id, korea_day), db)
    return rows[0]['message_id'] if rows else None


def set_plan(chat_id, korea_day, message_id, db=None):
    _write('INSERT OR REPLACE INTO plans VALUES (?,?,?)', (chat_id, korea_day, message_id), db)


def legend_posted(chat_id, db=None):
    return bool(_rows('SELECT 1 FROM legends WHERE chat_id = ?', (chat_id,), db))


def set_legend(chat_id, message_id, db=None):
    _write('INSERT OR REPLACE INTO legends VALUES (?,?)', (chat_id, message_id), db)


def stats(db=None):
    """Для учёта в кабинете (второй шаг): по дням и по тому, кто ставил."""
    return _rows("SELECT substr(start, 1, 10) AS day, by_name, status, COUNT(*) AS count, SUM(video != '') AS videos, "
                 "SUM(price_usd) AS won_usd FROM bids WHERE status != 'sent' GROUP BY 1, 2, 3 ORDER BY 1 DESC", (), db)
