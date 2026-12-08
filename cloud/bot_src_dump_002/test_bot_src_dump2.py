#!/usr/bin/env python3
"""BOTSRC2 source dump: full source is returned, tokens/secrets are redacted, code (numbers) is preserved."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402

SAMPLE = (
    "BOT_TOKEN = '123456789:AAFxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'\n"
    "LINK_GROUP = -10000\n"
    "app.add_handler(CommandHandler('start', start), group=min(app.handlers, default=0) - 1)\n"
    "MANAGER_CHAT_ID = 987654321\n"
)


class RedactTests(unittest.TestCase):
    def test_token_and_secret_hidden_numbers_kept(self):
        clean, count = remote.redact(SAMPLE)
        self.assertNotIn('AAFxxxx', clean)                 # token value gone
        self.assertIn("BOT_TOKEN = '<redacted>'", clean)   # token inside a TOKEN-named assignment -> redacted
        self.assertIn('LINK_GROUP = -10000', clean)        # code numbers preserved
        self.assertIn('group=min(app.handlers, default=0) - 1', clean)
        self.assertIn('MANAGER_CHAT_ID = 987654321', clean)  # a plain int assignment is NOT a secret-name match
        self.assertEqual(count, 2)

    def test_bare_token_becomes_token_marker(self):
        clean, count = remote.redact("x = '123456789:AAByyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy'\n")
        self.assertEqual(clean, "x = '<token>'\n")         # not a secret-named var -> only the token mask applies
        self.assertEqual(count, 1)


class ReportTests(unittest.TestCase):
    def test_dumps_present_files_and_marks_missing(self):
        with tempfile.TemporaryDirectory() as home:
            (Path(home) / 'run_all.py').write_text(SAMPLE, encoding='utf-8')
            value = remote.report(home=home)
            lead = value['files']['run_all.py']
            self.assertTrue(lead['present'])
            self.assertEqual(lead['redactions'], 2)
            self.assertIn("CommandHandler('start', start)", lead['source'])
            self.assertNotIn('AAFxxxx', json.dumps(value))
            self.assertFalse(value['files']['ua_order/host.py']['present'])


class ControllerTests(unittest.TestCase):
    TASK = 'BOTSRC3-20261208'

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
                    return {'status': 'PASS', 'mode': mode,
                            'files': {'lead_bot.py': {'present': True, 'source': "x = 1\n", 'redactions': 0}}}

                def json(self, method, path):
                    return [] if path == 'always_on/' else {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/bot_src_dump_002/20261208.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_SOURCE')


if __name__ == '__main__':
    unittest.main()
