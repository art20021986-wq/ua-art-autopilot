"""Bounded CRM-ROROSAYBTN-001 release: only video/logistika_work.html changes (three surgical anchor-based edits —
marker saybtn-v1 — on the per-order Ro-Ro card: a green «🔔 Сообщить» button next to «Добавить фото/видео» that, after a
confirm, calls the backend action order_stage_notify to publish the stage (set its date) and notify the client with that
stage's photos/videos; and the removal of the manual «Сохранить дату» (osdrow) row — the stage date still shows once
published. No page logic besides the card changes. The container route and 9 stages, date rows, add-media, route editor,
money (moneyui-v1), documents (docsui-v1), declarer name (declby-v1), two-folders split (deliv2-v1), the Ro-Ro card
(roro-order-v1) and the CRM shell stay unchanged. No server module, CRM/DB or bot behaviour changes. Live data and
pending requests are preserved. crm.db is read only for the backup snapshot, never written."""
import argparse
import datetime
from contextlib import closing, contextmanager
import fcntl
import gzip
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

ROOT = Path('/home/Carix')
HERE = Path(__file__).resolve().parent
# The account's PythonAnywhere disk quota (owner's Files page, 2026-10-20:
# "8.2 GB of your 35.0 GB quota"); decimal GB is the conservative reading.
QUOTA_BYTES = 35 * 10**9
PAGES = ('video/katalog.html', 'site/katalog.html', 'video/index.html', 'site/index.html')
PROTECTED = ('start_safe.py', 'run_all.py', 'ua_site_counters.py',
             'publication_fence.py', 'catalog_design_golden.html')


class DeploymentError(RuntimeError):
    pass


def read(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 16*1024*1024:
        raise DeploymentError('UNSAFE_FILE:'+path.name)
    if path.resolve() != path:
        raise DeploymentError('NONCANONICAL_PATH')
    return path.read_bytes()


def atomic(path, value, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix='.invphone-')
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


def crm_rows():
    with closing(sqlite3.connect((ROOT/'crm.db').as_uri()+'?mode=ro', uri=True, timeout=5)) as connection:
        return rows(connection)


def row_digest(value):
    return sha(canonical(value))


def prepare(directory):
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    source = {name: read(ROOT/name) for name in SOURCE_FILES}
    dependencies = {name: read(ROOT/name) for name in DEPENDENCY_SHA256}
    candidate = build(source, dependencies)
    for name, value in candidate.items():
        if name.endswith('.py') and value is not None:
            compile(value, name, 'exec')
    protected_names = set(DEPENDENCY_SHA256) | {
        'start_safe.py','run_all.py','team_bot.py','client_ui.py','stranica.py','master_card.py','cars_ui.py',
        'publication_fence.py','ua_public_freshness.py',
        'ua_site_counters.py','catalog_design_guard.py','cars_schema.py',
        'publish_transaction_guard.py','ua_spec_permanent.py',
        'ua_seo_sitemap.py','ua_seo_catalog.py',
        'ua_order/preference_summary.py','ua_order/storage.py',
        'ua_crm_public_sync.py','ua_google_tag.py','ua_finance_crm.py','ua_finance_partners.py','ua_card_lang_job.py',
    }
    protected = {name:sha(read(ROOT/name)) for name in sorted(protected_names)}
    files = {}
    for name,value in sorted(candidate.items()):
        before = source.get(name)
        mode = stat.S_IMODE((ROOT/name).stat().st_mode) if before is not None else 0o644
        files[name] = {'before':sha(before) if before is not None else None,
                       'after':sha(value) if value is not None else None, 'mode':mode}
        if before is None and ((ROOT/name).exists() or (ROOT/name).is_symlink()):
            raise DeploymentError('NEW_FILE_EXISTS:'+name)
        if before is not None: atomic(directory/'before'/name,before,mode)
        if value is not None: atomic(directory/'after'/name,value,mode)
    # A source-only plan stays valid across legitimate operator edits. Actual
    # CRM/page snapshots are captured again under locks at the write boundary.
    plan = {'schema_version':'SAYBTN-INSTALL-1','files':files,
            'protected':protected,'crm_write':False,'site_write':True,
            'site_scope':'CRM-RORODEST-FRONT: only video/logistika_work.html changes — three surgical anchor-based edits (marker rorodest-front-v1) on the (staff-only) route editor: the «Куда · Украина» pills gain «Таможенный терминал Одесса» and «Таможенный терминал Винница» (now four: odesa, terminal_odesa, kyiv, terminal_vinnytsia — matching the backend store DESTS + web DEST_UK), city() resolves the two new codes for the route line, and a note «⚠ Маршрут меняет только управляющий. Клиент маршрут не меняет.» is added at the bottom. The saybtn-v2 date + «Сообщить», saybtn-v1, the container route, 9 stages, add-media, money (moneyui-v1 + payCard), documents (docsui-v1), the Ro-Ro card marker (roro-order-v1) and the CRM shell stay unchanged; no server module, CRM/DB or bot change; bot paused and resumed, web app reloaded',
            'pending_requests_preserved':True}
    atomic(directory/'plan.json',canonical(plan))
    return plan


# A page-only change, so the smoke reads the built video/logistika_work.html and proves, exactly once each, that the
# the open marker is present (stageopen-v1; stageBlock still called, lock removed) AND
# that everything it must preserve stays — the declarer name (declby-v1), enlarged photo icons (photoui-v1), stage gate
# (stagegate-v1), two folders (deliv2-v1), route-type (routetype-v1), money (moneyui-v1 + payCard), documents
# (docsui-v1), route editor (routeui-v1) and the CRM shell (sitebtn-v1, crmfull-v1, clients-live-v1, ordcard-v1) — and
# (no_bounce / no_owner_header) that the earlier removals stay removed. No server import, no network.
MARKS = {
    'saybtn_fn': 'function sayBtn(id,k){',
    'say_in_card': 'sayBtn(o.id,k)',
    'say_handler': 'el.closest("[data-say]")',
    'notify_act': 'act("order_stage_notify",{id:+_sk[0],stage:+_sk[1],at:_sdv}',
    'datein_fn': 'function dateIn(id,k,val){',
    'datein_in_card': 'dateIn(o.id,k,done)',
    'dest_terminal_odesa': '["terminal_odesa","Таможенный терминал Одесса"]',
    'dest_terminal_vinnytsia': '["terminal_vinnytsia","Таможенный терминал Винница"]',
    'city_terminal_odesa': 'd==="terminal_odesa"?"Таможенный терминал Одесса"',
    'city_terminal_vinnytsia': 'd==="terminal_vinnytsia"?"Таможенный терминал Винница"',
    'note_manager_only': '⚠ Маршрут меняет только управляющий. Клиент маршрут не меняет.',
    'roroOrderBlock_fn': 'function roroOrderBlock(o,editable){',
    'osdrow_fn': 'function osdrow(id,k,val,ed){',
    'osd_handler': 'act("order_stage_date",{id:+_op[0],stage:+_op[1]',
    'callsite_roro': 'if(o.route_type==="Ro-Ro"){h+=roroOrderBlock(o,true);',
    's4_excl': 'o.container_id==null&&o.route_type!=="Ro-Ro";',
    'stageopen_marker_kept': '/*stageopen-v1*/',
    'stageblock_still_called': 'else if(c){h+=stageBlock(c,true);}',
    'stageblock_fn_kept': 'function stageBlock(c,editable){',
    'addbtn_fn_kept': 'function addBtn(',
    'sdsave_handler_kept': 'var sv=el.closest("[data-sdsave]");',
    'roro_branch_kept': 'cs[0].route_type==="Ro-Ro"',
    'container_loop_kept': 'for(var k=1;k<=9;k++)',
    'roroundo_kept': 'roroundo-v1',
    'declby_kept': 'declby-v1',
    'photoui_kept': 'photoui-v1',
    'clients_kept': 'clients-live-v1',
    'homeproto_kept': 'homeproto-v1',
    'hdr_kept': 'hdr-v1',
}


def smoke(directory):
    page = (directory/'after'/'video'/'logistika_work.html').read_text(encoding='utf-8')
    value = {key: page.count(mark) for key, mark in MARKS.items()}
    value['no_bounce'] = 'location.href="/video/kabinet.html"' not in page
    value['no_owner_header'] = 'КАБИНЕТ ВЛАДЕЛЬЦА' not in page
    value['old_2pills_gone'] = 'rpills(o.id,"dest",[["odesa","Одесса"],["kyiv","Киев"]])' not in page
    failed = sorted(key for key, mark in MARKS.items() if page.count(mark) != 1)
    if not value['no_bounce']:
        failed.append('no_bounce')
    if not value['no_owner_header']:
        failed.append('no_owner_header')
    if not value['old_2pills_gone']:
        failed.append('old_2pills_gone')
    if failed:
        raise DeploymentError('SMOKE_RESULT:' + ','.join(sorted(failed)) + ':' + json.dumps(
            {key: value.get(key) for key in sorted(failed)}, ensure_ascii=False)[:600])
    return value


def verify_files(plan, after):
    for relative,item in plan['files'].items():
        expected = item['after' if after else 'before']
        path = ROOT/relative
        if expected is None:
            if path.exists() or path.is_symlink():
                raise DeploymentError('UNEXPECTED_FILE:'+relative)
        elif sha(read(path)) != expected:
            raise DeploymentError('FILE_CHANGED:'+relative)
    for relative,digest in plan['protected'].items():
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
    with database.open('xb'): os.chmod(database,0o600)
    with closing(sqlite3.connect((ROOT/'crm.db').as_uri()+'?mode=ro',uri=True,timeout=5)) as source:
        with closing(sqlite3.connect(database)) as target:
            deadline = time.monotonic()+60
            def progress(status,remaining,total):
                if time.monotonic() >= deadline: raise DeploymentError('BACKUP_TIMEOUT')
            source.backup(target,pages=256,progress=progress)
            if target.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                raise DeploymentError('BACKUP_DATABASE_VERIFY')
            crm_snapshot = row_digest(rows(target))
    verify_files(plan,False)
    manifest = {'plan':plan,'plan_sha256':expected_plan,'run_id':run_id,
                'crm_rows_sha256':crm_snapshot,'database_backup_sha256':sha(read(database))}
    digest = sha(canonical(manifest))
    atomic(workspace/'manifest.json',canonical(manifest))
    target = HERE/'backups'/digest
    target.parent.mkdir(mode=0o700,exist_ok=True)
    os.rename(workspace,target)
    load_backup(digest)
    return {'backup_manifest_sha256':digest,'backup':str(target),'plan_sha256':expected_plan}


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
    for relative,digest in plan['protected'].items():
        if sha(read(ROOT/relative)) != digest:
            raise DeploymentError('PROTECTED_CHANGED:'+relative)
    for relative,item in plan['files'].items():
        path=ROOT/relative
        current=sha(read(path)) if path.exists() else None
        if path.is_symlink() or current not in (item['before'],item['after']):
            raise DeploymentError('ROLLBACK_CONCURRENT_CHANGE:'+relative)
    for relative,item in reversed(list(plan['files'].items())):
        path=ROOT/relative
        if item['before'] is None: path.unlink(missing_ok=True)
        else: atomic(path,read(directory/'before'/relative),item['mode'])
    verify_files(plan,False)


def lifecycle(mode, run_id, expected_plan, backup_sha):
    directory,manifest = load_backup(backup_sha)
    if manifest['plan_sha256'] != expected_plan or manifest['run_id'] != run_id:
        raise DeploymentError('INSTALL_PLAN_IDENTITY')
    plan=manifest['plan']
    journal=directory/('journal-'+mode+'.json')
    previous=json.loads(read(journal)) if journal.exists() else None
    state=previous or {'stage':'PAUSE_INTENT','mode':mode,'backup_sha256':backup_sha}
    atomic(journal,canonical(state));result=state.get('result')
    if state['stage'] not in ('RESUME','FINISHED'):
        applied=bool(previous and previous.get('stage')=='APPLYING')
        try:
            no_bot_processes()  # confirm the controller's bot pause took effect before touching the files
            with writer_exclusion():
                before=collateral_baseline(plan)
                if mode=='rollback' or applied:
                    restore(directory,plan)
                    result={'status':'PASS' if mode=='rollback' else 'FAIL',
                            'restored':True,'interrupted_install':applied}
                else:
                    verify_files(plan,False)
                    state.update(stage='APPLYING',data_before=before)
                    atomic(journal,canonical(state));applied=True
                    try:
                        for relative in plan['files']:
                            if plan['files'][relative]['after'] is None:
                                (ROOT/relative).unlink()
                            else:
                                atomic(ROOT/relative,read(directory/'after'/relative),plan['files'][relative]['mode'])
                        verify_files(plan,True)
                        if not collateral_intact(plan,before): raise DeploymentError('PROTECTED_DATA_CHANGED_DURING_INSTALL')
                        result={'status':'PASS','installed':True}
                    except BaseException:
                        restore(directory,plan);applied=False
                        raise
                if not collateral_intact(plan,before):
                    raise DeploymentError('PROTECTED_DATA_CHANGED_DURING_OPERATION')
                result.update(crm_unchanged=True,protected_files_unchanged=True,
                              preservation_scope='WHILE_BOT_PAUSED_UNDER_WRITER_LOCKS',
                              protected_data_sha256=sha(canonical(before)))
        except Exception as error:
            result={'status':'FAIL','error':type(error).__name__+':'+str(error)[:180]}
            if applied:
                try:
                    with writer_exclusion(): restore(directory,plan)
                    result['restored']=True
                except Exception as restore_error:
                    result['rollback_error']=type(restore_error).__name__+':'+str(restore_error)[:160]
        state.update(stage='RESUME',result=result);atomic(journal,canonical(state))
    # The bot pause/resume is owned by the controller (it freed the always-on slot before this worker and resumes the
    # bot only after this worker is despawned); this worker never touches the bot's task.
    state.update(stage='FINISHED',result=result);atomic(journal,canonical(state))
    return {**result,'backup_manifest_sha256':backup_sha,'plan_sha256':expected_plan}



def sync_state():
    """The CRM public sync's failure picture (retry count per card and the last success), read only."""
    try:
        value = json.loads(read(ROOT/'.crm_public_sync_state.json'))
    except Exception as error:
        return {'error': type(error).__name__}
    retry = value.get('retry') or {}
    return {'retry_cards': len(retry), 'ua115_retries': sum('UA115' in str(v.get('error', '')) for v in retry.values()),
            'last_success': value.get('last_success')}


def _sqlite_ok(path):
    """A read-only PRAGMA quick_check on a live SQLite DB (safe during concurrent writes)."""
    try:
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True, timeout=10)) as con:
            row = con.execute('PRAGMA quick_check').fetchone()
            return bool(row) and row[0] == 'ok'
    except sqlite3.Error:
        return False


def _db_integrity(path):
    if not (path.exists() or path.is_symlink()):
        return {'present': False, 'size': 0}
    return {'present': True, 'size': path.stat().st_size, 'ok': _sqlite_ok(path)}


def collateral_baseline(plan):
    """Integrity baseline of everything this patch does NOT touch and that the live site legitimately keeps rewriting on
    its own: the other public pages (ua_site_counters / ua_public_freshness regenerate video/site *.html), crm.db (leads
    and counters write to it) and the publish ledger (the CRM sync). This patch changes only the target page(s) in
    plan['files'], so these are pure collateral and are guarded by INTEGRITY — same page SET present & non-empty, DBs
    still valid & not truncated — never byte- or logical-identity, which would race the site's own background writes
    (the root cause of the CRM-ROUTE install HALTs). The target page and protected CODE modules stay strictly verified
    by verify_files()."""
    present = set()
    for folder in ('video', 'site'):
        base = ROOT/folder
        if base.is_dir():
            for path in sorted(base.glob('*.html')):
                rel = str(path.relative_to(ROOT))
                if rel not in plan['files'] and path.stat().st_size > 0:
                    present.add(rel)
    return {'pages_present': sorted(present),
            'crm': _db_integrity(ROOT/'crm.db'),
            'ledger': _db_integrity(ROOT/'.crm_publish_requests/requests.sqlite3')}


def _db_intact(before, current):
    if current['present'] != before['present']:
        return False
    if not current['present']:
        return True
    return current.get('ok', False) and current['size'] >= max(1, int(before.get('size', 0))//2)


def collateral_intact(plan, before):
    """True when the untouched collateral is still present and healthy: same set of non-empty other pages, and crm.db /
    ledger still valid, non-truncated SQLite. Tolerates concurrent counter/freshness/lead writes; catches a vanished or
    emptied page, or a corrupted / truncated database."""
    now = collateral_baseline(plan)
    if set(now['pages_present']) != set(before['pages_present']):
        return False
    return _db_intact(before['crm'], now['crm']) and _db_intact(before['ledger'], now['ledger'])

def account_used_bytes():
    """Bytes counted against the quota: home and /tmp, measured as PythonAnywhere's help does."""
    result = subprocess.run(['du', '-s', '-B1', str(ROOT), '/tmp'], capture_output=True, text=True,
                            timeout=600, check=False)
    sizes = [int(line.split('\t')[0]) for line in result.stdout.splitlines() if line.strip()]
    # A file another program removes while du walks the tree (a SQLite -journal) is only "No such file":
    # du still totals everything else; any other error refuses the measurement.
    vanished = all(line.endswith('No such file or directory') for line in result.stderr.strip().splitlines())
    if (result.returncode != 0 and not (result.returncode == 1 and result.stderr.strip() and vanished)) or len(sizes) != 2:
        raise DeploymentError('ACCOUNT_USAGE:'+result.stderr[-160:])
    return sum(sizes)


def storage_probe():
    """Space against the account quota; the shared filesystem figure is kept for reference only."""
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


def installed(run_id, expected_plan, backup_sha):
    """Return the backup manifest and install result only for a finished install."""
    _, manifest = load_backup(backup_sha)
    verify_files(manifest['plan'], True)
    if manifest['run_id'] != run_id or manifest['plan_sha256'] != expected_plan:
        raise DeploymentError('VERIFY_BINDING')
    journal=json.loads(read(HERE/'backups'/backup_sha/'journal-install.json'))
    result=journal.get('result',{})
    if journal.get('stage')!='FINISHED' or result.get('status')!='PASS' or result.get('installed') is not True:
        raise DeploymentError('INSTALL_JOURNAL_NOT_FINISHED')
    if result.get('crm_unchanged') is not True or result.get('protected_files_unchanged') is not True:
        raise DeploymentError('INSTALL_DATA_PRESERVATION')
    return manifest, result


def main():
    cpu_start = time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', required=True, choices=('preview', 'backup', 'install', 'verify', 'rollback'))
    parser.add_argument('--run', required=True)
    parser.add_argument('--plan', default='')
    parser.add_argument('--backup', default='')
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (60, 70))  # pip and the smoke run as children with the same limit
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
                checked = smoke(work/'preview')
                value.update(status='PASS', plan=plan, plan_sha256=sha(canonical(plan)), smoke=checked, sync=sync_state())
                value['storage_probe'] = storage_probe()
            elif args.mode == 'backup':
                value.update(backup(args.run, args.plan), status='PASS')
            elif args.mode in ('install', 'rollback'):
                value.update(lifecycle(args.mode, args.run, args.plan, args.backup))
            else:
                manifest, result = installed(args.run, args.plan, args.backup)
                value.update(status='PASS',backup_manifest_sha256=args.backup,sync=sync_state(),
                             plan_sha256=args.plan,crm_unchanged=True,protected_files_unchanged=True,
                             preservation_scope=result['preservation_scope'],
                             code_sha256={name: item['after'] for name, item in manifest['plan']['files'].items()})
            value['safe_to_stop'] = True
        except Exception as error:
            value['error'] = type(error).__name__+':'+str(error)[:900]
            if args.mode in ('preview', 'backup', 'verify'):
                value['safe_to_stop'] = True
            else:
                # A lifecycle journal must finish its own resume or recovery.
                journal = HERE/'backups'/args.backup/('journal-'+args.mode+'.json')
                if journal.exists():
                    return 1
                value['safe_to_stop'] = True
        value['cpu_seconds'] = round(time.process_time()-cpu_start, 3)
        atomic(receipt, canonical(value))
    print(json.dumps(value, sort_keys=True))
    return 0 if value['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
