#!/usr/bin/env python3
"""CRMSCHEMA-PROBE: structure only — no row values, read-only, backups skipped."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402


class RemoteTests(unittest.TestCase):
    def test_structure_without_values(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            with sqlite3.connect(home / 'crm.db') as db:
                db.execute('CREATE TABLE orders (id INTEGER, phone TEXT, contract_date TEXT)')
                db.execute("INSERT INTO orders VALUES (1, '+380992222002', '2026-11-30')")
            (home / 'backups').mkdir()
            with sqlite3.connect(home / 'backups' / 'old.db') as db:
                db.execute('CREATE TABLE x (a)')
            before = (home / 'crm.db').read_bytes()
            value = remote.report(home)
            self.assertEqual((home / 'crm.db').read_bytes(), before)
        text = json.dumps(value)
        self.assertEqual(value['databases']['crm.db']['tables']['orders'],
                         {'columns': [['id', 'INTEGER'], ['phone', 'TEXT'], ['contract_date', 'TEXT']], 'rows': 1})
        self.assertNotIn('2222002', text)
        self.assertNotIn('2026-11-30', text)
        self.assertNotIn('backups/old.db', text)

    def test_main_writes_only_its_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            with patch.object(remote, 'HERE', home / 'pkg'), patch.object(remote, 'report', lambda: {'status': 'PASS'}), \
                 patch.object(remote.resource, 'setrlimit'), patch.object(sys, 'argv', ['x', '--run', '7']):
                self.assertEqual(remote.main(), 0)
            receipt = json.loads((home / 'pkg/runs/7/receipt-probe.json').read_text())
        self.assertEqual((receipt['status'], receipt['remote_write_count']), ('PASS', 0))


class ControllerTests(unittest.TestCase):
    TASK = 'CRMSCHEMA-PROBE-20261201'

    def test_execute_writes_evidence_and_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            request = root / ('tasks/requests/%s.json' % self.TASK)
            request.parent.mkdir(parents=True)
            request.write_text(json.dumps({'production_required': False}))
            env = {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                   'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK, 'UAART_RUN_ID': '42',
                   'UAART_REQUEST_SHA256': c.sha(request.read_bytes()), 'PYTHONANYWHERE_API_TOKEN': 't'}

            class FakeAPI:
                def run(self, mode, run_id, bundle):
                    return {'status': 'PASS', 'mode': mode}

                def json(self, method, path):
                    return {}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'b' * 64)
        self.assertEqual(receipt['evidence_path'], 'cloud/crm_schema_probe_001/20261201.json')


if __name__ == '__main__':
    unittest.main()
