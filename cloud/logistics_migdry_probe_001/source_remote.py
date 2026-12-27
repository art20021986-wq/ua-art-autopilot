"""LOGISTMIG dry-run probe (read-only wrt live): prove the CRM route-editor DB migration (owner Вариант 2, step 2)
is additive, idempotent and money-preserving BEFORE it ever runs on the live DB.

It NEVER writes to /home/Carix/logistics/logistics.db. It copies that file to a throwaway temp path and does all work
on the COPY:
  • records, from the copy, the per-order sum of confirmed payments, the orders count and the payments count, and the
    current orders column list;
  • applies the exact migration (ALTER TABLE orders ADD COLUMN route_type / europort, each guarded by a column-presence
    check) and applies it a SECOND time to prove idempotency (no error, no duplicate column, no data change);
  • re-reads the per-order payment sums, counts and columns and checks: route_type + europort now exist, every order's
    paid total is byte-equal before vs after (клиентские деньги целы), orders/payments counts unchanged, and all other
    existing columns are still present;
  • exercises a set_route-equivalent UPDATE on one order on the copy (set route_type/origin/europort/dest, read back),
    proving the new columns are writable and that it does not touch the payments total.
The temp copy is deleted. The live DB and modules are never opened for write; remote_write_count is always 0. No car
model, VIN, phone, name or chat id is emitted — only ids, integer sums, counts and booleans.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import resource
import shutil
import sqlite3
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
LOGDB = HOME / 'logistics' / 'logistics.db'

# The exact migration the store patch will run (ADD COLUMN, constant default — additive & backward compatible).
NEW_COLUMNS = ('route_type', 'europort')
SAMPLE_ROUTE = {'route_type': 'Ro-Ro', 'origin': 'Поти', 'europort': 'Констанца', 'dest': 'odesa'}


def stamp(seconds):
    if seconds is None:
        return None
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _paid_by_order(connection):
    return {row[0]: row[1] for row in connection.execute(
        'SELECT o.id, COALESCE((SELECT SUM(amount) FROM payments WHERE order_id = o.id), 0) FROM orders o')}


def _columns(connection, table='orders'):
    return [row[1] for row in connection.execute('PRAGMA table_info(%s)' % table)]


def _migrate(connection):
    """Idempotent: add each new column only if absent. Returns the list actually added this call."""
    have = set(_columns(connection))
    added = []
    for col in NEW_COLUMNS:
        if col not in have:
            connection.execute("ALTER TABLE orders ADD COLUMN %s TEXT NOT NULL DEFAULT ''" % col)
            added.append(col)
    return added


def report():
    value = {'status': 'PASS', 'now': stamp(time.time())}
    if not LOGDB.is_file():
        value['logistics_db'] = {'present': False, 'path': str(LOGDB)}
        value['status'] = 'FAIL'
        return value
    value['logistics_db'] = {'present': True, 'bytes': LOGDB.stat().st_size, 'mtime': stamp(LOGDB.stat().st_mtime)}

    tmpdir = tempfile.mkdtemp(prefix='migdry-')
    copy = Path(tmpdir) / 'logistics_copy.db'
    try:
        shutil.copy2(str(LOGDB), str(copy))               # work only on the throwaway copy
        connection = sqlite3.connect(str(copy), timeout=30)
        try:
            cols_before = _columns(connection)
            paid_before = _paid_by_order(connection)
            orders_before = connection.execute('SELECT COUNT(*) FROM orders').fetchone()[0]
            payments_before = connection.execute('SELECT COUNT(*) FROM payments').fetchone()[0]
            total_paid_before = connection.execute('SELECT COALESCE(SUM(amount), 0) FROM payments').fetchone()[0]

            added_first = _migrate(connection)
            connection.commit()
            added_second = _migrate(connection)              # idempotency: must add nothing
            connection.commit()

            cols_after = _columns(connection)
            paid_after = _paid_by_order(connection)
            orders_after = connection.execute('SELECT COUNT(*) FROM orders').fetchone()[0]
            payments_after = connection.execute('SELECT COUNT(*) FROM payments').fetchone()[0]
            total_paid_after = connection.execute('SELECT COALESCE(SUM(amount), 0) FROM payments').fetchone()[0]

            # per-order money reconciliation
            mismatched = sorted(oid for oid in set(paid_before) | set(paid_after)
                                if paid_before.get(oid) != paid_after.get(oid))

            # set_route-equivalent write on one order (on the copy) — new columns writable, payments untouched
            route_ok = None
            sample_id = None
            if orders_after:
                sample_id = connection.execute('SELECT id FROM orders ORDER BY id LIMIT 1').fetchone()[0]
                before_sum = paid_after.get(sample_id)
                connection.execute(
                    'UPDATE orders SET route_type = ?, origin = ?, europort = ?, dest = ? WHERE id = ?',
                    (SAMPLE_ROUTE['route_type'], SAMPLE_ROUTE['origin'], SAMPLE_ROUTE['europort'],
                     SAMPLE_ROUTE['dest'], sample_id))
                connection.commit()
                back = dict(zip(('route_type', 'origin', 'europort', 'dest'), connection.execute(
                    'SELECT route_type, origin, europort, dest FROM orders WHERE id = ?', (sample_id,)).fetchone()))
                after_sum = connection.execute(
                    'SELECT COALESCE(SUM(amount), 0) FROM payments WHERE order_id = ?', (sample_id,)).fetchone()[0]
                route_ok = (back['route_type'] == SAMPLE_ROUTE['route_type'] and back['europort'] == SAMPLE_ROUTE['europort']
                            and before_sum == after_sum)
        finally:
            connection.close()
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    checks = {
        'added_on_first_run': sorted(added_first),
        'added_on_second_run_is_empty': added_second == [],
        'route_type_present_after': 'route_type' in cols_after,
        'europort_present_after': 'europort' in cols_after,
        'all_old_columns_kept': all(c in cols_after for c in cols_before),
        'orders_count_unchanged': orders_before == orders_after,
        'payments_count_unchanged': payments_before == payments_after,
        'total_paid_unchanged': total_paid_before == total_paid_after,
        'per_order_paid_unchanged': mismatched == [],
        'set_route_write_ok': route_ok,
    }
    value.update(
        orders_count=orders_after, payments_count=payments_after,
        total_paid_before=total_paid_before, total_paid_after=total_paid_after,
        columns_before=cols_before, columns_after=cols_after,
        mismatched_orders=mismatched, sample_order_id=sample_id, checks=checks,
    )
    must_pass = ['added_on_second_run_is_empty', 'route_type_present_after', 'europort_present_after',
                 'all_old_columns_kept', 'orders_count_unchanged', 'payments_count_unchanged',
                 'total_paid_unchanged', 'per_order_paid_unchanged']
    if orders_after:
        must_pass.append('set_route_write_ok')
    if not all(checks[k] for k in must_pass):
        value['status'] = 'FAIL'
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
