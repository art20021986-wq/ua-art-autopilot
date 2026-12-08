#!/usr/bin/env python3
"""BOTSRC3 structure probe: structure flags are returned, the raw source never is, long numbers/tokens are masked."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402

SAMPLE = (
    "import runpy\n"
    "from lead_bot import build_application\n"
    "BOT_TOKEN = '123456789:AAFxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'\n"
    "MANAGER_CHAT_ID = -1009876543210\n"
    "def register(app, owners):\n"
    "    app.add_handler(CommandHandler('start', start_link,\n"
    "        filters=filters.ChatType.GROUPS & filters.Regex(START)), group=-10000)\n"
    "    _vitrina.register(app, owners)\n"
    "    app.add_handler(CommandHandler('start', _zaglushka), group=0)\n"
    "app = build_application()\n"
    "app.run_polling()\n"
)


class AnalyseTests(unittest.TestCase):
    def test_structure_without_source_and_with_masking(self):
        out = remote.analyse(SAMPLE)
        blob = json.dumps(out)
        self.assertNotIn('AAFxxxx', blob)                       # token value never present
        self.assertNotIn('9876543210', blob)                    # long id never present (masked)
        self.assertIn('runpy', out['imports'])
        self.assertIn('lead_bot', out['imports'])
        self.assertEqual(out['builds']['build_application'], 2)  # import line + the call
        self.assertEqual(out['builds']['run_polling'], 1)
        self.assertEqual(out['builds']['run_module'], 1)         # runpy
        starts = [s for s in out['signals'] if s['kind'] == 'command_start']
        self.assertEqual(len(starts), 2)
        self.assertEqual(starts[0]['callback'], 'start_link')
        self.assertEqual(starts[0]['group'], -10000)            # literal group kept as int (structural)
        self.assertEqual(starts[0]['chat_type'], ['GROUPS'])
        self.assertEqual(starts[1]['callback'], '_zaglushka')
        self.assertEqual(starts[1]['group'], 0)
        regs = [s for s in out['signals'] if s['kind'] == 'register_call']
        self.assertEqual(regs[0]['registers'], '_vitrina')
        # snippets are structural lines only: long numbers AND string-literal contents masked
        snippets = json.dumps([s.get('snippet') for s in out['signals']])
        self.assertIn('group=-<num>', snippets)
        self.assertIn('<str>', snippets)                        # quoted contents masked
        self.assertNotIn("'start'", snippets)                   # the raw literal is gone (callback field keeps it)
        self.assertNotIn('MANAGER_CHAT', snippets)              # non-structural line never emitted

    def test_signals_are_in_file_order(self):
        out = remote.analyse(SAMPLE)
        lines = [s['line'] for s in out['signals']]
        self.assertEqual(lines, sorted(lines))


class ReportTests(unittest.TestCase):
    def test_report_marks_missing_and_omits_source(self):
        with tempfile.TemporaryDirectory() as home:
            (Path(home) / 'run_all.py').write_text(SAMPLE, encoding='utf-8')
            value = remote.report(home=home)
            lead = value['files']['run_all.py']
            self.assertTrue(lead['present'])
            self.assertNotIn('source', lead)                    # the full source is never returned
            self.assertIn('signals', lead)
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
                            'files': {'run_all.py': {'present': True, 'bytes': 7,
                                                     'signals': [{'line': 1, 'kind': 'run', 'snippet': 'app.run_polling()'}],
                                                     'imports': ['lead_bot'], 'redactions': 0}}}

                def json(self, method, path):
                    return [] if path == 'always_on/' else {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/bot_src_dump_002/20261208.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_SOURCE')
            evidence = json.loads((root / 'cloud/bot_src_dump_002/20261208.json').read_text())
            self.assertNotIn('source', json.dumps(evidence['files']))


if __name__ == '__main__':
    unittest.main()
