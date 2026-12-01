"""Read-only probe for REFERRAL-001: where orders/contracts, their dates and the client phone live in the CRM.

Opens crm.db and the other SQLite files directly under /home/Carix and one level below (not backups, not the autopilot
inbox) read-only (mode=ro), and reports only their structure: table names, column names and declared types, row counts.
No row value is read out. Nothing is written outside this run's own receipt.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import resource
import sqlite3
import time

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
SKIP = {'backups', 'backup', 'autopilot_inbox', 'node_modules', 'staroe', '__pycache__', 'opt', 'foto', 'archive',
        'sandbox', 'video', 'site', '.virtualenvs', 'vendor'}
MAX_FILES = 40
MAX_BYTES = 2 * 1024 ** 3


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def databases(home=None):
    home = Path(home or HOME)
    found = []
    for pattern in ('*.db', '*.sqlite3', '*/*.db', '*/*.sqlite3'):
        for path in sorted(home.glob(pattern)):
            parts = path.relative_to(home).parts
            if any(p in SKIP or p.startswith('.') for p in parts[:-1]) or not path.is_file() or path.is_symlink():
                continue
            if path.stat().st_size <= MAX_BYTES:
                found.append(path)
    return found[:MAX_FILES]


def structure(path):
    connection = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=5)
    try:
        tables = {}
        for (name,) in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"):
            if not re.fullmatch(r'[A-Za-z0-9_]+', name):
                continue
            columns = [[row[1], row[2]] for row in connection.execute('PRAGMA table_info("%s")' % name)]
            count = connection.execute('SELECT COUNT(*) FROM "%s"' % name).fetchone()[0]
            tables[name] = {'columns': columns, 'rows': count}
        return tables
    finally:
        connection.close()


def report(home=None):
    home = Path(home or HOME)
    value = {'status': 'PASS', 'now': stamp(time.time()), 'databases': {}}
    for path in databases(home):
        name = str(path.relative_to(home))
        try:
            value['databases'][name] = {'bytes': path.stat().st_size, 'mtime': stamp(path.stat().st_mtime),
                                        'tables': structure(path)}
        except Exception as error:
            value['databases'][name] = {'error': type(error).__name__}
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
        value = {'status': 'FAIL', 'error': type(error).__name__}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
