"""Build the CRM-ROUTE candidate (owner Вариант 2, step 2 — route editor): two surgical, anchor-based patches to the
live logistics backend so a manager can edit a car's route (type Ro-Ro/Контейнеровоз · Georgia port · Europe port ·
destination) from the order card, exactly as the approved prototype shows, and the client is notified (cabinet +
Telegram) on every change. No money model change (that is step 3).

Patched modules (both verified against their before-sha at the write boundary; the build aborts on any drift or if a
module is already patched):

  ua_logistics.py (store):
    • new constants ROUTE_TYPES / EUROPORTS;
    • two new nullable columns route_type / europort in the orders CREATE (for fresh DBs) PLUS an idempotent, additive
      lazy migration in _connect (PRAGMA-guarded ALTER TABLE ADD COLUMN, race-safe: a concurrent first-connect that
      hits "duplicate column name" is treated as already-migrated, never a 500), SCHEMA 1 -> 2;
    • set_route(order_id, data, by): validate the four fields, UPDATE them (allowed until the car is delivered /
      cancelled), return the fresh order view.  payments / confirm_payment are untouched.

  ua_logistics_web.py (web):
    • STAFF_POST gains 'route';
    • staff_action grows a 'route' branch -> store.set_route + _event(order, 'route', ...) so the client gets the
      change in the cabinet feed AND their Telegram group;
    • _route_line(order) composes the human route string; text_uk gains a 'route' template (uk).

The additive migration was proven on a copy of the live DB (dry-run LOGISTMIG-20261227 FINISHED: idempotent, every
order's paid total byte-equal before/after, counts and old columns intact) and independently reconciled by the
coordinator. The deploy additionally byte-backs-up logistics.db for rollback.
"""
import hashlib

STORE = 'ua_logistics.py'
WEB = 'ua_logistics_web.py'
TARGETS = (STORE, WEB)

# markers proving each patch is present (each appears after patch; used to detect an already-patched module)
STORE_MARKER = 'def set_route('
WEB_MARKER = "'media_delete', 'route')"


class CandidateError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


# ── store (ua_logistics.py) ───────────────────────────────────────────────────────────────────────────────────────
_S_ORIGINS = "ORIGINS = ('Поти', 'Батуми', 'Рустави')\n"
_S_ORIGINS_NEW = _S_ORIGINS + "ROUTE_TYPES = ('Ro-Ro', 'Контейнеровоз')\nEUROPORTS = ('Констанца', 'Варна')\n"

_S_SCHEMA = '\nSCHEMA = 1\n'
_S_SCHEMA_NEW = '\nSCHEMA = 2\n'

_S_CREATE = "  accepted_at TEXT, accepted_by TEXT, ready_at TEXT, ready_by TEXT, cancelled_at TEXT);"
_S_CREATE_NEW = ("  accepted_at TEXT, accepted_by TEXT, ready_at TEXT, ready_by TEXT, cancelled_at TEXT,\n"
                 "  route_type TEXT NOT NULL DEFAULT '', europort TEXT NOT NULL DEFAULT '');")

_S_META = ("    connection.execute(\"INSERT OR IGNORE INTO meta VALUES ('schema', ?)\", (str(SCHEMA),))\n"
           "    return connection\n")
_S_META_NEW = ("    connection.execute(\"INSERT OR IGNORE INTO meta VALUES ('schema', ?)\", (str(SCHEMA),))\n"
               "    _have = {_row[1] for _row in connection.execute('PRAGMA table_info(orders)')}\n"
               "    for _col in ('route_type', 'europort'):\n"
               "        if _col not in _have:\n"
               "            try:\n"
               "                connection.execute(\"ALTER TABLE orders ADD COLUMN %s TEXT NOT NULL DEFAULT ''\" % _col)\n"
               "            except sqlite3.OperationalError as _error:\n"
               "                if 'duplicate column' not in str(_error).lower():\n"
               "                    raise\n"
               "    connection.execute(\"UPDATE meta SET value = ? WHERE key = 'schema'\", (str(SCHEMA),))\n"
               "    return connection\n")

_S_ACCEPT = "def accept_car(order_id, by, db=None):"
_S_SETROUTE = (
    "def set_route(order_id, data, by, db=None):\n"
    "    \"\"\"Управляющий меняет маршрут заказа (тип рейса, порт Грузии, европорт, направление) — до оплаты и в пути,\n"
    "    пока авто не выдано и заявка не отменена. Деньги/оплаты не затрагиваются.\"\"\"\n"
    "    route_type = str(data.get('route_type') or '')\n"
    "    origin = str(data.get('origin') or '')\n"
    "    europort = str(data.get('europort') or '')\n"
    "    dest = str(data.get('dest') or '')\n"
    "    if route_type not in ROUTE_TYPES or origin not in ORIGINS or europort not in EUROPORTS or dest not in DESTS:\n"
    "        raise Refused('route')\n"
    "    with closing(_connect(db)) as connection, connection:\n"
    "        row = _order_row(connection, order_id)\n"
    "        if row['cancelled_at'] or row['ready_at']:\n"
    "            raise Refused('state')\n"
    "        connection.execute('UPDATE orders SET route_type = ?, origin = ?, europort = ?, dest = ? WHERE id = ?',\n"
    "                           (route_type, origin, europort, dest, row['id']))\n"
    "        return _order_view(connection, _order_row(connection, row['id']))\n"
    "\n\n"
)


def transform_store(text):
    if STORE_MARKER in text or 'ROUTE_TYPES' in text:
        raise CandidateError('STORE_ALREADY_PATCHED')
    for anchor, count in ((_S_ORIGINS, 1), (_S_SCHEMA, 1), (_S_CREATE, 1), (_S_META, 1), (_S_ACCEPT, 1)):
        if text.count(anchor) != 1:
            raise CandidateError('STORE_ANCHOR:%r=%d' % (anchor[:24], text.count(anchor)))
    out = text.replace(_S_ORIGINS, _S_ORIGINS_NEW, 1)
    out = out.replace(_S_SCHEMA, _S_SCHEMA_NEW, 1)
    out = out.replace(_S_CREATE, _S_CREATE_NEW, 1)
    out = out.replace(_S_META, _S_META_NEW, 1)
    out = out.replace(_S_ACCEPT, _S_SETROUTE + _S_ACCEPT, 1)
    checks = {
        'constants': out.count("ROUTE_TYPES = ('Ro-Ro', 'Контейнеровоз')") == 1 and out.count("EUROPORTS = ('Констанца', 'Варна')") == 1,
        'schema2': out.count('\nSCHEMA = 2\n') == 1 and '\nSCHEMA = 1\n' not in out,
        'columns': out.count("route_type TEXT NOT NULL DEFAULT ''") == 1 and out.count("europort TEXT NOT NULL DEFAULT ''") == 1,
        'migration': out.count("ALTER TABLE orders ADD COLUMN %s TEXT NOT NULL DEFAULT ''") == 1 and 'duplicate column' in out,
        'set_route': out.count(STORE_MARKER) == 1,
        'accept_kept': out.count(_S_ACCEPT) == 1,
    }
    if not all(checks.values()):
        raise CandidateError('STORE_PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


# ── web (ua_logistics_web.py) ─────────────────────────────────────────────────────────────────────────────────────
_W_STAFFPOST = "STAFF_POST = ('pay', 'accept', 'form', 'gps', 'stage', 'ready', 'close', 'cancel', 'media_delete')"
_W_STAFFPOST_NEW = "STAFF_POST = ('pay', 'accept', 'form', 'gps', 'stage', 'ready', 'close', 'cancel', 'media_delete', 'route')"

_W_STAFFDEF = "def staff_action(action, data, user, send=None):"
_W_ROUTELINE = (
    "def _route_line(order):\n"
    "    \"\"\"Собранный маршрут: тип · порт Грузии → європорт → напрямок (для картки й повідомлення).\"\"\"\n"
    "    ge = ORIGIN_UK.get(order['origin'], order['origin'])\n"
    "    return '%s · %s \u2192 %s \u2192 %s' % (order.get('route_type') or '', ge, order.get('europort') or '', DEST_UK[order['dest']])\n"
    "\n\n"
)

_W_RAISE = "    raise store.Refused('not_found')"
_W_ROUTEBRANCH = (
    "    if action == 'route':\n"
    "        order = store.set_route(data['id'], data, by)\n"
    "        line = _route_line(order)\n"
    "        _event(order, 'route', {'route_line': line}, send=send)\n"
    "        return {'ok': True, 'route_line': line}\n"
    "    raise store.Refused('not_found')"
)

_W_RETURN = "    return ''\n"
_W_RETURN_NEW = (
    "    if kind == 'route':\n"
    "        return '\U0001f9ed %s \u2014 маршрут оновлено: %s.' % (args['car'], args['route_line'])\n"
    "    return ''\n"
)


def transform_web(text):
    if WEB_MARKER in text or '_route_line' in text:
        raise CandidateError('WEB_ALREADY_PATCHED')
    for anchor, count in ((_W_STAFFPOST, 1), (_W_STAFFDEF, 1), (_W_RAISE, 1), (_W_RETURN, 1)):
        if text.count(anchor) != 1:
            raise CandidateError('WEB_ANCHOR:%r=%d' % (anchor[:24], text.count(anchor)))
    out = text.replace(_W_STAFFPOST, _W_STAFFPOST_NEW, 1)
    out = out.replace(_W_STAFFDEF, _W_ROUTELINE + _W_STAFFDEF, 1)
    out = out.replace(_W_RAISE, _W_ROUTEBRANCH, 1)
    out = out.replace(_W_RETURN, _W_RETURN_NEW, 1)
    checks = {
        'staff_post': out.count(WEB_MARKER) == 1,
        'route_line': out.count('def _route_line(') == 1,
        'route_branch': out.count("if action == 'route':") == 1 and out.count('store.set_route(') == 1,
        'text_template': out.count("if kind == 'route':") == 1,
        'raise_kept': out.count("raise store.Refused('not_found')") == 1,
    }
    if not all(checks.values()):
        raise CandidateError('WEB_PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


def transform(name, text):
    return transform_store(text) if name == STORE else transform_web(text)


def targets(root):
    """Existing server files the candidate replaces in place (read for the before-sha)."""
    return {name: str((root / name)) for name in TARGETS}


def build(source):
    """{module path: new bytes}. `source` holds the CURRENT server bytes of each target (before-sha checked upstream)."""
    out = {}
    for name in TARGETS:
        current = source[name].decode('utf-8')
        patched = transform(name, current)
        if patched == current:
            raise CandidateError('NO_CHANGE:' + name)
        out[name] = patched.encode('utf-8')
    return out
