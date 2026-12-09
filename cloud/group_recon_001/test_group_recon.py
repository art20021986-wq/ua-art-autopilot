#!/usr/bin/env python3
"""GRPRECON probe: report() finds the client by phone-SHA, returns PII-safe group facts, never raw name/title; no writes."""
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
    def __init__(self, name):
        self._name = name

    def contacts(self):
        return [{'id': 7, 'phone': PHONE, 'name': self._name, 'chat_id': 5464248373},
                {'id': 8, 'phone': '+380000000000', 'name': 'Інший Клієнт', 'chat_id': None}]


class FakeWork:
    BOT = 'UA_artcompany_LLC_bot'

    @staticmethod
    def _load():
        return {}   # no session -> job returns {'work': 'off'} without any network call

    @staticmethod
    def _client(session=''):
        raise AssertionError('must not build a client when session is empty')


class HelperTests(unittest.TestCase):
    def test_tokens_drops_short(self):
        self.assertEqual(remote._tokens('Олійник Віталій'), ['Олійник', 'Віталій'])

    def test_old_brand_description(self):
        self.assertTrue(remote._old_brand('UA ART COMPANY · автомобили из Кореи', 'desc'))
        self.assertTrue(remote._old_brand('desc', 'desc'))
        self.assertFalse(remote._old_brand('', 'desc'))
        self.assertFalse(remote._old_brand('щось нейтральне', 'desc'))


class ReportTests(unittest.TestCase):
    def setUp(self):
        remote.PHONE_SHA256 = hashlib.sha256(PHONE.encode()).hexdigest()

    def test_contact_found_and_no_raw_name_or_title(self):
        out = remote.report(alerts=FakeAlerts('Олійник Віталій'), work=FakeWork(),
                            text=type('T', (), {'DESCRIPTION': 'd'}))
        self.assertEqual(out['contact_matches'], 1)
        self.assertEqual(out['work'], 'off')          # no session -> no network, safe
        blob = json.dumps(out, ensure_ascii=False)
        self.assertNotIn('Олійник', blob)             # raw name never in report
        self.assertNotIn(PHONE, blob)

    def test_no_contact_fails_cleanly(self):
        remote.PHONE_SHA256 = 'f' * 64
        out = remote.report(alerts=FakeAlerts('Олійник Віталій'), work=FakeWork(),
                            text=type('T', (), {'DESCRIPTION': 'd'}))
        self.assertEqual(out['status'], 'FAIL')
        self.assertEqual(out['error'], 'CONTACT_MATCHES')


class TransportTests(unittest.TestCase):
    def test_run_uses_schedule_not_always_on(self):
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
                        now=datetime.datetime(2026, 12, 9, 16, 0, tzinfo=datetime.timezone.utc))
        self.assertEqual(out['status'], 'PASS')
        self.assertTrue(any(x == ('json', 'POST', 'schedule/') for x in calls))
        self.assertTrue(any(x == ('request', 'DELETE', 'schedule/55/') for x in calls))


class ControllerTests(unittest.TestCase):
    TASK = 'GRPRECON-20261209'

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
                    return {'status': 'PASS', 'mode': mode, 'group_count': 2, 'target_found': True}

            receipt = c.execute(env, root=root, api=Api(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/group_recon_001/20261209.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_RECON')


if __name__ == '__main__':
    unittest.main()
