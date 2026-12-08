#!/usr/bin/env python3
"""BOTSCHED scheduled-transport probe: run() uses schedule/ (not always_on) and deletes the task; structure only."""
import datetime
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402
import transport as t  # noqa: E402

BUNDLE = 'a' * 64
RUN = '1700'


class FakeAPI:
    """Records schedule/ calls; serves the receipt on the 2nd poll."""
    def __init__(self):
        self.calls = []
        self._polls = 0
        self.receipt = {'status': 'PASS', 'run_id': RUN, 'mode': 'probe', 'safe_to_stop': True,
                        'files': {'run_all.py': {'present': True, 'signals': []}}}

    def file(self, path, missing=False):
        self.calls.append(('file', path))
        if 'receipt-probe.json' in path:
            self._polls += 1
            return json.dumps(self.receipt).encode() if self._polls >= 2 else None
        return None

    def json(self, method, endpoint, fields=None, allowed=(200,)):
        self.calls.append(('json', method, endpoint, fields))
        if method == 'POST' and endpoint == 'schedule/':
            return {'id': 77, 'command': fields['command']}
        return {}

    def request(self, method, endpoint, data=None, content_type=None, allowed=(200,)):
        self.calls.append(('request', method, endpoint))
        return (200, b'')


class TransportTests(unittest.TestCase):
    def test_run_uses_schedule_and_deletes_task(self):
        api = FakeAPI()
        now = datetime.datetime(2026, 12, 8, 13, 10, tzinfo=datetime.timezone.utc)
        out = t.API.run(api, 'probe', RUN, BUNDLE, now=now)
        self.assertEqual(out['status'], 'PASS')
        posts = [x for x in api.calls if x[0] == 'json' and x[2] == 'schedule/']
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0][3]['interval'], 'hourly')
        self.assertEqual(posts[0][3]['minute'], 12)                 # now.minute + 2
        self.assertIn('botsched_bootstrap.py', posts[0][3]['command'])
        self.assertTrue(any(x == ('request', 'DELETE', 'schedule/77/') for x in api.calls))  # task removed
        self.assertFalse(any('always_on' in str(x) for x in api.calls))                      # never always-on

    def test_idempotent_prior_receipt(self):
        class Prior(FakeAPI):
            def file(self, path, missing=False):
                return json.dumps(self.receipt).encode()
        api = Prior()
        out = t.API.run(api, 'probe', RUN, BUNDLE)
        self.assertEqual(out['status'], 'PASS')
        self.assertFalse(any(x[0] == 'json' for x in api.calls))    # no schedule POST when receipt already there


class AnalyseTests(unittest.TestCase):
    def test_structure_masked_no_source(self):
        sample = ("from lead_bot import build_application\n"
                  "ADMIN = -1001234567890\n"
                  "app.add_handler(CommandHandler('start', _storefront), group=min(app.handlers, default=0) - 1)\n")
        out = remote.analyse(sample)
        blob = json.dumps(out)
        self.assertNotIn('source', out['signals'][0] if out['signals'] else {})
        self.assertNotIn('1001234567890', blob)
        self.assertEqual(out['signals'][0]['callback'], '_storefront')


class ControllerTests(unittest.TestCase):
    TASK = 'BOTSCHED2-20261208'

    def test_execute_writes_evidence_and_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            request = root / ('tasks/requests/%s.json' % self.TASK)
            request.parent.mkdir(parents=True)
            request.write_text(json.dumps({'production_required': False}))
            env = {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                   'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK, 'UAART_RUN_ID': '42',
                   'UAART_REQUEST_SHA256': c.sha(request.read_bytes())}

            class Api:
                def run(self, mode, run_id, bundle):
                    return {'status': 'PASS', 'mode': mode, 'files': {'run_all.py': {'present': True, 'signals': []}}}

                def json(self, method, path):
                    return [] if path == 'always_on/' else {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=Api(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/bot_struct_sched_002/20261208.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_STRUCTURE')


if __name__ == '__main__':
    unittest.main()
