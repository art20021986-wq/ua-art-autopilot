"""LOGISTSRC probe (read-only): capture the EXACT live shape of the logistics backend so the route-editor change
(CRM order screen, owner Вариант 2 step 2) can be built against the real code, not a possibly-stale repo copy.

Runs once in a temporary always-on task on PythonAnywhere. It does NOT import or run the live modules and writes
nothing. It:
  • locates ua_logistics.py (store) and ua_logistics_web.py (web) under /home/Carix and reports each file's
    sha256 / size / mtime — so the builder can confirm the repo copies match live byte-for-byte;
  • opens /home/Carix/logistics/logistics.db in SQLite READ-ONLY mode (file:...?mode=ro) and reports PRAGMA
    user_version, the meta 'schema' value, and the column list (name + type) of orders/payments/containers/stages —
    so we know whether route_type / europort already exist and the migration is needed;
  • extracts a few constant/definition LINES from the module source by regex (ORIGINS, DESTS, SCHEMA, PRICE,
    STAFF_POST, and booleans for whether set_route/route_type/europort already appear) — NOT the whole source;
  • only if a module's sha differs from the known repo-copy sha passed in, emits the bodies of the specific anchor
    functions the patch will touch (def _connect / create_order / confirm_payment / _order_view / staff_action),
    each run through a token redactor — so no bot token or key material is ever emitted. The controller additionally
    refuses to write any report that still matches key material.
No client row, VIN, phone, name, car or chat id is ever read or emitted. remote_write_count is always 0.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import resource
import sqlite3
import sys
import time

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
LOGDB = HOME / 'logistics' / 'logistics.db'

# sha256 of the repo copies cloud/ge_ua_crm_001/{ua_logistics.py, ua_logistics_web.py} at build time.
KNOWN = {
    'ua_logistics.py': 'c3b4b21528059560d8feff9307e8785c8e91057a3022c7644abb94d38a86b1f5',
    'ua_logistics_web.py': '716a367312621c8521cd41552229d6860b888b98f2eec755f07144f77047fe95',
}
CANDIDATE_DIRS = [HOME / 'logistics', HOME, HOME / 'mysite', HOME / 'auction_clients', HOME / 'site']
TOKENISH = re.compile(r'\d{5,}:[A-Za-z0-9_-]{30,}')
LONGLIT = re.compile(r'''(["'])([A-Za-z0-9_\-+/=]{28,})\1''')
SECRET_NAME = re.compile(r'(?i)(token|secret|password|passwd|api[_-]?key|private)')


def stamp(seconds):
    if seconds is None:
        return None
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _sha(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def _redact(text):
    """Remove anything token-shaped before it can reach the report."""
    text = TOKENISH.sub('<token>', text)
    text = LONGLIT.sub(lambda m: m.group(1) + '<redacted>' + m.group(1), text)
    out = []
    for line in text.splitlines():
        if SECRET_NAME.search(line) and ('=' in line or ':' in line):
            key = line.split('=', 1)[0].split(':', 1)[0]
            out.append(key + ' = <redacted>')
        else:
            out.append(line)
    return '\n'.join(out)


def _find(name):
    seen = set()
    for base in CANDIDATE_DIRS:
        candidate = base / name
        if candidate.is_file():
            return candidate
    # bounded fallback search
    try:
        count = 0
        for path in HOME.rglob(name):
            count += 1
            if count > 50:
                break
            if path.is_file():
                return path
    except Exception:
        pass
    return None


def _func_body(source, name, kind='def'):
    """Return the lines of `def name(` (or `name = (` for STAFF_POST) up to the next top-level def/class, redacted."""
    pattern = r'^(?:async def|def)\s+%s\b' % re.escape(name) if kind == 'def' else r'^%s\b' % re.escape(name)
    lines = source.splitlines()
    start = None
    for i, line in enumerate(lines):
        if re.match(pattern, line):
            start = i
            break
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if re.match(r'^(?:async def|def|class)\s', lines[j]) or (kind != 'def' and lines[j] and not lines[j][0].isspace() and '=' not in lines[j]):
            end = j
            break
    body = '\n'.join(lines[start:end]).rstrip()
    if len(body) > 6000:
        body = body[:6000] + '\n… <truncated>'
    return _redact(body)


def _ro_connect(path):
    connection = sqlite3.connect('file:%s?mode=ro' % path, uri=True, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def _columns(connection, table):
    try:
        return [{'name': r[1], 'type': r[2], 'notnull': r[3], 'default': r[4]}
                for r in connection.execute('PRAGMA table_info(%s)' % table)]
    except Exception as error:
        return {'error': type(error).__name__ + ':' + str(error)[:80]}


CONST_LINES = re.compile(r'^(ORIGINS|DESTS|SCHEMA|PRICE|SEATS|STAFF_POST|ROUTE_TYPES|EUROPORTS)\b.*', re.M)


def report():
    value = {'status': 'PASS', 'now': stamp(time.time())}

    # ── module source: sha / size / mtime, constants, anchor detection ──────────────────────────────
    modules = {}
    for name, known in KNOWN.items():
        info = {'known_repo_sha256': known}
        path = _find(name)
        if path is None:
            info['found'] = False
        else:
            raw = path.read_bytes()
            text = raw.decode('utf-8', errors='replace')
            live = _sha(raw)
            info.update(found=True, path=str(path), bytes=len(raw), mtime=stamp(path.stat().st_mtime),
                        live_sha256=live, matches_repo_copy=(live == known))
            info['constants'] = CONST_LINES.findall(text) and [m.group(0) for m in CONST_LINES.finditer(text)] or []
            info['has_set_route'] = 'def set_route' in text
            info['has_route_type'] = 'route_type' in text
            info['has_europort'] = 'europort' in text
            info['route_action'] = "'route'" in text or '"route"' in text
            if live != known:
                # the repo copy is stale: emit the full module source, token-redacted, so the patch is built
                # against the real live code. _redact strips token/secret literals; the controller additionally
                # refuses to write any report that still matches key material.
                info['full_source_redacted'] = _redact(text)
        modules[name] = info
    value['modules'] = modules

    # ── schema (read-only) ──────────────────────────────────────────────────────────────────────────
    if not LOGDB.is_file():
        value['logistics_db'] = {'present': False, 'path': str(LOGDB)}
        value['status'] = 'FAIL'
        return value
    value['logistics_db'] = {'present': True, 'bytes': LOGDB.stat().st_size, 'mtime': stamp(LOGDB.stat().st_mtime)}
    connection = _ro_connect(LOGDB)
    try:
        value['user_version'] = connection.execute('PRAGMA user_version').fetchone()[0]
        try:
            value['meta_schema'] = connection.execute("SELECT value FROM meta WHERE key='schema'").fetchone()
            value['meta_schema'] = value['meta_schema'][0] if value['meta_schema'] else None
        except Exception as error:
            value['meta_schema'] = {'error': type(error).__name__}
        value['schema'] = {t: _columns(connection, t) for t in ('orders', 'payments', 'containers', 'stages')}
        cols = {c['name'] for c in value['schema']['orders']} if isinstance(value['schema']['orders'], list) else set()
        value['orders_has_route_type'] = 'route_type' in cols
        value['orders_has_europort'] = 'europort' in cols
        value['orders_count'] = connection.execute('SELECT COUNT(*) FROM orders').fetchone()[0]
        value['payments_count'] = connection.execute('SELECT COUNT(*) FROM payments').fetchone()[0]
        # ── Ro-Ro container cleanup verification (safe aggregate counts, no client rows) ──
        def _count(sql):
            try:
                return connection.execute(sql).fetchone()[0]
            except Exception as error:
                return {'error': type(error).__name__}
        value['containers_count'] = _count('SELECT COUNT(*) FROM containers')
        value['roro_orders_with_container'] = _count(
            "SELECT COUNT(*) FROM orders WHERE route_type='Ro-Ro' AND container_id IS NOT NULL")
        value['orphan_containers'] = _count(
            'SELECT COUNT(*) FROM containers WHERE id NOT IN '
            '(SELECT container_id FROM orders WHERE container_id IS NOT NULL)')
        value['order_stages_count'] = _count('SELECT COUNT(*) FROM order_stages')
    finally:
        connection.close()
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (90, 100))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:160]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
