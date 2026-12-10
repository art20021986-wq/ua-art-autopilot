"""Controller tests over a fake PythonAnywhere API: dryrun previews without writes; install creates the permanent
task + one real pass; the receipt scopes are correct and the PII/secret filter fails closed."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller          # noqa: E402
import transport           # noqa: E402


class FakeApi:
    def __init__(self, run_id, mode, alwayson_capacity=True):
        self.mode = mode
        self.alwayson_capacity = alwayson_capacity
        self.uploaded = {}
        self.schedule_posts = []
        self.deleted = []
        self._file_calls = 0
        self.receipt = {'status': 'PASS', 'dry_run': mode == 'dryrun', 'eligible_count': 0, 'eligible_ids': [],
                        'linked_count': 1, 'run_id': run_id, 'mode': 'probe', 'safe_to_stop': True}
        if mode != 'dryrun':
            self.receipt.update(created_count=0, results=[], work='on')

    def upload(self, path, payload):
        self.uploaded[path] = payload

    def file(self, path, missing=False):
        self._file_calls += 1
        return None if self._file_calls == 1 else json.dumps(self.receipt).encode()

    def json(self, method, endpoint, fields=None, allowed=(200,)):
        if method == 'GET' and endpoint in ('schedule/', 'always_on/'):
            return []
        if method == 'POST' and endpoint == 'always_on/':
            self.schedule_posts.append(fields)
            return {'id': 303, 'status': 'running'} if self.alwayson_capacity else self._raise_full()
        if method == 'POST' and endpoint == 'schedule/':
            self.schedule_posts.append(fields)
            return {'id': 202 if fields.get('description') == transport.PERMANENT_DESC else 101}
        return {}

    def _raise_full(self):
        raise transport.TransportError('HTTP_400')

    def request(self, method, endpoint, data=None, content_type=None, allowed=(200,), idempotent=False):
        if method == 'DELETE':
            self.deleted.append(endpoint)
        return 204, b''


def _env_root(tmp, mode, run_id='5'):
    root = Path(tmp)
    (root / 'tasks' / 'requests').mkdir(parents=True)
    (root / 'state' / 'receipts').mkdir(parents=True)
    task = 'AUTOCREATE-20261210-R9'
    req = root / 'tasks' / 'requests' / (task + '.json')
    req.write_bytes(json.dumps({'production_required': False, 'autocreate_mode': mode}).encode())
    env = {'UAART_TASK_ID': task, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % task,
           'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % task,
           'UAART_REQUEST_SHA256': hashlib.sha256(req.read_bytes()).hexdigest(), 'UAART_RUN_ID': run_id}
    return env, root, task


class TestController(unittest.TestCase):
    def test_dryrun_previews_without_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            env, root, task = _env_root(tmp, 'dryrun')
            api = FakeApi('5', 'dryrun')
            receipt = controller.execute(env, root=root, api=api)
            self.assertEqual(receipt['status'], 'FINISHED')
            self.assertEqual(receipt['tests_scope'], 'AUTO_GROUP_CREATE_DRYRUN')
            self.assertEqual(receipt['rollback_ready_scope'], 'NO_WRITES')
            self.assertEqual(receipt['probe_status'], 'PASS')
            self.assertIn(transport.HOST_SCRIPT, api.uploaded)                 # creator uploaded
            self.assertEqual(api.schedule_posts[0]['description'], 'UAART autocreate dryrun 5')
            self.assertTrue(all(p['description'] != transport.PERMANENT_DESC for p in api.schedule_posts))
            evidence = json.loads((root / controller.PACKAGE / '20261210-R9.json').read_text())
            self.assertNotIn('permanent_task_id', evidence)

    def test_install_alwayson_when_slot_free(self):
        with tempfile.TemporaryDirectory() as tmp:
            env, root, task = _env_root(tmp, 'install')
            api = FakeApi('5', 'install', alwayson_capacity=True)
            receipt = controller.execute(env, root=root, api=api)
            self.assertEqual(receipt['tests_scope'], 'AUTO_GROUP_CREATE_INSTALL')
            self.assertEqual(receipt['rollback_ready_scope'], 'UNINSTALL_AUTO_TASK')
            evidence = json.loads((root / controller.PACKAGE / '20261210-R9.json').read_text())
            self.assertTrue(evidence['alwayson']['installed'])
            self.assertEqual(evidence['alwayson']['alwayson_id'], 303)
            self.assertNotIn('permanent_task_id', evidence)      # no hourly fallback needed

    def test_install_falls_back_to_hourly_when_no_slot(self):
        with tempfile.TemporaryDirectory() as tmp:
            env, root, task = _env_root(tmp, 'install')
            api = FakeApi('5', 'install', alwayson_capacity=False)
            controller.execute(env, root=root, api=api)
            evidence = json.loads((root / controller.PACKAGE / '20261210-R9.json').read_text())
            self.assertFalse(evidence['alwayson']['installed'])
            self.assertEqual(evidence['permanent_task_id'], 202)
            self.assertTrue(any(p['description'] == transport.PERMANENT_DESC for p in api.schedule_posts))

    def test_bad_mode_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            env, root, task = _env_root(tmp, 'nonsense')
            with self.assertRaises(controller.ProbeError):
                controller.execute(env, root=root, api=FakeApi('5', 'nonsense'))

    def test_secret_filter_fails_closed(self):
        with self.assertRaises(controller.ProbeError):
            controller.dump({'leak': 'password = hunter2secret'})
        with self.assertRaises(controller.ProbeError):
            controller.dump({'tok': '123456789:ABCDEFGHijklmnopqrstuvwxyz0123456789'})
        self.assertIn(b'ok', controller.dump({'fine': 'ok', 'count': 3}))


if __name__ == '__main__':
    unittest.main()
