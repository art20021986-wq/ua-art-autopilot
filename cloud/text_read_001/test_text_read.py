#!/usr/bin/env python3
"""TEXTREAD probe: analyse() returns verbatim allow-listed names only, masks tokens/long numbers, never executes."""
import datetime
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402
import transport as t  # noqa: E402

SAMPLE = (
    "import telegram\n"
    "CHANGE_URL = 'https://ua-art.example/criteria'\n"
    "CHANGE_BUTTON = 'Змінити критерії пошуку'\n"
    "WAIT = 'На жаль, за вашим запитом автомобіль поки не знайдено.'\n"
    "SECRET_TOKEN = '123456789:AAABBBCCCDDDEEEFFFGGGHHHIIIJJJKKKLLL'\n"
    "ADMIN_CHAT = -1001234567890\n"
    "def hello(name):\n"
    "    return 'Вітаємо, %s! 👋' % name\n"
    "def welcome(name, rule, first, purchase, greeted):\n"
    "    return 'За вашим запитом: ' + rule\n"
)


class AnalyseTests(unittest.TestCase):
    def test_allow_listed_names_returned_verbatim(self):
        out = remote.analyse(SAMPLE)
        self.assertIn('hello', out['extracted'])
        self.assertIn('welcome', out['extracted'])
        self.assertIn('Вітаємо, %s! 👋', out['extracted']['hello'])
        self.assertIn('Змінити критерії пошуку', out['extracted']['CHANGE_BUTTON'])
        self.assertIn('поки не знайдено', out['extracted']['WAIT'])

    def test_non_allow_listed_values_not_returned(self):
        out = remote.analyse(SAMPLE)
        self.assertNotIn('SECRET_TOKEN', out['extracted'])
        self.assertNotIn('ADMIN_CHAT', out['extracted'])
        # the secret token's value never appears anywhere in the report
        self.assertNotIn('AAABBBCCCDDDEEEFFFGGGHHHIIIJJJKKKLLL', json.dumps(out, ensure_ascii=False))

    def test_names_list_has_identifiers_only(self):
        out = remote.analyse(SAMPLE)
        self.assertIn('SECRET_TOKEN', out['names'])   # the NAME is listed (identifier only)
        self.assertIn('hello', out['names'])

    def test_token_and_long_numbers_masked_inside_returned_text(self):
        sample = "WAIT = 'code 123456789:AAABBBCCCDDDEEEFFFGGGHHHIIIJJJKKKLLL id 1001234567890'\n"
        out = remote.analyse(sample)
        self.assertNotIn('123456789:AAABBBCCCDDDEEEFFFGGGHHHIIIJJJKKKLLL', out['extracted']['WAIT'])
        self.assertNotIn('1001234567890', out['extracted']['WAIT'])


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
                        now=datetime.datetime(2026, 12, 9, 14, 0, tzinfo=datetime.timezone.utc))
        self.assertEqual(out['status'], 'PASS')
        self.assertTrue(any(x == ('json', 'POST', 'schedule/') for x in calls))
        self.assertTrue(any(x == ('request', 'DELETE', 'schedule/55/') for x in calls))
        self.assertFalse(any('always_on' in str(x) for x in calls))


class ControllerTests(unittest.TestCase):
    TASK = 'TEXTREAD-20261209'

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
                    return {'status': 'PASS', 'mode': mode, 'module': 'ua_lot_alerts_telegram.py',
                            'present': True, 'extracted': {'WAIT': 'x'}, 'names': ['WAIT']}

            receipt = c.execute(env, root=root, api=Api(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/text_read_001/20261209.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_TEXT')
            self.assertEqual(receipt['status'], 'FINISHED')


if __name__ == '__main__':
    unittest.main()
