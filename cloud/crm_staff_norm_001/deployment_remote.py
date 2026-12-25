"""CRM-LOGISTAFF remote (host-side) — make the logistics staff gate honour the owner-managed admin registry.

ONE surgical code patch to the live `ua_logistics_web.py` (two staff-gate lines honour `ua_site_roles.is_admin`, two
actor args widen `real -> (real or client)`), verified against its before-sha at the write boundary (candidate_builder
aborts on any drift). Touches NO data, NO alerts.db, NO crm.db, NO public HTML page and NO other module; the NOTIF-SPLIT
`_chat` patch is preserved byte-for-byte. Every phase proves byte-stability. Done the production way: backup (the one
module) -> bot pause + writer-exclusion -> apply -> verify -> webapp reload (controller) -> bot resume, with a full
rollback. The preview additionally READS (never writes) the live admin registry and reports who is in it and whether
each already holds a ua_site_managers login (so a new entry point is told apart from new access).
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
import stat
import subprocess
import sys
import tempfile
import time

from deployment_transport import canonical, sha
import candidate_builder
from release_constants import TARGET_MODULE, OWNER_PHONE

ROOT = Path('/home/Carix')
HERE = Path(__file__).resolve().parent
MODULE = TARGET_MODULE
QUOTA_BYTES = 35 * 10**9   # PythonAnywhere plan quota (owner's Files page): 35.0 GB, decimal
PAGE_DIRS = ('video', 'site')
STAGING = '.staffnorm-'
# Live modules that must stay byte-identical (everything the release relies on but does NOT change). The target
# module (ua_logistics_web.py) is deliberately excluded — it is the one file replaced. ua_site_roles.py and
# ua_site_managers.py are read by the patched gate and must themselves be untouched.
PROTECTED_MODULES = (
    'start_safe.py', 'run_all.py', 'team_bot.py', 'lead_bot.py', 'db.py',
    'ua_lot_alerts.py', 'ua_lot_alerts_bot.py', 'ua_lot_alerts_telegram.py', 'ua_logistics.py',
    'stranica.py', 'master_card.py', 'cars_schema.py', 'catalog_design_guard.py',
    'publication_fence.py', 'ua_public_freshness.py', 'ua_site_counters.py', 'ua_auction_web.py',
    'ua_site_roles.py', 'ua_site_managers.py',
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
    """candidate_builder confirms the exact anchors and returns the patched bytes (or aborts)."""
    return candidate_builder.build({MODULE: source_bytes})[MODULE]


def restore_module(directory):
    payload = read(directory / 'module-before')
    atomic(ROOT / MODULE, payload, module_mode())
    if sha(read(ROOT / MODULE)) != sha(payload):
        raise DeploymentError('MODULE_RESTORE_READBACK')


def _mask_phone(phone):
    text = str(phone)
    digits = re.sub(r'\D', '', text)
    if len(digits) < 6:
        return '…'
    return (('+' if text.strip().startswith('+') else '') + digits[:3] + '…' + digits[-4:])


def admin_registry():
    """READ-ONLY report of the owner-managed admin registry (site_admins.json via ua_site_roles) and whether each
    listed phone already holds a ua_site_managers login (i.e. already has management access today). Best-effort:
    any sub-probe failure is reported, never fatal."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    out = {}
    try:
        import ua_site_roles as roles
        admins = sorted(str(p) for p in roles.admins())
    except Exception as error:
        return {'admins_error': type(error).__name__ + ':' + str(error)[:120]}
    out['admin_count'] = len(admins)
    out['admins_masked'] = [_mask_phone(p) for p in admins]
    out['owner_in_admins'] = OWNER_PHONE in admins
    managers_present = []
    try:
        import ua_site_managers as managers
        for phone in admins:
            has = False
            try:
                has = bool(managers.get(phone))
            except Exception:
                has = False
            managers_present.append(bool(has))
        out['already_has_manager_login'] = managers_present
        out['all_admins_already_managers'] = bool(admins) and all(managers_present)
    except Exception as error:
        out['managers_probe_error'] = type(error).__name__ + ':' + str(error)[:120]
    return out


def _fmt(phone):
    """Report a phone's FORMAT without leaking it: leading '+' and digit length only, e.g. '+12d' or '10d'."""
    text = str(phone)
    digits = ''.join(c for c in text if c.isdigit())
    return ('+' if text.strip().startswith('+') else '') + str(len(digits)) + 'd'


def _last9(phone):
    return ''.join(c for c in str(phone) if c.isdigit())[-9:]


def owner_probe():
    """READ-ONLY: resolve the owner's client record the way the login path would, and report whether the admin check
    recognises it EXACTLY vs by last-9-digits (the fix). Masks phones; best-effort — never fatal."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    out = {}
    try:
        import ua_site_roles as roles
    except Exception as error:
        return {'roles_error': type(error).__name__ + ':' + str(error)[:120]}
    client = None
    for how in ('site_store', 'clients_module', 'people'):
        if client is not None:
            break
        try:
            if how == 'site_store':
                import ua_auction_web as site
                store = getattr(site, 'store', None)
                client = store.get(OWNER_PHONE) if store is not None and hasattr(store, 'get') else None
            elif how == 'clients_module':
                import ua_auction_clients as cl
                client = cl.get(OWNER_PHONE)
            else:
                import ua_auction_web as site
                people = getattr(site, 'people', None)
                client = people.find(OWNER_PHONE) if people is not None and hasattr(people, 'find') else None
        except Exception as error:
            out[how + '_error'] = type(error).__name__ + ':' + str(error)[:100]
    if client is None:
        out['client_resolved'] = False
        try:
            admins = sorted(str(p) for p in roles.admins())
            out['admins_formats'] = sorted({_fmt(a) for a in admins})
            out['owner_const_last9_in_admins'] = _last9(OWNER_PHONE) in {_last9(a) for a in admins}
            out['owner_const_exact_in_admins'] = OWNER_PHONE in admins
        except Exception as error:
            out['admins_error'] = type(error).__name__ + ':' + str(error)[:100]
        return out
    cphone = client.get('phone') if isinstance(client, dict) else getattr(client, 'phone', None)
    out['client_resolved'] = True
    out['client_phone_masked'] = _mask_phone(cphone)
    out['client_phone_format'] = _fmt(cphone)
    try:
        admins = sorted(str(p) for p in roles.admins())
        out['admin_count'] = len(admins)
        out['admins_formats'] = sorted({_fmt(a) for a in admins})
        out['is_admin_exact'] = bool(roles.is_admin(cphone))
        out['is_admin_norm'] = _last9(cphone) in {_last9(a) for a in admins}
    except Exception as error:
        out['admins_error'] = type(error).__name__ + ':' + str(error)[:100]
    return out


def prepare(directory):
    """Build the stable plan from the live module's before/after sha. The plan binds to WHAT this task touches (the one
    module's before/after bytes); pages / crm.db / protected modules are proven byte-identical at the write boundary."""
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    source = live_module_bytes()
    patched = patched_module_bytes(source)          # confirms the anchors; raises on drift / already-patched
    compile(patched, MODULE, 'exec')
    if sha(patched) == sha(source):
        raise DeploymentError('MODULE_NO_CHANGE')
    if candidate_builder._CHAT_KEEP.encode('utf-8') in source and candidate_builder._CHAT_KEEP.encode('utf-8') not in patched:
        raise DeploymentError('CHAT_PATCH_WOULD_BE_LOST')
    plan = {'schema_version': 'CRM-STAFF-NORM-INSTALL-1', 'module': MODULE,
            'module_before_sha256': sha(source), 'module_after_sha256': sha(patched),
            'module_mode': module_mode(), 'protected': protected_snapshot(),
            'crm_write': False, 'site_write': True, 'alerts_write': False,
            'scope': 'CRM-STAFF-NORM: make the logistics admin check in ua_logistics_web.handle()/file() format-robust '
                     '(ALSO match admins() by last-9 digits, on top of the exact ua_site_roles.is_admin); one surgical '
                     'module patch, no data op, no other file, no public page, no crm.db; the NOTIF-SPLIT _chat patch '
                     'and the (real or client) actor widening are kept byte-for-byte.'}
    atomic(directory / 'plan.json', canonical(plan))
    return plan


def smoke(directory):
    """Preview proof, writing NOTHING: confirm the live module is patchable on a throwaway shadow copy (anchors found,
    exactly the four edits land, it still compiles, the NOTIF-SPLIT _chat line survives byte-for-byte), and READ the
    live admin registry to report who would gain the cabinet entry point and whether they already have a manager login."""
    source = live_module_bytes()
    patched = patched_module_bytes(source)
    compile(patched, MODULE, 'exec')
    marker = candidate_builder.MARKER
    chat_keep = candidate_builder._CHAT_KEEP
    before_lines, after_lines = source.decode('utf-8').splitlines(), patched.decode('utf-8').splitlines()
    patchable = (patched.count(marker.encode('utf-8')) == 2
                 and b'(real or client)' in patched
                 and sha(patched) != sha(source))
    chat_intact = (source.decode('utf-8').count(chat_keep) == patched.decode('utf-8').count(chat_keep))
    out = {'module_patchable': bool(patchable), 'module_before_sha256': sha(source),
           'module_after_sha256': sha(patched), 'chat_patch_intact': bool(chat_intact),
           'chat_patch_present_live': chat_keep in source.decode('utf-8'),
           'marker_count': patched.decode('utf-8').count(marker),
           'added_lines': len(after_lines) - len(before_lines)}
    out['admin_registry'] = admin_registry()
    out['owner_probe'] = owner_probe()
    if not patchable or not chat_intact:
        raise DeploymentError('SMOKE_FAILED:' + json.dumps({'module_patchable': out['module_patchable'],
                                                             'chat_patch_intact': out['chat_patch_intact']}))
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
    module_before = live_module_bytes()
    if sha(module_before) != plan['module_before_sha256']:
        raise DeploymentError('MODULE_DRIFT_AT_BACKUP')
    atomic(workspace / 'module-before', module_before, 0o600)
    manifest = {'plan': plan, 'plan_sha256': expected_plan, 'run_id': run_id,
                'module_before_sha256': sha(module_before),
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


def apply_patch(directory, plan):
    """Write the patched module after confirming the live file still matches the plan before-sha."""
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
    (PAUSE_INTENT -> APPLYING -> RESUME -> FINISHED) and the bot is always resumed. install: write the patched module;
    on ANY failure restore it. rollback: restore it. Pages, crm.db and protected modules are proven byte-identical
    across the whole operation."""
    from deployment_transport import API
    directory, manifest = load_backup(backup_sha)
    if manifest['plan_sha256'] != expected_plan or manifest['run_id'] != run_id:
        raise DeploymentError('INSTALL_PLAN_IDENTITY')
    plan = manifest['plan']
    pages_before, crm_before = manifest['pages_before'], manifest['crm_sha256']
    protected_before = manifest['protected_before']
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
                restore_module(directory)
                result = {'status': 'PASS' if mode == 'rollback' else 'FAIL', 'restored': True,
                          'interrupted_install': applied}
            else:
                state.update(stage='APPLYING')
                atomic(journal, canonical(state))
                applied = True
                try:
                    apply_patch(directory, plan)
                    if sha(live_module_bytes()) != plan['module_after_sha256']:
                        raise DeploymentError('POST_WRITE_VERIFY')
                    if candidate_builder.MARKER.encode('utf-8') not in live_module_bytes():
                        raise DeploymentError('POST_WRITE_MARKER_MISSING')
                    result = {'status': 'PASS', 'installed': True,
                              'module_after_sha256': plan['module_after_sha256']}
                except BaseException:
                    restore_module(directory)
                    applied = False
                    raise
            no_collateral_change(pages_before, crm_before, protected_before)
            result.update(crm_unchanged=True, protected_files_unchanged=True, pages_unchanged=True,
                          preservation_scope='WHILE_BOT_PAUSED_ONE_MODULE')
        except Exception as error:
            result = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:180]}
            if applied:
                try:
                    restore_module(directory)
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
    """verify mode: confirm the live module is byte-identical to the planned patched bytes, the staff-gate marker is
    present, the NOTIF-SPLIT _chat line still present, pages / crm.db / protected modules byte-identical."""
    directory, manifest = load_backup(backup_sha)
    if manifest['run_id'] != run_id or manifest['plan_sha256'] != expected_plan:
        raise DeploymentError('VERIFY_BINDING')
    plan = manifest['plan']
    journal = json.loads(read(directory / 'journal-install.json'))
    result = journal.get('result', {})
    if journal.get('stage') != 'FINISHED' or result.get('status') != 'PASS' or result.get('installed') is not True:
        raise DeploymentError('INSTALL_JOURNAL_NOT_FINISHED')
    live = live_module_bytes()
    if sha(live) != plan['module_after_sha256']:
        raise DeploymentError('LIVE_MODULE_NOT_PATCHED')
    if candidate_builder.MARKER.encode('utf-8') not in live:
        raise DeploymentError('STAFF_MARKER_MISSING')
    if candidate_builder._CHAT_KEEP.encode('utf-8') not in live:
        raise DeploymentError('CHAT_PATCH_MISSING')
    if (pages_snapshot() != manifest['pages_before'] or crm_sha() != manifest['crm_sha256']
            or protected_snapshot() != manifest['protected_before']):
        raise DeploymentError('COLLATERAL_CHANGED_AFTER_INSTALL')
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
                             module_after_sha256=manifest['plan']['module_after_sha256'], staff_gate_patched=True)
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
