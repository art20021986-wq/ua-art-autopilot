#!/usr/bin/env python3
"""ALERTSDB probe: aggregate counts are correct, the DB is opened strictly read-only, and the report carries no PII."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402


def _make_db(path):
    con = sqlite3.connect(path)
    con.executescript(
        'CREATE TABLE contacts (id INTEGER PRIMARY KEY, phone TEXT, nick TEXT, chat_id INTEGER);'
        'CREATE TABLE requests (id INTEGER PRIMARY KEY, contact_id INTEGER, criteria TEXT, welcomed INTEGER);'
        'CREATE TABLE posted (request_id INTEGER, lot_id TEXT);'
    )
    # 1: client, linked; 2: client, NOT linked; 3: purchase (no phone/nick), linked
    con.executemany('INSERT INTO contacts (id, phone, nick, chat_id) VALUES (?,?,?,?)', [
        (1, '380670000001', None, 555),
        (2, '380670000002', None, None),
        (3, None, None, 777),
    ])
    con.executemany('INSERT INTO requests (id, contact_id, criteria, welcomed) VALUES (?,?,?,?)', [
        (10, 1, '{"country":"korea"}', 1),
        (11, 2, '{"country":"korea"}', 0),
        (12, 3, '{"country":"korea"}', 1),
    ])
    con.commit()
    con.close()


class ReportTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._db = Path(self._tmp.name) / 'alerts.db'
        _make_db(self._db)
        self._saved = remote.DB
        remote.DB = self._db

    def tearDown(self):
        remote.DB = self._saved
        self._tmp.cleanup()

    def test_aggregates_are_correct(self):
        out = remote.report()
        self.assertEqual(out['status'], 'PASS')
        self.assertTrue(out['alerts_db']['present'])
        self.assertEqual(out['contacts'], {
            'total': 3, 'client': 2, 'purchase': 1,
            'linked_total': 2, 'linked_client': 1, 'linked_purchase': 1})
        self.assertEqual(out['requests']['total'], 3)
        self.assertEqual(out['requests']['welcomed'], 2)
        self.assertEqual(out['requests']['unwelcomed'], 1)
        self.assertEqual(out['requests']['on_linked_contact'], 2)  # requests 10 and 12

    def test_report_carries_no_pii(self):
        out = remote.report()
        blob = json.dumps(out, ensure_ascii=False)
        for secret in ('380670000001', '380670000002', '555', '777', 'country":"korea'):
            self.assertNotIn(secret, blob)

    def test_connection_is_read_only(self):
        con = remote._ro_connect(self._db)
        try:
            with self.assertRaises(sqlite3.OperationalError):
                con.execute('INSERT INTO posted (request_id, lot_id) VALUES (99, "x")')
        finally:
            con.close()

    def test_missing_db_is_fail_not_crash(self):
        remote.DB = Path(self._tmp.name) / 'absent.db'
        out = remote.report()
        self.assertFalse(out['alerts_db']['present'])
        self.assertEqual(out['status'], 'FAIL')


class ExecuteTests(unittest.TestCase):
    TASK = 'ALERTSDB-20261214'

    def test_execute_writes_evidence_and_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            request = root / ('tasks/requests/%s.json' % self.TASK)
            request.parent.mkdir(parents=True)
            request.write_text(json.dumps({'production_required': False}))
            env = {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                   'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK, 'UAART_RUN_ID': '42',
                   'UAART_REQUEST_SHA256': c.sha(request.read_bytes())}

            class FakeAPI:
                def run(self, mode, run_id, bundle):
                    return {'status': 'PASS', 'mode': mode,
                            'contacts': {'total': 3, 'linked_client': 1}}

                def json(self, method, path):
                    return [] if path == 'always_on/' else {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/alerts_db_probe_001/20261214.json')
            self.assertEqual(receipt['status'], 'FINISHED')
            self.assertEqual(receipt['probe_status'], 'PASS')
            ev = json.loads((root / 'cloud/alerts_db_probe_001/20261214.json').read_text())
            self.assertEqual(ev['contacts']['total'], 3)


if __name__ == '__main__':
    unittest.main()
