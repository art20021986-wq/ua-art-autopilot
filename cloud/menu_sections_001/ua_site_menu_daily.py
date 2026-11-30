"""The site menu's daily check (SITE-MENU-001; owner 2026-11-29: «раз в день делал осмотр сайта и подстраивал своё
меню»; 2026-11-30: «структура сайта полностью соответствовала меню, и ты это делал автоматически»).

Run once a day by a PythonAnywhere scheduled task (python3.10 /home/Carix/ua_site_menu_daily.py):
1. What the menu shows now (ua_site_menu.state(): items and countries whose pages exist) against yesterday's
   (ua_site_menu_state.json).
2. Changed: the menu block is written again into every page that carries it (video/**/*.html and the golden catalogue,
   so the catalogue guard keeps matching), under the page writers' locks; only the block changes on a page.
3. A top-level page under video/ that is neither a menu section nor a known page appeared: it is not added by itself
   (the owner approves a new section's place and name) — the CRM bot asks.
4. Something changed or a new page appeared: the CRM bot tells the owner, the admins and the managers (one message);
   nothing changed: silence. The first run only records the state.
"""
from contextlib import closing, contextmanager
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import time
import urllib.parse
import urllib.request

ROOT = Path('/home/Carix')
STATE = 'ua_site_menu_state.json'
GOLDEN = 'catalog_design_golden.html'
TOKEN = 'team_token.txt'
# Top-level pages that are not menu sections on purpose: cards, their diagnostics and share copies (UA-0001-00cf71c0),
# the cabinet, privacy, the Google site check, service reports and test pages (seen by the preview 2026-11-30).
KNOWN = re.compile(r'^(?:UA-\d{4}(?:-diag|-[0-9a-f]{8})?|privacy|kabinet|404|google[0-9a-f]+|otchet_[\w-]+|proba[\w-]*'
                   r'|proverka|izmeritel)\.html$')
NAMES = {'home': 'Головна', 'auctions': 'Аукціони онлайн', 'katalog': 'Автомобілі в наявності',
         'podbor': 'Замовити авто', 'info': 'Умови купівлі та доставки', 'cabinet': 'Особистий кабінет',
         'fin': 'Кредит і лізинг', 'how': '5 кроків до вашого авто', 'rev': 'Відгуки та історія продажів'}


def menu_module(root):
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    import ua_site_menu
    return ua_site_menu


def top_pages(root):
    return sorted(p.name for p in (Path(root)/'video').glob('*.html') if p.is_file() and not p.is_symlink())


def snapshot(root):
    menu = menu_module(root)
    video = str(Path(root)/'video')
    state = menu.state(video)
    sections = {href.rsplit('/', 1)[-1] for _, href, *_ in menu.ITEMS if href}
    sections |= {slug + '.html' for slug, *_ in menu.COUNTRIES}
    state['other_pages'] = [n for n in top_pages(root) if n not in sections and not KNOWN.match(n)]
    return state


def changes(old, new):
    """Owner-readable lines: what the menu gained / lost, which new pages wait for a decision."""
    menu = sys.modules.get('ua_site_menu') or menu_module(ROOT)
    country = {slug: uk for slug, uk, *_ in menu.COUNTRIES}
    lines = []
    section = {kind: '%d %s' % (number, uk) for kind, number, uk, *_ in getattr(menu, 'SECTIONS', {}).values()}
    labels = (('items', lambda k: NAMES.get(k, k)), ('countries', lambda k: 'Аукціони онлайн → ' + country.get(k, k)),
              ('sections', lambda k: 'Розділ головної → ' + section.get(k, k)))
    for key, label in labels:
        added = [label(k) for k in new.get(key, []) if k not in old.get(key, [])]
        gone = [label(k) for k in old.get(key, []) if k not in new.get(key, [])]
        lines += ['➕ ' + x for x in added] + ['➖ ' + x for x in gone]
    if new['cabinet'] != old.get('cabinet', new['cabinet']):
        lines.append(('➕ ' if new['cabinet'] else '➖ ') + NAMES['cabinet'])
    fresh = [n for n in new['other_pages'] if n not in old.get('other_pages', [])]
    return lines, fresh


def atomic(path, value, mode):
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix='.sitemenu-daily-')
    try:
        with os.fdopen(descriptor, 'wb') as handle:
            handle.write(value)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(name, mode)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


@contextmanager
def writer_locks(root):
    """The page writers' locks (as the installers take them): the public sync lock, the publication fence and the CRM
    database write lock."""
    lock = open(Path(root)/'.crm_public_sync_worker.lock', 'a+')
    deadline = time.monotonic() + 60
    try:
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise RuntimeError('WRITERS_BUSY')
                time.sleep(.2)
        spec = importlib.util.spec_from_file_location('sitemenu_daily_fence', Path(root)/'publication_fence.py')
        fence = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fence)
        with fence.publication_fence(timeout=60):
            with closing(sqlite3.connect((Path(root)/'crm.db').as_uri() + '?mode=rw', uri=True, timeout=10)) as db:
                db.execute('BEGIN IMMEDIATE')
                try:
                    yield
                finally:
                    db.rollback()
    finally:
        lock.close()


def refresh(root):
    """The menu block written again into every page that carries it (only the block changes). -> pages rewritten."""
    menu = menu_module(root)
    video = str(Path(root)/'video')
    paths = [p for p in (Path(root)/'video').rglob('*.html') if p.is_file() and not p.is_symlink()]
    golden = Path(root)/GOLDEN
    if golden.is_file() and not golden.is_symlink():
        paths.append(golden)
    written = 0
    for path in sorted(paths):
        raw = path.read_bytes()
        if menu.START.encode() not in raw:
            continue
        html = raw.decode('utf-8')
        new = menu.apply(html, video)
        if menu.remove(new) != menu.remove(html):
            raise RuntimeError('REFRESH_OUTSIDE_BLOCK:' + path.name)  # never: apply only replaces its block
        if new != html:
            atomic(path, new.encode('utf-8'), path.stat().st_mode & 0o777)
            written += 1
    return written


def staff(root):
    """The CRM owner, admins and managers (managers see what the owner sees: owner's rule 2026-11-12)."""
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    import db
    ids = []
    for role in (db.ROLE_OWNER, db.ROLE_ADMIN, db.ROLE_MANAGER):
        ids += [int(i) for i in db.staff_ids_by_role(role) if int(i) not in ids]
    return ids


def post(token, chat, message):
    data = urllib.parse.urlencode({'chat_id': chat, 'text': message}).encode('utf-8')
    url = 'https://api.telegram.org/bot%s/sendMessage' % urllib.parse.quote(token, safe=':')
    with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=15) as response:
        response.read()


def message(lines, fresh, written):
    text = ['🧭 Меню сайта обновлено (ежедневная проверка):'] + lines if lines else ['🧭 Меню сайта: проверка']
    if lines:
        text.append('Страниц обновлено: %d' % written)
    if fresh:
        text.append('На сайте новая страница (в меню сама не добавляется — скажите, добавить ли и как назвать):')
        text += ['• https://www.uaart.com.ua/video/' + n for n in fresh]
    return '\n'.join(text)


def run(root=ROOT, deliver=post, people=staff):
    root = Path(root)
    path = root/STATE
    new = snapshot(root)
    try:
        old = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        old = None
    if old is None:  # the first run: only the state
        atomic(path, json.dumps(new, ensure_ascii=False, sort_keys=True).encode('utf-8'), 0o600)
        return {'status': 'BASELINE', 'state': new}
    lines, fresh = changes(old, new)
    written = 0
    if lines:
        with writer_locks(root):
            written = refresh(root)
    told = 0
    if lines or fresh:
        secret = (root/TOKEN).read_text(encoding='utf-8').strip()
        for chat in people(root):
            try:
                deliver(secret, chat, message(lines, fresh, written))
                told += 1
            except Exception as error:  # one person unreachable: the others still get it
                print('site menu report not sent: %s' % type(error).__name__, file=sys.stderr)
    atomic(path, json.dumps(new, ensure_ascii=False, sort_keys=True).encode('utf-8'), 0o600)
    return {'status': 'CHANGED' if lines else 'NEW_PAGES' if fresh else 'SAME', 'changes': lines, 'new_pages': fresh,
            'pages_written': written, 'told': told}


if __name__ == '__main__':
    print(json.dumps(run(), ensure_ascii=False, sort_keys=True))
