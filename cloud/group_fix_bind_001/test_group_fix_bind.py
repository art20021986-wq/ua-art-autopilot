#!/usr/bin/env python3
"""GRPFIX (OP-A): report() derives title from CRM name at runtime (no PII), fails cleanly without work session/contact."""
import datetime
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402
import transport as t  # noqa: E402

PHONE = '+380991112233'


class FakeAlerts:
    def __init__(self, name, code='ABCDEFGHIJKLMNOP'):
        self._name, self._code = name, code

    def contacts(self):
        return [{'id': 7, 'phone': PHONE, 'name': self._name, 'chat_id': None}]

    def link_code(self, cid):
        return self._code


class FakeWorkOff:
    BOT = 'UA_artcompany_LLC_bot'

    @staticmethod
    def _load():
        return {}

    @staticmethod
    def _client(session=''):
        raise AssertionError('no client when session empty')


class ReportTests(unittest.TestCase):
    def setUp(self):
        remote.PHONE_SHA256 = hashlib.sha256(PHONE.encode()).hexdigest()

    def test_title_from_name_and_no_raw_name_or_phone(self):
        out = remote.report(alerts=FakeAlerts('Олійник Віталій'), work=FakeWorkOff())
        # work off -> no network; still computed the title hash from the runtime name, never exposing it
        self.assertEqual(out['keep_id'], 5464248373)
        self.assertEqual(out['title_sha256'], hashlib.sha256('Олійник Віталій · Автопідбір UA ART'.encode()).hexdigest())
        self.assertEqual(out.get('error'), 'WORK_TG_OFF')
        blob = json.dumps(out, ensure_ascii=False)
        self.assertNotIn('Олійник', blob)
        self.assertNotIn(PHONE, blob)
        self.assertNotIn('ABCDEFGHIJKLMNOP', blob)   # the link code is never in the report

    def test_bad_code_fails(self):
        out = remote.report(alerts=FakeAlerts('Олійник Віталій', code='short'), work=FakeWorkOff())
        self.assertEqual(out['status'], 'FAIL')
        self.assertEqual(out['error'], 'CODE')

    def test_no_contact_fails(self):
        remote.PHONE_SHA256 = 'f' * 64
        out = remote.report(alerts=FakeAlerts('Олійник Віталій'), work=FakeWorkOff())
        self.assertEqual(out['status'], 'FAIL')
        self.assertEqual(out['error'], 'CONTACT_MATCHES')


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
                        now=datetime.datetime(2026, 12, 9, 17, 0, tzinfo=datetime.timezone.utc))
        self.assertEqual(out['status'], 'PASS')
        self.assertTrue(any(x == ('json', 'POST', 'schedule/') for x in calls))


class ControllerTests(unittest.TestCase):
    TASK = 'GRPFIX-20261209'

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
                    return {'status': 'PASS', 'mode': mode, 'title_set': True, 'linked': True, 'greeting_sent': True}

            receipt = c.execute(env, root=root, api=Api(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/group_fix_bind_001/20261209.json')
            self.assertEqual(receipt['tests_scope'], 'GROUP_FIX_BIND')


if __name__ == '__main__':
    unittest.main()
