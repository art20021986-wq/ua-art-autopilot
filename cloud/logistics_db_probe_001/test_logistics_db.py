"""Tests for the LOGISTDB read-only probe report() — on throwaway SQLite files, no network, no PA."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

import source_remote


def _make_logistics(path):
    connection = sqlite3.connect(path)
    connection.executescript('''
CREATE TABLE orders (id INTEGER PRIMARY KEY, phone TEXT, route_no INTEGER, origin TEXT, dest TEXT,
  created_at TEXT, accepted_at TEXT, ready_at TEXT, cancelled_at TEXT, container_id INTEGER);
CREATE TABLE feed (id INTEGER PRIMARY KEY, order_id INTEGER, phone TEXT, kind TEXT, at TEXT, seen INTEGER DEFAULT 0);
''')
    connection.executemany('INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?,?)', [
        (1, '+100', 7, 'Батумі', 'Одеса', '2026-12-20T10:00:00Z', '2026-12-21T09:00:00Z', None, None, 5),
        (2, '+200', 8, 'Поті', 'Київ', '2026-12-24T12:00:00Z', None, None, None, None),
        (3, '+300', None, 'Батумі', 'Одеса', '2026-12-25T08:00:00Z', None, None, '2026-12-25T09:00:00Z', None),
    ])
    connection.executemany('INSERT INTO feed (order_id, phone, kind, at) VALUES (?,?,?,?)', [
        (1, '+100', 'accepted', '2026-12-21T09:00:05Z'),
        (1, '+100', 'stage', '2026-12-22T10:00:00Z'),
    ])
    connection.commit()
    connection.close()


def _make_alerts(path):
    connection = sqlite3.connect(path)
    connection.execute('CREATE TABLE contacts (id INTEGER PRIMARY KEY, phone TEXT, chat_id INTEGER, logistics_group INTEGER)')
    connection.executemany('INSERT INTO contacts (phone, chat_id, logistics_group) VALUES (?,?,?)', [
        ('+100', -5576041631, -1002228538),
        ('+200', -5576043874, None),
    ])
    connection.commit()
    connection.close()


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.log = base / 'logistics.db'
        self.alerts = base / 'alerts.db'
        _make_logistics(str(self.log))
        _make_alerts(str(self.alerts))
        self._orig = (source_remote.LOGDB, source_remote.ALERTSDB)
        source_remote.LOGDB = self.log
        source_remote.ALERTSDB = self.alerts

    def tearDown(self):
        source_remote.LOGDB, source_remote.ALERTSDB = self._orig
        self.tmp.cleanup()

    def test_counts(self):
        value = source_remote.report()
        self.assertEqual(value['status'], 'PASS')
        self.assertEqual(value['orders']['total'], 3)
        self.assertEqual(value['orders']['active'], 2)
        self.assertEqual(value['orders']['on_route'], 2)
        self.assertEqual(value['orders']['accepted'], 1)
        self.assertEqual(value['orders']['cancelled'], 1)
        self.assertEqual(value['feed']['total'], 2)
        self.assertEqual(value['feed']['by_kind'], {'accepted': 1, 'stage': 1})

    def test_recent_and_binding(self):
        value = source_remote.report()
        by_id = {o['id']: o for o in value['recent_orders']}
        self.assertTrue(by_id[1]['accepted_notified'])
        self.assertEqual(by_id[1]['notify_count'], 2)
        self.assertTrue(by_id[1]['contact_has_logistics_group'])
        self.assertEqual(by_id[1]['contact_logistics_group_tail'], '\u20268538')
        self.assertFalse(by_id[2]['accepted_notified'])
        self.assertFalse(by_id[2]['contact_has_logistics_group'])
        self.assertTrue(by_id[2]['contact_has_chat_id'])

    def test_no_pii_fields(self):
        value = source_remote.report()
        for order in value['recent_orders']:
            self.assertNotIn('phone', order)
            self.assertNotIn('vin', order)
            self.assertNotIn('car', order)
            self.assertNotIn('name', order)

    def test_missing_db_fails(self):
        source_remote.LOGDB = Path(self.tmp.name) / 'nope.db'
        value = source_remote.report()
        self.assertEqual(value['status'], 'FAIL')
        self.assertFalse(value['logistics_db']['present'])


if __name__ == '__main__':
    unittest.main()
