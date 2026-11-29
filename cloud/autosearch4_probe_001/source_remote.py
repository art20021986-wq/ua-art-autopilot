"""Read-only probe on the server for AUTOSEARCH-004 (owner 2026-11-29: clients in the manager cabinet, Telegram groups).

Reads only (SQLite opened read-only): how many site-manager logins exist (no names or phones — only whether a first
name is «Олег», blocked, created_at), how many records the cabinet base alerts.db holds per table, the hashes of the
installed files the next package edits, marker lines of lead_bot.py, and the shape of the Korea/Japan/USA lots.json
(keys, fuel words, date format). Nothing is written outside this run's own receipt.
"""
import argparse
from collections import Counter
from contextlib import closing
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import sqlite3

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
FILES = ('lead_bot.py', 'ua_auction_web.py', 'ua_auction_clients.py', 'ua_auction_clients_bot.py', 'ua_lot_alerts.py',
         'ua_lot_alerts_web.py', 'ua_lot_alerts_view.py', 'ua_lot_alerts_whatsapp.py', 'ua_site_managers.py',
         'ua_site_managers_bot.py', 'ua_site_managers_view.py', 'video/kabinet.html', 'video/korea.html',
         'video/japan.html', 'video/usa.html')
LEAD_MARKERS = ('# LEAD-FOLDERS-001: the lead desk', 'job_queue', 'run_polling', 'ua_lot_alerts', 'allowed_updates',
                'ApplicationBuilder')
PAGE_MARKERS = ('#lot-', 'lot-share.js', 'kl-card')
COUNTRIES = ('korea', 'japan', 'usa')
LONG_NUMBER = re.compile(r'(?<!\d)\+?\d[\d\s()-]{8,}\d(?!\d)')


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def readonly(path):
    return closing(sqlite3.connect('file:%s?mode=ro' % path, uri=True, timeout=10))


def tables(connection):
    names = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
    return {name: connection.execute('SELECT COUNT(*) FROM "%s"' % name).fetchone()[0] for name in names}


def managers():
    path = HOME / 'auction_clients/managers.db'
    if not path.is_file():
        return {'exists': False}
    with readonly(path) as connection:
        connection.row_factory = sqlite3.Row
        counts = tables(connection)
        rows = []
        for table in counts:
            columns = {row[1] for row in connection.execute('PRAGMA table_info("%s")' % table)}
            if {'phone', 'name', 'surname'} <= columns:
                for row in connection.execute('SELECT * FROM "%s"' % table):
                    row = dict(row)
                    rows.append({'first_name_is_oleg': (row.get('name') or '').strip().lower() in ('олег', 'oleg'),
                                 'blocked': row.get('blocked'), 'created_at': str(row.get('created_at', ''))[:19]})
    return {'exists': True, 'tables': counts, 'managers': rows}


def alerts():
    path = HOME / 'auction_clients/alerts.db'
    if not path.is_file():
        return {'exists': False}
    with readonly(path) as connection:
        value = {'exists': True, 'user_version': connection.execute('PRAGMA user_version').fetchone()[0],
                 'tables': tables(connection)}
        if 'contacts' in value['tables']:
            value['contacts_per_manager'] = sorted(row[0] for row in connection.execute(
                'SELECT COUNT(*) FROM contacts GROUP BY manager_phone'))
    return value


def folder():
    """File names and sizes in auction_clients (names only, no contents)."""
    base = HOME / 'auction_clients'
    return {p.name: p.stat().st_size for p in sorted(base.iterdir()) if p.is_file()} if base.is_dir() else {}


def files():
    value = {}
    for name in FILES:
        path = HOME / name
        if not path.is_file():
            value[name] = None
            continue
        data = path.read_bytes()
        text = data.decode('utf-8', 'replace')
        markers = LEAD_MARKERS if name == 'lead_bot.py' else PAGE_MARKERS if name.endswith('.html') else ()
        lines = text.splitlines()
        value[name] = {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data), 'mtime': stamp(path.stat().st_mtime),
                       'hits': {m: [n + 1 for n, line in enumerate(lines) if m in line][:20] for m in markers}}
    return value


def lots():
    value = {}
    for country in COUNTRIES:
        path = HOME / 'video' / country / 'lots.json'
        try:
            data = json.loads(path.read_bytes())
        except (OSError, ValueError) as error:
            value[country] = {'error': type(error).__name__}
            continue
        items = data.get('lots') or []
        keys = Counter(key for lot in items for key in lot)
        value[country] = {'generated_at': data.get('generated_at'), 'count': len(items), 'keys': dict(keys),
                          'fuel': dict(Counter(str(lot.get('fuel', ''))[:20] for lot in items).most_common(12)),
                          'color': dict(Counter(str(lot.get('color', ''))[:20] for lot in items).most_common(12)),
                          'auction_start': [str(lot.get('auction_start', ''))[:25] for lot in items[:3]],
                          'photo': [(lot.get('photos') or [''])[0][:80] for lot in items[:2]],
                          'id': [str(lot.get('id', ''))[:30] for lot in items[:3]]}
    return value


def report():
    value = {'status': 'PASS', 'now': stamp(datetime.datetime.now(datetime.timezone.utc).timestamp())}
    for key, call in (('managers', managers), ('alerts', alerts), ('folder', folder), ('files', files), ('lots', lots)):
        try:
            value[key] = call()
        except Exception as error:
            value[key] = {'error': type(error).__name__ + ':' + LONG_NUMBER.sub('[N]', str(error))[:160]}
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (120, 130))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + LONG_NUMBER.sub('[N]', str(error))[:160]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
