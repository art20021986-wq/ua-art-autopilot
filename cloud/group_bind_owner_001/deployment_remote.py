"""OWNER-GROUP-BIND remote (host-side) — a DATA-only bind of ONE existing Telegram group to ONE CRM contact in the live
alerts.db, done the production way: backup → bot pause + writer-exclusion → bind → verify → bot resume, with full
rollback. Touches NO site file and NO crm.db (vehicle) record; the existing site pages must stay byte-identical, which
every phase proves. Imports and CALLS the live host modules (ua_lot_alerts, ua_work_tg, ua_lot_alerts_telegram) only.
"""
import argparse
import asyncio
import datetime
from contextlib import closing, contextmanager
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
import bind_logic
from release_constants import PHONE_SHA256

ROOT = Path('/home/Carix')
HERE = Path(__file__).resolve().parent
ALERTS_DB = ROOT / 'auction_clients' / 'alerts.db'
QUOTA_BYTES = 35 * 10**9   # PythonAnywhere plan quota (owner's Files page): 35.0 GB, decimal
# Existing site pages — this task changes NONE of them; both the plan and the install prove they stay byte-identical.
PAGE_DIRS = ('video', 'site')
STAGING = '.grpbindowner-'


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


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def host_modules():
    """The live host modules — imported, never edited (ua_lot_alerts is the module of session 51)."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import ua_lot_alerts as alerts
    import ua_lot_alerts_telegram as text
    import ua_work_tg as work
    return alerts, work, text


def pages_snapshot():
    """sha of every existing site page — the evidence that this DATA-only task changes no page (byte-identical)."""
    out = {}
    for folder in PAGE_DIRS:
        base = ROOT / folder
        if base.is_dir():
            for path in sorted(base.glob('*.html')):
                out[str(path.relative_to(ROOT))] = sha(read(path))
    return out


def crm_sha():
    """sha of the vehicle crm.db file — the evidence that this task never touches crm.db. '' when there is none."""
    path = ROOT / 'crm.db'
    return sha(read(path)) if path.exists() else ''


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


def _resolved_contact(alerts, db):
    matches = bind_logic.resolve_contacts(alerts, PHONE_SHA256, db=db)
    if len(matches) != 1:
        raise DeploymentError('SCOPE_CONTACT_NOT_EXACTLY_ONE:' + str(len(matches)))
    return matches[0]


def prepare(directory):
    """Build the stable plan: the ONE contact resolved by hash (on a read-only copy of the live alerts.db) and the
    approved title. The plan deliberately binds ONLY to what this task touches (the contact + its title) and the fact
    that it is a data-only / no-site-write operation; it does not bind to volatile page bytes (other queued tasks may
    touch pages), so the live pages are checked byte-identical at the write boundary instead."""
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    alerts, _work, _text = host_modules()
    copy = directory / 'alerts-read.db'
    copy_alerts_db(copy)
    client = _resolved_contact(alerts, str(copy))
    plan = {'schema_version': 'GRPBINDOWNER-BIND-1', 'phone_sha256': PHONE_SHA256,
            'contact_id': int(client['id']), 'title': bind_logic.title_for(client),
            'crm_write': False, 'site_write': False, 'alerts_write': True,
            'scope': 'OWNER-GROUP-BIND: bind the owner\'s own existing Telegram group to his one CRM contact '
                     '(resolved by phone hash) in alerts.db — rotate code, link_group, set approved title, lock the '
                     'group read-only, send the approved welcome; no site page or crm.db change.'}
    atomic(directory / 'plan.json', canonical(plan))
    copy.unlink(missing_ok=True)
    return plan


def smoke(directory):
    """Preview proof, writing NOTHING to the live site or Telegram: on a throwaway copy of the live alerts.db, resolve
    EXACTLY ONE contact and run the full reversible DB bind (code → link_group → set title) with a synthetic chat_id,
    then verify it took and that the code is spent. Plus a read-only Telegram probe (non-fatal if the work session is
    off) that the contact maps to EXACTLY ONE candidate group. No site file is read for mutation; pages are snapshotted
    for the install to compare against."""
    alerts, work, _text = host_modules()
    copy = directory / 'alerts-dry.db'
    copy_alerts_db(copy)
    client = _resolved_contact(alerts, str(copy))
    synthetic = -(10 ** 11 + (int(client['id']) % 1000))   # a fake chat_id that cannot collide with a real group
    title = bind_logic.title_for(client)
    bind_logic.db_bind(alerts, client['id'], synthetic, title, db=str(copy))
    dry_ok = bind_logic.bound_ok(alerts, client['id'], synthetic, db=str(copy))
    copy.unlink(missing_ok=True)
    out = {'contact_resolved': True, 'contact_id': int(client['id']), 'dry_bind_ok': bool(dry_ok)}
    try:
        probe = asyncio.run(asyncio.wait_for(bind_logic.probe_group(alerts, work, PHONE_SHA256), 180))
    except Exception as error:
        probe = {'probe_error': type(error).__name__ + ':' + str(error)[:120]}
    out['probe'] = probe
    if not dry_ok:
        raise DeploymentError('SMOKE_DRY_BIND_FAILED')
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
    manifest = {'plan': plan, 'plan_sha256': expected_plan, 'run_id': run_id,
                'alerts_db_backup_sha256': alerts_backup_sha,
                'pages_before': pages_snapshot(), 'crm_sha256': crm_sha()}
    digest = sha(canonical(manifest))
    atomic(workspace / 'manifest.json', canonical(manifest))
    target = HERE / 'backups' / digest
    target.parent.mkdir(mode=0o700, exist_ok=True)
    os.rename(workspace, target)
    load_backup(digest)
    return {'backup_manifest_sha256': digest, 'backup': str(target), 'plan_sha256': expected_plan}


def restore_alerts(directory):
    """Put the backed-up alerts.db back, byte-for-byte (atomic rename within the same directory)."""
    payload = read(directory / 'alerts.db')
    atomic(ALERTS_DB, payload, 0o600)
    if sha(read(ALERTS_DB)) != sha(payload):
        raise DeploymentError('RESTORE_READBACK')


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


def no_site_change(pages_before, crm_before):
    if pages_snapshot() != pages_before:
        raise DeploymentError('SITE_PAGE_CHANGED')
    if crm_sha() != crm_before:
        raise DeploymentError('CRM_DB_CHANGED')


def lifecycle(mode, run_id, expected_plan, backup_sha):
    """Bot-paused, writer-excluded apply/rollback with a persisted journal, so the transaction is ALWAYS closed
    (PAUSE_INTENT → APPLYING → RESUME → FINISHED) and the bot is always resumed. install: run the live bind; on any
    failure restore the alerts.db copy + unlink the group. rollback: restore the copy + unlink the group. Pages and
    crm.db are proven byte-identical across the whole operation."""
    directory, manifest = load_backup(backup_sha)
    if manifest['plan_sha256'] != expected_plan or manifest['run_id'] != run_id:
        raise DeploymentError('INSTALL_PLAN_IDENTITY')
    plan = manifest['plan']
    pages_before, crm_before = manifest['pages_before'], manifest['crm_sha256']
    alerts, work, text = host_modules()
    api = API(os.environ.get('API_TOKEN'))
    journal = directory / ('journal-' + mode + '.json')
    previous = json.loads(read(journal)) if journal.exists() else None
    observed = api.bot()
    install_journal = directory / 'journal-install.json'
    owner = json.loads(read(install_journal)) if install_journal.exists() else {}
    owner_result = owner.get('result') or {}
    owned_pause = (mode == 'rollback' and owner.get('backup_sha256') == backup_sha
                   and owner.get('stage') in ('PAUSE_INTENT', 'APPLYING', 'RESUME', 'FINISHED'))
    if not previous and not owned_pause and (observed.get('enabled') is not True
                                             or str(observed.get('state')).lower() != 'running'):
        raise DeploymentError('BOT_NOT_RUNNING_BEFORE_PAUSE')
    state = previous or {'stage': 'PAUSE_INTENT', 'mode': mode, 'backup_sha256': backup_sha}
    atomic(journal, canonical(state))
    result = state.get('result')
    bound_chat = (result or {}).get('botapi_chat_id') or owner_result.get('botapi_chat_id')
    if state['stage'] not in ('RESUME', 'FINISHED'):
        applied = bool(previous and previous.get('stage') == 'APPLYING')
        try:
            api.set_bot(False)
            no_bot_processes()
            no_site_change(pages_before, crm_before)
            if mode == 'rollback' or applied:
                restore_alerts(directory)
                if bound_chat is not None:
                    try:
                        alerts.unlink_group(bound_chat)
                    except Exception:
                        pass
                result = {'status': 'PASS' if mode == 'rollback' else 'FAIL', 'restored': True,
                          'interrupted_install': applied, 'botapi_chat_id': bound_chat}
            else:
                state.update(stage='APPLYING')
                atomic(journal, canonical(state))
                applied = True
                try:
                    out = asyncio.run(asyncio.wait_for(bind_logic.live_bind(alerts, work, text, PHONE_SHA256), 600))
                    if int(out.get('contact_id', -1)) != int(plan['contact_id']):
                        raise DeploymentError('BOUND_CONTACT_IDENTITY')
                    if out.get('scope'):
                        # strict scope not met -> treat as a clean no-write stop, revert anything to be safe
                        restore_alerts(directory)
                        applied = False
                        result = {'status': 'ROLLED_BACK', 'scope': out['scope'], 'restored': True, **out}
                    elif out.get('bound') is True:
                        result = {'status': 'PASS', 'installed': True, **out}
                        bound_chat = out.get('botapi_chat_id')
                    else:
                        raise DeploymentError('BIND_FAILED:' + str(out.get('error') or out.get('scope') or '?'))
                except BaseException:
                    restore_alerts(directory)
                    if bound_chat is not None:
                        try:
                            alerts.unlink_group(bound_chat)
                        except Exception:
                            pass
                    applied = False
                    raise
            no_site_change(pages_before, crm_before)
            result.update(crm_unchanged=True, protected_files_unchanged=True,
                          preservation_scope='WHILE_BOT_PAUSED_DATA_ONLY_ALERTS_DB',
                          pages_unchanged=True)
        except Exception as error:
            result = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:180]}
            if applied:
                try:
                    restore_alerts(directory)
                    if bound_chat is not None:
                        alerts.unlink_group(bound_chat)
                    result['restored'] = True
                except Exception as restore_error:
                    result['rollback_error'] = type(restore_error).__name__ + ':' + str(restore_error)[:160]
        state.update(stage='RESUME', result=result)
        atomic(journal, canonical(state))
    if result.get('rollback_error'):
        result['crm_resume'] = {'enabled': False, 'state': 'rollback_requires_reconciliation'}
    else:
        result['crm_resume'] = api.set_bot(True)
    state.update(stage='FINISHED', result=result)
    atomic(journal, canonical(state))
    return {**result, 'backup_manifest_sha256': backup_sha, 'plan_sha256': expected_plan}


def installed(run_id, expected_plan, backup_sha):
    """verify mode: confirm the live state matches a FINISHED, successful install — exactly the ONE contact bound to the
    group, its code spent, pages byte-identical, crm.db untouched."""
    directory, manifest = load_backup(backup_sha)
    if manifest['run_id'] != run_id or manifest['plan_sha256'] != expected_plan:
        raise DeploymentError('VERIFY_BINDING')
    journal = json.loads(read(directory / 'journal-install.json'))
    result = journal.get('result', {})
    if journal.get('stage') != 'FINISHED' or result.get('status') != 'PASS' or result.get('installed') is not True:
        raise DeploymentError('INSTALL_JOURNAL_NOT_FINISHED')
    chat_id = result.get('botapi_chat_id')
    alerts, _work, _text = host_modules()
    if not bind_logic.bound_ok(alerts, int(manifest['plan']['contact_id']), chat_id):
        raise DeploymentError('LIVE_BIND_NOT_PRESENT')
    if pages_snapshot() != manifest['pages_before'] or crm_sha() != manifest['crm_sha256']:
        raise DeploymentError('SITE_OR_CRM_CHANGED_AFTER_INSTALL')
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
                             bound_contact_id=int(manifest['plan']['contact_id']),
                             botapi_chat_id=result.get('botapi_chat_id'))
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
