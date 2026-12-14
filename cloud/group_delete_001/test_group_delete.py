#!/usr/bin/env python3
"""GRPDEL (reset): deletes BOTH hard-coded group ids; guards on member count; touches only the two ids; no PII."""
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


class FakeWorkOff:
    BOT = 'UA_artcompany_LLC_bot'

    @staticmethod
    def _load():
        return {}


class ReportTests(unittest.TestCase):
    def test_targets_fixed_and_both_present(self):
        self.assertEqual(remote.TARGETS, [5464248373, 5347153313])
        self.assertEqual(len(remote.TARGETS), len(set(remote.TARGETS)))
        self.assertEqual(remote.MAX_MEMBERS, 6)

    def test_work_off_fails_without_delete(self):
        out = remote.report(work=FakeWorkOff())
        self.assertEqual(out['status'], 'FAIL')
        self.assertEqual(out.get('error'), 'WORK_TG_OFF')
        self.assertEqual(out.get('remote_write_count'), 0)
        self.assertNotIn('groups', out)  # no deletion attempted


class TransportTests(unittest.TestCase):
    def test_run_uses_schedule(self):
        calls = []

        class Api:
            def __init__(self):
                self.n = 0

            def file(self, path, missing=False):
                calls.append(('file', path))
                if 'receipt-probe.json' in path:
                    self.n += 1
                    return (json.dumps({'status': 'PASS', 'run_id': '5', 'mode': 'probe', 'safe_to_stop': True}).encode()
                            if self.n >= 2 else None)
                return None

            def json(self, method, endpoint, fields=None, allowed=(200,)):
                calls.append(('json', method, endpoint))
                return {'id': 55} if endpoint == 'schedule/' else {}

            def request(self, method, endpoint, data=None, content_type=None, allowed=(200,)):
                calls.append(('request', method, endpoint))
                return (200, b'')

        out = t.API.run(Api(), 'probe', '5', 'a' * 64,
                        now=datetime.datetime(2026, 12, 9, 18, 0, tzinfo=datetime.timezone.utc))
        self.assertEqual(out['status'], 'PASS')
        self.assertTrue(any(x == ('json', 'POST', 'schedule/') for x in calls))


class ControllerTests(unittest.TestCase):
    TASK = 'GRPDEL-20261209'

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
                    return {'status': 'PASS', 'mode': mode, 'groups': [{'id': 1, 'deleted': True}]}

            receipt = c.execute(env, root=root, api=Api(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/group_delete_001/20261209.json')
            self.assertEqual(receipt['tests_scope'], 'GROUP_DELETE_BOTH')


if __name__ == '__main__':
    unittest.main()
