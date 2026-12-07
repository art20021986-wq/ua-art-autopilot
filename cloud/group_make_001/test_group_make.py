#!/usr/bin/env python3
"""GROUPMAKE: one client found by the phone hash gets the group once; no phone, name or link in the report."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402


class Alerts:
    def __init__(self, chat=None):
        self.rows = {1: {'id': 1, 'phone': '+380000000000', 'chat_id': chat}, 2: {'id': 2, 'phone': '+380000000001',
                                                                                    'chat_id': None}}
        self.codes = []

    def contacts(self):
        return list(self.rows.values())

    def contact(self, cid):
        return dict(self.rows[cid])

    def requests(self, contact_id=None):
        return [{'id': 9}]

    def link_code(self, cid):
        self.codes.append(cid)
        self.rows[cid]['chat_id'] = -100  # the bot links it right away in this stand-in
        return 'code'

    def members(self, cid):
        return []


class Work:
    WorkError = RuntimeError

    def __init__(self):
        self.made = []

    def connected(self):
        return True

    def create_group(self, row, code, nicks):
        self.made.append((row['id'], code))
        return {'title': 'T', 'invite': 'https://t.me/+x', 'missing': []}


class RemoteTests(unittest.TestCase):
    def setUp(self):
        self.phone = patch.object(remote, 'PHONE_SHA256', __import__('hashlib').sha256(b'+380000000000').hexdigest())
        self.phone.start()
        self.addCleanup(self.phone.stop)
        sleep = patch.object(remote.time, 'sleep')
        sleep.start()
        self.addCleanup(sleep.stop)

    def test_makes_the_group_once_for_the_one_client(self):
        alerts, work = Alerts(), Work()
        value = remote.report(alerts, work)
        self.assertEqual((value['made'], value['linked'], value['matches'], work.made), (True, True, 1, [(1, 'code')]))
        text = json.dumps(value)
        self.assertNotIn('380000000000', text)
        self.assertNotIn('t.me', text)

    def test_existing_group_is_left_alone(self):
        alerts, work = Alerts(chat=-5), Work()
        value = remote.report(alerts, work)
        self.assertEqual((value['made'], value['had_group'], work.made), (False, True, []))

    def test_no_match_fails_without_change(self):
        alerts, work = Alerts(), Work()
        alerts.rows.pop(1)
        value = remote.report(alerts, work)
        self.assertEqual((value['status'], value['error'], work.made), ('FAIL', 'MATCHES', []))


class ControllerTests(unittest.TestCase):
    TASK = 'GROUPMAKE-20261207'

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
            self.assertEqual(receipt['evidence_path'], 'cloud/group_make_001/20261207.json')


if __name__ == '__main__':
    unittest.main()
