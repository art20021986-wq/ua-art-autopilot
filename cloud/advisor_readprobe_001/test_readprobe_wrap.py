#!/usr/bin/env python3
"""ADVADMIN-READPROBE wrapper: runs the read-only pa_readprobe and saves its JSON; writes only its evidence+receipt."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402

TOKEN = 'secrettoken1234567890'
BUNDLE = 'f' * 64
BACKUP = 'e' * 64


class ControllerTests(unittest.TestCase):
    TASK = 'ADVADMIN-READPROBE-20261211'

    def _env(self, root, probe_args):
        request = root / ('tasks/requests/%s.json' % self.TASK)
        request.parent.mkdir(parents=True, exist_ok=True)
        request.write_text(json.dumps({'production_required': False, 'probe_args': probe_args}))
        return {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK, 'UAART_RUN_ID': '42',
                'UAART_REQUEST_SHA256': c.sha(request.read_bytes()), 'PYTHONANYWHERE_API_TOKEN': TOKEN}

    def test_execute_writes_evidence_and_receipt(self):
        captured = {}

        def runner(root, args, token):
            captured['args'] = args
            captured['token'] = token
            return {'classification': {'ua_site_managers.py': 'BEFORE_original'}, 'bot': {'state': 'Running'}}

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            env = self._env(root, [BUNDLE, BACKUP])
            receipt = c.execute(env, root=root, runner=runner)
            evidence = (root / receipt['evidence_path']).read_text()
        self.assertEqual(receipt['evidence_path'], 'cloud/advisor_readprobe_001/20261211.json')
        self.assertEqual(receipt['status'], 'FINISHED')
        self.assertEqual(captured['args'], [BUNDLE, BACKUP])
        self.assertEqual(captured['token'], TOKEN)
        self.assertIn('BEFORE_original', evidence)
        self.assertNotIn(TOKEN, evidence)

    def test_execute_runs_with_no_args(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            env = self._env(root, [])
            receipt = c.execute(env, root=root, runner=lambda root, args, token: {'classification': {}})
        self.assertEqual(receipt['status'], 'FINISHED')

    def test_rejects_non_probe_scope(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            request = root / ('tasks/requests/%s.json' % self.TASK)
            request.parent.mkdir(parents=True)
            request.write_text(json.dumps({'production_required': True}))
            env = {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                   'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK, 'UAART_RUN_ID': '42',
                   'UAART_REQUEST_SHA256': c.sha(request.read_bytes())}
            with self.assertRaises(c.ProbeError):
                c.execute(env, root=root, runner=lambda *a: {})

    def test_rejects_bad_probe_args(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            env = self._env(root, ['not-a-sha'])
            with self.assertRaises(c.ProbeError):
                c.execute(env, root=root, runner=lambda *a: {})


if __name__ == '__main__':
    unittest.main()
