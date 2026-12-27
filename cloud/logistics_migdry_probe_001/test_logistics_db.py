"""Tests for the LOGISTMIG migration dry-run — on a throwaway SQLite file, no network, no PA, live DB never touched."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

import source_remote


def _make_db(path, with_route_cols=False):
    connection = sqlite3.connect(path)
    extra = ", route_type TEXT NOT NULL DEFAULT '', europort TEXT NOT NULL DEFAULT ''" if with_route_cols else ''
    connection.executescript('''
CREATE TABLE orders (id INTEGER PRIMARY KEY, phone TEXT, car TEXT, vin TEXT, origin TEXT, dest TEXT,
  price INTEGER, route_no INTEGER, container_id INTEGER, accepted_at TEXT, ready_at TEXT, cancelled_at TEXT%s);
CREATE TABLE payments (id INTEGER PRIMARY KEY, order_id INTEGER, amount INTEGER, part TEXT, confirmed_at TEXT);
''' % extra)
    connection.execute("INSERT INTO orders (id, phone, car, vin, origin, dest, price) VALUES (1,'+1','BMW','V1','Поти','odesa',1700)")
    connection.execute("INSERT INTO orders (id, phone, car, vin, origin, dest, price) VALUES (2,'+2','Audi','V2','Батуми','kyiv',1700)")
    connection.executemany('INSERT INTO payments (order_id, amount, part, confirmed_at) VALUES (?,?,?,?)', [
        (1, 850, 'half', 't1'), (1, 850, 'second', 't2'), (2, 1700, 'full', 't3')])
    connection.commit()
    connection.close()


class DryRunTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.live = Path(self.tmp.name) / 'logistics.db'
        _make_db(str(self.live))
        self._orig = source_remote.LOGDB
        source_remote.LOGDB = self.live

    def tearDown(self):
        source_remote.LOGDB = self._orig
        self.tmp.cleanup()

    def test_migration_additive_idempotent_money_safe(self):
        value = source_remote.report()
        self.assertEqual(value['status'], 'PASS', value.get('checks'))
        c = value['checks']
        self.assertEqual(c['added_on_first_run'], ['europort', 'route_type'])
        self.assertTrue(c['added_on_second_run_is_empty'])
        self.assertTrue(c['route_type_present_after'])
        self.assertTrue(c['europort_present_after'])
        self.assertTrue(c['all_old_columns_kept'])
        self.assertTrue(c['orders_count_unchanged'])
        self.assertTrue(c['payments_count_unchanged'])
        self.assertTrue(c['total_paid_unchanged'])
        self.assertTrue(c['per_order_paid_unchanged'])
        self.assertTrue(c['set_route_write_ok'])
        self.assertEqual(value['total_paid_before'], value['total_paid_after'])
        self.assertEqual(value['total_paid_before'], 850 + 850 + 1700)
        self.assertEqual(value['mismatched_orders'], [])

    def test_live_db_is_never_written(self):
        before = self.live.read_bytes()
        source_remote.report()
        self.assertEqual(self.live.read_bytes(), before)  # the live file is byte-identical: only the copy was migrated

    def test_idempotent_when_columns_already_present(self):
        self.live.unlink()
        _make_db(str(self.live), with_route_cols=True)
        value = source_remote.report()
        self.assertEqual(value['status'], 'PASS', value.get('checks'))
        self.assertEqual(value['checks']['added_on_first_run'], [])  # nothing to add → still safe

    def test_missing_db_fails(self):
        source_remote.LOGDB = Path(self.tmp.name) / 'nope.db'
        value = source_remote.report()
        self.assertEqual(value['status'], 'FAIL')
        self.assertFalse(value['logistics_db']['present'])


if __name__ == '__main__':
    unittest.main()
