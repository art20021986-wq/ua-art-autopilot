"""Build the CRM-STAGEDATE-001 candidate (owner 2026-12-29): one small, additive, anchor-based backend patch letting the
owner/manager set a MANUAL DATE for a route stage on step 5, instead of the date always being «now». No schema change,
no new column, no change to the sequential stage pipeline, money, or the client cabinet.

  ua_logistics.py (store):
    • stage_done() gains an optional `at` argument. When given, the stage's done_at is that date; otherwise it stays
      now() exactly as before. The INSERT keeps its 5 values (done_at column already exists) — no table change, so no
      INSERT-arity risk.

  ua_logistics_web.py (web):
    • the 'stage' action passes the optional date from the request (data.get('at')) through to stage_done. When the page
      sends no date, behaviour is byte-identical to today.

Pure additive: every existing caller of stage_done (which passes no `at`) behaves exactly as before; the event sent to
clients, GPS, MANDATORY media checks and stage ordering are untouched. logistics.db is byte-backed-up by the deploy.
"""
import hashlib

STORE = 'ua_logistics.py'
WEB = 'ua_logistics_web.py'
TARGETS = (STORE, WEB)

# markers proving each patch is present (detect an already-patched module)
STORE_MARKER = "stamp = str(at)[:40] if at else now()  # srv-stagedate-v1"
WEB_MARKER = "by, at=data.get('at'))  # srv-stagedate-v1"


class CandidateError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


# ── store (ua_logistics.py) ───────────────────────────────────────────────────────────────────────────────────────
_S_SIG = "def stage_done(container_id, stage, by, via='hand', db=None):"
_S_SIG_NEW = "def stage_done(container_id, stage, by, via='hand', db=None, at=None):"

_S_STAMP = ("        stamp = now()\n"
            "        connection.execute('INSERT INTO stages VALUES (?, ?, ?, ?, ?)', (row['id'], stage, stamp, str(by), via))")
_S_STAMP_NEW = ("        stamp = str(at)[:40] if at else now()  # srv-stagedate-v1\n"
                "        connection.execute('INSERT INTO stages VALUES (?, ?, ?, ?, ?)', (row['id'], stage, stamp, str(by), via))")


def transform_store(text):
    if STORE_MARKER in text:
        raise CandidateError('STORE_ALREADY_PATCHED')
    for anchor, name in ((_S_SIG, 'signature'), (_S_STAMP, 'stamp')):
        if text.count(anchor) != 1:
            raise CandidateError('STORE_ANCHOR:%s=%d' % (name, text.count(anchor)))
    out = text.replace(_S_SIG, _S_SIG_NEW, 1).replace(_S_STAMP, _S_STAMP_NEW, 1)
    checks = {
        'sig_at': out.count("def stage_done(container_id, stage, by, via='hand', db=None, at=None):") == 1,
        'stamp_manual': out.count("stamp = str(at)[:40] if at else now()  # srv-stagedate-v1") == 1,
        # the stages INSERTs keep their arity (no schema/column change): stage_done's 5-placeholder insert and
        # close_route's literal-9 insert both stay, total two `INTO stages VALUES` statements
        'stages_insert_5': out.count("INSERT INTO stages VALUES (?, ?, ?, ?, ?)") == 1,
        'stages_insert_total': out.count("INTO stages VALUES") == 2,
        'stage_done_kept': out.count('def stage_done(') == 1,
        'need_media_kept': out.count('def _need_media(') == 1,
    }
    if not all(checks.values()):
        raise CandidateError('STORE_PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


# ── web (ua_logistics_web.py) ─────────────────────────────────────────────────────────────────────────────────────
_W_STAGE = "        at = store.stage_done(data['id'], stage, by)"
_W_STAGE_NEW = "        at = store.stage_done(data['id'], stage, by, at=data.get('at'))  # srv-stagedate-v1"


def transform_web(text):
    if WEB_MARKER in text:
        raise CandidateError('WEB_ALREADY_PATCHED')
    if text.count(_W_STAGE) != 1:
        raise CandidateError('WEB_ANCHOR:stage=%d' % text.count(_W_STAGE))
    out = text.replace(_W_STAGE, _W_STAGE_NEW, 1)
    checks = {
        'stage_at': out.count("store.stage_done(data['id'], stage, by, at=data.get('at'))") == 1,
        'stage_done_called_once': out.count('store.stage_done(') == 1,
        'stage_action_kept': out.count("if action == 'stage':") == 1,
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
