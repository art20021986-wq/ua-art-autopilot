"""Tests for ADVADMIN-ALWAYSON-LIST: read-only PA always_on listing. No network."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller  # noqa: E402


class FakeAPI:
    def __init__(self, tasks):
        self.tasks = tasks
        self.calls = []

    def json(self, method, endpoint, allowed=(200,)):
        self.calls.append((method, endpoint))
        return self.tasks


def env_for(root, task, request_bytes, run_id='48000000001'):
    request_path = 'tasks/requests/%s.json' % task
    (root / request_path).parent.mkdir(parents=True, exist_ok=True)
    (root / request_path).write_bytes(request_bytes)
    return {'UAART_TASK_ID': task, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % task,
            'UAART_REQUEST_PATH': request_path, 'UAART_RUN_ID': run_id,
            'UAART_REQUEST_SHA256': hashlib.sha256(request_bytes).hexdigest()}


TASKS = [
    {'id': 287779, 'command': 'python3.10 /home/Carix/x/deploy_bootstrap.py --run 9', 'enabled': True,
     'expiry': None, 'logfile': '/a.log'},
    {'id': 266084, 'command': 'python3.10 /home/Carix/start_safe.py', 'enabled': True,
     'expiry': None, 'logfile': '/b.log'},
    {'id': 287700, 'command': 'python3.10 /home/Carix/autopilot_inbox/cloud/task_068_ferry_vin/patailcleanup_bootstrap.py --run 3',
     'enabled': True, 'expiry': None, 'logfile': '/c.log'},
]


class SummarizeTest(unittest.TestCase):
    def test_flags_only_patail_probe_as_mine(self):
        rows = controller.summarize(TASKS)
        mine = {r['id'] for r in rows if r['mine']}
        self.assertEqual(mine, {287700})
        self.assertNotIn(287779, mine)   # the deploy probe is NOT mine
        self.assertNotIn(266084, mine)   # the CRM bot is NOT mine

    def test_sorted_by_id(self):
        rows = controller.summarize(TASKS)
        self.assertEqual([r['id'] for r in rows], [266084, 287700, 287779])


class ExecuteTest(unittest.TestCase):
    def test_writes_receipt_and_evidence_without_deleting(self):
        task = 'ADVADMIN-ALWAYSON-LIST-20261211'
        request_bytes = json.dumps({'production_required': False, 'task_id': task},
                                    sort_keys=True, separators=(',', ':')).encode()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = env_for(root, task, request_bytes)
            api = FakeAPI(TASKS)
            receipt = controller.execute(env, root=root, api=api)
            self.assertEqual(api.calls, [('GET', 'always_on/')])          # read only, one list call
            self.assertEqual(receipt['status'], 'FINISHED')
            self.assertEqual(receipt['always_on_count'], 3)
            self.assertEqual(receipt['mine_count'], 1)
            evidence = json.loads((root / 'cloud/advadmin_alwayson_list_001/20261211.json').read_bytes())
            self.assertEqual(evidence['mine_count'], 1)
            self.assertEqual({r['id'] for r in evidence['tasks'] if r['mine']}, {287700})
            self.assertTrue((root / ('state/receipts/%s.json' % task)).exists())

    def test_results_wrapper_is_accepted(self):
        task = 'ADVADMIN-ALWAYSON-LIST-20261211'
        request_bytes = json.dumps({'production_required': False, 'task_id': task},
                                    sort_keys=True, separators=(',', ':')).encode()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = env_for(root, task, request_bytes)
            api = FakeAPI({'results': TASKS})
            receipt = controller.execute(env, root=root, api=api)
            self.assertEqual(receipt['always_on_count'], 3)

    def test_identity_mismatch_rejected(self):
        task = 'ADVADMIN-ALWAYSON-LIST-20261211'
        request_bytes = json.dumps({'production_required': False}, sort_keys=True, separators=(',', ':')).encode()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = env_for(root, task, request_bytes)
            env['UAART_REQUEST_SHA256'] = 'deadbeef'
            with self.assertRaises(controller.AlwaysOnListError):
                controller.execute(env, root=root, api=FakeAPI(TASKS))

    def test_production_required_true_rejected(self):
        task = 'ADVADMIN-ALWAYSON-LIST-20261211'
        request_bytes = json.dumps({'production_required': True}, sort_keys=True, separators=(',', ':')).encode()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = env_for(root, task, request_bytes)
            with self.assertRaises(controller.AlwaysOnListError):
                controller.execute(env, root=root, api=FakeAPI(TASKS))


if __name__ == '__main__':
    unittest.main()
