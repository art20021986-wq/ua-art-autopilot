"""LOGISTDB probe (read-only): did the logistics greeting/notification reach the car's group?

Runs once in a temporary always-on task on PythonAnywhere. Opens /home/Carix/logistics/logistics.db AND
/home/Carix/auction_clients/alerts.db in SQLite READ-ONLY mode (file:...?mode=ro — never the live modules, so no
schema is created/migrated and nothing is written). Reports ONLY ids/route numbers/timestamps/booleans and masked
chat tails — NEVER car model, VIN, phone, client name or full chat id. Answers: which orders exist, their state
(on route / accepted / ready / cancelled), whether the 'accepted' greeting notification was recorded in `feed`, and
whether the contact has a logistics_group / chat_id bound (so where the notification would route). Nothing is sent or
written; remote_write_count is always 0.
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
ALERTSDB = HOME / 'auction_clients' / 'alerts.db'


def stamp(seconds):
    if seconds is None:
        return None
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _ro_connect(path):
    """Strictly read-only connection: no create, no migrate, no write."""
    connection = sqlite3.connect('file:%s?mode=ro' % path, uri=True, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def _mask(value):
    if value is None:
        return None
    text = str(value)
    return '\u2026' + text[-4:] if len(text) >= 4 else '\u2026'


WEB_LOGS = [Path('/var/log/www.uaart.com.ua.access.log'), Path('/var/log/uaart.com.ua.access.log'),
            Path('/var/log/uaart.pythonanywhere.com.access.log')]
_LINE = re.compile(r'"(?P<method>[A-Z]+)\s+(?P<path>\S+)\s+HTTP[^"]*"\s+(?P<status>\d{3})')
_TIME = re.compile(r'\[([^\]]+)\]')


def web_log():
    """Read-only scan of the PA web access log for today's POSTs to the logistics API. PII-safe:
    emits only time / method / path (query stripped) / status — never IP, user-agent, referer or body."""
    out = {'checked': []}
    today = datetime.datetime.now(datetime.timezone.utc).strftime('%d/%b/%Y')
    seen = set()
    for path in WEB_LOGS:
        if str(path) in seen:
            continue
        seen.add(str(path))
        info = {'path': str(path), 'present': path.is_file()}
        if path.is_file():
            order_hits, by_key, scanned = [], {}, 0
            try:
                with path.open('r', errors='replace') as handle:
                    for line in handle:
                        scanned += 1
                        if scanned > 3000000:
                            info['truncated'] = True
                            break
                        if '/api/logistics/' not in line:
                            continue
                        match = _LINE.search(line)
                        if not match:
                            continue
                        endpoint = match.group('path').split('?')[0]
                        status = match.group('status')
                        tmatch = _TIME.search(line)
                        tstr = tmatch.group(1) if tmatch else ''
                        is_today = today in tstr
                        key = '%s %s %s%s' % (match.group('method'), endpoint, status, '' if is_today else ' (<today)')
                        by_key[key] = by_key.get(key, 0) + 1
                        if endpoint.rstrip('/').endswith('/api/logistics/order') and is_today and len(order_hits) < 50:
                            order_hits.append({'t': tstr, 'method': match.group('method'), 'status': status})
            except Exception as error:
                info['error'] = type(error).__name__ + ':' + str(error)[:100]
            info['today'] = today
            info['order_endpoint_today'] = order_hits
            info['logistics_by_key'] = by_key
        out['checked'].append(info)
    return out


def _by_kind(rows):
    out = {}
    for row in rows:
        out[row['kind']] = out.get(row['kind'], 0) + 1
    return out


def report():
    value = {'status': 'PASS', 'now': stamp(time.time())}

    if not LOGDB.is_file():
        value['logistics_db'] = {'present': False, 'path': str(LOGDB)}
        value['status'] = 'FAIL'
        return value
    value['logistics_db'] = {'present': True, 'bytes': LOGDB.stat().st_size, 'mtime': stamp(LOGDB.stat().st_mtime)}

    connection = _ro_connect(LOGDB)
    try:
        value['user_version'] = connection.execute('PRAGMA user_version').fetchone()[0]
        orders = [dict(row) for row in connection.execute(
            'SELECT id, phone, route_no, origin, dest, created_at, accepted_at, ready_at, cancelled_at, container_id '
            'FROM orders ORDER BY id')]
        feed = [dict(row) for row in connection.execute(
            'SELECT order_id, phone, kind, at FROM feed ORDER BY id')]
    finally:
        connection.close()

    feed_by_order = {}
    for row in feed:
        feed_by_order.setdefault(row['order_id'], []).append((row['kind'], row['at']))

    contacts_by_phone = {}
    alerts_info = {'present': False}
    if ALERTSDB.is_file():
        alerts = _ro_connect(ALERTSDB)
        try:
            columns = [row[1] for row in alerts.execute('PRAGMA table_info(contacts)')]
            has_logistics_group = 'logistics_group' in columns
            select = 'SELECT phone, chat_id' + (', logistics_group' if has_logistics_group else '') + ' FROM contacts'
            for row in alerts.execute(select):
                record = dict(row)
                contacts_by_phone[record.get('phone')] = record
            alerts_info = {'present': True, 'has_logistics_group_column': has_logistics_group,
                           'contacts_total': len(contacts_by_phone),
                           'with_logistics_group': sum(1 for c in contacts_by_phone.values() if c.get('logistics_group')),
                           'with_chat_id': sum(1 for c in contacts_by_phone.values() if c.get('chat_id'))}
        finally:
            alerts.close()
    value['alerts_db'] = alerts_info

    active = [o for o in orders if not o['cancelled_at']]
    value['orders'] = {
        'total': len(orders),
        'active': len(active),
        'on_route': sum(1 for o in active if o['route_no'] is not None),
        'accepted': sum(1 for o in active if o['accepted_at']),
        'ready': sum(1 for o in active if o['ready_at']),
        'cancelled': sum(1 for o in orders if o['cancelled_at']),
    }

    recent = []
    for order in orders[-12:]:
        contact = contacts_by_phone.get(order['phone'])
        kinds = feed_by_order.get(order['id'], [])
        recent.append({
            'id': order['id'],
            'route_no': order['route_no'],
            'origin': order['origin'],
            'dest': order['dest'],
            'created_at': order['created_at'],
            'accepted_at': order['accepted_at'],
            'ready': bool(order['ready_at']),
            'cancelled': bool(order['cancelled_at']),
            'has_container': order['container_id'] is not None,
            'notify_count': len(kinds),
            'notify_kinds': sorted({k for k, _ in kinds}),
            'accepted_notified': any(k == 'accepted' for k, _ in kinds),
            'last_notify_at': max((a for _, a in kinds), default=None),
            'contact_known': contact is not None,
            'contact_has_chat_id': bool(contact and contact.get('chat_id')),
            'contact_chat_tail': _mask(contact.get('chat_id')) if contact else None,
            'contact_has_logistics_group': bool(contact and contact.get('logistics_group')),
            'contact_logistics_group_tail': _mask(contact.get('logistics_group')) if contact and contact.get('logistics_group') else None,
        })
    value['recent_orders'] = recent
    value['feed'] = {'total': len(feed), 'by_kind': _by_kind(feed),
                     'last_at': max((f['at'] for f in feed), default=None)}
    try:
        value['web_log'] = web_log()
    except Exception as error:
        value['web_log'] = {'error': type(error).__name__ + ':' + str(error)[:120]}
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
