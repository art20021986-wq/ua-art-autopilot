#!/usr/bin/env python3
"""WORKTG-PROBE: flags only — no session, phone, name or API keys in the report."""
import json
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
        (self.home / 'auction_clients').mkdir()
        (self.home / 'auction_clients/work_telegram.json').write_text(json.dumps(
            {'session': '1SECRETSESSION', 'name': 'Work Name', 'phone': '+380992222002'}))
        (self.home / 'telegram_api.txt').write_text('12345\n' + 'a' * 32 + '\n')

    def test_report_without_secrets(self):
        with patch.object(remote, 'HOME', self.home), \
             patch.object(remote, 'me', lambda s, k: {'vendor': True, 'authorized': s == '1SECRETSESSION'}):
            value = remote.report()
        text = json.dumps(value, ensure_ascii=False)
        self.assertTrue(value['store']['session_present'])
        self.assertTrue(value['telegram']['authorized'])
        for secret in ('SECRETSESSION', 'Work Name', '2222002', '12345', 'aaaa'):
            self.assertNotIn(secret, text)

    def test_no_store(self):
        (self.home / 'auction_clients/work_telegram.json').unlink()
        with patch.object(remote, 'HOME', self.home):
            value = remote.report()
        self.assertEqual((value['store'], value['telegram']), ({'exists': False}, {'skipped': 'no session'}))

    def test_main_writes_only_its_receipt(self):
        with patch.object(remote, 'HOME', self.home), patch.object(remote, 'HERE', self.home / 'pkg'), \
             patch.object(remote, 'me', lambda s, k: {'vendor': False}), \
             patch.object(remote.resource, 'setrlimit'), patch.object(sys, 'argv', ['x', '--run', '7']):
            self.assertEqual(remote.main(), 0)
        receipt = json.loads((self.home / 'pkg/runs/7/receipt-probe.json').read_text())
        self.assertEqual((receipt['status'], receipt['remote_write_count']), ('PASS', 0))


class ControllerTests(unittest.TestCase):
    TASK = 'WORKTG-PROBE-20261201'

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
            self.assertEqual(receipt['evidence_path'], 'cloud/worktg_probe_001/20261201.json')


if __name__ == '__main__':
    unittest.main()
