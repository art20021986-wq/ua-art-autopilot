"""TEST-IVAN-PROBE on the server (owner 2026-11-29: «удали тестовый, Иван»). Read-only (SQLite mode=ro): the records whose
name looks like the test client — in the auction clients, the site managers and the cabinet clients — with what hangs
on them. A phone is reported only as a short hash (enough to name the record in the delete package)."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import sqlite3

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
NAME = re.compile(r'(?i)ив[аa]н|іван|тест|test')


def ro(path):
    return closing(sqlite3.connect('file:%s?mode=ro' % path, uri=True, timeout=10))


def short(phone):
    return hashlib.sha256(str(phone or '').encode()).hexdigest()[:12]


def people(path, table, fields):
    if not path.is_file():
        return {'exists': False}
    with ro(path) as connection:
        connection.row_factory = sqlite3.Row
        rows = [dict(r) for r in connection.execute('SELECT * FROM "%s"' % table)]
        extra = {}
        if table == 'contacts':
            for r in rows:
                extra[r['id']] = {'requests': connection.execute('SELECT COUNT(*) FROM requests WHERE contact_id = ?',
                                                                 (r['id'],)).fetchone()[0], 'group': bool(r.get('chat_id'))}
    found = []
    for r in rows:
        name = ' '.join(str(r.get(f) or '') for f in fields)
        if NAME.search(name):
            found.append({'name': name.strip()[:60], 'phone': short(r.get('phone')), 'id': r.get('id'),
                          'created_at': str(r.get('created_at') or '')[:19], **extra.get(r.get('id'), {})})
    return {'exists': True, 'total': len(rows), 'found': found}


def bids(phones):
    path = HOME / 'auction_clients/bids.db'
    if not path.is_file():
        return {}
    with ro(path) as connection:
        tables = [r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        result = {}
        for table in tables:
            columns = [r[1] for r in connection.execute('PRAGMA table_info("%s")' % table)]
            if 'phone' in columns:
                for (phone,) in connection.execute('SELECT phone FROM "%s"' % table):
                    if short(phone) in phones:
                        result[short(phone)] = result.get(short(phone), 0) + 1
        return result


def report():
    value = {'status': 'PASS',
             'auction_clients': people(HOME / 'auction_clients/clients.db', 'clients', ('surname', 'name')),
             'site_managers': people(HOME / 'auction_clients/managers.db', 'clients', ('surname', 'name')),
             'cabinet_clients': people(HOME / 'auction_clients/alerts.db', 'contacts', ('name', 'nick'))}
    phones = {f['phone'] for v in value.values() if isinstance(v, dict) for f in v.get('found', [])}
    try:
        value['bids'] = bids(phones)
    except Exception as error:
        value['bids'] = {'error': type(error).__name__}
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (60, 70))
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
