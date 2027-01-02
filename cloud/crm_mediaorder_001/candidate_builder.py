"""Build the CRM-MEDIAORDER candidate (owner backlog #4): let a manager reorder the photos/videos of a stage.

Additive store migration + one reorder action; the page (separate package crm_mediaorder_front) adds ◀ ▶ controls.

  ua_logistics.py (store):
    • _connect: additive migration — ALTER TABLE media ADD COLUMN pos INTEGER (NULL for existing rows), mirroring the
      proven route_type/europort self-healing migration. No data rewrite, payments untouched.
    • _media_list: ORDER BY COALESCE(pos, id), id — explicit order first, upload order as the stable fallback.
    • reorder_media(media_id, direction, by): normalizes pos densely across the media's stage-siblings (same order_id
      or container_id + stage) and swaps the target with its neighbour ('up' = earlier, 'down' = later). Media rows
      only; never touches payments/orders/containers.

  ua_logistics_web.py (web):
    • STAFF_POST gains 'media_order' (without it the POST handler 404s — the «Сообщить» lesson).
    • staff_action: a 'media_order' branch → store.reorder_media(id, dir, by). Manager-only like every staff action;
      the owner-only pay gate is untouched.

No money/schema-of-payments change; logistics.db is byte-snapshotted and the money invariant asserted at the boundary.
"""
import hashlib

STORE = 'ua_logistics.py'
WEB = 'ua_logistics_web.py'
TARGETS = (STORE, WEB)

STORE_MARKER = 'def reorder_media(media_id, direction, by, db=None):  # mediaorder-v1'
WEB_MARKER = "if action == 'media_order':  # mediaorder-v1"


class CandidateError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


# ── store ─────────────────────────────────────────────────────────────────────────────────────────────────────────
_S_MIGRATE = ("    for _col in ('route_type', 'europort'):\n"
              "        if _col not in _have:\n"
              "            try:\n"
              "                connection.execute(\"ALTER TABLE orders ADD COLUMN %s TEXT NOT NULL DEFAULT ''\" % _col)\n"
              "            except sqlite3.OperationalError as _error:\n"
              "                if 'duplicate column' not in str(_error).lower():\n"
              "                    raise")
_S_MIGRATE_NEW = (_S_MIGRATE + "\n"
                  "    _mhave = {_row[1] for _row in connection.execute('PRAGMA table_info(media)')}  # mediaorder-v1\n"
                  "    if 'pos' not in _mhave:\n"
                  "        try:\n"
                  "            connection.execute('ALTER TABLE media ADD COLUMN pos INTEGER')\n"
                  "        except sqlite3.OperationalError as _error:\n"
                  "            if 'duplicate column' not in str(_error).lower():\n"
                  "                raise")

_S_ORDERBY = "            for r in connection.execute('SELECT * FROM media WHERE %s ORDER BY id' % where, args)]"
_S_ORDERBY_NEW = ("            for r in connection.execute("
                  "'SELECT * FROM media WHERE %s ORDER BY COALESCE(pos, id), id' % where, args)]  # mediaorder-v1")

_S_DELMEDIA = ("        connection.execute('DELETE FROM media WHERE id = ?', (row['id'],))\n"
               "        return dict(row)")
_S_REORDER = '''
def reorder_media(media_id, direction, by, db=None):  # mediaorder-v1
    """Move a photo/video earlier ('up') or later ('down') among the media of its stage (same order/container + stage).
    Normalizes pos densely across the siblings, then swaps the target with its neighbour. Media rows only."""
    with closing(_connect(db)) as connection, connection:
        row = connection.execute('SELECT * FROM media WHERE id = ?', (int(media_id),)).fetchone()
        if row is None:
            raise Refused('not_found')
        column = 'order_id' if row['order_id'] is not None else 'container_id'
        ids = [r['id'] for r in connection.execute(
            'SELECT id FROM media WHERE %s = ? AND stage = ? ORDER BY COALESCE(pos, id), id' % column,
            (row[column], row['stage']))]
        index = ids.index(int(row['id']))
        swap = index - 1 if str(direction) == 'up' else index + 1
        if 0 <= swap < len(ids):
            ids[index], ids[swap] = ids[swap], ids[index]
        for position, identifier in enumerate(ids):
            connection.execute('UPDATE media SET pos = ? WHERE id = ?', (position, identifier))
        return {'ok': True, 'order': ids}
'''


def transform_store(text):
    if STORE_MARKER in text:
        raise CandidateError('STORE_ALREADY_PATCHED')
    for anchor, name in ((_S_MIGRATE, 'migrate'), (_S_ORDERBY, 'orderby'), (_S_DELMEDIA, 'delmedia')):
        if text.count(anchor) != 1:
            raise CandidateError('STORE_ANCHOR:%s=%d' % (name, text.count(anchor)))
    out = text.replace(_S_MIGRATE, _S_MIGRATE_NEW, 1)
    out = out.replace(_S_ORDERBY, _S_ORDERBY_NEW, 1)
    out = out.replace(_S_DELMEDIA, _S_DELMEDIA + '\n\n' + _S_REORDER.strip() + '\n', 1)
    checks = {
        'migrate_media_pos': out.count("connection.execute('ALTER TABLE media ADD COLUMN pos INTEGER')") == 1,
        'orderby_pos': out.count("ORDER BY COALESCE(pos, id), id' % where") == 1,
        'reorder_fn': out.count(STORE_MARKER) == 1,
        'orders_migrate_kept': out.count("ALTER TABLE orders ADD COLUMN %s TEXT NOT NULL DEFAULT ''") == 1,
        'delete_media_kept': out.count('def delete_media(media_id, db=None):') == 1,
        # money invariant: payments INSERT unchanged count
        'payments_insert_two_funcs': out.count('INSERT INTO payments (order_id, amount, part, confirmed_at, confirmed_by)') == 2,
        'media_table_kept': out.count('CREATE TABLE IF NOT EXISTS media') == 1,
    }
    if not all(checks.values()):
        raise CandidateError('STORE_PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


# ── web ───────────────────────────────────────────────────────────────────────────────────────────────────────────
_W_STAFFPOST = "'order_stage_notify', 'order_stage_date', 'stage_date')"
_W_STAFFPOST_NEW = "'order_stage_notify', 'order_stage_date', 'stage_date', 'media_order')  # mediaorder-v1"

_W_BRANCH_ANCHOR = ("    if action == 'stage_date':  # srv-stageupd-v1\n"
                    "        stage = int(data['stage'])\n"
                    "        at = store.stage_set_date(data['id'], stage, by, at=data.get('at'))\n"
                    "        return {'at': at}")
_W_BRANCH_NEW = (_W_BRANCH_ANCHOR + "\n"
                 "    if action == 'media_order':  # mediaorder-v1\n"
                 "        return store.reorder_media(data['id'], data.get('dir'), by)")


def transform_web(text):
    if WEB_MARKER in text:
        raise CandidateError('WEB_ALREADY_PATCHED')
    for anchor, name in ((_W_STAFFPOST, 'staffpost'), (_W_BRANCH_ANCHOR, 'branch')):
        if text.count(anchor) != 1:
            raise CandidateError('WEB_ANCHOR:%s=%d' % (name, text.count(anchor)))
    out = text.replace(_W_STAFFPOST, _W_STAFFPOST_NEW, 1)
    out = out.replace(_W_BRANCH_ANCHOR, _W_BRANCH_NEW, 1)
    checks = {
        'staffpost_media_order': out.count("'stage_date', 'media_order')") == 1,
        'branch_media_order': out.count(WEB_MARKER) == 1,
        'reorder_called': out.count('store.reorder_media(data[\'id\'], data.get(\'dir\'), by)') == 1,
        # owner-only pay gate + declare flow untouched
        'owner_gate_kept': out.count("_roles.is_owner((real or client)['phone'])") >= 1,
        'confirm_pay_kept': out.count('store.confirm_declared(') == 1,
        'staffpost_once': out.count('STAFF_POST = (') == 1,
    }
    if not all(checks.values()):
        raise CandidateError('WEB_PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


def transform(name, text):
    return transform_store(text) if name == STORE else transform_web(text)


def targets(root):
    return {name: str((root / name)) for name in TARGETS}


def build(source):
    out = {}
    for name in TARGETS:
        current = source[name].decode('utf-8')
        patched = transform(name, current)
        if patched == current:
            raise CandidateError('NO_CHANGE:' + name)
        out[name] = patched.encode('utf-8')
    return out
