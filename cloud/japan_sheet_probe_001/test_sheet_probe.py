#!/usr/bin/env python3
"""JAPAN-SHEET-PROBE: chosen sources with secrets masked, column names only, nothing written but its receipt."""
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

TOKEN = '1234567890:AAH' + 'x' * 32
KEY = 'sk-ant-' + 'k' * 40


class RemoteTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        (self.home / 'ai_filter.py').write_text(
            'BOT = "%s"\ndef store(data, actor, inbox):\n    return 1\n\ndef store(data, actor, inbox):\n'
            '    password = "hunter22"\n    return 2\n' % TOKEN, encoding='utf-8')
        (self.home / 'photo_card.py').write_text('KEY = "%s"\nmail = "a@b.co"\n' % KEY, encoding='utf-8')
        (self.home / 'cars_schema.py').write_text('PHOTO_LIMIT = 30\nSTAGES = [(1, "x")]\n', encoding='utf-8')
        (self.home / 'cars_ui.py').write_text('x = 1\ncontext.user_data["car_last"] = cid\n', encoding='utf-8')
        (self.home / 'anthropic_api.txt').write_text(KEY, encoding='utf-8')
        with sqlite3.connect(str(self.home / 'crm.db')) as db:
            db.execute('CREATE TABLE cars (id, vin, brand)')
            db.execute("INSERT INTO cars VALUES (1, 'KMHL141EBNA246813', 'Клиентская')")

    def test_report_masks_secrets_and_reads_no_rows(self):
        before = {p: p.read_bytes() for p in self.home.rglob('*') if p.is_file()}
        with patch.object(remote, 'HOME', self.home):
            value = remote.report()
        text = json.dumps(value, ensure_ascii=False)
        for secret in (TOKEN, KEY, 'hunter22', 'a@b.co', 'KMHL141EBNA246813', 'Клиентская'):
            self.assertNotIn(secret, text)
        store = value['sources']['ai_filter.py']['functions']['store']
        self.assertEqual([d['line'] for d in store], [2, 5])
        self.assertEqual(value['sources']['cars_schema.py']['constants']['PHOTO_LIMIT'], 'PHOTO_LIMIT = 30')
        self.assertEqual(value['sources']['cars_ui.py']['grep']['car_last'][0][0], 2)
        self.assertIsNone(value['sources']['db.py'])
        self.assertEqual(value['columns'], {'cars': ['id', 'vin', 'brand']})
        self.assertIs(value['runtime']['anthropic_key_file'], True)
        self.assertEqual(before, {p: p.read_bytes() for p in self.home.rglob('*') if p.is_file()})

    def test_main_writes_only_its_receipt(self):
        with patch.object(remote, 'HOME', self.home), patch.object(remote, 'HERE', self.home / 'pkg'), \
             patch.object(remote.resource, 'setrlimit'), patch.object(sys, 'argv', ['x', '--run', '7']):
            self.assertEqual(remote.main(), 0)
        receipt = json.loads((self.home / 'pkg/runs/7/receipt-probe.json').read_text())
        self.assertEqual((receipt['status'], receipt['remote_write_count']), ('PASS', 0))


class ControllerTests(unittest.TestCase):
    TASK = 'JAPAN-SHEET-PROBE-20261129'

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
                    return {'status': 'PASS', 'mode': mode}

                def json(self, method, path):
                    return {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/japan_sheet_probe_001/20261129.json')


if __name__ == '__main__':
    unittest.main()
