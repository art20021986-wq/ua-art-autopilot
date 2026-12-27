"""Tests for the LOGISTSRC read-only probe source_remote.py — throwaway files, no network, no PA, no live modules."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

import source_remote


MODULE_OK = '''\
PRICE = 1700
DESTS = ('odesa', 'kyiv')
ORIGINS = ('Поти', 'Батуми', 'Рустави')
SCHEMA = 1
BOT_TOKEN = "1234567890:AAE_this_is_a_fake_token_value_abcdef"
def _connect(db=None):
    return 1
def confirm_payment(order_id, part, by, db=None):
    return {'amount': 1}
def _order_view(connection, row):
    return dict(row)
'''


def _make_logistics(path, route_cols=False):
    connection = sqlite3.connect(path)
    extra = ', route_type TEXT, europort TEXT' if route_cols else ''
    connection.executescript('''
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE orders (id INTEGER PRIMARY KEY, phone TEXT, car TEXT, vin TEXT, origin TEXT, dest TEXT,
  price INTEGER, route_no INTEGER, container_id INTEGER, accepted_at TEXT, ready_at TEXT, cancelled_at TEXT%s);
CREATE TABLE payments (id INTEGER PRIMARY KEY, order_id INTEGER, amount INTEGER, part TEXT, confirmed_at TEXT);
CREATE TABLE containers (id INTEGER PRIMARY KEY, formed_at TEXT);
CREATE TABLE stages (container_id INTEGER, stage INTEGER, done_at TEXT);
''' % extra)
    connection.execute("INSERT INTO meta VALUES ('schema', '1')")
    connection.execute("INSERT INTO orders (id, phone, car, vin, origin, dest, price) VALUES (1,'+100','BMW','V','Поти','odesa',1700)")
    connection.commit()
    connection.close()


class RedactorTest(unittest.TestCase):
    def test_token_and_secret_name_redacted(self):
        out = source_remote._redact(MODULE_OK)
        self.assertNotIn('AAE_this_is_a_fake_token_value', out)
        self.assertIn('<redacted>', out)
        # ordinary code lines survive
        self.assertIn('def confirm_payment', out)
        self.assertIn("DESTS = ('odesa', 'kyiv')", out)

    def test_func_body_extraction(self):
        body = source_remote._func_body(MODULE_OK, 'confirm_payment')
        self.assertIn('def confirm_payment', body)
        self.assertIn("return {'amount': 1}", body)
        self.assertNotIn('def _order_view', body)
        self.assertIsNone(source_remote._func_body(MODULE_OK, 'does_not_exist'))


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.log = self.base / 'logistics.db'
        _make_logistics(str(self.log))
        (self.base / 'ua_logistics.py').write_text(MODULE_OK, encoding='utf-8')
        self._orig = (source_remote.LOGDB, source_remote.CANDIDATE_DIRS, dict(source_remote.KNOWN), source_remote.HOME)
        source_remote.LOGDB = self.log
        source_remote.HOME = self.base
        source_remote.CANDIDATE_DIRS = [self.base]
        import hashlib
        live = hashlib.sha256((self.base / 'ua_logistics.py').read_bytes()).hexdigest()
        source_remote.KNOWN = {'ua_logistics.py': live, 'ua_logistics_web.py': 'deadbeef'}

    def tearDown(self):
        source_remote.LOGDB, source_remote.CANDIDATE_DIRS, source_remote.KNOWN, source_remote.HOME = self._orig
        self.tmp.cleanup()

    def test_module_sha_and_constants(self):
        value = source_remote.report()
        self.assertEqual(value['status'], 'PASS')
        store = value['modules']['ua_logistics.py']
        self.assertTrue(store['found'])
        self.assertTrue(store['matches_repo_copy'])
        self.assertIn("ORIGINS ('Поти', 'Батуми', 'Рустави')".split()[0], ' '.join(store['constants']))
        self.assertFalse(store['has_route_type'])
        # matching sha ⇒ no body dump needed
        self.assertNotIn('anchor_bodies', store)
        web = value['modules']['ua_logistics_web.py']
        self.assertFalse(web['found'])

    def test_schema_columns_and_flags(self):
        value = source_remote.report()
        names = {c['name'] for c in value['schema']['orders']}
        self.assertIn('origin', names)
        self.assertIn('price', names)
        self.assertFalse(value['orders_has_route_type'])
        self.assertFalse(value['orders_has_europort'])
        self.assertEqual(value['orders_count'], 1)
        self.assertEqual(value['user_version'], 0)

    def test_route_columns_detected_when_present(self):
        self.log.unlink()
        _make_logistics(str(self.log), route_cols=True)
        # rebuild db with the extra columns
        value = source_remote.report()
        self.assertTrue(value['orders_has_route_type'])
        self.assertTrue(value['orders_has_europort'])

    def test_sha_mismatch_emits_redacted_full_source(self):
        source_remote.KNOWN = {'ua_logistics.py': 'not_the_real_sha', 'ua_logistics_web.py': 'x'}
        value = source_remote.report()
        store = value['modules']['ua_logistics.py']
        self.assertFalse(store['matches_repo_copy'])
        self.assertIn('full_source_redacted', store)
        self.assertIn('def confirm_payment', store['full_source_redacted'])
        # redaction applied: no token literal survives in the emitted source
        self.assertNotIn('AAE_this_is_a_fake_token_value', store['full_source_redacted'])
        self.assertIn('<redacted>', store['full_source_redacted'])

    def test_missing_db_fails(self):
        source_remote.LOGDB = self.base / 'nope.db'
        value = source_remote.report()
        self.assertEqual(value['status'], 'FAIL')
        self.assertFalse(value['logistics_db']['present'])


if __name__ == '__main__':
    unittest.main()
