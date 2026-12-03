#!/usr/bin/env python3
"""TURBO-REPLIES: only strangers' chats, redaction (public repo), receipt and controller evidence."""
import datetime
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402


class User:
    def __init__(self, **flags):
        self.bot, self.is_self, self.contact = flags.get('bot', False), flags.get('is_self', False), flags.get('contact', False)


class Message:
    def __init__(self, text, media=None):
        self.message, self.media = text, media
        self.date = datetime.datetime(2026, 12, 2, 12, 0, tzinfo=datetime.timezone.utc)


class RemoteTests(unittest.TestCase):
    def test_only_strangers(self):
        self.assertTrue(remote.responder(User()))
        for flags in ({'contact': True}, {'bot': True}, {'is_self': True}):
            self.assertFalse(remote.responder(User(**flags)))
        self.assertFalse(remote.responder(object()))

    def test_item_redacts_contacts(self):
        value = remote.item(Message('Варна-Одеса 1800$ 5 днів, пишіть @ivan_cargo або +380 67 123 45 67'))
        self.assertIn('1800$', value['text'])
        for secret in ('ivan_cargo', '123 45 67'):
            self.assertNotIn(secret, value['text'])

    def test_service_message(self):
        class Service:
            date = datetime.datetime(2026, 12, 2, tzinfo=datetime.timezone.utc)
        self.assertEqual(remote.item(Service())['text'], '')

    def test_main_writes_only_its_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            with patch.object(remote, 'HERE', home / 'pkg'), patch.object(remote, 'report', lambda: {'status': 'PASS'}), \
                 patch.object(remote.resource, 'setrlimit'), patch.object(sys, 'argv', ['x', '--run', '7']):
                self.assertEqual(remote.main(), 0)
            receipt = json.loads((home / 'pkg/runs/7/receipt-probe.json').read_text())
        self.assertEqual((receipt['status'], receipt['remote_write_count']), ('PASS', 0))

    def test_no_session_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(remote, 'HOME', Path(temp)):
            self.assertEqual(remote.report(), {'status': 'FAIL', 'error': 'FileNotFoundError'})


class ControllerTests(unittest.TestCase):
    TASK = 'TURBO-REPLIES-20261203'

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
            self.assertEqual(receipt['evidence_path'], 'cloud/turbo_replies_001/20261203.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_PROBE')


if __name__ == '__main__':
    unittest.main()
