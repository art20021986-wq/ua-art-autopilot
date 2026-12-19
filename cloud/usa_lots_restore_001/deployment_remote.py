"""Bounded USA-RESTORE release: put back only the USA IAAI lots collector (usa_auction/, usa_ticker_job.py) and its
hourly scheduled task, as USA-LOTS-FIX6-INSTALL-20261128 left them before USA-REMOVE; no page, CRM or bot change;
preserve live data and pending requests."""
import argparse
import datetime
from contextlib import closing, contextmanager
import fcntl
import importlib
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
from candidate_builder import (ABSENT, DATA, DEPENDENCY_SHA256, FOLDER, JOB_COMMAND, JOB_DELAY_MINUTES,
                               JOB_DESCRIPTION, LAUNCHER, LAUNCHER_SOURCE, LOT_KEYS, OUTPUTS, RESTORED_SHA256, WEB,
                               build, is_page)

ROOT = Path('/home/Carix')
HERE = Path(__file__).resolve().parent
# The account's PythonAnywhere disk quota (owner's Files page, 2026-10-20:
# "8.2 GB of your 35.0 GB quota"); decimal GB is the conservative reading.
QUOTA_BYTES = 35 * 10**9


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
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix='.usarestore-')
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




def present(root):
    """What of the collector is already on the server (nothing may be: the preview and the install refuse)."""
    return [name for name in ABSENT if (root/name).exists() or (root/name).is_symlink()]


def jobs(api):
    """The scheduled tasks running the USA collector (matched by the exact command, as USA-REMOVE matched it)."""
    return [{k: task.get(k) for k in ('id', 'command', 'description', 'enabled', 'hour', 'interval', 'minute')}
            for task in api.json('GET', 'schedule/') if task.get('command') == JOB_COMMAND]


def prepare(directory, api):
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    found = present(ROOT)
    if found:
        raise DeploymentError('ALREADY_PRESENT:'+','.join(found))
    if jobs(api):
        raise DeploymentError('USA_JOB_PRESENT')
    web = ROOT/WEB
    if web.is_symlink() or (web.exists() and not web.is_dir()):
        raise DeploymentError('NOT_A_FOLDER:'+WEB)
    candidate = build(HERE, sha=sha)
    for name, value in candidate.items():
        compile(value, name, 'exec')
    protected_names = set(DEPENDENCY_SHA256) | {
        'start_safe.py','run_all.py','team_bot.py','lead_bot.py','db.py',
        'publication_fence.py','ua_public_freshness.py',
        'ua_site_counters.py','catalog_design_guard.py','cars_schema.py',
        'stranica.py','master_card.py','publish_transaction_guard.py',
    }
    protected = {name:sha(read(ROOT/name)) for name in sorted(protected_names)}
    files = {}
    for name,value in sorted(candidate.items()):
        files[name] = {'before':None,'after':sha(value),'mode':0o644,'page':is_page(name)}
        atomic(directory/'after'/name,value,0o644)
    # A source-only plan stays valid across legitimate operator edits. Actual CRM/page snapshots are captured again
    # under locks at the write boundary. The task's minute is chosen at the install (first run within minutes).
    plan = {'schema_version':'USA-RESTORE-INSTALL-1','files':files,
            'job':{'command':JOB_COMMAND,'description':JOB_DESCRIPTION,'interval':'hourly','enabled':True},
            'outputs':list(OUTPUTS),'web_folder_existed':web.is_dir(),
            'protected':protected,'crm_write':False,'site_write':True,
            'site_scope':'only the USA IAAI lots collector restored as last installed (usa_auction/, usa_ticker_job.py) '
                         'and its hourly task; its first run writes usa_auction_data/ and video/usa/lots.json, '
                         'feed.json, gallery/, lots/; not restored: usa_costs.py, usa_tariffs_sync.py and its task, '
                         'tariffs.json, usa-calc.js, the usa.html lots block; no page, korea_auction, bot or CRM change',
            'pending_requests_preserved':True}
    atomic(directory/'plan.json',canonical(plan))
    return plan


@contextmanager
def collector(after):
    """The candidate usa_auction package imported from the preview's copy (no byte-code written, nothing kept)."""
    names = [n for n in sys.modules if n == 'usa_auction' or n.startswith('usa_auction.')]
    saved = {n: sys.modules.pop(n) for n in names}
    bytecode = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(after))
    try:
        yield {n: importlib.import_module('usa_auction.'+n) for n in ('fetch', 'job', 'selection', 'views')}
    finally:
        sys.path.remove(str(after))
        sys.dont_write_bytecode = bytecode
        for n in [n for n in sys.modules if n == 'usa_auction' or n.startswith('usa_auction.')]:
            del sys.modules[n]
        sys.modules.update(saved)


def smoke(directory):
    """The collector on the server's Python without network (a client IAAI «refuses» at once): exactly the files last
    installed, the gentle limits, its paths, the rule, the lots.json contract and an offline run in a temporary folder."""
    plan = json.loads(read(directory/'plan.json'))
    after = directory/'after'
    lot = {'id': '41000001', 'make': 'TOYOTA', 'model': 'RAV4', 'year': 2021, 'odometer_mi': 48000,
           'damage': 'Minor Dent/Scratches', 'runs': True, 'auction_start': '2026-12-22T15:30Z',
           'actual_cash_value_usd': 24900, 'photos': []}
    now = datetime.datetime(2026, 12, 19, 9, 0, tzinfo=datetime.timezone.utc)
    with collector(after) as m:
        fetch, job, selection, views = m['fetch'], m['job'], m['selection'], m['views']

        class Refused:
            requests = 0

            def page(self, url):
                raise fetch.Closed('SMOKE_NO_NETWORK')

        value = views.build([lot], {'41000001': ['41000001-a.jpg']}, 'now')
        feed = views.feed(value['lots'], 'now')
        with tempfile.TemporaryDirectory() as folder:
            report = job.run(Refused(), {'models': {}, 'models_at': '', 'listings': {}, 'pages': {}}, now,
                             Path(folder)/'usa')
            published = {n: json.loads((Path(folder)/'usa'/n).read_bytes()) for n in ('lots.json', 'feed.json')}
        checks = {
            'files': {n: sha(read(after/n)) for n in plan['files']} == RESTORED_SHA256
                     == {n: item['after'] for n, item in plan['files'].items()},
            'launcher': read(after/LAUNCHER) == LAUNCHER_SOURCE,
            'gentle': fetch.UA == 'UAArtAutopilot/1.0 (+https://uaart.com.ua)' and fetch.PAUSE == 4 and job.REQUESTS == 60,
            'paths': (str(job.OUT), str(job.DATA), str(job.LOCK))
                     == ('/home/Carix/'+WEB, '/home/Carix/'+DATA, '/home/Carix/.usa_auction_job.lock'),
            'rule': selection.keep(lot) and not selection.keep(dict(lot, damage='Water/Flood'))
                    and not selection.keep(dict(lot, runs=False)),
            'contract': sorted(value) == ['generated_at', 'lots', 'source'] and value['source'] == 'IAAI'
                        and tuple(value['lots'][0]) == LOT_KEYS and value['lots'][0]['maker'] == 'Toyota'
                        and value['lots'][0]['title'] == 'Toyota RAV4',
            'list': value['lots'][0]['photos'] == ['/video/usa/lots/41000001-a.jpg']
                    and feed['items'][0]['value_usd'] == 24900,
            'offline_run': report['stop'] == 'SMOKE_NO_NETWORK' and report['shown'] == 0
                           and published['lots.json']['lots'] == [] and published['feed.json']['items'] == [],
        }
    if not all(checks.values()):
        raise DeploymentError('SMOKE_RESULT:' + json.dumps(checks)[:300])
    return dict(checks, created=sorted(plan['files']), job=JOB_COMMAND, absent=list(ABSENT),
                web_folder_existed=plan['web_folder_existed'])


def verify_files(plan, after):
    """Installed: every restored file exactly; before (or rolled back): none of the collector, nothing it writes."""
    for relative,item in plan['files'].items():
        path = ROOT/relative
        if after:
            if sha(read(path)) != item['after']:
                raise DeploymentError('FILE_CHANGED:'+relative)
        elif path.exists() or path.is_symlink():
            raise DeploymentError('UNEXPECTED_FILE:'+relative)
    for relative,digest in plan['protected'].items():
        if sha(read(ROOT/relative)) != digest:
            raise DeploymentError('PROTECTED_CHANGED:'+relative)
    if not after and present(ROOT):
        raise DeploymentError('ALREADY_PRESENT:'+','.join(present(ROOT)))


def ensure_job(api, now=None):
    """Create the hourly task (never a second one): first run JOB_DELAY_MINUTES from now, then hourly at that minute."""
    if jobs(api):
        raise DeploymentError('USA_JOB_PRESENT')
    now = now or datetime.datetime.now(datetime.timezone.utc)
    minute = (now.minute + JOB_DELAY_MINUTES) % 60
    api.json('POST', 'schedule/', {'command': JOB_COMMAND, 'enabled': 'true', 'interval': 'hourly',
                                   'minute': minute, 'description': JOB_DESCRIPTION}, (200, 201))
    found = jobs(api)
    if len(found) != 1 or found[0]['interval'] != 'hourly' or found[0]['enabled'] is not True:
        raise DeploymentError('JOB_STATE')
    return {'id': found[0]['id'], 'interval': 'hourly', 'minute': found[0]['minute'], 'enabled': True}


def remove_job(api):
    for task in jobs(api):
        api.request('DELETE', 'schedule/%d/' % task['id'], allowed=(200, 202, 204, 404))
    if jobs(api):
        raise DeploymentError('JOB_LEFT')


def remove_collector(plan):
    """The restored files, the byte-code Python wrote for them, then what the job wrote (OUTPUTS); video/usa itself
    only if this release found it absent and it is empty now. video/usa.html and anything else are never touched."""
    for relative in plan['files']:
        (ROOT/relative).unlink(missing_ok=True)
    cache = ROOT/FOLDER/'__pycache__'
    if cache.is_symlink():
        cache.unlink()
    elif cache.is_dir():
        shutil.rmtree(cache)
    folder = ROOT/FOLDER
    if folder.is_symlink():
        raise DeploymentError('NOT_A_FOLDER:'+FOLDER)
    if folder.is_dir():
        left = sorted(p.name for p in folder.iterdir())
        if left:
            raise DeploymentError('ROLLBACK_UNKNOWN_FILE:'+FOLDER+'/'+','.join(left)[:80])
        folder.rmdir()
    for name in OUTPUTS:
        path = ROOT/name
        if path.is_symlink() or path.is_file():
            path.unlink()
        elif path.is_dir():
            shutil.rmtree(path)
    web = ROOT/WEB
    if not plan['web_folder_existed'] and web.is_dir() and not web.is_symlink() and not any(web.iterdir()):
        web.rmdir()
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
    plan = prepare(workspace, API(os.environ.get('API_TOKEN')))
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


JOB_LOCKS = ('.korea_auction_job.lock', '.japan_auction_job.lock', '.usa_auction_job.lock')


@contextmanager
def jobs_stopped():
    """Hold the auction jobs' locks (waiting for a run still working), so none writes a page meanwhile."""
    deadline = time.monotonic()+420
    held = []
    try:
        for name in JOB_LOCKS:
            lock = open(ROOT/name, 'a')
            held.append(lock)
            while True:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise DeploymentError('AUCTION_JOB_BUSY:'+name)
                    time.sleep(1)
        yield
    finally:
        for lock in held:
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




def restore(directory, plan, api):
    """Remove only what this release added (its files and task) and what the job wrote."""
    for relative,digest in plan['protected'].items():
        if sha(read(ROOT/relative)) != digest:
            raise DeploymentError('PROTECTED_CHANGED:'+relative)
    for relative,item in plan['files'].items():
        path=ROOT/relative
        current=sha(read(path)) if path.exists() else None
        if path.is_symlink() or current not in (None,item['after']):
            raise DeploymentError('ROLLBACK_CONCURRENT_CHANGE:'+relative)
    remove_job(api)
    remove_collector(plan)
    verify_files(plan,False)


def lifecycle(mode, run_id, expected_plan, backup_sha):
    directory,manifest = load_backup(backup_sha)
    if manifest['plan_sha256'] != expected_plan or manifest['run_id'] != run_id:
        raise DeploymentError('INSTALL_PLAN_IDENTITY')
    plan=manifest['plan']; api=API(os.environ.get('API_TOKEN'))
    journal=directory/('journal-'+mode+'.json')
    previous=json.loads(read(journal)) if journal.exists() else None
    observed=api.bot()
    install_journal=directory/'journal-install.json'
    owner=json.loads(read(install_journal)) if install_journal.exists() else {}
    owned_pause=(mode=='rollback' and owner.get('backup_sha256')==backup_sha
                 and owner.get('stage') in ('PAUSE_INTENT','APPLYING','RESUME','FINISHED'))
    if not previous and not owned_pause and (observed.get('enabled') is not True
            or str(observed.get('state')).lower()!='running'):
        raise DeploymentError('BOT_NOT_RUNNING_BEFORE_PAUSE')
    state=previous or {'stage':'PAUSE_INTENT','mode':mode,'backup_sha256':backup_sha}
    atomic(journal,canonical(state));result=state.get('result')
    if state['stage'] not in ('RESUME','FINISHED'):
        applied=bool(previous and previous.get('stage')=='APPLYING')
        try:
            api.set_bot(False); no_bot_processes()
            with jobs_stopped(), writer_exclusion():
                before=protected_data(plan)
                if mode=='rollback' or applied:
                    restore(directory,plan,api)
                    result={'status':'PASS' if mode=='rollback' else 'FAIL',
                            'restored':True,'interrupted_install':applied}
                else:
                    verify_files(plan,False)
                    if jobs(api): raise DeploymentError('USA_JOB_PRESENT')
                    state.update(stage='APPLYING',data_before=before)
                    atomic(journal,canonical(state));applied=True
                    try:
                        for relative,item in plan['files'].items():
                            atomic(ROOT/relative,read(directory/'after'/relative),item['mode'])
                        verify_files(plan,True)
                        job=ensure_job(api)
                        if protected_data(plan)!=before: raise DeploymentError('PROTECTED_DATA_CHANGED_DURING_INSTALL')
                        result={'status':'PASS','installed':True,'job':job}
                    except BaseException:
                        restore(directory,plan,api);applied=False
                        raise
                if protected_data(plan)!=before:
                    raise DeploymentError('PROTECTED_DATA_CHANGED_DURING_OPERATION')
                result.update(crm_unchanged=True,protected_files_unchanged=True,
                              preservation_scope='WHILE_BOT_PAUSED_UNDER_WRITER_LOCKS',
                              protected_data_sha256=sha(canonical(before)))
        except Exception as error:
            result={'status':'FAIL','error':type(error).__name__+':'+str(error)[:180]}
            if applied:
                try:
                    with jobs_stopped(), writer_exclusion(): restore(directory,plan,api)
                    result['restored']=True
                except Exception as restore_error:
                    result['rollback_error']=type(restore_error).__name__+':'+str(restore_error)[:160]
        state.update(stage='RESUME',result=result);atomic(journal,canonical(state))
    if result.get('rollback_error'):
        result['crm_resume']={'enabled':False,'state':'rollback_requires_reconciliation'}
    else:
        result['crm_resume']=api.set_bot(True)
    state.update(stage='FINISHED',result=result);atomic(journal,canonical(state))
    return {**result,'backup_manifest_sha256':backup_sha,'plan_sha256':expected_plan}


def protected_data(plan):
    # Only read while the existing publication and database locks are held.
    pages={}
    for folder in ('video','site'):
        for path in sorted((ROOT/folder).glob('*.html')):
            if str(path.relative_to(ROOT)) not in plan['files']:
                pages[str(path.relative_to(ROOT))]=sha(read(path))
    ledger=ROOT/'.crm_publish_requests/requests.sqlite3'
    if ledger.exists() or ledger.is_symlink():
        pages['.crm_publish_requests/requests.sqlite3']=sha(read(ledger))
        for suffix in ('-wal','-shm'):
            part=Path(str(ledger)+suffix)
            if part.exists(): pages[str(part.relative_to(ROOT))]=sha(read(part))
    with closing(sqlite3.connect((ROOT/'crm.db').as_uri()+'?mode=ro',uri=True,timeout=5)) as con:
        database=sha(('\n'.join(con.iterdump())+'\n').encode())
    return {'database_logical_sha256':database,'pages_and_pending_ledger':pages}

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
    """Return the backup manifest, install result and the task only for a finished install."""
    _, manifest = load_backup(backup_sha)
    verify_files(manifest['plan'], True)
    found = jobs(API(os.environ.get('API_TOKEN')))
    if len(found) != 1 or found[0]['interval'] != 'hourly' or found[0]['enabled'] is not True:
        raise DeploymentError('JOB_NOT_SCHEDULED')
    if manifest['run_id'] != run_id or manifest['plan_sha256'] != expected_plan:
        raise DeploymentError('VERIFY_BINDING')
    journal=json.loads(read(HERE/'backups'/backup_sha/'journal-install.json'))
    result=journal.get('result',{})
    if journal.get('stage')!='FINISHED' or result.get('status')!='PASS' or result.get('installed') is not True:
        raise DeploymentError('INSTALL_JOURNAL_NOT_FINISHED')
    if result.get('crm_unchanged') is not True or result.get('protected_files_unchanged') is not True:
        raise DeploymentError('INSTALL_DATA_PRESERVATION')
    return manifest, result, found[0]


def main():
    cpu_start = time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', required=True, choices=('preview', 'backup', 'install', 'verify', 'rollback'))
    parser.add_argument('--run', required=True)
    parser.add_argument('--plan', default='')
    parser.add_argument('--backup', default='')
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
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
                plan = prepare(work/'preview', API(os.environ.get('API_TOKEN')))
                value.update(status='PASS', plan=plan, plan_sha256=sha(canonical(plan)), smoke=smoke(work/'preview'))
                value['storage_probe'] = storage_probe()
            elif args.mode == 'backup':
                value.update(backup(args.run, args.plan), status='PASS')
            elif args.mode in ('install', 'rollback'):
                value.update(lifecycle(args.mode, args.run, args.plan, args.backup))
            else:
                manifest, result, job = installed(args.run, args.plan, args.backup)
                value.update(status='PASS',backup_manifest_sha256=args.backup,
                             plan_sha256=args.plan,crm_unchanged=True,protected_files_unchanged=True,
                             preservation_scope=result['preservation_scope'],
                             code_sha256={name: item['after'] for name, item in manifest['plan']['files'].items()},
                             job={k: job[k] for k in ('id', 'interval', 'minute', 'enabled')})
            value['safe_to_stop'] = True
        except Exception as error:
            value['error'] = type(error).__name__+':'+str(error)[:180]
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
