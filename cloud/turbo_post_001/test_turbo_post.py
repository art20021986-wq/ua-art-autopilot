#!/usr/bin/env python3
"""TURBO-POST: the approved ad text, receipt and controller evidence."""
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
    def test_ad_matches_approved_return_load(self):
        text = remote.ad()
        self.assertIn('Варна', text)
        self.assertIn('Одесса', text)
        self.assertIn('Лиски', text)
        self.assertIn('2 000 $', text)
        self.assertNotIn('Констанц', text)
        self.assertNotIn('[', text)

    def test_main_writes_only_its_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            with patch.object(remote, 'HERE', home / 'pkg'), patch.object(remote, 'report', lambda: {'status': 'PASS'}), \
                 patch.object(remote.resource, 'setrlimit'), patch.object(sys, 'argv', ['x', '--run', '7']):
                self.assertEqual(remote.main(), 0)
            receipt = json.loads((home / 'pkg/runs/7/receipt-probe.json').read_text())
        self.assertEqual((receipt['status'], receipt['safe_to_stop']), ('PASS', True))

    def test_same_utc_day_idempotency(self):
        import datetime
        now = datetime.datetime(2026, 12, 9, 8, 30, tzinfo=datetime.timezone.utc)
        today = datetime.datetime(2026, 12, 9, 7, 0, tzinfo=datetime.timezone.utc)
        yesterday = datetime.datetime(2026, 12, 8, 8, 52, tzinfo=datetime.timezone.utc)
        self.assertTrue(remote.same_utc_day(today, now))      # posted earlier today -> skip
        self.assertFalse(remote.same_utc_day(yesterday, now))  # same text yesterday -> post again

    def test_no_session_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(remote, 'HOME', Path(temp)):
            self.assertEqual(remote.report(), {'status': 'FAIL', 'error': 'FileNotFoundError'})


class ControllerTests(unittest.TestCase):
    TASK = 'TURBO-POST-20261202'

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
            self.assertEqual(receipt['evidence_path'], 'cloud/turbo_post_001/20261202.json')


if __name__ == '__main__':
    unittest.main()
