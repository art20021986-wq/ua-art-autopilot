"""Bounded HOME-BLOCKS-002 release (the home page sections, the strip of our cars, the CRM home photo button out);
preserve live data and pending requests."""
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
from candidate_builder import DEPENDENCY_SHA256, build, is_page, page as current_page, rewind as page_rewind, targets

ROOT = Path('/home/Carix')
HERE = Path(__file__).resolve().parent
# The account's PythonAnywhere disk quota (owner's Files page, 2026-10-20:
# "8.2 GB of your 35.0 GB quota"); decimal GB is the conservative reading.
QUOTA_BYTES = 35 * 10**9
# The home page the writers produce now carries the V2 style once and the three headings and the strip slot.
ROW = '<!--UA-HOME-BLOCKS-V2-->'
SECTION = '<!--UA-HOME-SECTION-V2-->'
SECTIONS = 8  # six headings, the strip slot and the terms by country
STRIP = 'video/home/own.html'  # written by the hourly strip task, not part of the plan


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
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix='.hblocks2-')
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
    source = {name: read(ROOT/name) for name in targets(ROOT)}
    dependencies = {name: read(ROOT/name) for name in DEPENDENCY_SHA256}
    candidate = build(source, dependencies)
    for name, value in candidate.items():
        if name.endswith('.py'):
            compile(value, name, 'exec')
    protected_names = set(DEPENDENCY_SHA256) | {
        'start_safe.py','run_all.py','team_bot.py','lead_bot.py','db.py',
        'publication_fence.py','ua_public_freshness.py',
        'ua_site_counters.py','catalog_design_guard.py','cars_schema.py',
        'stranica.py','master_card.py','publish_transaction_guard.py','ua_korea_home.py','korea_auction/ticker.py',
        'ua_layout_reserve.py','site_ge_inject.py','ua_head_block.py','ua_home_photo_bot.py','ua_home_photo_site.py',
        'ua_home_photo_crop.py','korea_auction/ticker.py','korea_auction/catalog.py','korea_auction/collect.py',
    }
    if sha(read(HERE/'ua_head_block.py')) != sha(read(ROOT/'ua_head_block.py')):
        raise DeploymentError('HEAD_BLOCK_COPY_DIFFERS')  # the release builds pages with the installed helper
    protected = {name:sha(read(ROOT/name)) for name in sorted(protected_names)}
    files = {}
    for name,value in sorted(candidate.items()):
        before = source.get(name)
        mode = stat.S_IMODE((ROOT/name).stat().st_mode) if before is not None else 0o644
        files[name] = {'before':sha(before) if before is not None else None,
                       'after':sha(value), 'mode':mode, 'page':is_page(name)}
        if before is None and ((ROOT/name).exists() or (ROOT/name).is_symlink()):
            raise DeploymentError('NEW_FILE_EXISTS:'+name)
        if before is not None: atomic(directory/'before'/name,before,mode)
        atomic(directory/'after'/name,value,mode)
    # A source-only plan stays valid across legitimate operator edits. Actual
    # CRM/page snapshots are captured again under locks at the write boundary.
    plan = {'schema_version':'HOME-BLOCKS2-INSTALL-1','files':files,
            'protected':protected,'crm_write':False,'site_write':True,
            'site_scope':'home page sections: ua_home_blocks.py V2 (headings, colours, spacing, computer schedule row, strip slot instead of the photo), used by every page writer through the existing site_ge_inject wrapper; ua_own_strip.py (new, hourly video/home/own.html from the published catalogue); the static home page now; cars_ui.py without the home photo button; no other page, card or CRM data change',
            'pending_requests_preserved':True}
    atomic(directory/'plan.json',canonical(plan))
    return plan


def smoke(directory):
    """The home page as the writers will produce it (three headings, the H1 «Авто під замовлення», the strip slot instead
    of the photo), back byte for byte when the release is taken out; cars_ui.py without the photo button compiles; the
    strip builds from the live catalogue (read only); a card is not changed."""
    plan = json.loads(read(directory/'plan.json'))
    names = sorted(plan['files'])
    after = directory/'after'
    text = lambda name: read(after/name).decode('utf-8')
    pages = [n for n in names if plan['files'][n]['page']]
    cards = sorted(ROOT.glob('video/UA-[0-9][0-9][0-9][0-9].html'))
    home = text('video/index.html')
    cars_ui = read(current(after, 'cars_ui.py')).decode('utf-8')  # the candidate, or the installed one when unchanged
    value = {'modules': [n for n in names if n.endswith('.py')], 'pages': pages,
             'pages_current': sum(current_page(text(n)) == text(n) for n in pages),
             'pages_with_row_once': sum(rows_once(text(n)) for n in pages),
             'pages_revert_exact': sum(rewind_row(read(after/n), read(directory/'before'/n)) == read(directory/'before'/n)
                                       for n in pages),
             'headings_in_order': home.count('class="hb-head hb-') == 6
                                  and home.index('class="hb-head hb-auc"') < home.index('class="ua-kr-auc"')
                                  < home.index('class="hb-head hb-ord"') < home.index('class="hero ua-order-first"')
                                  < home.index('class="hb-head hb-own"') < home.index('id="stages"')
                                  < home.index('id="ua-own-strip"') < home.index('class="outline-cta"'),
             'h1': home.count('<h1') == 1 and '>Авто під замовлення</h1>' in home,
             'photo_gone': '<!--UA-HOME-PHOTO-V1-->' not in home,
             'v1_style_gone': '<!--UA-HOME-BLOCKS-V1-->' not in home,
             'search_title_only': home.count('<!--UA-SEARCH-HOME-V1-->') == 1 and 'sh-form' not in home
                                  and 'sh-today' not in home,
             'tile': tile_ok(after),
             'cars_ui': 'ua_home_photo' not in cars_ui and compiles(cars_ui),
             'strip': strip_ok(after),
             'card_unchanged': bool(cards) and current_page(read(cards[0]).decode('utf-8')) == read(cards[0]).decode('utf-8')}
    total = len(pages)
    if (pages != ['video/index.html'] or value['pages_current'] != total or value['pages_with_row_once'] != total
            or value['pages_revert_exact'] != total or not all(value[k] for k in (
                'headings_in_order', 'h1', 'photo_gone', 'v1_style_gone', 'search_title_only', 'tile', 'cars_ui', 'strip',
                'card_unchanged'))
            or 'ua_home_blocks.py' not in names
            or not set(n for n in names if n.endswith('.py')) <= {'cars_ui.py', 'korea_auction/country_tabs.py',
                                                                 'ua_home_blocks.py', 'ua_own_strip.py',
                                                                 'ua_search_home.py'}):
        raise DeploymentError('SMOKE_RESULT:' + json.dumps(value)[:300])
    return value


def current(after, name):
    """The candidate file when the plan changes it, else the installed one (an update leaves it as it is)."""
    return after/name if (after/name).is_file() else ROOT/name


def strip_is_new(plan):
    """The strip task and file belong to this release only when it brings ua_own_strip.py (an update does not)."""
    item = plan['files'].get('ua_own_strip.py')
    return item is not None and item['before'] is None


def tile_ok(after):
    """The candidate week tile: the cars on the auctions now, four country buttons with their counts (all countries,
    Korea selected, America, Japan) and «Знайти авто»."""
    import datetime as dt
    module = load(current(after, 'korea_auction/country_tabs.py'), 'hblocks2_candidate_tabs')
    value = module.wrap('<span class="kt-wd">x</span>', dt.datetime.now(dt.timezone.utc), None)
    return (value.count('role="tab"') == 4 and 'data-kt-n="total"' in value and 'class="kt-find"' in value
            and 'id="kt-tab-korea" aria-controls="kt-panel-korea" aria-selected="true"' in value)


def compiles(source):
    compile(source, 'cars_ui.py', 'exec')
    return True


def verify_files(plan, after):
    for relative,item in plan['files'].items():
        expected = item['after' if after else 'before']
        path = ROOT/relative
        if expected is None:
            if path.exists() or path.is_symlink():
                raise DeploymentError('UNEXPECTED_FILE:'+relative)
        elif sha(read(path)) != expected and not (after and item.get('page') and has_row(path)):
            # A page the CRM sync rewrote after the install still carries the style (inject_html adds it).
            raise DeploymentError('FILE_CHANGED:'+relative)
    for relative,digest in plan['protected'].items():
        if sha(read(ROOT/relative)) != digest:
            raise DeploymentError('PROTECTED_CHANGED:'+relative)


def strip_ok(after):
    """The candidate's strip module reads the live catalogue (read only, nothing written): our cars are there."""
    module = load(current(after, 'ua_own_strip.py'), 'hblocks2_candidate_strip')
    value = module.build(ROOT)
    return (value.count('class="kt-item kt-own"') > 0 and 'id="ua-own-strip"' not in value and len(value) < 300000
            and '<button' not in value)  # no back/forward arrows (owner 2026-12-02)


def rows_once(text):
    """The page as the installed writers produce it: on the home page the V2 style once and the headings and the strip
    slot; nothing of it on any other page."""
    if 'class="ua-kr-auc"' in text:
        return text.count(ROW) == 1 and text.count(SECTION) == SECTIONS
    return ROW not in text and SECTION not in text


def has_row(path):
    return path.is_file() and not path.is_symlink() and rows_once(read(path).decode('utf-8', 'replace'))


def rewind_row(value, before):
    """A page with this release taken out (rollback of a page another writer rewrote since the install): the
    HOME-BLOCKS-001 style, the H1 and the photo come back from the pre-install copy."""
    return page_rewind(value.decode('utf-8'), before.decode('utf-8')).encode('utf-8')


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


def write_strip():
    """The first strip right after the install, with the installed module (the hourly task keeps it fresh)."""
    module = load(ROOT/'ua_own_strip.py', 'hblocks2_installed_strip')
    value = module.build(ROOT)
    module.write(value, ROOT)
    return {'cars': value.count('class="kt-item kt-own"'), 'bytes': len(value.encode('utf-8'))}


def redraw_ticker():
    """The auction strip page (video/korea/ticker.html) drawn again from its saved cars with the installed modules
    (korea_auction.job.roll, the strip's own day-change redraw: no auction access). Not fatal: the hourly job redraws
    it anyway."""
    import datetime as dt
    for name in [n for n in sys.modules if n == 'korea_auction' or n.startswith('korea_auction.')]:
        del sys.modules[name]
    sys.path.insert(0, str(ROOT))
    try:
        job = importlib.import_module('korea_auction.job')
        job.roll(dt.datetime.now(job.JST))
        page = ROOT/'video/korea/ticker.html'
        return {'status': 'PASS', 'tile': 'class="kt-find"' in page.read_text('utf-8', 'replace')}
    except Exception as error:
        return {'status': 'SKIPPED', 'error': type(error).__name__ + ':' + str(error)[:120]}
    finally:
        sys.path.remove(str(ROOT))


def drop_strip(api=None, new=True):
    """Rollback: the strip task and its file go with the release that brought them (not with a later update)."""
    if not new:
        return
    if api is not None:
        api.remove_strip_job()
    path = ROOT/STRIP
    if path.is_file() and not path.is_symlink():
        path.unlink()
    try:
        path.parent.rmdir()  # only when empty: video/home is this release's folder
    except OSError:
        pass


def undo_strip(api, plan):
    """Rollback of the strip: a release that brought it takes the task and the file away; an update of the module
    draws the strip again with the module put back (the file is not in the plan)."""
    if strip_is_new(plan):
        drop_strip(api, True)
    elif 'ua_own_strip.py' in plan['files']:
        write_strip()


def restore(directory, plan):
    for relative,digest in plan['protected'].items():
        if sha(read(ROOT/relative)) != digest:
            raise DeploymentError('PROTECTED_CHANGED:'+relative)
    for relative,item in plan['files'].items():
        path=ROOT/relative
        current=sha(read(path)) if path.exists() else None
        rewritten=item.get('page') and current not in (item['before'],item['after']) and has_row(path)
        if path.is_symlink() or (current not in (item['before'],item['after']) and not rewritten):
            raise DeploymentError('ROLLBACK_CONCURRENT_CHANGE:'+relative)
    rewritten=[]
    for relative,item in reversed(list(plan['files'].items())):
        path=ROOT/relative
        current=sha(read(path)) if path.exists() else None
        if item['before'] is None: path.unlink(missing_ok=True)
        elif item.get('page') and current not in (item['before'],item['after']):
            atomic(path,rewind_row(read(path),read(directory/'before'/relative)),item['mode']); rewritten.append(relative)
        else: atomic(path,read(directory/'before'/relative),item['mode'])
    for relative,item in plan['files'].items():
        path=ROOT/relative
        if relative in rewritten:
            text=read(path).decode('utf-8','replace')
            if ROW in text or SECTION in text:
                raise DeploymentError('ROLLBACK_ROW_LEFT:'+relative)
        elif item['before'] is None:
            if path.exists() or path.is_symlink(): raise DeploymentError('UNEXPECTED_FILE:'+relative)
        elif sha(read(path)) != item['before']:
            raise DeploymentError('FILE_CHANGED:'+relative)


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
            with writer_exclusion():
                before=protected_data(plan)
                if mode=='rollback' or applied:
                    restore_all(directory,plan); undo_strip(api, plan)
                    result={'status':'PASS' if mode=='rollback' else 'FAIL',
                            'restored':True,'interrupted_install':applied}
                else:
                    verify_files(plan,False)
                    state.update(stage='APPLYING',data_before=before)
                    atomic(journal,canonical(state));applied=True
                    try:
                        for relative in plan['files']:
                            atomic(ROOT/relative,read(directory/'after'/relative),plan['files'][relative]['mode'])
                        verify_files(plan,True)
                        refreshed=seo_refresh()
                        strip=write_strip()  # HOME-BLOCKS-002: the strip of our cars at once
                        strip['job']=api.ensure_strip_job()
                        strip['ticker']=redraw_ticker()  # the week tile with the counts at once
                        if protected_data(plan)!=before: raise DeploymentError('PROTECTED_DATA_CHANGED_DURING_INSTALL')
                        result={'status':'PASS','installed':True,'seo_refresh':refreshed,'strip':strip}
                    except BaseException:
                        restore_all(directory,plan);undo_strip(api, plan);applied=False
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
                    with writer_exclusion(): restore_all(directory,plan); undo_strip(api, plan)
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



def installed_modules():
    """Fresh imports of the installed SEO modules (and this release's), from the server root."""
    for name in [n for n in sys.modules if n.startswith(('ua_seo_', 'ua_card_lang')) or n in ('ua_indexnow', 'ua_google_sitemap', 'ua_photo_copies', 'ua_tg_script', 'ua_card_urls', 'ua_stage_images', 'ua_social_links', 'ua_chat_button', 'ua_autoria_badge', 'ua_autoria_text', 'ua_brand_home', 'ua_own_counter', 'ua_google_tag', 'ua_head_block', 'ua_layout_reserve', 'ua_lang_bar', 'ua_lcp_photo', 'ua_mobile_comfort', 'ua_home_blocks', 'ua_search_home', 'ua_own_strip')]:
        del sys.modules[name]
    sys.path.insert(0, str(ROOT))
    try:
        return importlib.import_module('ua_seo_index'), importlib.import_module('ua_seo_sitemap')
    finally:
        sys.path.remove(str(ROOT))


def seo_refresh():
    """Landing pages and sitemap with the installed modules; changed URLs go to IndexNow and Google."""
    value = installed_modules()[0].refresh(ROOT/'video')
    if value.get('status') != 'PASS':
        raise DeploymentError('SEO_REFRESH')
    return value


def restore_all(directory, plan):
    """The release's files back as they were and the landing pages rebuilt with them (new topic pages stay
    until removed by hand: the landing writer never deletes)."""
    restore(directory, plan)
    try:
        installed_modules()[0].refresh(ROOT/'video')
    except Exception:
        pass  # the next publication renews the pages; the restored files are what matters
    redraw_ticker()  # the strip with the restored week tile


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
                plan = prepare(work/'preview')
                value.update(status='PASS', plan=plan, plan_sha256=sha(canonical(plan)), smoke=smoke(work/'preview'))
                value['storage_probe'] = storage_probe()
            elif args.mode == 'backup':
                value.update(backup(args.run, args.plan), status='PASS')
            elif args.mode in ('install', 'rollback'):
                value.update(lifecycle(args.mode, args.run, args.plan, args.backup))
            else:
                manifest, result = installed(args.run, args.plan, args.backup)
                value.update(status='PASS',backup_manifest_sha256=args.backup,
                             plan_sha256=args.plan,crm_unchanged=True,protected_files_unchanged=True,
                             preservation_scope=result['preservation_scope'],
                             code_sha256={name: item['after'] for name, item in manifest['plan']['files'].items()})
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
