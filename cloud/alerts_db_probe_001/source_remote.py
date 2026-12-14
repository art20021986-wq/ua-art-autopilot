"""ALERTSDB probe (read-only): why do lot-alert notifications not reach groups/clients?

Runs once in a temporary always-on task on PythonAnywhere. Opens /home/Carix/auction_clients/alerts.db in SQLite
READ-ONLY mode (file:...?mode=ro) — never _connect(), so the schema is NOT created/migrated and nothing is written.
Reports ONLY aggregate counts and booleans. No phones, nicks, names, chat ids, titles or criteria text are ever
emitted. Nothing is sent or written. remote_write_count is always 0.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import resource
import sqlite3
import sys
import time

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
DB = HOME / 'auction_clients' / 'alerts.db'


def stamp(seconds):
    if seconds is None:
        return None
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _ro_connect(path):
    """Strictly read-only connection: no create, no migrate, no write."""
    connection = sqlite3.connect('file:%s?mode=ro' % path, uri=True, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def _one(connection, sql, *args):
    return connection.execute(sql, args).fetchone()[0]


def report():
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    value = {'status': 'PASS', 'now': stamp(time.time())}

    if not DB.is_file():
        value['alerts_db'] = {'present': False, 'path': str(DB)}
        value['status'] = 'FAIL'
        return value
    value['alerts_db'] = {'present': True, 'bytes': DB.stat().st_size, 'mtime': stamp(DB.stat().st_mtime)}

    connection = _ro_connect(DB)
    try:
        value['user_version'] = _one(connection, 'PRAGMA user_version')
        contacts = [dict(row) for row in connection.execute(
            'SELECT id, phone, nick, chat_id FROM contacts')]
        requests = [dict(row) for row in connection.execute(
            'SELECT id, contact_id, criteria, welcomed FROM requests')]
        posted = {}
        for row in connection.execute('SELECT request_id, lot_id FROM posted'):
            posted.setdefault(row['request_id'], set()).add(row['lot_id'])
    finally:
        connection.close()

    def is_purchase(contact):
        return not contact.get('phone') and not contact.get('nick')

    linked = [c for c in contacts if c['chat_id'] is not None]
    by_id = {c['id']: c for c in contacts}
    value['contacts'] = {
        'total': len(contacts),
        'client': sum(1 for c in contacts if not is_purchase(c)),
        'purchase': sum(1 for c in contacts if is_purchase(c)),
        'linked_total': len(linked),
        'linked_client': sum(1 for c in linked if not is_purchase(c)),
        'linked_purchase': sum(1 for c in linked if is_purchase(c)),
    }
    value['requests'] = {
        'total': len(requests),
        'welcomed': sum(1 for r in requests if r['welcomed']),
        'unwelcomed': sum(1 for r in requests if not r['welcomed']),
        'on_linked_contact': sum(1 for r in requests if (by_id.get(r['contact_id']) or {}).get('chat_id') is not None),
    }

    pending = {'error': None, 'lots_by_country': {},
               'linked_requests_checked': 0, 'linked_requests_with_pending': 0,
               'client_requests_with_pending': 0, 'purchase_requests_eligible': 0, 'pending_lots_total': 0}
    try:
        import ua_lot_alerts as alerts
        import ua_lot_sources as sources
        try:
            import ua_bid_chat as bids
        except Exception:
            bids = None
        lots = sources.lots()
        for lot in lots:
            country = lot.get('country')
            pending['lots_by_country'][country] = pending['lots_by_country'].get(country, 0) + 1
        for req in requests:
            contact = by_id.get(req['contact_id'])
            if not contact or contact['chat_id'] is None:
                continue
            pending['linked_requests_checked'] += 1
            try:
                rule = json.loads(req['criteria'])
            except Exception:
                continue
            seen = posted.get(req['id'], set())
            matching = [lot for lot in lots if alerts.matches(rule, lot)]
            unposted = [lot for lot in matching if lot['key'] not in seen]
            if unposted:
                pending['linked_requests_with_pending'] += 1
                pending['pending_lots_total'] += len(unposted)
                if not is_purchase(contact):
                    pending['client_requests_with_pending'] += 1
            if bids is not None and is_purchase(contact):
                if any(bids.eligible(rule, lot) and lot['key'] not in seen for lot in matching):
                    pending['purchase_requests_eligible'] += 1
    except Exception as error:
        pending['error'] = type(error).__name__ + ':' + str(error)[:160]
    value['pending'] = pending
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    import re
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
