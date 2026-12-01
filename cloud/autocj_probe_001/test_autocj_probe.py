#!/usr/bin/env python3
"""AUTOCJ-PROBE: no login, key file existence only, every failure ends in the receipt."""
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
    def test_report_without_browser_or_network(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / 'anthropic_api.txt').write_text('sk-ant-' + 'k' * 40)
            with patch.object(remote, 'HOME', home), \
                    patch.object(remote, 'plain_page', return_value={'status': 403}), \
                    patch.object(remote, 'selenium_page', side_effect=RuntimeError('no chrome')):
                value = remote.report()
        text = json.dumps(value)
        self.assertNotIn('sk-ant-', text)
        self.assertIs(value['ai_key_file'], True)
        self.assertEqual(value['plain_page'], {'status': 403})
        self.assertEqual(value['selenium_page'], {'error': 'RuntimeError:no chrome'})
        self.assertIn('selenium', value['modules'])

    def test_no_login_in_source(self):
        source = (Path(__file__).resolve().parent / 'source_remote.py').read_text(encoding='utf-8')
        for word in ('auction_logins', 'send_keys', 'password\'', '/api/v1/auth/login'):
            self.assertNotIn(word, source)

    def test_main_writes_only_its_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            with patch.object(remote, 'HERE', home / 'pkg'), patch.object(remote, 'report', return_value={'status': 'PASS'}), \
                    patch.object(remote.resource, 'setrlimit'), patch.object(sys, 'argv', ['x', '--run', '7']):
                self.assertEqual(remote.main(), 0)
            receipt = json.loads((home / 'pkg/runs/7/receipt-probe.json').read_text())
        self.assertEqual((receipt['status'], receipt['remote_write_count']), ('PASS', 0))


class ControllerTests(unittest.TestCase):
    TASK = 'AUTOCJ-PROBE-20261201'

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
                    return {}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/autocj_probe_001/20261201.json')


if __name__ == '__main__':
    unittest.main()
