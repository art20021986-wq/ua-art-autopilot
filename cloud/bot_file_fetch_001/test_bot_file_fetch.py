#!/usr/bin/env python3
"""BOTSRC-FILES file-fetch: source is returned via Files API, secrets redacted so the dump guard passes."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402

SAMPLE = (
    "BOT_TOKEN = '123456789:AAFxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'\n"
    "x = '987654321:AAByyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy'\n"
    "# note: -----BEGIN RSA PRIVATE KEY----- inline marker\n"
    "cfg = {'private_key': 1}\n"
    "app = build_application()\n"
    "app.run_polling()\n"
)
PEM_SAMPLE = "k = '''-----BEGIN PRIVATE KEY-----\nAAAABBBBCCCC\n-----END PRIVATE KEY-----'''\n"


class RedactTests(unittest.TestCase):
    def test_redaction_defeats_the_dump_guard(self):
        clean, count = c.redact(SAMPLE + PEM_SAMPLE)
        self.assertNotIn('AAFxxxx', clean)
        self.assertNotIn('AAByyyy', clean)
        self.assertIn("BOT_TOKEN = '<redacted>'", clean)
        self.assertIn("x = '<token>'", clean)
        self.assertIn('<key-block>', clean)
        self.assertIn('app = build_application()', clean)   # code preserved
        self.assertIn('app.run_polling()', clean)
        self.assertIsNone(c.SECRET.search(clean))           # guard would pass
        self.assertGreaterEqual(count, 4)


class ExecuteTests(unittest.TestCase):
    TASK = 'BOTSRC-FILES-20261208'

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
                def read_home(self, name, missing=True):
                    return (SAMPLE + PEM_SAMPLE).encode() if name == 'run_all.py' else None

            receipt = c.execute(env, root=root, api=FakeAPI())
            self.assertEqual(receipt['evidence_path'], 'cloud/bot_file_fetch_001/20261208.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_FILE_FETCH')
            ev = json.loads((root / 'cloud/bot_file_fetch_001/20261208.json').read_text())
            self.assertTrue(ev['files']['run_all.py']['present'])
            self.assertIn('build_application()', ev['files']['run_all.py']['source'])
            self.assertFalse(ev['files']['ua_order/host.py']['present'])
            self.assertNotIn('AAFxxxx', json.dumps(ev))


if __name__ == '__main__':
    unittest.main()
