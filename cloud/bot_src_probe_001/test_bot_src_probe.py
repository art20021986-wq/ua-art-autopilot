#!/usr/bin/env python3
"""BOTSRC read-only probe: structural flags are extracted and secrets are redacted; the report carries no token."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402

SAMPLE = """
import vitrina
TOKEN = "123456789:AAFxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
def build():
    app = ApplicationBuilder().token(TOKEN).build()
    _vitrina.register(app, owners)
    _register_orders(app, owners=owners)
    ua_lead_desk.register(app, owners=owners)
    app.add_handler(CommandHandler('start', v_start, filters=filters.ChatType.PRIVATE), group=0)
    return app
"""


class InspectTests(unittest.TestCase):
    def test_redact_hides_secrets(self):
        text = remote.redact("TOKEN = '123456789:AAFxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx' chat 123456789")
        self.assertNotIn('AAFxxxx', text)          # the token value is gone
        self.assertNotIn('123456789', text)        # long numbers are gone
        self.assertIn('<redacted>', text)          # a token= assignment is redacted
        self.assertEqual(remote.redact('bot 123456789:AAFyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy'),
                         'bot <token>')             # a bare token becomes <token>

    def test_inspect_extracts_structure(self):
        info = remote.inspect(SAMPLE)
        self.assertEqual(info['register_order'], ['_vitrina', '_register_orders', 'ua_lead_desk'])
        self.assertEqual(len(info['start_handlers']), 1)
        start = info['start_handlers'][0]
        self.assertEqual((start['private_filter'], start['group_filter'], start['group_arg']), (True, False, '0'))
        self.assertEqual((info['application_builds'], info['token_calls'], info['imports_vitrina']), (1, 1, True))
        self.assertNotIn('AAFxxxx', json.dumps(info))

    def test_report_over_dir(self):
        with tempfile.TemporaryDirectory() as home:
            (Path(home) / 'vitrina.py').write_text(SAMPLE, encoding='utf-8')
            value = remote.report(home=home)
            self.assertTrue(value['files']['vitrina.py']['present'])
            self.assertFalse(value['files']['lead_bot.py']['present'])
            self.assertEqual(value['total_token_calls'], 1)


class ControllerTests(unittest.TestCase):
    TASK = 'BOTSRC-20261208'

    def test_execute_adds_always_on_and_redacts(self):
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
                    if path == 'always_on/':
                        return [{'id': 266084, 'command': 'python3.10 run_all.py --token 123456789:AAFsecrettokenvaluexxxxxxxxxxxxxxxxx',
                                 'enabled': True, 'status': 'running'},
                                {'id': 270984, 'command': 'python3.10 web.py', 'enabled': True, 'status': 'running'}]
                    return {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/bot_src_probe_001/20261208.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_SOURCE')
            evidence = json.loads((root / 'cloud/bot_src_probe_001/20261208.json').read_text())
            ids = sorted(t['id'] for t in evidence['always_on'])
            self.assertEqual(ids, [266084, 270984])
            self.assertNotIn('AAFsecret', json.dumps(evidence))  # token redacted out of the command


if __name__ == '__main__':
    unittest.main()
