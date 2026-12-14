#!/usr/bin/env python3
"""BOTRT3 live-build probe: introspection reports only groups/callbacks/booleans; controller writes evidence+receipt."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402


def cmd(name):
    fn = type('f', (), {'__name__': name})
    return type('CommandHandler', (), {'commands': ('start',), 'callback': fn()})()


def conv(entry_names):
    entries = [cmd(n) for n in entry_names]
    return type('ConversationHandler', (), {'entry_points': entries})()


class App:
    def __init__(self, handlers):
        self.handlers = handlers


class IntrospectTests(unittest.TestCase):
    def test_start_link_first_wins(self):
        out = remote.introspect(App({-4: [cmd('start_link')], -1: [cmd('start_screen')], 0: [cmd('_zaglushka')]}))
        self.assertTrue(out['start_link_wins'])
        self.assertEqual(out['start_link_group'], -4)
        self.assertEqual(out['first_slash_callback'], 'start_link')
        self.assertEqual([s['callback'] for s in out['slash_start']], ['start_link', 'start_screen', '_zaglushka'])

    def test_storefront_first_when_start_link_not_lowest(self):
        # the live symptom: a storefront /start sits below start_link
        out = remote.introspect(App({-9: [cmd('start_screen')], -4: [cmd('start_link')]}))
        self.assertFalse(out['start_link_wins'])
        self.assertEqual(out['first_slash_callback'], 'start_screen')
        self.assertEqual(out['first_slash_group'], -9)
        self.assertEqual(out['start_link_group'], -4)

    def test_conversation_start_entry_detected(self):
        out = remote.introspect(App({-1: [conv(['start_screen'])]}))
        self.assertEqual(out['slash_start'], [{'group': -1, 'kind': 'conv', 'callback': 'start_screen'}])

    def test_report_only_structural_fields(self):
        out = remote.introspect(App({-4: [cmd('start_link')]}))
        self.assertEqual(set(out) - {'groups', 'slash_start', 'start_link_group', 'start_link_registered',
                                     'first_slash_group', 'first_slash_callback', 'start_link_wins'}, set())


class ExecuteTests(unittest.TestCase):
    TASK = 'BOTRT3-20261208'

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
                            'live_build': {'slash_start': [{'group': -9, 'kind': 'cmd', 'callback': 'start_screen'}],
                                           'start_link_wins': False},
                            'fresh_build': {'slash_start': [{'group': -4, 'kind': 'cmd', 'callback': 'start_link'}],
                                            'start_link_wins': True},
                            'matches_fresh': False}

                def json(self, method, path):
                    return [] if path == 'always_on/' else {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/bot_runtime_probe_003/20261208.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_LIVE_BUILD')
            ev = json.loads((root / 'cloud/bot_runtime_probe_003/20261208.json').read_text())
            self.assertFalse(ev['matches_fresh'])


if __name__ == '__main__':
    unittest.main()
