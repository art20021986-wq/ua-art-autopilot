"""Bounded SITE-MENU-001 release (the site menu, «Особистий кабінет», the one login window); preserve live data and
pending requests."""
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
from candidate_builder import (CABINET_BUTTON, CABINET_TEXTS, INFO_MAIL, DEPENDENCY_SHA256, GOLDEN, build, golden_page, is_page,
                               page as current_page, release, targets)

ROOT = Path('/home/Carix')
HERE = Path(__file__).resolve().parent
# The account's PythonAnywhere disk quota (owner's Files page, 2026-10-20:
# "8.2 GB of your 35.0 GB quota"); decimal GB is the conservative reading.
QUOTA_BYTES = 35 * 10**9
# The pages the writers produce now carry the menu block once (in a brand header) and no old three-link nav; the
# Korea page no old login line.
MENU = '<!--UA-SITE-MENU-V1-->'
MENU_END = '<!--/UA-SITE-MENU-V1-->'
OLD_NAV = re.compile(r'<nav class="desktop-nav".*?</nav>', re.S)
KOREA_LOGIN = ('<!--UA-KOREA-LOGIN-V1-->', '<!--/UA-KOREA-LOGIN-V1-->')
KOREA_ANCHOR = '<section class="kr-sec" id="lots">'
LOGIN_JS = 'video/order/ua-login.js'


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
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix='.sitemenu1-')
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
        'stranica.py','master_card.py','publish_transaction_guard.py','ua_korea_home.py','ua_search_home.py',
        'ua_layout_reserve.py','site_ge_inject.py','ua_head_block.py','ua_lang_bar.py','ua_seo_index.py',
        'korea_auction/ticker.py',
        'korea_auction/catalog.py','korea_auction/collect.py',
    }
    protected_names = {n for n in protected_names if (ROOT/n).is_file()}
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
    plan = {'schema_version':'SITE-MENU-INSTALL-1','files':files,
            'protected':protected,'crm_write':False,'site_write':True,
            'site_scope':'the site menu (ua_site_menu.py new: one list of sections, items only while their page exists; ☰ drawer on a phone, the sections in a row on a wide screen; «Особистий кабінет» first), written by ua_brand_home (replaced, already in every page writer) into every brand header; the old three-link .desktop-nav out; the Korea pages lose their old login line (build helper ua_korea_login.py, not installed); video/order/ua-login.js new: the one login window (👁, password saving); the golden catalogue and the static public pages now, landings by the landing refresh, cards republished once by the CRM sync (SEO_REVISION); no CRM data change',
            'pending_requests_preserved':True}
    atomic(directory/'plan.json',canonical(plan))
    return plan


def smoke(directory):
    """Every page as the writers will produce it (the menu once in a brand header, no old nav, the menu style in the
    header block), back byte for byte when the release is taken out; the catalogue guard still accepts the catalogue
    against the golden one; the Korea page without the old login line; a live card gets the menu; the login window is
    in the plan; the menu as the server's pages make it now."""
    plan = json.loads(read(directory/'plan.json'))
    names = sorted(plan['files'])
    after = directory/'after'
    guard = load(ROOT/'catalog_design_guard.py', 'sitemenu1_preview_guard')
    text = lambda name: read(after/name).decode('utf-8')
    pages = [n for n in names if plan['files'][n]['page']]
    golden = text(GOLDEN)
    catalog = text('video/katalog.html') if 'video/katalog.html' in plan['files'] else read(ROOT/'video/katalog.html').decode('utf-8')
    cards = sorted(ROOT.glob('video/UA-[0-9][0-9][0-9][0-9].html'))
    card = current_page(read(cards[0]).decode('utf-8')) if cards else ''
    korea = [n for n in pages if n.endswith('korea.html')]
    menu = release('ua_site_menu')
    value = {'modules': [n for n in names if n.endswith('.py')], 'pages': pages,
             'pages_current': sum(current_page(text(n)) == text(n) for n in pages),
             'pages_with_menu_once': sum(rows_once(text(n)) for n in pages),
             'pages_revert_exact': sum(rewind_row(read(after/n), read(directory/'before'/n)) == read(directory/'before'/n)
                                       for n in pages),
             'golden_current': golden_page(golden) == golden and rows_once(golden) and MENU in golden,
             'golden_revert_exact': rewind_row(read(after/GOLDEN), read(directory/'before'/GOLDEN))
                                    == read(directory/'before'/GOLDEN),
             'catalog_menu': catalog.count(MENU) == 1,
             'catalog_guard_after': guard.shell_fingerprint(catalog) == guard.shell_fingerprint(golden),
             'catalog_audit_after': guard.shell_audit(catalog)['status'],
             'korea_login_line_gone': bool(korea) and all(KOREA_LOGIN[0] not in text(n) and text(n).count(MENU) == 1
                                                         for n in korea),
             'login_window': LOGIN_JS in plan['files'] and plan['files'][LOGIN_JS]['before'] is None
                             and b'[data-ua-login]' in read(after/LOGIN_JS),
             'card': cards[0].name if cards else None,
             'card_menu': bool(card) and card.count(MENU) == 1 and rows_once(card),
             'menu_state': menu.state(),
             'daily': daily_preview(after, menu)}
    state = value['menu_state']
    total = len(pages)
    if (value['pages_current'] != total or value['pages_with_menu_once'] != total
            or value['pages_revert_exact'] != total or not all(value[k] for k in (
                'golden_current', 'golden_revert_exact', 'catalog_menu', 'catalog_guard_after', 'korea_login_line_gone',
                'login_window', 'card_menu'))
            or value['catalog_audit_after'] != 'PASS'
            or not {'home', 'auctions', 'katalog', 'podbor', 'info'} <= set(state['items'])
            or not {'korea', 'japan', 'usa'} <= set(state['countries']) or state['cabinet'] is not True
            or value['modules'] != ['ua_brand_home.py', 'ua_seo_metadata.py', 'ua_site_menu.py', 'ua_site_menu_daily.py']
            or value['daily'].get('items') != state['items']):
        raise DeploymentError('SMOKE_RESULT:' + json.dumps(value)[:300])
    return value


def daily_preview(after, menu):
    """The candidate's daily check, read only: what it would record today (with the candidate's menu module) and the
    top-level pages it would ask the owner about."""
    sys.modules['ua_site_menu'] = menu
    module = load(after/'ua_site_menu_daily.py', 'sitemenu1_candidate_daily')
    return module.snapshot(ROOT)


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


def rows_once(text):
    """The page as the installed writers produce it: in a brand header the menu once and no old three-link nav, the
    menu style in the header block; a page without a brand header carries no menu."""
    menu = release('ua_site_menu')
    if menu._HEADER.search(text, max(text.find('<body'), 0)) is None:
        return MENU not in text
    return (text.count(MENU) == 1 and text.count(MENU_END) == 1 and OLD_NAV.search(text) is None
            and menu.CSS in text and KOREA_LOGIN[0] not in text)


def has_row(path):
    return path.is_file() and not path.is_symlink() and rows_once(read(path).decode('utf-8', 'replace'))


def rewind_row(value, before):
    """A page with this release taken out (rollback of a page another writer rewrote since the install): the menu
    removed; the header style block, the old three-link nav and the Korea login line back as the page had them."""
    brand = release('ua_brand_home')
    block = re.compile(re.escape(brand.MARK) + r'.*?' + re.escape(brand.END), re.S)
    text = release('ua_site_menu').remove(value.decode('utf-8'))
    old = before.decode('utf-8')
    previous, current = block.search(old), block.search(text)
    if current is not None:
        text = text[:current.start()] + (previous.group(0) if previous else '') + text[current.end():]
    nav = OLD_NAV.search(old)
    if nav is not None and OLD_NAV.search(text) is None:
        head = old[:nav.start()]
        at = text.find(head[-400:]) if len(head) >= 400 else -1
        if at < 0:
            raise DeploymentError('REWIND_NAV_ANCHOR')
        at += 400
        text = text[:at] + nav.group(0) + text[at:]
    hnav = brand.ua_header_nav  # the installed one ua_brand_home uses
    if hnav.START in text and hnav.START not in old:  # a page that had no buttons before (the cabinet)
        text = hnav.remove(text)
    if INFO_MAIL in text and INFO_MAIL not in old:  # the terms page without the email
        text = text.replace(INFO_MAIL, '', 1)
    if CABINET_BUTTON in text and CABINET_BUTTON not in old:  # the cabinet's login card back
        text = text.replace(CABINET_BUTTON, '', 1)
        for previous_text, new_text in CABINET_TEXTS:
            if previous_text in old:
                text = text.replace(new_text, previous_text, 1)
    start = old.find(KOREA_LOGIN[0])
    if start >= 0 and KOREA_LOGIN[0] not in text and text.count(KOREA_ANCHOR) == 1:
        line = old[start:old.index(KOREA_LOGIN[1], start) + len(KOREA_LOGIN[1])]
        at = text.index(KOREA_ANCHOR) + len(KOREA_ANCHOR)
        text = text[:at] + line + text[at:]
    return text.encode('utf-8')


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


def daily_start(api):
    """Today's menu state with the installed module (nothing to report on its first run), then the daily task."""
    for name in ('ua_site_menu', 'ua_site_menu_daily'):
        sys.modules.pop(name, None)
    module = load(ROOT/'ua_site_menu_daily.py', 'sitemenu1_installed_daily')
    value = module.run(ROOT)
    if value.get('status') != 'BASELINE':
        raise DeploymentError('MENU_DAILY_BASELINE:' + str(value.get('status')))
    return {'state': value['state'], 'job': api.ensure_menu_job()}


def daily_stop(api=None):
    """Rollback: the daily task and its state file go with the release."""
    if api is not None:
        api.remove_menu_job()
    path = ROOT/'ua_site_menu_state.json'
    if path.is_file() and not path.is_symlink():
        path.unlink()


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
            if MENU in text:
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
                    restore_all(directory,plan); daily_stop(api)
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
                        daily=daily_start(api)  # the menu's daily check: today's state, then the daily task
                        if protected_data(plan)!=before: raise DeploymentError('PROTECTED_DATA_CHANGED_DURING_INSTALL')
                        result={'status':'PASS','installed':True,'seo_refresh':refreshed,'daily':daily}
                    except BaseException:
                        restore_all(directory,plan);daily_stop(api);applied=False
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
                    with writer_exclusion(): restore_all(directory,plan); daily_stop(api)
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
    for name in [n for n in sys.modules if n.startswith(('ua_seo_', 'ua_card_lang')) or n in ('ua_indexnow', 'ua_google_sitemap', 'ua_photo_copies', 'ua_tg_script', 'ua_card_urls', 'ua_stage_images', 'ua_social_links', 'ua_chat_button', 'ua_autoria_badge', 'ua_autoria_text', 'ua_brand_home', 'ua_own_counter', 'ua_google_tag', 'ua_head_block', 'ua_layout_reserve', 'ua_lang_bar', 'ua_lcp_photo', 'ua_mobile_comfort', 'ua_home_blocks', 'ua_search_home', 'ua_own_strip', 'ua_site_menu', 'ua_korea_login', 'ua_logo_c', 'ua_header_nav')]:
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
