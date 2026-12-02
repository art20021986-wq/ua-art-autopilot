#!/usr/bin/env python3
"""TURBO-WATCH: Odesa filter, redaction (public repo), receipt and controller evidence."""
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


class Message:
    def __init__(self, text, id_=5):
        self.message, self.id = text, id_
        self.date = datetime.datetime(2026, 11, 3, 10, 0, tzinfo=datetime.timezone.utc)


class RemoteTests(unittest.TestCase):
    def test_odesa_filter_and_link(self):
        item = remote.matches_of(1122784153, Message('40HC Нинбо - Одесса 3200$ тел +38 (067) 123-45-67'))
        self.assertEqual(item['link'], 'https://t.me/c/1122784153/5')
        self.assertIn('3200$', item['text'])
        self.assertIn('[телефон]', item['text'])
        self.assertIsNone(remote.matches_of(1, Message('40HC Шанхай - Гданьск 2500$')))
        self.assertIsNotNone(remote.matches_of(1, Message('FOB Busan → ODESA 40ft')))
        self.assertIsNotNone(remote.matches_of(1, Message('Варна - Украина 40HC 1800 EUR')))

    def test_service_message_without_text(self):
        class Service:
            id = 1
        self.assertIsNone(remote.matches_of(1, Service()))

    def test_redact_contacts(self):
        text = remote.redact('Пишите @ivan_logist, ivan@mail.com, t.me/+AbcdEfghIjklMnop12, https://x.ua/a 0671234567')
        for secret in ('ivan_logist', 'ivan@mail', 'AbcdEfgh', 'x.ua', '0671234567'):
            self.assertNotIn(secret, text)

    def test_invite_pattern(self):
        self.assertEqual(remote.INVITE.findall('экспорт t.me/+H4HjjRJVbWQd6KDq2VKS0g и t.me/joinchat/AAAAbbbbCCCCdddd1'),
                         ['H4HjjRJVbWQd6KDq2VKS0g', 'AAAAbbbbCCCCdddd1'])

    def test_main_writes_only_its_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            with patch.object(remote, 'HERE', home / 'pkg'), patch.object(remote, 'report', lambda: {'status': 'PASS'}), \
                 patch.object(remote.resource, 'setrlimit'), patch.object(sys, 'argv', ['x', '--run', '7']):
                self.assertEqual(remote.main(), 0)
            receipt = json.loads((home / 'pkg/runs/7/receipt-probe.json').read_text())
        self.assertEqual((receipt['status'], receipt['remote_write_count'], receipt['safe_to_stop']), ('PASS', 0, True))

    def test_no_session_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(remote, 'HOME', Path(temp)):
            value = remote.report()
        self.assertEqual((value['status'], value['error'], value['stage']), ('FAIL', 'FileNotFoundError', 'start'))
        self.assertIn('source_remote.py', value['line'][0])


class ControllerTests(unittest.TestCase):
    TASK = 'TURBO-WATCH-20261202'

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
            self.assertEqual(receipt['evidence_path'], 'cloud/turbo_watch_001/20261202.json')


if __name__ == '__main__':
    unittest.main()
