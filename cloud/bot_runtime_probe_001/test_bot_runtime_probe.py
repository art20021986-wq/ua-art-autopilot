#!/usr/bin/env python3
"""BOTRT runtime probe: report() reads app.handlers and tells whether start_link is registered and wins /start."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402


# Stand-ins whose class names match what PTB uses (report() keys off type(handler).__name__).
class CommandHandler:
    def __init__(self, command, callback):
        self.commands = frozenset({command})
        self.callback = callback


class ConversationHandler:
    def __init__(self, entry_points):
        self.entry_points = entry_points


class App:
    def __init__(self, handlers):
        self.handlers = handlers


def _fn(name):
    f = lambda *a, **k: None  # noqa: E731
    f.__name__ = name
    return f


class ReportTests(unittest.TestCase):
    def _app_with_start_link(self):
        storefront = ConversationHandler([CommandHandler('start', _fn('storefront_start'))])
        zaglushka = CommandHandler('start', _fn('_zaglushka'))
        link = CommandHandler('start', _fn('start_link'))
        return App({0: [storefront, zaglushka], -3: [link]})

    def test_start_link_registered_and_wins(self):
        value = remote.report(build=self._app_with_start_link)
        self.assertTrue(value['start_link_registered'])
        self.assertEqual(value['start_link_group'], -3)
        self.assertEqual(value['first_slash_group'], -3)
        self.assertTrue(value['start_link_wins'])
        self.assertEqual(value['slash_start'][0], {'group': -3, 'kind': 'cmd', 'callback': 'start_link'})

    def test_start_link_absent_is_reported(self):
        storefront = ConversationHandler([CommandHandler('start', _fn('storefront_start'))])
        value = remote.report(build=lambda: App({0: [storefront]}))
        self.assertFalse(value['start_link_registered'])
        self.assertFalse(value['start_link_wins'])
        self.assertEqual(value['first_slash_group'], 0)

    def test_storefront_below_start_link_does_not_win(self):
        storefront = CommandHandler('start', _fn('storefront_start'))
        link = CommandHandler('start', _fn('start_link'))
        value = remote.report(build=lambda: App({-5: [storefront], -3: [link]}))
        self.assertTrue(value['start_link_registered'])
        self.assertEqual(value['start_link_group'], -3)
        self.assertEqual(value['first_slash_group'], -5)   # storefront lower → it wins, not start_link
        self.assertFalse(value['start_link_wins'])

    def test_build_none_fails(self):
        value = remote.report(build=lambda: None)
        self.assertEqual((value['status'], value['error']), ('FAIL', 'BUILD_RETURNED_NONE'))


class ControllerTests(unittest.TestCase):
    TASK = 'BOTRT-20261208'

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
                    return {'status': 'PASS', 'mode': mode, 'start_link_registered': True}

                def json(self, method, path):
                    return [] if path == 'always_on/' else {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/bot_runtime_probe_001/20261208.json')


if __name__ == '__main__':
    unittest.main()
