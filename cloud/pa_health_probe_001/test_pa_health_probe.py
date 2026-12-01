#!/usr/bin/env python3
"""PAHEALTH-PROBE: only GETs; the token never appears in the report."""
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402

TOKEN = 'secrettoken1234567890'


class Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def opener(request, timeout):
    assert request.get_method() == 'GET'
    if request.full_url.endswith('cpu/'):
        raise urllib.error.HTTPError(request.full_url, 403, 'x', {}, io.BytesIO(b''))
    return Response(json.dumps({'id': remote.BOT_ID, 'enabled': True, 'state': 'running'}).encode())


class RemoteTests(unittest.TestCase):
    def test_report_without_token(self):
        value = remote.report({'API_TOKEN': TOKEN}, opener)
        self.assertEqual(value['bot_server'], {'http': 200, 'enabled': True, 'state': 'running', 'id_ok': True})
        self.assertEqual(value['cpu_server'], {'http': 403})
        self.assertNotIn(TOKEN, json.dumps(value))
        self.assertEqual(len(value['server_token_sha8']), 8)

    def test_no_token(self):
        self.assertFalse(remote.report({}, opener)['server_token_present'])

    def test_main_writes_only_its_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            with patch.object(remote, 'HERE', home / 'pkg'), patch.object(remote, 'report', lambda: {'status': 'PASS'}), \
                 patch.object(remote.resource, 'setrlimit'), patch.object(sys, 'argv', ['x', '--run', '7']):
                self.assertEqual(remote.main(), 0)
            receipt = json.loads((home / 'pkg/runs/7/receipt-probe.json').read_text())
        self.assertEqual((receipt['status'], receipt['remote_write_count']), ('PASS', 0))


class ControllerTests(unittest.TestCase):
    TASK = 'PAHEALTH-PROBE-20261201'

    def test_execute_writes_evidence_and_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            request = root / ('tasks/requests/%s.json' % self.TASK)
            request.parent.mkdir(parents=True)
            request.write_text(json.dumps({'production_required': False}))
            env = {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                   'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK, 'UAART_RUN_ID': '42',
                   'UAART_REQUEST_SHA256': c.sha(request.read_bytes()), 'PYTHONANYWHERE_API_TOKEN': TOKEN}

            class FakeAPI:
                def run(self, mode, run_id, bundle):
                    return {'status': 'PASS', 'mode': mode}

                def json(self, method, path):
                    assert method == 'GET'
                    return {'id': c.BOT_ID, 'enabled': True, 'state': 'running'} if 'always_on' in path else {}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'b' * 64)
            evidence = (root / receipt['evidence_path']).read_text()
        self.assertEqual(receipt['evidence_path'], 'cloud/pa_health_probe_001/20261201.json')
        self.assertIn('"bot_github"', evidence)
        self.assertNotIn(TOKEN, evidence)


if __name__ == '__main__':
    unittest.main()
