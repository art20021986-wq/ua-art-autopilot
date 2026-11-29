#!/usr/bin/env python3
"""AUTOSEARCH4-PROBE: sources and changed files without secrets or personal data; no CRM read."""
import json
import os
import sqlite3
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402


class RemoteTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        base = self.home / 'auction_clients'
        base.mkdir()
        with sqlite3.connect(str(base / 'managers.db')) as db:
            db.execute('CREATE TABLE clients (phone, surname, name, blocked, created_at)')
            db.execute("INSERT INTO clients VALUES ('+380992222002', 'Петренко', 'Олег', 0, '2026-11-20T10:00:00')")
        with sqlite3.connect(str(base / 'alerts.db')) as db:
            db.executescript("CREATE TABLE contacts (manager_phone, name, phone); PRAGMA user_version = 3;"
                             "INSERT INTO contacts VALUES ('+380992222002', 'Клиент Тестов', '+380993333003');")
        (self.home / 'lead_bot.py').write_text('    # LEAD-FOLDERS-001: the lead desk\n    if app.job_queue:\n',
                                               encoding='utf-8')
        (self.home / 'video/usa').mkdir(parents=True)
        (self.home / 'video/usa/lots.json').write_text(json.dumps({'generated_at': 'x', 'lots': [
            {'id': '1', 'fuel': 'Gasoline', 'auction_start': '2026-12-02T15:30Z', 'photos': ['/video/usa/lots/1.jpg']}]}))

    def test_report_without_names_or_phones(self):
        before = {p: p.read_bytes() for p in self.home.rglob('*') if p.is_file()}
        with patch.object(remote, 'HOME', self.home):
            value = remote.report()
        text = json.dumps(value, ensure_ascii=False)
        for private in ('Петренко', 'Олег', '2222002', '3333003', 'Клиент'):
            self.assertNotIn(private, text)
        self.assertEqual(value['managers']['managers'][0]['first_name_is_oleg'], True)
        self.assertEqual(value['alerts']['tables'], {'contacts': 1})
        self.assertEqual(value['alerts']['user_version'], 3)
        self.assertEqual(value['files']['lead_bot.py']['hits']['job_queue'], [2])
        self.assertEqual(value['lots']['usa']['fuel'], {'Gasoline': 1})
        self.assertEqual(value['lots']['japan'], {'error': 'FileNotFoundError'})
        self.assertEqual(before, {p: p.read_bytes() for p in self.home.rglob('*') if p.is_file()})

    def test_main_writes_only_its_receipt(self):
        with patch.object(remote, 'HOME', self.home), patch.object(remote, 'HERE', self.home / 'pkg'), \
             patch.object(remote.resource, 'setrlimit'), patch.object(sys, 'argv', ['x', '--run', '7']):
            self.assertEqual(remote.main(), 0)
        receipt = json.loads((self.home / 'pkg/runs/7/receipt-probe.json').read_text())
        self.assertEqual((receipt['status'], receipt['remote_write_count']), ('PASS', 0))


class ControllerTests(unittest.TestCase):
    TASK = 'AUTOSEARCH4-PROBE-20261129'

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
            self.assertEqual(receipt['evidence_path'], 'cloud/autosearch4_probe_001/20261129.json')


if __name__ == '__main__':
    unittest.main()
