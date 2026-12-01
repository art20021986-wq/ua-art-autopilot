#!/usr/bin/env python3
"""CRMBOTSRC-PROBE: sources without secrets or personal data; no CRM read."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402


class RemoteTests(unittest.TestCase):
    def test_report_without_secrets(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            old = (remote.SINCE - 86400, remote.SINCE - 86400)
            (home / 'ua_auction_bids_bot.py').write_text('TOKEN = "123456789:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"\nx = 1\n')
            (home / 'db.py').write_text("OWNER = '+380 99 222 2002'\ndef list_staff(): pass\n")
            (home / 'other.py').write_text('print(1)\n')
            (home / 'glue.py').write_text('import ua_auction_bids_bot\n')
            for name in ('ua_auction_bids_bot.py', 'db.py', 'other.py', 'glue.py'):
                os.utime(home / name, old)
            (home / 'crm.db').write_bytes(b'not read')
            with patch.object(remote, 'HOME', home):
                value = remote.report()
        text = json.dumps(value, ensure_ascii=False)
        self.assertEqual(sorted(value['full_sources']), ['db.py', 'glue.py', 'ua_auction_bids_bot.py'])
        for secret in ('AAAAAAAA', '222 2002', 'crm.db'):
            self.assertNotIn(secret, text)

    def test_main_writes_only_its_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            with patch.object(remote, 'HOME', home), patch.object(remote, 'HERE', home / 'pkg'), \
                 patch.object(remote.resource, 'setrlimit'), patch.object(sys, 'argv', ['x', '--run', '7']):
                self.assertEqual(remote.main(), 0)
            receipt = json.loads((home / 'pkg/runs/7/receipt-probe.json').read_text())
        self.assertEqual((receipt['status'], receipt['remote_write_count']), ('PASS', 0))


class ControllerTests(unittest.TestCase):
    TASK = 'CRMBOTSRC-PROBE-20261201'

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
        self.assertEqual(receipt['evidence_path'], 'cloud/crmbot_src_probe_001/20261201.json')


if __name__ == '__main__':
    unittest.main()
