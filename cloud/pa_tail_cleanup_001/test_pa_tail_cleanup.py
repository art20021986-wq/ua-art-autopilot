#!/usr/bin/env python3
"""PATAIL-CLEANUP: deletes only the two pinned leftovers; never the bot or the monitor."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402


class FakeAPI:
    def __init__(self, tasks):
        self.tasks = {t['id']: t for t in tasks}
        self.deleted = []

    def request(self, method, endpoint, data=None, content_type=None, allowed=(200,)):
        if endpoint == 'always_on/':
            return 200, json.dumps(list(self.tasks.values())).encode()
        task_id = int(endpoint.split('/')[1])
        if method == 'DELETE':
            assert task_id in c.TARGETS
            self.deleted.append(task_id)
            del self.tasks[task_id]
            return 204, b''
        if task_id not in self.tasks:
            return 404, b''
        return 200, json.dumps(self.tasks[task_id]).encode()

    def json(self, method, endpoint):
        return json.loads(self.request(method, endpoint)[1])


TASKS = [
    {'id': 266084, 'enabled': True, 'state': 'Running', 'command': 'python3.10 /home/Carix/start_safe.py', 'description': ''},
    {'id': 270984, 'command': 'python3.10 -I /home/Carix/uaart_connection_monitor.py', 'description': 'watch'},
    {'id': 285742, 'description': 'auction cards preview 46237371248',
     'command': "python3.10 /x/acards_bootstrap.py --bundle b --run 46237371248 --mode preview --plan '' --backup ''"},
    {'id': 286223, 'description': 'quick lead backup 46610458405',
     'command': "python3.10 /x/cabfix4_bootstrap.py --bundle b --run 46610458405 --mode backup --plan p --backup ''"},
]


class CleanupTests(unittest.TestCase):
    def env(self, root):
        task = 'PATAIL-CLEANUP-20261201'
        request = root / ('tasks/requests/%s.json' % task)
        request.parent.mkdir(parents=True)
        request.write_text(json.dumps({'production_required': False}))
        return {'UAART_TASK_ID': task, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % task,
                'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % task, 'UAART_RUN_ID': '42',
                'UAART_REQUEST_SHA256': c.sha(request.read_bytes())}

    def test_deletes_only_targets(self):
        api = FakeAPI([dict(t) for t in TASKS])
        with tempfile.TemporaryDirectory() as temp:
            receipt = c.execute(self.env(Path(temp)), root=Path(temp), api=api)
        self.assertEqual(receipt['status'], 'FINISHED')
        self.assertEqual(sorted(api.deleted), [285742, 286223])
        self.assertEqual(sorted(api.tasks), [266084, 270984])

    def test_mismatch_kept(self):
        tasks = [dict(t) for t in TASKS]
        tasks[3]['description'] = 'something else'
        api = FakeAPI(tasks)
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(c.CleanupError):
            c.execute(self.env(Path(temp)), root=Path(temp), api=api)
        self.assertEqual(api.deleted, [285742])

    def test_already_gone(self):
        api = FakeAPI([dict(t) for t in TASKS[:2]])
        with tempfile.TemporaryDirectory() as temp:
            self.assertEqual(c.execute(self.env(Path(temp)), root=Path(temp), api=api)['status'], 'FINISHED')
        self.assertEqual(api.deleted, [])


if __name__ == '__main__':
    unittest.main()
