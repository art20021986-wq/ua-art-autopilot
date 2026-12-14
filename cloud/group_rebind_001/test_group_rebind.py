#!/usr/bin/env python3
"""GROUPREBIND: the code is re-sent once into the existing unlinked group; no phone, name or code in the report."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402

CODE = 'abcd1234ABCD-_90'  # 16 chars, matches the link-code shape


class Alerts:
    def __init__(self, chat=None):
        self.rows = {1: {'id': 1, 'name': 'Клиент', 'phone': '+380000000000', 'chat_id': chat},
                     2: {'id': 2, 'name': 'Другой', 'phone': '+380000000001', 'chat_id': -77}}
        self.codes = []

    def contacts(self):
        return [dict(r) for r in self.rows.values()]

    def contact(self, cid):
        return dict(self.rows[cid])

    def requests(self, contact_id=None):
        return [{'id': 9}]

    def link_code(self, cid):
        self.codes.append(cid)
        return CODE


class Work:
    def connected(self):
        return True


class Text:
    TEXT = {'bad_code': 'bad'}

    def title(self, name):
        return 'GROUP-' + str(name)


class RemoteTests(unittest.TestCase):
    def setUp(self):
        self.phone = patch.object(remote, 'PHONE_SHA256', __import__('hashlib').sha256(b'+380000000000').hexdigest())
        self.phone.start()
        self.addCleanup(self.phone.stop)
        sleep = patch.object(remote.time, 'sleep')
        sleep.start()
        self.addCleanup(sleep.stop)

    def test_sends_code_once_and_confirms_link(self):
        alerts = Alerts()
        sent = []

        def send(work, title, code, linked_ids):
            sent.append((title, code, sorted(linked_ids)))
            alerts.rows[1]['chat_id'] = -500  # the fixed client bot links the group right after the code
            return {'candidates': 2, 'sent': True, 'target_id': 500, 'target_created': '2026-12-07T04:55:21Z'}

        def read(work, text, target_id):
            return {'bot_hello': True, 'bot_car': True, 'bot_replies': ['car', 'hello']}

        value = remote.report(alerts, Work(), Text(), send=send, read=read)
        self.assertEqual((value['matches'], value['sent'], value['linked'], value['linked_is_target'], value['code_ok']),
                         (1, True, True, True, True))
        self.assertEqual(value['has_search'], True)
        self.assertEqual(value['verify'], {'bot_hello': True, 'bot_car': True, 'bot_replies': ['car', 'hello']})
        self.assertEqual((len(sent), sent[0][0], sent[0][1]), (1, 'GROUP-Клиент', CODE))  # exactly one write
        self.assertEqual(sent[0][2], [77])  # the already-linked other client is excluded as a candidate
        text = json.dumps(value)
        self.assertNotIn('380000000000', text)
        self.assertNotIn('Клиент', text)
        self.assertNotIn(CODE, text)  # the code value is never reported

    def test_already_linked_sends_nothing(self):
        calls = []
        value = remote.report(Alerts(chat=-9), Work(), Text(),
                              send=lambda *a: calls.append(a) or {}, read=lambda *a: calls.append(a) or {})
        self.assertEqual((value['sent'], value['linked'], value['already_linked'], calls), (False, True, True, []))

    def test_no_match_fails_without_write(self):
        alerts = Alerts()
        alerts.rows.pop(1)
        calls = []
        value = remote.report(alerts, Work(), Text(), send=lambda *a: calls.append(a))
        self.assertEqual((value['status'], value['error'], calls), ('FAIL', 'MATCHES', []))

    def test_no_target_group_does_not_link(self):
        alerts = Alerts()

        def send(work, title, code, linked_ids):
            return {'candidates': 0, 'sent': False, 'error': 'NO_TARGET_GROUP'}

        value = remote.report(alerts, Work(), Text(), send=send, read=lambda *a: 1 / 0)
        self.assertEqual((value['sent'], value['linked'], value['error']), (False, False, 'NO_TARGET_GROUP'))


class ControllerTests(unittest.TestCase):
    TASK = 'GROUPREBIND-20261208'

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
            self.assertEqual(receipt['evidence_path'], 'cloud/group_rebind_001/20261208.json')
            self.assertEqual(receipt['tests_scope'], 'ONE_GROUP_REBOUND')


if __name__ == '__main__':
    unittest.main()
