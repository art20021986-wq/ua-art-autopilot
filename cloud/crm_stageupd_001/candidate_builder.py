"""Build the CRM-STAGEUPD-001 candidate (owner 2026-12-29, approved Картинка 5): an ADDITIVE backend patch letting the
owner/manager SET and CORRECT the date of ANY stage (1–9) at any time while GPS is off — not only the next stage on
completion. Nothing existing is modified: stage_done («✅ этап выполнен»), its sequential + mandatory-media guards,
money, schema and the client cabinet all stay byte-identical.

  ua_logistics.py (store):
    • NEW function stage_set_date(container_id, stage, by, at=None, db=None): upserts the stage's done_at for any
      stage 1–9, with no order/media guard (the owner curates dates by hand until GPS works). It INSERTs a stages row
      or, if one exists, updates only its done_at (done_by/via preserved). No schema/column/arity change.

  ua_logistics_web.py (web):
    • NEW action 'stage_date': calls stage_set_date with the date from the request. Silent (no client push) — a date
      correction is not a stage-completion event.

Both are inserted before a stable, unchanged anchor, so the patch is independent of the earlier srv-stagedate-v1 patch.
logistics.db is byte-backed-up by the deploy; preview compiles the real live modules server-side.
"""
import hashlib

STORE = 'ua_logistics.py'
WEB = 'ua_logistics_web.py'
TARGETS = (STORE, WEB)

STORE_MARKER = "def stage_set_date(container_id, stage, by, at=None, db=None):  # srv-stageupd-v1"
WEB_MARKER = "if action == 'stage_date':  # srv-stageupd-v1"


class CandidateError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


# ── store (ua_logistics.py): insert stage_set_date right before _need_media ───────────────────────────────────────────
_S_ANCHOR = "def _need_media(connection, stage, order_id=None, container_id=None):"
_S_NEWFUNC = (
    "def stage_set_date(container_id, stage, by, at=None, db=None):  # srv-stageupd-v1\n"
    "    \"\"\"Поставить/исправить дату любого этапа (1\u20139) вручную, пока нет GPS \u2014 без гейта очередности и медиа.\n"
    "    Создаёт запись этапа или обновляет только её done_at (done_by/via сохраняются).\"\"\"\n"
    "    stage = int(stage)\n"
    "    if not 1 <= stage <= 9:\n"
    "        raise Refused('stage')\n"
    "    stamp = str(at)[:40] if at else now()\n"
    "    with closing(_connect(db)) as connection, connection:\n"
    "        row = _container_row(connection, container_id)\n"
    "        connection.execute('INSERT INTO stages VALUES (?, ?, ?, ?, ?) ON CONFLICT(container_id, stage) '\n"
    "                           'DO UPDATE SET done_at = excluded.done_at', (row['id'], stage, stamp, str(by), 'hand'))\n"
    "    return stamp\n"
    "\n\n"
    "def _need_media(connection, stage, order_id=None, container_id=None):"
)


def transform_store(text):
    if STORE_MARKER in text:
        raise CandidateError('STORE_ALREADY_PATCHED')
    if text.count(_S_ANCHOR) != 1:
        raise CandidateError('STORE_ANCHOR:need_media=%d' % text.count(_S_ANCHOR))
    out = text.replace(_S_ANCHOR, _S_NEWFUNC, 1)
    checks = {
        'new_func': out.count('def stage_set_date(container_id, stage, by, at=None, db=None):') == 1,
        'marker': out.count('# srv-stageupd-v1') == 1,
        'upsert': out.count('ON CONFLICT(container_id, stage) ') == 1,
        'need_media_kept': out.count('def _need_media(connection, stage, order_id=None, container_id=None):') == 1,
        'stage_done_kept': out.count('def stage_done(') == 1,
        'close_route_kept': out.count('def close_route(') == 1,
    }
    if not all(checks.values()):
        raise CandidateError('STORE_PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


# ── web (ua_logistics_web.py): insert the 'stage_date' action right before the 'ready' action ─────────────────────────
_W_ANCHOR = "    if action == 'ready':"
_W_NEW = (
    "    if action == 'stage_date':  # srv-stageupd-v1\n"
    "        stage = int(data['stage'])\n"
    "        at = store.stage_set_date(data['id'], stage, by, at=data.get('at'))\n"
    "        return {'at': at}\n"
    "    if action == 'ready':"
)


def transform_web(text):
    if WEB_MARKER in text:
        raise CandidateError('WEB_ALREADY_PATCHED')
    if text.count(_W_ANCHOR) != 1:
        raise CandidateError('WEB_ANCHOR:ready=%d' % text.count(_W_ANCHOR))
    out = text.replace(_W_ANCHOR, _W_NEW, 1)
    checks = {
        'new_action': out.count("if action == 'stage_date':  # srv-stageupd-v1") == 1,
        'calls_set_date': out.count('store.stage_set_date(data[\'id\'], stage, by, at=data.get(\'at\'))') == 1,
        'ready_kept': out.count("    if action == 'ready':") == 1,
        'stage_action_kept': out.count("    if action == 'stage':") == 1,
    }
    if not all(checks.values()):
        raise CandidateError('WEB_PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


def transform(name, text):
    return transform_store(text) if name == STORE else transform_web(text)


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
