"""NOTIF-SPLIT remote (host-side) — route the owner's LOGISTICS notifications to a SECOND Telegram group.

Hybrid of the two proven patterns, done the production way (backup -> bot pause + writer-exclusion -> apply -> verify
-> webapp reload (controller) -> bot resume, with a full rollback):
  * ONE surgical code patch to the live `ua_logistics_web.py` (`_chat` prefers `logistics_group`), verified against its
    before-sha at the write boundary (candidate_builder aborts on any drift);
  * a DATA op on the live alerts.db: idempotent ADD COLUMN `logistics_group`, then set it for the ONE contact (resolved
    by phone hash) to the NEW group's chat_id — resolved via the work account (ua_work_tg), disambiguated from the
    existing auto-search group.
Touches NO other site file, NO public HTML page and NO crm.db (vehicle) record; every phase proves it. Imports and
CALLS the live host modules (ua_lot_alerts, ua_work_tg) only — never edits them. 266084 (start_safe.py) is never
touched except the deliberate pause/resume. PII-safe: the receipt masks the chat_id; the raw value lives only in the
PA-side journal used for the verify comparison.
"""
import argparse
import asyncio
from contextlib import closing
import datetime
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import re
import resource
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time

from deployment_transport import API, canonical, sha
import candidate_builder
import notif_logic
from release_constants import PHONE_SHA256, TARGET_MODULE

ROOT = Path('/home/Carix')
HERE = Path(__file__).resolve().parent
ALERTS_DB = ROOT / 'auction_clients' / 'alerts.db'
MODULE = TARGET_MODULE
QUOTA_BYTES = 35 * 10**9   # PythonAnywhere plan quota (owner's Files page): 35.0 GB, decimal
PAGE_DIRS = ('video', 'site')
STAGING = '.notifsplit-'
# Live modules that must stay byte-identical (everything the release relies on but does NOT change). The target
# module (ua_logistics_web.py) is deliberately excluded — it is the one file replaced.
PROTECTED_MODULES = (
    'start_safe.py', 'run_all.py', 'team_bot.py', 'lead_bot.py', 'db.py',
    'ua_lot_alerts.py', 'ua_lot_alerts_bot.py', 'ua_lot_alerts_telegram.py', 'ua_logistics.py',
    'stranica.py', 'master_card.py', 'cars_schema.py', 'catalog_design_guard.py',
    'publication_fence.py', 'ua_public_freshness.py', 'ua_site_counters.py', 'ua_auction_web.py',
)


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


def host_modules():
    """The live host modules — imported, never edited (ua_lot_alerts is the module of session 51)."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import ua_lot_alerts as alerts
    import ua_work_tg as work
    return alerts, work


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


def module_mode():
    return stat.S_IMODE((ROOT / MODULE).stat().st_mode)


def live_module_bytes():
    return read(ROOT / MODULE)


def patched_module_bytes(source_bytes):
    """candidate_builder confirms the exact `_chat` anchor and returns the one-line-changed bytes (or aborts)."""
    return candidate_builder.build({MODULE: source_bytes})[MODULE]


def copy_alerts_db(target):
    """A consistent copy of the live alerts.db via the SQLite backup API (safe while readers run)."""
    with target.open('xb'):
        os.chmod(target, 0o600)
    with closing(sqlite3.connect((ALERTS_DB.as_uri()) + '?mode=ro', uri=True, timeout=10)) as source:
        with closing(sqlite3.connect(str(target), timeout=10)) as copy:
            deadline = time.monotonic() + 60

            def progress(status, remaining, total):
                if time.monotonic() >= deadline:
                    raise DeploymentError('ALERTS_BACKUP_TIMEOUT')
            source.backup(copy, pages=256, progress=progress)
            if copy.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                raise DeploymentError('ALERTS_BACKUP_VERIFY')
    return sha(read(target))


def restore_alerts(directory):
    payload = read(directory / 'alerts.db')
    atomic(ALERTS_DB, payload, 0o600)
    if sha(read(ALERTS_DB)) != sha(payload):
        raise DeploymentError('ALERTS_RESTORE_READBACK')


def restore_module(directory):
    payload = read(directory / 'module-before')
    atomic(ROOT / MODULE, payload, module_mode())
    if sha(read(ROOT / MODULE)) != sha(payload):
        raise DeploymentError('MODULE_RESTORE_READBACK')


def _resolved_contact(alerts, db):
    matches = notif_logic.resolve_contacts(alerts, PHONE_SHA256, db=db)
    if len(matches) != 1:
        raise DeploymentError('SCOPE_CONTACT_NOT_EXACTLY_ONE:' + str(len(matches)))
    return matches[0]


def prepare(directory):
    """Build the stable plan on a read-only copy of the live alerts.db plus the live module's before/after sha. The
    plan binds to WHAT this task touches (the one contact + the one module's before/after bytes), not to volatile
    page bytes; pages / crm.db / protected modules are proven byte-identical at the write boundary instead."""
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    alerts, _work = host_modules()
    copy = directory / 'alerts-read.db'
    copy_alerts_db(copy)
    client = _resolved_contact(alerts, str(copy))
    source = live_module_bytes()
    patched = patched_module_bytes(source)          # confirms the anchor; raises on drift / already-patched
    compile(patched, MODULE, 'exec')
    if sha(patched) == sha(source):
        raise DeploymentError('MODULE_NO_CHANGE')
    plan = {'schema_version': 'NOTIFSPLIT-INSTALL-1', 'phone_sha256': PHONE_SHA256,
            'contact_id': int(client['id']), 'module': MODULE,
            'module_before_sha256': sha(source), 'module_after_sha256': sha(patched),
            'module_mode': module_mode(), 'protected': protected_snapshot(),
            'crm_write': False, 'site_write': True, 'alerts_write': True,
            'scope': 'NOTIF-SPLIT: route the owner\'s logistics notifications to a SECOND Telegram group — one surgical '
                     'patch to ua_logistics_web._chat (prefer logistics_group) + idempotent ADD COLUMN logistics_group '
                     'and set it for the ONE contact (by phone hash) to the new group chat_id (resolved via the work '
                     'account, disambiguated from the auto-search group); no other file, no public page, no crm.db.'}
    atomic(directory / 'plan.json', canonical(plan))
    copy.unlink(missing_ok=True)
    return plan


def smoke(directory):
    """Preview proof, writing NOTHING to the live alerts.db / module / Telegram: on a throwaway copy of alerts.db,
    resolve EXACTLY ONE contact and run the full reversible split (ADD COLUMN + set) with a synthetic chat_id, then
    verify it took and that no other contact holds it; confirm the live `_chat` anchor is patchable (no write); plus a
    read-only Telegram probe (non-fatal if the work session is off) reporting the work-account identity and, if it is
    already in the new group, the masked new chat_id."""
    alerts, work = host_modules()
    copy = directory / 'alerts-dry.db'
    copy_alerts_db(copy)
    client = _resolved_contact(alerts, str(copy))
    synthetic = -(10 ** 11 + (int(client['id']) % 1000))     # a fake chat_id that cannot collide with a real group
    with closing(sqlite3.connect(str(copy), timeout=10)) as conn:
        conn.execute('BEGIN IMMEDIATE')
        dry_ok = notif_logic.apply_split(conn, int(client['id']), synthetic)
        conn.commit()
    copy.unlink(missing_ok=True)
    source = live_module_bytes()
    patched = patched_module_bytes(source)
    compile(patched, MODULE, 'exec')
    patchable = (b"logistics_group" in patched) and (sha(patched) != sha(source))
    out = {'contact_resolved': True, 'contact_id': int(client['id']), 'dry_split_ok': bool(dry_ok),
           'module_patchable': bool(patchable), 'module_before_sha256': sha(source),
           'module_after_sha256': sha(patched)}
    try:
        probe = asyncio.run(asyncio.wait_for(notif_logic.probe_new_group(alerts, work, PHONE_SHA256), 180))
    except Exception as error:
        probe = {'probe_error': type(error).__name__ + ':' + str(error)[:120]}
    out['probe'] = probe
    if not dry_ok or not patchable:
        raise DeploymentError('SMOKE_FAILED:' + json.dumps({k: out[k] for k in ('dry_split_ok', 'module_patchable')}))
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
    if sha(read(directory / 'alerts.db')) != manifest['alerts_db_backup_sha256']:
        raise DeploymentError('ALERTS_BACKUP_CHANGED')
    if sha(read(directory / 'module-before')) != manifest['module_before_sha256']:
        raise DeploymentError('MODULE_BACKUP_CHANGED')
    plan = manifest['plan']
    if sha(canonical(plan)) != manifest['plan_sha256']:
        raise DeploymentError('BACKUP_PLAN_HASH')
    return directory, manifest


def backup(run_id, expected_plan):
    workspace = HERE / 'runs' / run_id / 'backup-prepared'
    plan = prepare(workspace)
    if sha(canonical(plan)) != expected_plan:
        raise DeploymentError('LIVE_PLAN_DRIFT')
    database = workspace / 'alerts.db'
    alerts_backup_sha = copy_alerts_db(database)
    module_before = live_module_bytes()
    if sha(module_before) != plan['module_before_sha256']:
        raise DeploymentError('MODULE_DRIFT_AT_BACKUP')
    atomic(workspace / 'module-before', module_before, 0o600)
    manifest = {'plan': plan, 'plan_sha256': expected_plan, 'run_id': run_id,
                'alerts_db_backup_sha256': alerts_backup_sha, 'module_before_sha256': sha(module_before),
                'pages_before': pages_snapshot(), 'crm_sha256': crm_sha(), 'protected_before': protected_snapshot()}
    digest = sha(canonical(manifest))
    atomic(workspace / 'manifest.json', canonical(manifest))
    target = HERE / 'backups' / digest
    target.parent.mkdir(mode=0o700, exist_ok=True)
    os.rename(workspace, target)
    load_backup(digest)
    return {'backup_manifest_sha256': digest, 'backup': str(target), 'plan_sha256': expected_plan}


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


def no_collateral_change(pages_before, crm_before, protected_before):
    if pages_snapshot() != pages_before:
        raise DeploymentError('SITE_PAGE_CHANGED')
    if crm_sha() != crm_before:
        raise DeploymentError('CRM_DB_CHANGED')
    if protected_snapshot() != protected_before:
        raise DeploymentError('PROTECTED_MODULE_CHANGED')


def write_split(contact_id, chat_id):
    """The alerts.db DATA step on the LIVE db (bot paused): add the column once, set logistics_group for the ONE
    contact, verify no other contact holds it. All inside one immediate transaction; rolls back on any failure."""
    with closing(sqlite3.connect(str(ALERTS_DB), timeout=10)) as conn:
        conn.execute('BEGIN IMMEDIATE')
        try:
            if not notif_logic.apply_split(conn, int(contact_id), int(chat_id)):
                raise DeploymentError('SPLIT_VERIFY_IN_TXN')
            conn.commit()
        except BaseException:
            conn.rollback()
            raise


def apply_patch(directory, plan):
    """Write the one-line-patched module after confirming the live file still matches the plan before-sha."""
    current = live_module_bytes()
    if sha(current) != plan['module_before_sha256']:
        raise DeploymentError('MODULE_DRIFT_AT_WRITE')
    patched = patched_module_bytes(current)
    if sha(patched) != plan['module_after_sha256']:
        raise DeploymentError('MODULE_AFTER_MISMATCH')
    compile(patched, MODULE, 'exec')
    atomic(ROOT / MODULE, patched, plan['module_mode'])
    if sha(read(ROOT / MODULE)) != plan['module_after_sha256']:
        raise DeploymentError('MODULE_WRITE_READBACK')


def lifecycle(mode, run_id, expected_plan, backup_sha):
    """Bot-paused, writer-excluded apply/rollback with a persisted journal, so the transaction is ALWAYS closed
    (PAUSE_INTENT -> APPLYING -> RESUME -> FINISHED) and the bot is always resumed. install: resolve the new chat_id
    (read-only on Telegram), then write alerts.db + the patched module; on ANY failure restore both. rollback: restore
    both. Pages, crm.db and protected modules are proven byte-identical across the whole operation."""
    directory, manifest = load_backup(backup_sha)
    if manifest['plan_sha256'] != expected_plan or manifest['run_id'] != run_id:
        raise DeploymentError('INSTALL_PLAN_IDENTITY')
    plan = manifest['plan']
    pages_before, crm_before = manifest['pages_before'], manifest['crm_sha256']
    protected_before = manifest['protected_before']
    alerts, work = host_modules()
    api = API(os.environ.get('API_TOKEN'))
    journal = directory / ('journal-' + mode + '.json')
    previous = json.loads(read(journal)) if journal.exists() else None
    observed = api.bot()
    install_journal = directory / 'journal-install.json'
    owner = json.loads(read(install_journal)) if install_journal.exists() else {}
    owned_pause = (mode == 'rollback' and owner.get('backup_sha256') == backup_sha
                   and owner.get('stage') in ('PAUSE_INTENT', 'APPLYING', 'RESUME', 'FINISHED'))
    if not previous and not owned_pause and (observed.get('enabled') is not True
                                             or str(observed.get('state')).lower() != 'running'):
        raise DeploymentError('BOT_NOT_RUNNING_BEFORE_PAUSE')
    state = previous or {'stage': 'PAUSE_INTENT', 'mode': mode, 'backup_sha256': backup_sha}
    atomic(journal, canonical(state))
    result = state.get('result')
    if state['stage'] not in ('RESUME', 'FINISHED'):
        applied = bool(previous and previous.get('stage') == 'APPLYING')
        try:
            api.set_bot(False)
            no_bot_processes()
            no_collateral_change(pages_before, crm_before, protected_before)
            if mode == 'rollback' or applied:
                restore_alerts(directory)
                restore_module(directory)
                result = {'status': 'PASS' if mode == 'rollback' else 'FAIL', 'restored': True,
                          'interrupted_install': applied}
            else:
                # Resolve BEFORE marking APPLYING: a read-only Telegram resolve that writes nothing.
                chat = asyncio.run(asyncio.wait_for(
                    notif_logic.resolve_new_chat_id(alerts, work, PHONE_SHA256), 600))
                if int(chat.get('contact_id', -1)) != int(plan['contact_id']) and 'contact_id' in chat:
                    raise DeploymentError('RESOLVE_CONTACT_IDENTITY')
                if chat.get('scope') or not chat.get('chat_id'):
                    # strict scope not met (e.g. work account not yet in the new group) -> clean no-write stop
                    result = {'status': 'ROLLED_BACK', 'scope': chat.get('scope', 'NO_CHAT_ID'),
                              'work_not_in_new_group': bool(chat.get('work_not_in_new_group')), 'restored': True}
                else:
                    state.update(stage='APPLYING')
                    atomic(journal, canonical(state))
                    applied = True
                    try:
                        write_split(plan['contact_id'], chat['chat_id'])
                        apply_patch(directory, plan)
                        with closing(sqlite3.connect((ALERTS_DB.as_uri()) + '?mode=ro', uri=True, timeout=10)) as vconn:
                            if not notif_logic.split_ok(vconn, int(plan['contact_id']), int(chat['chat_id'])):
                                raise DeploymentError('POST_WRITE_SPLIT_VERIFY')
                        result = {'status': 'PASS', 'installed': True, 'bound': True,
                                  'contact_id': int(plan['contact_id']),
                                  'new_chat_id': int(chat['chat_id']),
                                  'new_chat_id_masked': notif_logic.mask_chat_id(chat['chat_id'])}
                    except BaseException:
                        restore_alerts(directory)
                        restore_module(directory)
                        applied = False
                        raise
            no_collateral_change(pages_before, crm_before, protected_before)
            result.update(crm_unchanged=True, protected_files_unchanged=True, pages_unchanged=True,
                          preservation_scope='WHILE_BOT_PAUSED_ALERTS_DB_AND_ONE_MODULE')
        except Exception as error:
            result = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:180]}
            if applied:
                try:
                    restore_alerts(directory)
                    restore_module(directory)
                    result['restored'] = True
                except Exception as restore_error:
                    result['rollback_error'] = type(restore_error).__name__ + ':' + str(restore_error)[:160]
        # Persist the real chat_id in the PA-side journal (never returned raw) for the verify comparison.
        state.update(stage='RESUME', result=result)
        atomic(journal, canonical(state))
    if result.get('rollback_error'):
        result['crm_resume'] = {'enabled': False, 'state': 'rollback_requires_reconciliation'}
    else:
        result['crm_resume'] = api.set_bot(True)
    state.update(stage='FINISHED', result=result)
    atomic(journal, canonical(state))
    public = dict(result)
    public.pop('new_chat_id', None)       # the raw chat_id stays only in the PA-side journal
    return {**public, 'backup_manifest_sha256': backup_sha, 'plan_sha256': expected_plan}


def installed(run_id, expected_plan, backup_sha):
    """verify mode: confirm the live state matches a FINISHED, successful install — the module is byte-identical to the
    planned patched bytes, the ONE contact's logistics_group is exactly the resolved chat_id and NO OTHER contact holds
    it, pages / crm.db / protected modules byte-identical."""
    directory, manifest = load_backup(backup_sha)
    if manifest['run_id'] != run_id or manifest['plan_sha256'] != expected_plan:
        raise DeploymentError('VERIFY_BINDING')
    plan = manifest['plan']
    journal = json.loads(read(directory / 'journal-install.json'))
    result = journal.get('result', {})
    if journal.get('stage') != 'FINISHED' or result.get('status') != 'PASS' or result.get('installed') is not True:
        raise DeploymentError('INSTALL_JOURNAL_NOT_FINISHED')
    chat_id = result.get('new_chat_id')
    if not chat_id:
        raise DeploymentError('INSTALL_CHAT_ID_MISSING')
    if sha(live_module_bytes()) != plan['module_after_sha256']:
        raise DeploymentError('LIVE_MODULE_NOT_PATCHED')
    if b"(contact.get('logistics_group') or contact.get('chat_id'))" not in live_module_bytes():
        raise DeploymentError('CHAT_PATCH_MISSING')
    with closing(sqlite3.connect((ALERTS_DB.as_uri()) + '?mode=ro', uri=True, timeout=10)) as conn:
        if not notif_logic.split_ok(conn, int(plan['contact_id']), int(chat_id)):
            raise DeploymentError('LIVE_SPLIT_NOT_PRESENT')
    if (pages_snapshot() != manifest['pages_before'] or crm_sha() != manifest['crm_sha256']
            or protected_snapshot() != manifest['protected_before']):
        raise DeploymentError('COLLATERAL_CHANGED_AFTER_INSTALL')
    return manifest, result


def testnotify(run_id):
    """Send ONE test "order created" logistics notification through the LIVE patched module, to PROVE the owner's
    logistics notifications now land in the NEW group. Confirms the live module carries the patch, resolves EXACTLY
    ONE owner contact (by phone hash), and calls ua_logistics_web.telegram(phone, text) -> _chat(phone) = the new
    group (the real bot send path). Writes NOTHING to alerts.db / the module / pages / crm.db (proven byte-identical
    before and after), touches no order and no bot state. PII-safe: returns the masked routed chat_id only."""
    pages_before, crm_before, protected_before = pages_snapshot(), crm_sha(), protected_snapshot()
    if b"(contact.get('logistics_group') or contact.get('chat_id'))" not in live_module_bytes():
        raise DeploymentError('LIVE_MODULE_NOT_PATCHED')
    alerts, _work = host_modules()
    matches = notif_logic.resolve_contacts(alerts, PHONE_SHA256)
    if len(matches) != 1:
        raise DeploymentError('SCOPE_CONTACT_NOT_EXACTLY_ONE:' + str(len(matches)))
    client = matches[0]
    import ua_logistics_web as logistics
    routed = logistics._chat(client['phone'])
    if routed is None:
        raise DeploymentError('NO_CHAT_FOR_OWNER')
    text = ('\U0001F9EA Тест (перевірка нової групи «Особистий кабінет логістика»)\n\n'
            'Вітаємо! Вашу заявку на мультимодальну доставку авто з Грузії в Україну створено.\n'
            '\U0001F697 ТЕСТ-авто \u00b7 VIN \u2026000000\n\U0001F4CD Поті \u2192 Одеса\n'
            'Це перевірочне повідомлення: воно має прийти саме в цю (нову) групу. '
            'Автопідбір залишається у старій групі. Відповідати не потрібно.')
    sent = bool(logistics.telegram(client['phone'], text))
    no_collateral_change(pages_before, crm_before, protected_before)
    if not sent:
        raise DeploymentError('TELEGRAM_SEND_FAILED')
    return {'test_sent': True, 'contact_id': int(client['id']),
            'routed_chat_id_masked': notif_logic.mask_chat_id(routed)}


def main():
    cpu_start = time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', required=True,
                        choices=('preview', 'backup', 'install', 'verify', 'rollback', 'testnotify'))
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
            elif args.mode == 'testnotify':
                value.update(testnotify(args.run), status='PASS')
            elif args.mode == 'backup':
                value.update(backup(args.run, args.plan), status='PASS')
            elif args.mode in ('install', 'rollback'):
                value.update(lifecycle(args.mode, args.run, args.plan, args.backup))
            else:
                manifest, result = installed(args.run, args.plan, args.backup)
                value.update(status='PASS', backup_manifest_sha256=args.backup, plan_sha256=args.plan,
                             crm_unchanged=True, protected_files_unchanged=True, pages_unchanged=True,
                             preservation_scope=result['preservation_scope'],
                             bound_contact_id=int(manifest['plan']['contact_id']),
                             new_chat_id_masked=result.get('new_chat_id_masked'), logistics_group_set=True)
            value['safe_to_stop'] = True
        except Exception as error:
            value['error'] = type(error).__name__ + ':' + str(error)[:900]
            if args.mode in ('preview', 'backup', 'verify', 'testnotify'):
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
