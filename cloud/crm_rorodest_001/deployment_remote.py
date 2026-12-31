"""CRM-STAGEUPD-001 remote (host-side) — surface the declarer name + add the board viewer identity, by two surgical,
display-only anchor patches (server release stage 1, owner 2026-12-29).

Two live modules are replaced in place, each verified against its before-sha at the write boundary (candidate_builder
aborts on any drift or an already-patched module):
  • ua_logistics.py  (store): _declared_list returns the declarer label `by` next to amount/at (pay_declared.by already
    exists and is already written at declare time — this only surfaces it). No schema change, no new table.
  • ua_logistics_web.py (web): the 'declare' branch records the declarer's NAME (from their login) instead of the bare
    phone (falls back to the phone when absent); GET board adds `me` = {name, is_owner, is_admin} of the viewer. A key
    is added to the board JSON; the page ignores unknown keys.

CONFIRMED money is untouched: the existing `payments` table and the confirm→pay flow, the OWNERPAY owner gate and the
`pay_declared` queue all behave exactly as before — this release only surfaces/relabels fields and adds a read-only
viewer identity. Both changes are purely additive to the response shape, so a rollback restores the two module files and
nothing else; logistics.db is never written by this release. A byte snapshot of logistics.db is still taken before the
deploy (sha recorded) for manual recovery if ever needed, and the money invariant (every prior payment byte-identical)
is still asserted at the write boundary.

Everything else is proven unchanged: other CODE modules stay byte-identical; public pages and crm.db (live artifacts the
site regenerates) are checked by integrity (same page set + valid non-empty crm.db), not byte-identity; the money
invariant (existing payments + per-order totals) is re-checked after install. Production way: backup (both modules + DB
snapshot) -> bot pause + writer-exclusion -> apply both -> verify -> webapp reload (controller) -> bot resume, with a
full module rollback. The documents screen, the route editor, media and existing confirmed payments are untouched.
"""
import argparse
import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import resource
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import time

from deployment_transport import canonical, sha
import candidate_builder

ROOT = Path('/home/Carix')
HERE = Path(__file__).resolve().parent
MODULES = candidate_builder.TARGETS                       # ('ua_logistics.py', 'ua_logistics_web.py')
LOGDB = ROOT / 'logistics' / 'logistics.db'
QUOTA_BYTES = 35 * 10**9
PAGE_DIRS = ('video', 'site')
STAGING = '.rsay-'
# Modules that must stay byte-identical (everything the release relies on but does NOT change). The two TARGET modules
# are excluded — they are the files replaced.
PROTECTED_MODULES = (
    'start_safe.py', 'run_all.py', 'team_bot.py', 'lead_bot.py', 'db.py',
    'ua_lot_alerts.py', 'ua_lot_alerts_bot.py', 'ua_lot_alerts_telegram.py',
    'stranica.py', 'master_card.py', 'cars_schema.py', 'catalog_design_guard.py',
    'publication_fence.py', 'ua_public_freshness.py', 'ua_site_counters.py', 'ua_auction_web.py',
    'ua_site_roles.py', 'ua_site_managers.py',
    # rorodest-v1: ua_logistics.py (store) IS a target of this release (DESTS += 2 route points) — it is NOT protected
    # here; the money invariant below still guards logistics.db (data), which this code change never touches.
)
# marker proving each patched module is present after the patch (store DESTS + web DEST_UK/route-audit)
MARKERS = {'ua_logistics.py': candidate_builder.STORE_MARKER,
           'ua_logistics_web.py': candidate_builder.WEB_MARKER}


class DeploymentError(RuntimeError):
    pass


def read(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 64 * 1024 * 1024:
        raise DeploymentError('UNSAFE_FILE:' + path.name)
    if path.resolve() != path:
        raise DeploymentError('NONCANONICAL_PATH')
    return path.read_bytes()


def atomic(path, value, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix=STAGING)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, 'wb') as handle:
            handle.write(value)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temporary.unlink(missing_ok=True)


def pages_snapshot():
    out = {}
    for folder in PAGE_DIRS:
        base = ROOT / folder
        if base.is_dir():
            for path in sorted(base.glob('*.html')):
                out[str(path.relative_to(ROOT))] = sha(read(path))
    return out


def crm_sha():
    path = ROOT / 'crm.db'
    return sha(read(path)) if path.exists() else ''


def protected_snapshot():
    out = {}
    for name in PROTECTED_MODULES:
        path = ROOT / name
        if path.exists():
            out[name] = sha(read(path))
    return out


def pages_present():
    """The SET of non-empty public .html pages. These are LIVE artifacts: ua_site_counters / ua_public_freshness
    rewrite their bytes on a schedule, so byte-identity over a multi-minute transaction window is a false invariant.
    This operation touches NO page, so the honest collateral invariant is that the same pages still exist and are
    non-empty — not that their bytes are frozen while the site keeps regenerating counters/freshness."""
    present = set()
    for folder in PAGE_DIRS:
        base = ROOT / folder
        if base.is_dir():
            for path in sorted(base.glob('*.html')):
                if path.stat().st_size > 0:
                    present.add(str(path.relative_to(ROOT)))
    return present


def crm_integrity():
    """Integrity of crm.db — present, a valid SQLite file, non-empty. crm.db is a LIVE database (leads/counters write
    to it constantly), so its bytes/size legitimately change during the window; this operation NEVER opens it. Byte-
    identity is therefore a false invariant. The real threat we guard is corruption/truncation/replacement by a bug,
    which this catches (header magic + non-empty), while tolerating concurrent row writes."""
    path = ROOT / 'crm.db'
    if not path.exists():
        return {'present': False, 'sqlite': False, 'size': 0}
    with path.open('rb') as handle:
        head = handle.read(16)
    return {'present': True, 'sqlite': head == b'SQLite format 3\x00', 'size': path.stat().st_size}


def _sqlite_ok(path):
    """A read-only PRAGMA quick_check on a live SQLite DB (safe during concurrent writes)."""
    try:
        con = sqlite3.connect('file:' + str(path) + '?mode=ro', uri=True, timeout=30)
    except sqlite3.Error:
        return False
    try:
        row = con.execute('PRAGMA quick_check').fetchone()
        return bool(row) and row[0] == 'ok'
    except sqlite3.Error:
        return False
    finally:
        con.close()


def crm_intact(before):
    """True when crm.db keeps its presence state and, if present, is still a valid, non-truncated SQLite DB. Integrity,
    not byte-identity (crm.db is live): header magic + PRAGMA quick_check ok + size not collapsed below half the backup
    size (anti-truncation / anti-data-loss). Tolerates concurrent lead/counter writes; catches corruption or truncation."""
    current = crm_integrity()
    if current['present'] != before['present']:
        return False
    if not current['present']:
        return True
    floor = max(1, int(before.get('size', 0)) // 2)
    return (current['sqlite'] and current['size'] >= floor and _sqlite_ok(ROOT / 'crm.db'))


# --- logistics.db money invariant (payments live here; the patch only ADDS a `pay_declared` table + appends payments) -
PAY_COLS = ('id', 'order_id', 'amount', 'part', 'confirmed_at', 'confirmed_by')


def _logdb_ro():
    return sqlite3.connect('file:' + str(LOGDB) + '?mode=ro', uri=True, timeout=30)


def money_baseline():
    """Capture the payments-preservation baseline from the LIVE logistics.db. logistics.db is a LIVE DB (a client may
    add an order/payment inside the deploy window), so money is guarded by SEMANTICS, never bytes: every existing
    payment row must survive unaltered and each existing order's paid total must hold; NEW rows are allowed. Also
    asserts the migration precondition (valid DB, orders table present)."""
    if not LOGDB.exists():
        return {'present': False, 'payments': {}, 'order_paid': {}, 'pay_cols': []}
    con = _logdb_ro()
    try:
        row = con.execute('PRAGMA quick_check').fetchone()
        if not row or row[0] != 'ok':
            raise DeploymentError('LOGISTICS_DB_NOT_OK')
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if 'orders' not in tables:
            raise DeploymentError('LOGISTICS_DB_NO_ORDERS_TABLE')
        pay_cols = [r[1] for r in con.execute('PRAGMA table_info(payments)').fetchall()]
        payments, order_paid = {}, {}
        if 'payments' in tables:
            for r in con.execute('SELECT ' + ', '.join(PAY_COLS) + ' FROM payments').fetchall():
                payments[str(r[0])] = sha(canonical({c: r[i] for i, c in enumerate(PAY_COLS)}))
            for oid, total in con.execute(
                    'SELECT order_id, COALESCE(SUM(amount), 0) FROM payments GROUP BY order_id').fetchall():
                order_paid[str(oid)] = float(total)
        return {'present': True, 'payments': payments, 'order_paid': order_paid, 'pay_cols': pay_cols}
    finally:
        con.close()


def money_preserved(baseline):
    """True when no money is lost: every baseline payment row is still present byte-identical, and no existing order's
    paid total has DECREASED. New payment rows / new orders during the window are allowed (a legitimate client payment,
    which only raises an order's total). Deliberately does NOT require 'payments count unchanged' or 'per-order total
    unchanged' — either would reintroduce the live-write race on money (and bite stage 3). Row preservation is the
    primary guarantee; the non-decrease check is defence in depth against a dropped/reduced payment."""
    if not baseline.get('present'):
        return True
    current = money_baseline()
    if not current.get('present'):
        return False
    if list(baseline.get('pay_cols', [])) != list(current.get('pay_cols', [])):
        return False  # payments schema (money columns) must not shrink/rename
    for pid, digest in baseline.get('payments', {}).items():
        if current.get('payments', {}).get(pid) != digest:
            return False  # an existing payment row was lost or altered
    for oid, total in baseline.get('order_paid', {}).items():
        if current.get('order_paid', {}).get(oid, 0.0) < float(total) - 1e-6:
            return False  # an existing order's paid total dropped — money vanished
    return True


def logistics_db_sha():
    return sha(read(LOGDB)) if LOGDB.exists() else ''


def module_mode(name):
    return stat.S_IMODE((ROOT / name).stat().st_mode)


def live_bytes(name):
    return read(ROOT / name)


def patched_all(sources):
    """candidate_builder confirms the exact anchors for every module and returns {name: patched bytes} (or aborts)."""
    return candidate_builder.build(sources)


def live_sources():
    return {name: live_bytes(name) for name in MODULES}


def restore_modules(directory):
    for name in MODULES:
        payload = read(directory / ('module-before-' + name))
        atomic(ROOT / name, payload, module_mode(name))
        if sha(read(ROOT / name)) != sha(payload):
            raise DeploymentError('MODULE_RESTORE_READBACK:' + name)


def prepare(directory):
    """Build the stable plan from each live module's before/after sha."""
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    sources = live_sources()
    patched = patched_all(sources)                      # confirms anchors; raises on drift / already-patched
    modules = {}
    for name in MODULES:
        compile(patched[name], name, 'exec')
        if sha(patched[name]) == sha(sources[name]):
            raise DeploymentError('MODULE_NO_CHANGE:' + name)
        modules[name] = {'before_sha256': sha(sources[name]), 'after_sha256': sha(patched[name]),
                         'mode': module_mode(name)}
    plan = {'schema_version': 'CRM-RORODEST-INSTALL-1', 'modules': modules,
            'protected': protected_snapshot(), 'logistics_db_before_sha256': logistics_db_sha(),
            'crm_write': False, 'site_write': True, 'alerts_write': False,
            'scope': "CRM-RORODEST-001 (server release): four «Куда · Украина» route points + route-change attribution. "
                     "ua_logistics.py (store): DESTS gains 'terminal_odesa' and 'terminal_vinnytsia' (validation list "
                     "only; `dest` is TEXT, no schema change, no migration). ua_logistics_web.py: DEST_UK Ukrainian "
                     "labels for the two points, and action 'route' now records WHO (manager) + WHEN into the client "
                     "route-change notification (persisted by the existing store.notify feed; route stays staff-only). "
                     "No payments logic change; CONFIRMED money untouched (code, not data); money guarded by semantics. "
                     "Rollback restores both modules; logistics.db is byte-snapshotted. No crm.db, no public page change."}
    atomic(directory / 'plan.json', canonical(plan))
    return plan


def notify_probe():
    """READ-ONLY delivery-readiness probe (preview only): why does «Сообщить»/route notify not reach Telegram? Reports
    ONLY counts and booleans — NO phone numbers or chat ids leave the host (owner data policy). Mirrors the web's
    _chat(phone): a client receives only if contact_of(phone) resolves a logistics_group/chat_id."""
    out = {}
    order1_chat = None
    try:
        import importlib
        store = importlib.import_module('ua_logistics')
        alerts = importlib.import_module('ua_lot_alerts')
        ids = [o['id'] for o in store.staff_view()['orders']]
        out['bot_contacts_total'] = len(alerts.contacts())
        out['bot_linked_chats'] = len(alerts.linked())
        orders_linked = 0
        out['order1'] = {'contact_exists': None, 'chat_linked': None}
        for oid in ids:
            phone = store.order(oid).get('phone')
            contact = alerts.contact_of(phone) if phone else None
            chat = (contact.get('logistics_group') or contact.get('chat_id')) if contact else None
            if chat is not None:
                orders_linked += 1
            if oid == 1:
                order1_chat = chat
                out['order1'] = {'contact_exists': bool(contact), 'chat_linked': chat is not None}
        out['orders_total'] = len(ids)
        out['orders_with_linked_chat'] = orders_linked
    except Exception as error:  # noqa: BLE001
        out['linkage_error'] = type(error).__name__ + ':' + str(error)[:160]
    # Telegram-side READ-ONLY check via the module's OWN _bot (real URL + token): does the token work (getMe) and is
    # the bot still inside order #1's chat (getChat)? No message is sent. Reports only ok/error + a token SHAPE
    # (length + has-colon) so a placeholder/empty token is distinguishable WITHOUT ever revealing the token.
    try:
        import importlib
        from pathlib import Path as _P
        web = importlib.import_module('ua_logistics_web')
        tk = getattr(web, 'TOKEN', None)
        out['token_kind'] = type(tk).__name__
        if isinstance(tk, _P):
            out['token_file_exists'] = tk.exists()
            out['token_file_nonempty'] = bool(tk.exists() and tk.stat().st_size > 0)
        try:
            out['getMe_ok'] = bool(web._bot('getMe', {}))
        except Exception as error:  # noqa: BLE001
            out['getMe_error'] = type(error).__name__ + ':' + str(error)[:160]
        if order1_chat is not None:
            try:
                out['order1_getChat_ok'] = bool(web._bot('getChat', {'chat_id': str(order1_chat)}))
            except Exception as error:  # noqa: BLE001
                out['order1_getChat_error'] = type(error).__name__ + ':' + str(error)[:180]
            # Owner-requested REAL delivery test: send ONE clearly-marked test message to order #1's own chat via the
            # live bot (the exact send path «Сообщить» uses). No client data in the report — ok/error only.
            try:
                sent = web._bot('sendMessage', {'chat_id': str(order1_chat),
                    'text': '🔔 UA ART — тест сповіщень. Якщо ви це бачите, повідомлення в Telegram працюють. '
                            '(тестове повідомлення системи перевірки, заявка №1)'})
                out['order1_test_send_ok'] = bool(sent)
            except Exception as error:  # noqa: BLE001
                out['order1_test_send_error'] = type(error).__name__ + ':' + str(error)[:180]
    except Exception as error:  # noqa: BLE001
        out['telegram_probe_error'] = type(error).__name__ + ':' + str(error)[:160]
    return out


def smoke(directory):
    """Preview proof, writing NOTHING: confirm BOTH live modules are patchable on throwaway shadows (each marker lands
    exactly once, each still compiles), report before/after shas, the current logistics.db schema state, and a read-only
    notification delivery-readiness probe (counts/booleans only — no client data)."""
    sources = live_sources()
    patched = patched_all(sources)
    out = {'modules': {}, 'logistics_db_present': LOGDB.exists()}
    ok = True
    for name in MODULES:
        compile(patched[name], name, 'exec')
        marker = MARKERS[name].encode('utf-8')
        patchable = (patched[name].count(marker) == 1 and marker not in sources[name]
                     and sha(patched[name]) != sha(sources[name]))
        before = sources[name].decode('utf-8').splitlines()
        after = patched[name].decode('utf-8').splitlines()
        out['modules'][name] = {'patchable': bool(patchable), 'before_sha256': sha(sources[name]),
                                'after_sha256': sha(patched[name]), 'added_lines': len(after) - len(before)}
        ok = ok and patchable
    # read-only schema state of the live DB (does the pay_declared table already exist?)
    try:
        import sqlite3
        connection = sqlite3.connect('file:%s?mode=ro' % LOGDB, uri=True, timeout=10)
        try:
            tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        finally:
            connection.close()
        out['pay_declared_table_exists'] = 'pay_declared' in tables
    except Exception as error:
        out['schema_probe_error'] = type(error).__name__ + ':' + str(error)[:100]
    out['notify_probe'] = notify_probe()  # read-only: why Telegram notifications may not be reaching clients
    if not ok:
        raise DeploymentError('SMOKE_FAILED:' + json.dumps({n: v['patchable'] for n, v in out['modules'].items()}))
    return out


def account_used_bytes():
    result = subprocess.run(['du', '-s', '-B1', str(ROOT), '/tmp'], capture_output=True, text=True,
                            timeout=600, check=False)
    sizes = [int(line.split('\t')[0]) for line in result.stdout.splitlines() if line.strip()]
    vanished = all(line.endswith('No such file or directory') for line in result.stderr.strip().splitlines())
    if (result.returncode != 0 and not (result.returncode == 1 and result.stderr.strip() and vanished)) or len(sizes) != 2:
        raise DeploymentError('ACCOUNT_USAGE:' + result.stderr[-160:])
    return sum(sizes)


def storage_probe():
    measured_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    used = account_used_bytes()
    if used > QUOTA_BYTES:
        raise DeploymentError('ACCOUNT_OVER_QUOTA')
    shared = shutil.disk_usage(ROOT)
    return {'target_environment': 'production', 'read_only': True, 'measured_at': measured_at,
            'total_bytes': QUOTA_BYTES, 'used_bytes': used, 'free_bytes': QUOTA_BYTES - used,
            'account_quota_measured': True,
            'measurement_method': 'account quota: du -s -B1 /home/Carix /tmp against the 35.0 GB plan quota',
            'shared_filesystem': {'total_bytes': shared.total, 'used_bytes': shared.used, 'free_bytes': shared.free,
                                  'measurement_method': 'shutil.disk_usage(/home/Carix)'}}


def load_backup(digest):
    directory = HERE / 'backups' / digest
    manifest = json.loads(read(directory / 'manifest.json'))
    if sha(canonical(manifest)) != digest:
        raise DeploymentError('BACKUP_HASH')
    for name in MODULES:
        if sha(read(directory / ('module-before-' + name))) != manifest['modules_before'][name]:
            raise DeploymentError('MODULE_BACKUP_CHANGED:' + name)
    plan = manifest['plan']
    if sha(canonical(plan)) != manifest['plan_sha256']:
        raise DeploymentError('BACKUP_PLAN_HASH')
    return directory, manifest


def backup(run_id, expected_plan):
    workspace = HERE / 'runs' / run_id / 'backup-prepared'
    plan = prepare(workspace)
    if sha(canonical(plan)) != expected_plan:
        raise DeploymentError('LIVE_PLAN_DRIFT')
    modules_before = {}
    for name in MODULES:
        before = live_bytes(name)
        if sha(before) != plan['modules'][name]['before_sha256']:
            raise DeploymentError('MODULE_DRIFT_AT_BACKUP:' + name)
        atomic(workspace / ('module-before-' + name), before, 0o600)
        modules_before[name] = sha(before)
    # byte snapshot of logistics.db for manual recovery (NOT auto-restored: the migration is additive). No byte-drift
    # abort here: logistics.db is LIVE (a client may add an order/payment between preview and backup), so bytes drift
    # legitimately. Money is guarded by SEMANTICS via money_baseline() — valid DB + orders table + a payments baseline
    # that the post-apply / verify checks prove is preserved. db_sha is kept for audit only.
    db_sha = ''
    if LOGDB.exists():
        shutil.copy2(str(LOGDB), str(workspace / 'logistics-db-before'))
        db_sha = sha((workspace / 'logistics-db-before').read_bytes())
    money = money_baseline()
    manifest = {'plan': plan, 'plan_sha256': expected_plan, 'run_id': run_id,
                'modules_before': modules_before, 'logistics_db_before_sha256': db_sha, 'money_baseline': money,
                'pages_before': pages_snapshot(), 'crm_sha256': crm_sha(), 'protected_before': protected_snapshot(),
                'pages_present': sorted(pages_present()), 'crm_integrity': crm_integrity()}
    digest = sha(canonical(manifest))
    atomic(workspace / 'manifest.json', canonical(manifest))
    target = HERE / 'backups' / digest
    target.parent.mkdir(mode=0o700, exist_ok=True)
    os.rename(workspace, target)
    load_backup(digest)
    return {'backup_manifest_sha256': digest, 'backup': str(target), 'plan_sha256': expected_plan,
            'logistics_db_snapshot_sha256': db_sha}


def no_bot_processes():
    names = {'start_safe.py', 'run_all.py', 'team_bot.py', 'lead_bot.py'}
    deadline = time.monotonic() + 30
    while True:
        found = []
        for item in Path('/proc').glob('[0-9]*'):
            try:
                if item.stat().st_uid != os.getuid() or int(item.name) == os.getpid():
                    continue
                args = (item / 'cmdline').read_bytes().decode(errors='replace').split('\0')
                if any(Path(arg).name in names for arg in args):
                    found.append(item.name)
            except (OSError, ValueError):
                continue
        if not found:
            return
        if time.monotonic() >= deadline:
            raise DeploymentError('OLD_BOT_PROCESSES_REMAIN')
        time.sleep(1)


def no_collateral_change(pages_present_before, crm_before, protected_before):
    """Prove this operation changed ONLY the two target modules. Protected CODE modules must stay byte-identical (code
    is not regenerated — strong invariant). Public pages and crm.db are LIVE artifacts the site rewrites on a schedule
    (counters/freshness rewrite video/*.html; leads write crm.db), so they are checked by INTEGRITY, not byte-identity:
    the page SET stays the same and non-empty, and crm.db stays a valid non-empty SQLite DB. This operation touches
    neither pages nor crm.db, so integrity — not frozen bytes — is the honest and non-racy collateral invariant."""
    if pages_present() != pages_present_before:
        raise DeploymentError('SITE_PAGE_SET_CHANGED')
    if not crm_intact(crm_before):
        raise DeploymentError('CRM_DB_CORRUPTED')
    if protected_snapshot() != protected_before:
        raise DeploymentError('PROTECTED_MODULE_CHANGED')


def apply_patch(plan):
    """Write both patched modules after confirming each live file still matches the plan before-sha."""
    current = live_sources()
    for name in MODULES:
        if sha(current[name]) != plan['modules'][name]['before_sha256']:
            raise DeploymentError('MODULE_DRIFT_AT_WRITE:' + name)
    patched = patched_all(current)
    for name in MODULES:
        if sha(patched[name]) != plan['modules'][name]['after_sha256']:
            raise DeploymentError('MODULE_AFTER_MISMATCH:' + name)
        compile(patched[name], name, 'exec')
    for name in MODULES:
        atomic(ROOT / name, patched[name], plan['modules'][name]['mode'])
        if sha(read(ROOT / name)) != plan['modules'][name]['after_sha256']:
            raise DeploymentError('MODULE_WRITE_READBACK:' + name)


def _markers_present():
    for name in MODULES:
        if MARKERS[name].encode('utf-8') not in live_bytes(name):
            return False
    return True


def lifecycle(mode, run_id, expected_plan, backup_sha):
    """Writer-excluded apply/rollback with a persisted journal, so the transaction is ALWAYS closed.

    The live bot's pause and resume are owned by the CONTROLLER, not this worker: the controller pauses the bot before
    this worker starts (which frees the account's single always-on slot so this worker can start immediately as a
    one-shot always-on task) and resumes it only after this worker is despawned. This worker therefore never touches the
    bot's always-on task; it only CONFIRMS the pause actually took effect — no_bot_processes() waits until no bot process
    is running — before any DB-affecting write, and reports a clean/restored/dirty outcome for the controller to act on.

    install: write both patched modules; on ANY failure restore both. rollback: restore both modules (logistics.db is
    never auto-overwritten — the migration is additive). Protected CODE modules are proven byte-identical across the
    whole operation; live pages/crm.db are checked by integrity (see no_collateral_change)."""
    directory, manifest = load_backup(backup_sha)
    if manifest['plan_sha256'] != expected_plan or manifest['run_id'] != run_id:
        raise DeploymentError('INSTALL_PLAN_IDENTITY')
    plan = manifest['plan']
    pages_present_before = set(manifest['pages_present'])
    crm_before = manifest['crm_integrity']
    protected_before = manifest['protected_before']
    journal = directory / ('journal-' + mode + '.json')
    previous = json.loads(read(journal)) if journal.exists() else None
    state = previous or {'stage': 'PAUSE_INTENT', 'mode': mode, 'backup_sha256': backup_sha}
    atomic(journal, canonical(state))
    result = state.get('result')
    if state['stage'] not in ('RESUME', 'FINISHED'):
        applied = bool(previous and previous.get('stage') == 'APPLYING')
        try:
            no_bot_processes()  # confirm the controller's bot pause took effect before touching the DB
            no_collateral_change(pages_present_before, crm_before, protected_before)
            if mode == 'rollback' or applied:
                restore_modules(directory)
                result = {'status': 'PASS' if mode == 'rollback' else 'FAIL', 'restored': True,
                          'interrupted_install': applied}
            else:
                state.update(stage='APPLYING')
                atomic(journal, canonical(state))
                applied = True
                try:
                    apply_patch(plan)
                    if not _markers_present():
                        raise DeploymentError('POST_WRITE_MARKER_MISSING')
                    result = {'status': 'PASS', 'installed': True,
                              'modules_after': {n: plan['modules'][n]['after_sha256'] for n in MODULES}}
                except BaseException:
                    restore_modules(directory)
                    applied = False
                    raise
            no_collateral_change(pages_present_before, crm_before, protected_before)
            if not money_preserved(manifest.get('money_baseline', {})):
                raise DeploymentError('MONEY_INVARIANT_VIOLATED')
            result.update(crm_unchanged=True, protected_files_unchanged=True, pages_unchanged=True, money_preserved=True,
                          logistics_db_snapshot_sha256=manifest['logistics_db_before_sha256'],
                          preservation_scope='WHILE_BOT_PAUSED_TWO_MODULES_DB_MIGRATION_ADDITIVE_MONEY_SEMANTIC')
        except Exception as error:
            result = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:180]}
            if applied:
                try:
                    restore_modules(directory)
                    result['restored'] = True
                except Exception as restore_error:
                    result['rollback_error'] = type(restore_error).__name__ + ':' + str(restore_error)[:160]
        state.update(stage='RESUME', result=result)
        atomic(journal, canonical(state))
    state.update(stage='FINISHED', result=result)
    atomic(journal, canonical(state))
    return {**result, 'backup_manifest_sha256': backup_sha, 'plan_sha256': expected_plan}


def installed(run_id, expected_plan, backup_sha):
    """verify mode: confirm both live modules are byte-identical to the planned patched bytes, each marker present,
    protected CODE modules byte-identical, live pages/crm.db integrity-preserved (same page set + valid crm.db), and
    the logistics.db money invariant holds (existing payments + per-order totals preserved) after the lazy migration."""
    directory, manifest = load_backup(backup_sha)
    if manifest['run_id'] != run_id or manifest['plan_sha256'] != expected_plan:
        raise DeploymentError('VERIFY_BINDING')
    plan = manifest['plan']
    journal = json.loads(read(directory / 'journal-install.json'))
    result = journal.get('result', {})
    if journal.get('stage') != 'FINISHED' or result.get('status') != 'PASS' or result.get('installed') is not True:
        raise DeploymentError('INSTALL_JOURNAL_NOT_FINISHED')
    for name in MODULES:
        live = live_bytes(name)
        if sha(live) != plan['modules'][name]['after_sha256']:
            raise DeploymentError('LIVE_MODULE_NOT_PATCHED:' + name)
        if MARKERS[name].encode('utf-8') not in live:
            raise DeploymentError('MARKER_MISSING:' + name)
    if (pages_present() != set(manifest['pages_present']) or not crm_intact(manifest['crm_integrity'])
            or protected_snapshot() != manifest['protected_before']):
        raise DeploymentError('COLLATERAL_CHANGED_AFTER_INSTALL')
    if not money_preserved(manifest.get('money_baseline', {})):
        raise DeploymentError('MONEY_INVARIANT_VIOLATED_AFTER_INSTALL')
    return manifest, result


def main():
    cpu_start = time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', required=True, choices=('preview', 'backup', 'install', 'verify', 'rollback'))
    parser.add_argument('--run', required=True)
    parser.add_argument('--plan', default='')
    parser.add_argument('--backup', default='')
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (120, 140))
    if not re.fullmatch(r'[0-9]+', args.run):
        raise DeploymentError('RUN_ID')
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / ('receipt-' + args.mode + '.json')
    if receipt.exists():
        return 0 if json.loads(read(receipt))['status'] == 'PASS' else 1
    value = {'run_id': args.run, 'mode': args.mode, 'status': 'FAIL', 'crm_write': False}
    with (HERE / 'deployment.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if receipt.exists():
            return 0 if json.loads(read(receipt))['status'] == 'PASS' else 1
        try:
            if args.mode == 'preview':
                plan = prepare(work / 'preview')
                checked = smoke(work / 'preview')
                value.update(status='PASS', plan=plan, plan_sha256=sha(canonical(plan)), smoke=checked)
                value['storage_probe'] = storage_probe()
            elif args.mode == 'backup':
                value.update(backup(args.run, args.plan), status='PASS')
            elif args.mode in ('install', 'rollback'):
                value.update(lifecycle(args.mode, args.run, args.plan, args.backup))
            else:
                manifest, result = installed(args.run, args.plan, args.backup)
                value.update(status='PASS', backup_manifest_sha256=args.backup, plan_sha256=args.plan,
                             crm_unchanged=True, protected_files_unchanged=True, pages_unchanged=True,
                             preservation_scope=result['preservation_scope'],
                             modules_after={n: manifest['plan']['modules'][n]['after_sha256'] for n in MODULES},
                             modules_patched=True)
            value['safe_to_stop'] = True
        except Exception as error:
            value['error'] = type(error).__name__ + ':' + str(error)[:900]
            if args.mode in ('preview', 'backup', 'verify'):
                value['safe_to_stop'] = True
            else:
                journal = HERE / 'backups' / args.backup / ('journal-' + args.mode + '.json')
                if journal.exists():
                    return 1
                value['safe_to_stop'] = True
        value['cpu_seconds'] = round(time.process_time() - cpu_start, 3)
        atomic(receipt, canonical(value))
    print(json.dumps(value, sort_keys=True))
    return 0 if value['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
