"""«Ваш майбутній автомобіль» клиента (CABINET-MIRROR-001, владелец 29.11, макет 55 «да»).

Одна ответственность — авто, которое клиент покупает, и какие блоки его кабинета он видит (hidden — скрытые
блоки; владелец 29.11: «под каждого клиента давал право выбора блоков»). Авто, до и сразу после покупки: модель, лот, фото, цена под ключ
(по договору), дата договора и дата купівлі. Заполняют управляющие в своём кабинете; клиент видит это в «Мій кабінет»
и шкалу шагов по Корее (сроки — с korea.html; даты после купівлі считаются от даты купівлі). После покупки этапы и
оплаты показывает «Мої авто» (CRM), как и раньше.
База — /home/Carix/auction_clients/future.db (своя, без WAL); каждое изменение — с кем и когда (поле updated_by).
"""
from contextlib import closing
import datetime
import json
from pathlib import Path
import re
import sqlite3

DB = Path('/home/Carix/auction_clients/future.db')
FIELDS = {'title': 80, 'year': 4, 'km': 9, 'fuel': 20, 'auction': 40, 'lot': 30, 'photo': 300, 'price_usd': 9,
          'contract_date': 10, 'purchase_date': 10, 'note': 300, 'search_limit': 2}
NUMBERS = ('year', 'km', 'price_usd', 'search_limit')
LIMIT = 10  # most searches for one client (ua_lot_alerts.MAX_REQUESTS); owner 29.11: «каждому… одну машину… либо 5»
DATES = ('contract_date', 'purchase_date')
# the client cabinet blocks (owner 29.11: «сразу блоками… под каждого клиента… что ему можно, что нельзя»)
BLOCKS = ('search', 'future', 'path', 'cars', 'bids')  # «Мої дані» (name, login, «Вийти») is always shown


class FutureError(ValueError):
    pass


def _connect(db=None):
    path = Path(db or DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute('CREATE TABLE IF NOT EXISTS future (phone TEXT PRIMARY KEY, data TEXT NOT NULL, '
                       'updated_at TEXT NOT NULL, updated_by TEXT NOT NULL)')
    return connection


def clean(data):
    """Только известные поля, обрезанные; числа — цифрами; даты — ГГГГ-ММ-ДД; фото — только https."""
    value = {}
    for key, limit in FIELDS.items():
        raw = ' '.join(str((data or {}).get(key) or '').split())[:limit]
        if not raw:
            continue
        if key in NUMBERS:
            raw = re.sub(r'\D', '', raw)
            if not raw:
                raise FutureError(key)
        elif key in DATES:
            try:
                raw = datetime.date.fromisoformat(raw).isoformat()
            except ValueError:
                raise FutureError(key)
        elif key == 'photo' and not raw.startswith('https://'):
            raise FutureError(key)
        value[key] = int(raw) if key in NUMBERS else raw
        if key == 'search_limit' and not 1 <= value[key] <= LIMIT:
            raise FutureError(key)
    hidden = (data or {}).get('hidden') or []
    if not isinstance(hidden, list) or any(x not in BLOCKS for x in hidden):
        raise FutureError('hidden')
    if hidden:
        value['hidden'] = [x for x in BLOCKS if x in hidden]
    return value


def get(phone, db=None):
    with closing(_connect(db)) as connection:
        row = connection.execute('SELECT data FROM future WHERE phone = ?', (phone,)).fetchone()
    return json.loads(row['data']) if row else None


def search_limit(phone, db=None):
    """Сколько поисков авто можно этому клиенту (не задано — LIMIT)."""
    return (get(phone, db) or {}).get('search_limit') or LIMIT


def save(phone, data, by, db=None):
    """Записать (пустое — убрать) -> сохранённое или None."""
    value = clean(data)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    with closing(_connect(db)) as connection, connection:
        if not value:
            connection.execute('DELETE FROM future WHERE phone = ?', (phone,))
            return None
        connection.execute('INSERT INTO future (phone, data, updated_at, updated_by) VALUES (?, ?, ?, ?) '
                           'ON CONFLICT(phone) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at, '
                           'updated_by = excluded.updated_by', (phone, json.dumps(value, ensure_ascii=False), now,
                                                                str(by)[:80]))
    return value
