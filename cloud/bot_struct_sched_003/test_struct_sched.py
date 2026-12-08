#!/usr/bin/env python3
"""BOTSCHED3 probe: analyse() adds group_expr + command (guarded, non-secret); all other masking unchanged."""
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


class AnalyseFieldsTests(unittest.TestCase):
    def test_group_expr_and_command_extracted(self):
        sample = (
            "app.add_handler(CommandHandler('start', start_link,\n"
            "    filters=filters.ChatType.GROUPS & filters.Regex(START)), group=min(app.handlers, default=0) - 1)\n"
            "app.add_handler(CommandHandler('start', desk_start), group=-1)\n"
            "app.add_handler(MessageHandler(f, answered), group=ANSWERS)\n"
        )
        sig = remote.analyse(sample)['signals']
        by_line = {s['line']: s for s in sig}
        self.assertEqual(by_line[1]['command'], 'start')
        self.assertEqual(by_line[1]['group_expr'], 'min(app.handlers, default=0) - 1')   # parens balanced, add_handler ')' stripped
        self.assertEqual(by_line[1]['callback'], 'start_link')
        self.assertEqual(by_line[3]['command'], 'start')
        self.assertEqual(by_line[3]['group_expr'], '-1')
        self.assertEqual(by_line[3]['group'], -1)
        self.assertEqual(by_line[4]['group_expr'], 'ANSWERS')

    def test_group_expr_rejects_quotes_and_long_text(self):
        # a group= with a quoted string literal must NOT be emitted as group_expr (quote guard)
        sig = remote.analyse("app.add_handler(h, group='weird' + x)\n")['signals']
        self.assertNotIn('group_expr', sig[0])

    def test_command_masked_when_not_name_shaped(self):
        # a non-command-shaped literal (spaces) is NOT surfaced as command and is masked in the snippet
        sig = remote.analyse("app.add_handler(CommandHandler('two words', cb), group=0)\n")['signals'][0]
        self.assertNotIn('command', sig)
        self.assertNotIn('two words', json.dumps(sig))
        self.assertIn('<str>', sig['snippet'])

    def test_long_numbers_still_masked(self):
        sig = remote.analyse("CHANNEL = -1001234567890\napp.add_handler(CommandHandler('start', s), group=0)\n")
        self.assertNotIn('1001234567890', json.dumps(sig))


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
                        now=datetime.datetime(2026, 12, 8, 14, 0, tzinfo=datetime.timezone.utc))
        self.assertEqual(out['status'], 'PASS')
        self.assertTrue(any(x == ('json', 'POST', 'schedule/') for x in calls))
        self.assertTrue(any(x == ('request', 'DELETE', 'schedule/55/') for x in calls))
        self.assertFalse(any('always_on' in str(x) for x in calls))


class ControllerTests(unittest.TestCase):
    TASK = 'BOTSCHED3-20261208'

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
                    return {'status': 'PASS', 'mode': mode, 'files': {'lead_bot.py': {'present': True, 'signals': []}}}

                def json(self, method, path):
                    return [] if path == 'always_on/' else {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=Api(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/bot_struct_sched_003/20261208.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_STRUCTURE')


if __name__ == '__main__':
    unittest.main()
