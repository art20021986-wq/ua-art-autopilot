#!/usr/bin/env python3
"""CRM-REVIEW-PROBE: sources and changed files without secrets or personal data; no CRM read."""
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
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        old = (remote.SINCE - 86400, remote.SINCE - 86400)
        (self.home / 'db.py').write_text('TOKEN = "123456789:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"\nROLE_OWNER = "owner"\n'
                                         'def staff_ids_by_role(r): pass\n', encoding='utf-8')
        (self.home / 'ua_crm_orders.py').write_text("import ua_order_book\nPHONE = '+380 99 222 2002'\n", encoding='utf-8')
        (self.home / 'ua_order_book.py').write_text("STAGES = (('delivered', 'x'),)\ndef advance(): pass\n",
                                                    encoding='utf-8')
        (self.home / 'cars_ui.py').write_text('import ua_crm_orders\n', encoding='utf-8')
        (self.home / 'other.py').write_text('print(1)\n', encoding='utf-8')
        for name in ('db.py', 'ua_crm_orders.py', 'ua_order_book.py', 'cars_ui.py', 'other.py'):
            os.utime(self.home / name, old)
        (self.home / 'crm.db').write_bytes(b'not read')

    def test_report_without_secrets(self):
        with patch.object(remote, 'HOME', self.home):
            value = remote.report()
        text = json.dumps(value, ensure_ascii=False)
        self.assertEqual(sorted(value['full_sources']), ['cars_ui.py', 'db.py', 'ua_crm_orders.py', 'ua_order_book.py'])
        self.assertNotIn('other.py', value['files'])
        self.assertEqual(value['files']['ua_order_book.py']['hits']["'delivered'"], [1])
        for secret in ('AAAAAAAA', '222 2002'):
            self.assertNotIn(secret, text)
        self.assertNotIn('crm.db', text)

    def test_main_writes_only_its_receipt(self):
        with patch.object(remote, 'HOME', self.home), patch.object(remote, 'HERE', self.home / 'pkg'), \
             patch.object(remote.resource, 'setrlimit'), patch.object(sys, 'argv', ['x', '--run', '7']):
            self.assertEqual(remote.main(), 0)
        receipt = json.loads((self.home / 'pkg/runs/7/receipt-probe.json').read_text())
        self.assertEqual((receipt['status'], receipt['remote_write_count']), ('PASS', 0))


class ControllerTests(unittest.TestCase):
    TASK = 'CRM-REVIEW-PROBE-20261129'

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
            self.assertEqual(receipt['evidence_path'], 'cloud/crm_review_probe_001/20261129.json')


if __name__ == '__main__':
    unittest.main()
