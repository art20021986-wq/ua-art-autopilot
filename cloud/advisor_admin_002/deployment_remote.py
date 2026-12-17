"""Bounded site release ADVISOR-ADMIN-001: a login-name manager login (no phone) and a fixed «Управляющий» for it.

Changes two files only: ua_site_managers.py (a manager login may be a login-name; client logins stay phone-only) and
ua_site_roles.py (FIXED_ADMINS: a login with full rights that site_admins.json refresh never clears). After a finished
install, once: the «aleksandr» login is ensured (unblocked) with его own new random password generated on the server —
nothing secret is in the repo/package. The plaintext is written only to a transient 0600 credential file inside the
inbox package (never to the CRM bot, never to the install receipt, never to the repo); the operator reads it read-only,
hands the login to the owner in chat, then deletes it. The owner's own login and password are not touched. No crm.db
row, no HTML, no client record, no other code changes.
"""
import argparse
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
from candidate_builder import SOURCE_FILES, DEPENDENCY_SHA256, build
from release_constants import NEW_MODULES, ADMIN_LOGINS, ADMIN_NAMES, ADMIN_SURNAME

ROOT = Path('/home/Carix')
QUOTA_BYTES = 35 * 10**9
HERE = Path(__file__).resolve().parent

# zina/olya each get their OWN new random password, generated on the server at install (never in the repo/package); any
# login that already exists is NOT touched (no reset). The plaintext goes only to a transient 0600 file for the operator.
ISSUE_PEOPLE = [[login, ADMIN_SURNAME, ADMIN_NAMES[login]] for login in ADMIN_LOGINS]
SMOKE_LOGINS = [[login, ADMIN_NAMES[login]] for login in ADMIN_LOGINS]

# Файлы, которые установка менять не должна (их текущие хэши пишутся в план и сверяются). Единственный изменяемый файл —
# ua_site_roles.py — исключается. ua_site_managers.py НЕ меняется (create_login уже на проде) и остаётся защищённым.
PROTECTED_NAMES = (
    'start_safe.py', 'run_all.py', 'db.py', 'team_bot.py', 'lead_bot.py',
    'publication_fence.py', 'publish_transaction_guard.py', 'ua_public_freshness.py',
    'ua_site_counters.py', 'catalog_design_guard.py', 'cars_schema.py', 'cars_ui.py',
    'stranica.py', 'master_card.py', 'publikaciya.py',
    'ua_auction_clients.py', 'ua_auction_web.py', 'ua_cab_people.py',
    'ua_site_managers.py', 'ua_site_managers_join.py', 'ua_site_login_note.py', 'ua_lot_alerts_web.py',
    'ua_lot_alerts.py', 'ua_full_access.py',
)


class DeploymentError(RuntimeError):
    pass


def read(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 64*1024*1024:
        raise DeploymentError('UNSAFE_FILE:'+path.name)
    if path.resolve() != path:
        raise DeploymentError('NONCANONICAL_PATH')
    return path.read_bytes()


def atomic(path, value, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix='.advadmin2-')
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


def rows(connection):
    cursor = connection.execute('SELECT * FROM cars ORDER BY id')
    columns = tuple(item[0] for item in cursor.description)
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def row_digest(value):
    return sha(canonical(value))


def prepare(directory):
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    source = {name: read(ROOT/name) for name in SOURCE_FILES}
    dependencies = {name: read(ROOT/name) for name in DEPENDENCY_SHA256}
    candidate = build(source, dependencies)
    for name in candidate:
        if name.endswith('.py'):
            compile(candidate[name], name, 'exec')
    for name in NEW_MODULES:
        if (ROOT/name).exists() or (ROOT/name).is_symlink():
            raise DeploymentError('NEW_FILE_ALREADY_EXISTS:'+name)
    protected_names = set(PROTECTED_NAMES) - set(candidate)
    protected = {name: sha(read(ROOT/name)) for name in sorted(protected_names)}
    files = {}
    for name, value in sorted(candidate.items()):
        before = source.get(name)
        mode = stat.S_IMODE((ROOT/name).stat().st_mode) if before is not None else 0o644
        files[name] = {'before': sha(before) if before is not None else None, 'after': sha(value), 'mode': mode}
        if before is not None:
            atomic(directory/'before'/name, before, mode)
        atomic(directory/'after'/name, value, mode)
    plan = {'schema_version': 'ADVADMIN2-INSTALL-1', 'files': files, 'protected': protected,
            'crm_write': False, 'site_write': True, 'pending_requests_preserved': True,
            'site_scope': 'CABINET-ADMIN-002: one file changes — ua_site_roles.py — FIXED_ADMINS is extended to give the '
                          '«zina» and «olya» logins the same full «Управляющий» rights as «aleksandr» (the site_admins.json '
                          'refresh never clears them). ua_site_managers.py is NOT changed. After install, once: each of the '
                          '«zina»/«olya» logins is ensured and unblocked; a login that does not yet exist gets its own new '
                          'random password generated on the server (nothing secret in the repo), an existing one is left as '
                          'is; the plaintext goes only to a transient operator file. No crm.db, HTML, media, client record '
                          'or other code change.'}
    atomic(directory/'plan.json', canonical(plan))
    return plan


# Runs in a separate python3.10 (the web app's interpreter) with the candidate modules first on the path and the live
# server root. Everything written goes to a temporary folder in /tmp (stand-in logins): a login-name manager logs in and
# is «Управляющий» (admin) even with no site_admins.json and no Telegram; he can enter anyone's cabinet (people.find);
# an ordinary phone manager still logs in and is NOT admin by himself; a client login stays a client (not a manager).
SMOKE = r"""
import json, sys, tempfile, pathlib
after, root, logins = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
sys.path[:0] = [after, root]
import ua_site_roles as roles, ua_site_managers as managers
import ua_auction_clients as store, ua_auction_web as site, ua_cab_people as people
with tempfile.TemporaryDirectory(dir='/tmp') as folder:
    folder = pathlib.Path(folder)
    roles.FOLDER, roles.ADMINS, roles.ISSUED, roles.TELEGRAM = folder, folder/'a.json', folder/'i.json', folder/'t.json'
    store.DB, managers.DB = folder/'clients.db', folder/'managers.db'
    admin_login_ok = admin_flag = session_ok = True
    for login, name in logins:
        _, mpw = managers.create_login(login, 'UA ART', name)
        admin_login_ok = admin_login_ok and (site._verify(login, mpw) or {}).get('role') == 'manager'
        admin_flag = admin_flag and roles.is_admin(login) is True
        session_ok = session_ok and bool(managers.session_key(login))
    _, ppw = managers.create('Петро', 'Олег', '+380000000022', 'o@example.com', 'Киев', 5)
    phone_login_ok = (site._verify('+380000000022', ppw) or {}).get('role') == 'manager'
    phone_not_admin = roles.is_admin('+380000000022') is False
    _, cpw = store.create('Клиент', 'Иван', '+380000000011', 'c@example.com', 'Киев', 1)
    can_enter_client = people.find('+380000000011') is not None
    can_enter_manager = people.find('+380000000022') is not None
    client_not_manager = (site._verify('+380000000011', cpw) or {}).get('role') != 'manager'
    bad_login = site._verify('no-such-login', 'x') is None
    roles_from_after = roles.__file__.startswith(after)
    print(json.dumps({'admin_login_ok': admin_login_ok, 'admin_flag': admin_flag, 'session_ok': session_ok,
                      'phone_login_ok': phone_login_ok, 'phone_not_admin': phone_not_admin,
                      'can_enter_client': can_enter_client, 'can_enter_manager': can_enter_manager,
                      'client_not_manager': client_not_manager, 'bad_login': bad_login,
                      'roles_from_after': roles_from_after}, ensure_ascii=False))
"""


def smoke(directory):
    result = subprocess.run(['python3.10', '-B', '-c', SMOKE, str(directory/'after'), str(ROOT), json.dumps(SMOKE_LOGINS)],
                            capture_output=True, text=True, timeout=180, check=False, cwd=str(directory))
    if result.returncode != 0:
        raise DeploymentError('SMOKE:'+' | '.join(result.stderr.strip().splitlines()[-14:])[-700:])
    value = json.loads(result.stdout.strip().splitlines()[-1])
    expected = {'admin_login_ok': True, 'admin_flag': True, 'session_ok': True, 'phone_login_ok': True,
                'phone_not_admin': True, 'can_enter_client': True, 'can_enter_manager': True,
                'client_not_manager': True, 'bad_login': True, 'roles_from_after': True}
    failed = sorted(key for key, want in expected.items() if value.get(key) != want)
    if failed:
        raise DeploymentError('SMOKE_RESULT:'+','.join(failed)+':'+json.dumps(
            {key: value.get(key) for key in failed}, ensure_ascii=False)[:600])
    return value


def verify_files(plan, after):
    for relative, item in plan['files'].items():
        expected = item['after' if after else 'before']
        path = ROOT/relative
        if expected is None:
            if path.exists() or path.is_symlink():
                raise DeploymentError('UNEXPECTED_FILE:'+relative)
        elif sha(read(path)) != expected:
            raise DeploymentError('FILE_CHANGED:'+relative)
    for relative, digest in plan['protected'].items():
        if sha(read(ROOT/relative)) != digest:
            raise DeploymentError('PROTECTED_CHANGED:'+relative)


def load_backup(digest):
    directory = HERE/'backups'/digest
    manifest = json.loads(read(directory/'manifest.json'))
    if sha(canonical(manifest)) != digest:
        raise DeploymentError('BACKUP_HASH')
    if sha(read(directory/'crm.db')) != manifest['database_backup_sha256']:
        raise DeploymentError('DATABASE_BACKUP_CHANGED')
    plan = manifest['plan']
    if sha(canonical(plan)) != manifest['plan_sha256']:
        raise DeploymentError('BACKUP_PLAN_HASH')
    for relative, item in plan['files'].items():
        for prefix, key in (('before', 'before'), ('after', 'after')):
            if item[key] is not None and sha(read(directory/prefix/relative)) != item[key]:
                raise DeploymentError('BACKUP_FILE_CHANGED')
    return directory, manifest


def backup(run_id, expected_plan):
    workspace = HERE/'runs'/run_id/'backup-prepared'
    plan = prepare(workspace)
    if sha(canonical(plan)) != expected_plan:
        raise DeploymentError('LIVE_PLAN_DRIFT')
    database = workspace/'crm.db'
    with database.open('xb'):
        os.chmod(database, 0o600)
    with closing(sqlite3.connect((ROOT/'crm.db').as_uri()+'?mode=ro', uri=True, timeout=5)) as source:
        with closing(sqlite3.connect(database)) as target:
            deadline = time.monotonic()+60

            def progress(status, remaining, total):
                if time.monotonic() >= deadline:
                    raise DeploymentError('BACKUP_TIMEOUT')
            source.backup(target, pages=256, progress=progress)
            if target.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                raise DeploymentError('BACKUP_DATABASE_VERIFY')
            crm_snapshot = row_digest(rows(target))
    verify_files(plan, False)
    manifest = {'plan': plan, 'plan_sha256': expected_plan, 'run_id': run_id,
                'crm_rows_sha256': crm_snapshot, 'database_backup_sha256': sha(read(database))}
    digest = sha(canonical(manifest))
    atomic(workspace/'manifest.json', canonical(manifest))
    target = HERE/'backups'/digest
    target.parent.mkdir(mode=0o700, exist_ok=True)
    os.rename(workspace, target)
    load_backup(digest)
    return {'backup_manifest_sha256': digest, 'backup': str(target), 'plan_sha256': expected_plan}


@contextmanager
def writer_exclusion():
    lock = open(ROOT/'.crm_public_sync_worker.lock', 'a+')
    deadline = time.monotonic()+30
    try:
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise DeploymentError('WORKER_BUSY')
                time.sleep(.1)
        fence = load(ROOT/'publication_fence.py', 'delivery_publication_fence')
        with fence.publication_fence(timeout=30):
            with closing(sqlite3.connect((ROOT/'crm.db').as_uri()+'?mode=rw', uri=True, timeout=5)) as connection:
                connection.execute('BEGIN IMMEDIATE')
                try:
                    yield
                finally:
                    connection.rollback()
    finally:
        lock.close()


def no_bot_processes():
    names = {'start_safe.py', 'run_all.py', 'team_bot.py', 'lead_bot.py'}
    deadline = time.monotonic()+30
    while True:
        found = []
        for item in Path('/proc').glob('[0-9]*'):
            try:
                if item.stat().st_uid != os.getuid() or int(item.name) == os.getpid():
                    continue
                args = (item/'cmdline').read_bytes().decode(errors='replace').split('\0')
                if any(Path(arg).name in names for arg in args):
                    found.append(item.name)
            except (OSError, ValueError):
                continue
        if not found:
            return
        if time.monotonic() >= deadline:
            raise DeploymentError('OLD_BOT_PROCESSES_REMAIN')
        time.sleep(1)


def restore(directory, plan):
    for relative, digest in plan['protected'].items():
        if sha(read(ROOT/relative)) != digest:
            raise DeploymentError('PROTECTED_CHANGED:'+relative)
    for relative, item in plan['files'].items():
        path = ROOT/relative
        current = sha(read(path)) if path.exists() else None
        if path.is_symlink() or current not in (item['before'], item['after']):
            raise DeploymentError('ROLLBACK_CONCURRENT_CHANGE:'+relative)
    for relative, item in reversed(list(plan['files'].items())):
        path = ROOT/relative
        if item['before'] is None:
            path.unlink(missing_ok=True)
        else:
            atomic(path, read(directory/'before'/relative), item['mode'])
    verify_files(plan, False)


def lifecycle(mode, run_id, expected_plan, backup_sha):
    directory, manifest = load_backup(backup_sha)
    if manifest['plan_sha256'] != expected_plan or manifest['run_id'] != run_id:
        raise DeploymentError('INSTALL_PLAN_IDENTITY')
    plan = manifest['plan']
    api = API(os.environ.get('API_TOKEN'))
    journal = directory/('journal-'+mode+'.json')
    previous = json.loads(read(journal)) if journal.exists() else None
    observed = api.bot()
    install_journal = directory/'journal-install.json'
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
            with writer_exclusion():
                before = protected_data()
                if mode == 'rollback' or applied:
                    restore(directory, plan)
                    result = {'status': 'PASS' if mode == 'rollback' else 'FAIL',
                              'restored': True, 'interrupted_install': applied}
                else:
                    verify_files(plan, False)
                    state.update(stage='APPLYING', data_before=before)
                    atomic(journal, canonical(state))
                    applied = True
                    try:
                        ordered = sorted(plan['files'], key=lambda n: plan['files'][n]['before'] is not None)
                        for relative in ordered:
                            atomic(ROOT/relative, read(directory/'after'/relative), plan['files'][relative]['mode'])
                        verify_files(plan, True)
                        if protected_data() != before:
                            raise DeploymentError('PROTECTED_DATA_CHANGED_DURING_INSTALL')
                        result = {'status': 'PASS', 'installed': True}
                    except BaseException:
                        restore(directory, plan)
                        applied = False
                        raise
                if protected_data() != before:
                    raise DeploymentError('PROTECTED_DATA_CHANGED_DURING_OPERATION')
                result.update(crm_unchanged=True, protected_files_unchanged=True,
                              preservation_scope='WHILE_BOT_PAUSED_UNDER_WRITER_LOCKS',
                              protected_data_sha256=sha(canonical(before)))
        except Exception as error:
            result = {'status': 'FAIL', 'error': type(error).__name__+':'+str(error)[:180]}
            if applied:
                try:
                    with writer_exclusion():
                        restore(directory, plan)
                    result['restored'] = True
                except Exception as restore_error:
                    result['rollback_error'] = type(restore_error).__name__+':'+str(restore_error)[:160]
        state.update(stage='RESUME', result=result)
        atomic(journal, canonical(state))
    if result.get('rollback_error'):
        result['crm_resume'] = {'enabled': False, 'state': 'rollback_requires_reconciliation'}
    else:
        result['crm_resume'] = api.set_bot(True)
    state.update(stage='FINISHED', result=result)
    atomic(journal, canonical(state))
    return {**result, 'backup_manifest_sha256': backup_sha, 'plan_sha256': expected_plan}


def protected_data():
    # Only read while the existing publication and database locks are held.
    pages = {}
    for folder in ('video', 'site'):
        for path in sorted((ROOT/folder).glob('*.html')):
            pages[str(path.relative_to(ROOT))] = sha(read(path))
    ledger = ROOT/'.crm_publish_requests/requests.sqlite3'
    if ledger.exists() or ledger.is_symlink():
        pages['.crm_publish_requests/requests.sqlite3'] = sha(read(ledger))
        for suffix in ('-wal', '-shm'):
            part = Path(str(ledger)+suffix)
            if part.exists():
                pages[str(part.relative_to(ROOT))] = sha(read(part))
    with closing(sqlite3.connect((ROOT/'crm.db').as_uri()+'?mode=ro', uri=True, timeout=5)) as con:
        database = sha(('\n'.join(con.iterdump())+'\n').encode())
    return {'database_logical_sha256': database, 'pages_and_pending_ledger': pages}


def installed(run_id, expected_plan, backup_sha):
    """Return the backup manifest and install result only for a finished install."""
    _, manifest = load_backup(backup_sha)
    verify_files(manifest['plan'], True)
    if manifest['run_id'] != run_id or manifest['plan_sha256'] != expected_plan:
        raise DeploymentError('VERIFY_BINDING')
    journal = json.loads(read(HERE/'backups'/backup_sha/'journal-install.json'))
    result = journal.get('result', {})
    if journal.get('stage') != 'FINISHED' or result.get('status') != 'PASS' or result.get('installed') is not True:
        raise DeploymentError('INSTALL_JOURNAL_NOT_FINISHED')
    if result.get('crm_unchanged') is not True or result.get('protected_files_unchanged') is not True:
        raise DeploymentError('INSTALL_DATA_PRESERVATION')
    return manifest, result


# After a finished install, once: for each of the «zina»/«olya» logins ensure it exists and is unblocked. A login that
# does not yet exist is created with its OWN new random password generated here on the server; a login that ALREADY
# exists is left as is (its password is NOT reset). Nothing secret is in the repo/package. The plaintext of the
# newly-created passwords is written only to a transient 0600 credential file inside the inbox package (NOT the CRM bot,
# NOT the receipt, NOT the repo); the operator reads it read-only, delivers the logins to the owner, then deletes it. A
# retry never issues twice — the once-marker lives next to the backup; stdout and the marker carry NO password.
ISSUE = r"""
import json, pathlib, sys
root, credfile, people = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
sys.path.insert(0, root)
import ua_site_managers as m
creds = {}
status = []
for login, surname, name in people:
    if m.get(login) is None:
        _rec, password = m.create_login(login, surname, name)
        creds[login] = password            # plaintext only for a freshly created login
    m.set_blocked(login, False)            # ensure active; never resets an existing password
    rec = m.get(login)
    status.append({'login': login, 'active': bool(rec and not rec['blocked']), 'created': login in creds})
path = pathlib.Path(credfile)
path.parent.mkdir(parents=True, exist_ok=True)
tmp = path.with_name(path.name + '.tmp')
tmp.write_text(json.dumps(creds, ensure_ascii=False), encoding='utf-8')   # {login: password} for created logins only
tmp.chmod(0o600)
tmp.replace(path)
print(json.dumps({'logins': [p[0] for p in people], 'status': status,
                  'delivered_via': 'inbox_credential_file'}, ensure_ascii=False))
"""


def issue(backup_sha):
    # Post-install side step: NEVER raises. The install is already FINISHED and verified; a failure here must not stop
    # main() from writing the receipt (a missing receipt makes the transport time out and needlessly roll back a good
    # install). The plaintext passwords are written ONLY to a transient 0600 credential file inside the inbox package
    # (advisor_credential.json next to the once-marker): never to the CRM bot, never to this receipt, never to the repo.
    # The operator reads that file read-only, delivers the logins to the owner in chat, then deletes it. The marker and
    # the returned dict carry logins + status ONLY (no plaintext).
    marker = HERE/'backups'/backup_sha/'advisor_issued.json'
    try:
        if marker.exists():  # once per install: a retry never issues a new password
            return json.loads(read(marker))
        cred = HERE/'backups'/backup_sha/'advisor_credential.json'
        result = subprocess.run(['python3.10', '-B', '-c', ISSUE, str(ROOT), str(cred), json.dumps(ISSUE_PEOPLE)],
                                capture_output=True, text=True, timeout=120, check=False, cwd=str(ROOT))
        if result.returncode != 0:
            value = {'issued': False, 'error': (result.stderr.strip().splitlines() or [''])[-1][-200:]}
        else:
            out = result.stdout.strip().splitlines()
            value = dict(json.loads(out[-1]), issued=True, credential_path=str(cred)) if out \
                else {'issued': False, 'error': 'ISSUE_NO_OUTPUT'}
        atomic(marker, canonical(value))
        return value
    except Exception as error:
        return {'issued': False, 'error': 'ISSUE_'+type(error).__name__+':'+str(error)[:160]}


def account_used_bytes():
    result = subprocess.run(['du', '-s', '-B1', str(ROOT), '/tmp'], capture_output=True, text=True,
                            timeout=600, check=False)
    sizes = [int(line.split('\t')[0]) for line in result.stdout.splitlines() if line.strip()]
    if result.returncode != 0 or len(sizes) != 2:
        raise DeploymentError('ACCOUNT_USAGE:'+result.stderr[-160:])
    return sum(sizes)


def storage_probe():
    measured_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    used = account_used_bytes()
    if used > QUOTA_BYTES:
        raise DeploymentError('ACCOUNT_OVER_QUOTA')
    shared = shutil.disk_usage(ROOT)
    return {'target_environment': 'production', 'read_only': True, 'measured_at': measured_at,
            'total_bytes': QUOTA_BYTES, 'used_bytes': used, 'free_bytes': QUOTA_BYTES-used,
            'account_quota_measured': True,
            'measurement_method': 'account quota: du -s -B1 /home/Carix /tmp against the 35.0 GB plan quota',
            'shared_filesystem': {'total_bytes': shared.total, 'used_bytes': shared.used, 'free_bytes': shared.free,
                                  'measurement_method': 'shutil.disk_usage(/home/Carix)'}}


def main():
    cpu_start = time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', required=True, choices=('preview', 'backup', 'install', 'verify', 'rollback'))
    parser.add_argument('--run', required=True)
    parser.add_argument('--plan', default='')
    parser.add_argument('--backup', default='')
    args = parser.parse_args()
    limit = {'preview': 60, 'install': 120, 'rollback': 120}.get(args.mode, 20)
    resource.setrlimit(resource.RLIMIT_CPU, (limit, limit + 5))
    if not re.fullmatch(r'[0-9]+', args.run):
        raise DeploymentError('RUN_ID')
    work = HERE/'runs'/args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work/('receipt-'+args.mode+'.json')
    if receipt.exists():
        return 0 if json.loads(read(receipt))['status'] == 'PASS' else 1
    value = {'run_id': args.run, 'mode': args.mode, 'status': 'FAIL', 'crm_write': False}
    with (HERE/'deployment.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if receipt.exists():
            return 0 if json.loads(read(receipt))['status'] == 'PASS' else 1
        try:
            if args.mode == 'preview':
                plan = prepare(work/'preview')
                value.update(plan=plan, plan_sha256=sha(canonical(plan)), storage_probe=storage_probe(),
                             smoke=smoke(work/'preview'), status='PASS')
            elif args.mode == 'backup':
                value.update(backup(args.run, args.plan), status='PASS')
            elif args.mode in ('install', 'rollback'):
                value.update(lifecycle(args.mode, args.run, args.plan, args.backup))
                if args.mode == 'install' and value.get('status') == 'PASS' and value.get('installed') is True:
                    value['advisor'] = issue(args.backup)
            else:
                manifest, result = installed(args.run, args.plan, args.backup)
                value.update(status='PASS', backup_manifest_sha256=args.backup,
                             plan_sha256=args.plan, crm_unchanged=True, protected_files_unchanged=True,
                             preservation_scope=result['preservation_scope'],
                             code_sha256={name: item['after'] for name, item in manifest['plan']['files'].items()})
            value['safe_to_stop'] = True
        except Exception as error:
            value['error'] = type(error).__name__+':'+str(error)[:180]
            if args.mode in ('preview', 'backup', 'verify'):
                value['safe_to_stop'] = True
            else:
                journal = HERE/'backups'/args.backup/('journal-'+args.mode+'.json')
                interrupted = False
                if journal.exists():
                    try:
                        interrupted = json.loads(read(journal)).get('stage') != 'FINISHED'
                    except Exception:
                        interrupted = True
                if interrupted:  # genuinely stopped mid-lifecycle: no receipt → the watchdog rolls back
                    return 1
                value['safe_to_stop'] = True  # lifecycle FINISHED (bot resumed); a later step failed — still report
        value['cpu_seconds'] = round(time.process_time()-cpu_start, 3)
        atomic(receipt, canonical(value))
    print(json.dumps(value, sort_keys=True))
    return 0 if value['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
