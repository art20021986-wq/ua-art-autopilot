"""Build the CRM-ROROSRV-001 candidate (owner 2026-12-30, approved Картинка 14): an ADDITIVE backend patch that stores
Ro-Ro route stages PER ORDER (no container) and stops Ro-Ro orders from ever riding a container. Приём авто = «Оформление
авто» (stage 1, already per-order); the route stages (Прибытие / растаможка / Выдача) become editable directly in the
client card without forming a container. Nothing existing for container routes is changed: stages/stage_done/money/the
client cabinet stay as before.

  ua_logistics.py (store):
    1. SCHEMA 2 -> 3.
    2. NEW table order_stages(order_id, stage, done_at, done_by) PK(order_id, stage) — per-order stage dates.
    3. One-time migration (runs once, when stored schema < 3): Ro-Ro orders never ride a container — NULL their
       container_id and delete the now-empty, inactive containers (no gps, not closed, no container stages). Reversible
       via the deploy's logistics.db byte-backup.
    4. NEW order_stage_set_date(order_id, stage, by, at=None): upsert done_at for a Ro-Ro order's stage (1-9), GPS off.
    5. add_media relaxed: a Ro-Ro order may attach media on ANY stage (not only 1/9); container/non-Ro-Ro rules unchanged.
    6. _order_view_light adds item['ostages'] = {stage: done_at} so the card can render per-order stages.
    7. form_container refuses any Ro-Ro order (they are edited per-order, never containerised).

  ua_logistics_web.py (web):
    8. NEW action 'order_stage_date': calls order_stage_set_date. Silent (no client push) — a date edit is not a stage
       completion event.

Both modules are patched against the CURRENT live bytes (preview computes before/after sha); markers guard re-patching.
"""
import hashlib

STORE = 'ua_logistics.py'
WEB = 'ua_logistics_web.py'
TARGETS = (STORE, WEB)
MARK = 'roro-server-v1'
# one unique marker per module (count == 1 in the patched module, absent from the source) for the deploy smoke/guards
STORE_MARKER = "def order_stage_set_date(order_id, stage, by, at=None, db=None):  # roro-server-v1"
WEB_MARKER = "if action == 'order_stage_date':  # roro-server-v1"


class CandidateError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


# ── store edits (each old text must occur exactly once) ───────────────────────────────────────────────────────────────
_S_EDITS = (
    # 1. schema bump
    ('SCHEMA = 2', 'SCHEMA = 3'),
    # 2. new per-order stages table, before the first index
    ("CREATE INDEX IF NOT EXISTS orders_phone ON orders(phone);",
     "CREATE TABLE IF NOT EXISTS order_stages (\n"
     "  order_id INTEGER NOT NULL REFERENCES orders(id), stage INTEGER NOT NULL, done_at TEXT NOT NULL,\n"
     "  done_by TEXT NOT NULL, PRIMARY KEY (order_id, stage));\n"
     "CREATE INDEX IF NOT EXISTS orders_phone ON orders(phone);"),
    # 3. one-time Ro-Ro un-container migration, before the final schema write
    ("    connection.execute(\"UPDATE meta SET value = ? WHERE key = 'schema'\", (str(SCHEMA),))\n"
     "    return connection",
     "    _cur = connection.execute(\"SELECT value FROM meta WHERE key = 'schema'\").fetchone()  # roro-server-v1\n"
     "    if _cur is not None and str(_cur[0]).isdigit() and int(_cur[0]) < 3:\n"
     "        connection.execute(\"UPDATE orders SET container_id = NULL WHERE route_type = 'Ro-Ro' \"\n"
     "                           \"AND container_id IS NOT NULL\")\n"
     "        connection.execute(\"DELETE FROM containers WHERE id NOT IN \"\n"
     "                           \"(SELECT container_id FROM orders WHERE container_id IS NOT NULL) \"\n"
     "                           \"AND gps = '' AND closed_at IS NULL AND id NOT IN (SELECT container_id FROM stages)\")\n"
     "        connection.execute(\"UPDATE meta SET value = ? WHERE key = 'schema'\", (str(SCHEMA),))\n"
     "        connection.commit()\n"
     "        return connection\n"
     "    connection.execute(\"UPDATE meta SET value = ? WHERE key = 'schema'\", (str(SCHEMA),))\n"
     "    return connection"),
    # 4. per-order stage-date function, before _need_media
    ("def _need_media(connection, stage, order_id=None, container_id=None):",
     "def order_stage_set_date(order_id, stage, by, at=None, db=None):  # roro-server-v1\n"
     "    \"\"\"\u0414\u0430\u0442\u0430 \u044d\u0442\u0430\u043f\u0430 Ro-Ro \u041f\u041e \u0417\u0410\u041a\u0410\u0417\u0423 (\u0431\u0435\u0437 \u043a\u043e\u043d\u0442\u0435\u0439\u043d\u0435\u0440\u0430), \u043f\u043e\u043a\u0430 \u043d\u0435\u0442 GPS.\n"
     "    \u0421\u043e\u0437\u0434\u0430\u0451\u0442/\u043e\u0431\u043d\u043e\u0432\u043b\u044f\u0435\u0442 order_stages.done_at; done_by \u0441\u043e\u0445\u0440\u0430\u043d\u044f\u0435\u0442\u0441\u044f.\"\"\"\n"
     "    stage = int(stage)\n"
     "    if not 1 <= stage <= 9:\n"
     "        raise Refused('stage')\n"
     "    stamp = str(at)[:40] if at else now()\n"
     "    with closing(_connect(db)) as connection, connection:\n"
     "        row = _order_row(connection, order_id)\n"
     "        if (row['route_type'] or '') != 'Ro-Ro':\n"
     "            raise Refused('roro')\n"
     "        connection.execute('INSERT INTO order_stages VALUES (?, ?, ?, ?) ON CONFLICT(order_id, stage) '\n"
     "                           'DO UPDATE SET done_at = excluded.done_at', (row['id'], stage, stamp, str(by)))\n"
     "    return stamp\n"
     "\n\n"
     "def _need_media(connection, stage, order_id=None, container_id=None):"),
    # 5. relax add_media so a Ro-Ro order may carry media on any stage
    ("    if (stage in (1, 9)) != (order_id is not None):\n"
     "        raise Refused('media')\n"
     "    with closing(_connect(db)) as connection, connection:\n"
     "        if order_id is not None:\n"
     "            _order_row(connection, order_id)\n"
     "        else:\n"
     "            _container_row(connection, container_id)",
     "    with closing(_connect(db)) as connection, connection:  # roro-server-v1: Ro-Ro media per-order, any stage\n"
     "        if order_id is not None:\n"
     "            _mrow = _order_row(connection, order_id)\n"
     "            if stage not in (1, 9) and (_mrow['route_type'] or '') != 'Ro-Ro':\n"
     "                raise Refused('media')\n"
     "        else:\n"
     "            if stage in (1, 9):\n"
     "                raise Refused('media')\n"
     "            _container_row(connection, container_id)"),
    # 6. expose per-order stages in the light order view
    ("    item['docs'] = _doc_list(connection, row['id'])\n"
     "    return item\n\n\ndef client_view(phone, db=None):",
     "    item['docs'] = _doc_list(connection, row['id'])\n"
     "    item['ostages'] = {str(s['stage']): s['done_at'] for s in connection.execute(  # roro-server-v1\n"
     "        'SELECT stage, done_at FROM order_stages WHERE order_id = ? ORDER BY stage', (row['id'],))}\n"
     "    return item\n\n\ndef client_view(phone, db=None):"),
    # 7. form_container refuses Ro-Ro orders
    ("        if not set(ids) <= set(waiting):\n"
     "            raise Refused('queue')",
     "        if not set(ids) <= set(waiting):\n"
     "            raise Refused('queue')\n"
     "        for _r in connection.execute(  # roro-server-v1: Ro-Ro is edited per-order, never containerised\n"
     "                'SELECT route_type FROM orders WHERE id IN (%s)' % ','.join('?' for _ in ids), ids):\n"
     "            if (_r['route_type'] or '') == 'Ro-Ro':\n"
     "                raise Refused('roro')"),
)

# ── web edit ──────────────────────────────────────────────────────────────────────────────────────────────────────────
_W_EDITS = (
    ("    if action == 'stage_date':  # srv-stageupd-v1",
     "    if action == 'order_stage_date':  # roro-server-v1\n"
     "        stage = int(data['stage'])\n"
     "        at = store.order_stage_set_date(data['id'], stage, by, at=data.get('at'))\n"
     "        return {'at': at}\n"
     "    if action == 'stage_date':  # srv-stageupd-v1"),
)


def _apply(name, text, edits):
    if MARK in text:
        raise CandidateError('ALREADY_PATCHED:' + name)
    for i, (old, new) in enumerate(edits):
        c = text.count(old)
        if c != 1:
            raise CandidateError('ANCHOR:%s#%d=%d' % (name, i, c))
        text = text.replace(old, new, 1)
    return text


# kept-intact markers that must still be present exactly once after patching
_STORE_CHECKS = {
    'schema3': ('SCHEMA = 3', 1),
    'order_stages_table': ('CREATE TABLE IF NOT EXISTS order_stages (', 1),
    'migration_guard': ("if _cur is not None and str(_cur[0]).isdigit() and int(_cur[0]) < 3:", 1),
    'order_stage_func': ('def order_stage_set_date(order_id, stage, by, at=None, db=None):  # roro-server-v1', 1),
    'ostages_view': ("item['ostages'] = {str(s['stage']): s['done_at'] for s in connection.execute(  # roro-server-v1", 1),
    'form_roro_guard': ("            if (_r['route_type'] or '') == 'Ro-Ro':\n                raise Refused('roro')", 1),
    'need_media_kept': ('def _need_media(connection, stage, order_id=None, container_id=None):', 1),
    'stage_done_kept': ('def stage_done(', 1),
    'form_container_kept': ('def form_container(order_ids, by, db=None):', 1),
    'stageupd_kept': ('def stage_set_date(container_id, stage, by, at=None, db=None):  # srv-stageupd-v1', 1),
    'schema2_gone': ('SCHEMA = 2', 0),
}
_WEB_CHECKS = {
    'order_action': ("if action == 'order_stage_date':  # roro-server-v1", 1),
    'stageupd_action_kept': ("    if action == 'stage_date':  # srv-stageupd-v1", 1),
    'ready_kept': ("    if action == 'ready':", 1),
    'stage_action_kept': ("    if action == 'stage':", 1),
}


def _verify(name, out, checks):
    bad = [k for k, (s, n) in checks.items() if out.count(s) != n]
    if bad:
        raise CandidateError('PATCH_FAILED:%s:%s' % (name, ','.join(bad)))


def transform(name, text):
    if name == STORE:
        out = _apply(STORE, text, _S_EDITS)
        _verify(STORE, out, _STORE_CHECKS)
    else:
        out = _apply(WEB, text, _W_EDITS)
        _verify(WEB, out, _WEB_CHECKS)
    return out


def targets(root):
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
