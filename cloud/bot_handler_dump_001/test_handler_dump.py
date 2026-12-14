#!/usr/bin/env python3
"""BOTHDUMP probe: masking, bodies, entrypoint-structure, client detection, handler dump, transport, controller."""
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


class MaskTests(unittest.TestCase):
    def test_token_long_number_and_string_contents_masked(self):
        masked = remote.mask("token='123456:ABCDEFGHIJKLMNOPQRSTUVWXYZ012345' id=-1001234567890 \"secret\"")
        self.assertNotIn('123456:ABCDEFGHIJKLMNOPQRSTUVWXYZ012345', masked)
        self.assertNotIn('1001234567890', masked)
        self.assertIn('<str>', masked)


class FunctionBodiesTests(unittest.TestCase):
    def test_body_extracted_and_masked(self):
        text = ("import os\n"
                "def apply_all():\n"
                "    patch_bot_methods(app)\n"
                "    token = '123456:ABCDEFGHIJKLMNOPQRSTUVWXYZ012345'\n"
                "def main():\n"
                "    pass\n")
        bodies = remote.function_bodies(text, ('apply_all',))
        self.assertIn('apply_all', bodies)
        self.assertNotIn('main', bodies)
        joined = '\n'.join(bodies['apply_all'])
        self.assertIn('patch_bot_methods', joined)
        self.assertNotIn('123456:ABCDEFGHIJKLMNOPQRSTUVWXYZ012345', joined)


class IsClientAppTests(unittest.TestCase):
    def test_detects_client_modules(self):
        def cb():
            pass
        cb.__module__ = 'client_ui'

        class H:
            callback = staticmethod(cb)

        class App:
            handlers = {0: [H()]}
        self.assertTrue(remote._is_client_app(App()))

        def other():
            pass
        other.__module__ = 'team_bot'

        class H2:
            callback = staticmethod(other)

        class App2:
            handlers = {0: [H2()]}
        self.assertFalse(remote._is_client_app(App2()))


class EntryStructureTests(unittest.TestCase):
    def test_spawn_build_and_bodies(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / 'start_safe.py').write_text(
                "import runpy\n"
                "def apply_all():\n"
                "    patch_register_hook()\n"
                "def main():\n"
                "    apply_all()\n"
                "    runpy.run_path('run_all.py', run_name='__main__')\n"
                "if __name__ == '__main__':\n    main()\n")
            (home / 'run_all.py').write_text(
                "def run_bots():\n"
                "    app = lead_bot.build_application()\n"
                "    app.run_polling()\n")
            out = remote.read_entry_structure(home)
            self.assertTrue(out['start_safe.py']['spawns_child'])   # runpy flagged
            self.assertIn('apply_all', out['start_safe.py']['bodies'])
            self.assertIn('main', out['start_safe.py']['bodies'])
            self.assertIn('run_bots', out['run_all.py']['bodies'])

    def test_absent_file_marked(self):
        with tempfile.TemporaryDirectory() as temp:
            out = remote.read_entry_structure(Path(temp))
            self.assertFalse(out['start_safe.py']['present'])


class TargetAndReplyScanTests(unittest.TestCase):
    def test_target_assignment_extracted(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / 'start_safe.py').write_text(
                "import os\nBASE='/home/x'\nTARGET = os.path.join(BASE, 'run_all.py')\n"
                "def main():\n    pass\n")
            (home / 'run_all.py').write_text("def run_bots():\n    pass\n")
            out = remote.read_entry_structure(home)
            self.assertIn('target_assignment', out['start_safe.py'])
            self.assertIn('TARGET', out['start_safe.py']['target_assignment'])

    def test_reply_scan_finds_by_sha8(self):
        import types
        import hashlib
        import sys
        target_text = 'Z' * 97
        want = hashlib.sha256((remote.REPLY_SALT + target_text).encode()).hexdigest()[:8]
        mod = types.ModuleType('ua_order')
        mod.SOME_TEXT = target_text
        mod.MENU = {'hint': 'short'}
        sys.modules['ua_order'] = mod
        try:
            saved = remote.REPLY_TARGET_SHA8
            remote.REPLY_TARGET_SHA8 = want
            res = remote.scan_reply_source()
            names = [(m['module'], m['attr']) for m in res['matches']]
            self.assertIn(('ua_order', 'SOME_TEXT'), names)
        finally:
            remote.REPLY_TARGET_SHA8 = saved
            del sys.modules['ua_order']


class DumpHandlersTests(unittest.TestCase):
    def _app(self):
        def start_link(u, ctx):
            pass

        def start_screen(u, ctx):
            pass

        def _zaglushka(u, ctx):
            pass

        class Filt:
            def __init__(self, name):
                self.name = name

            def __repr__(self):
                return '<Filt %s>' % self.name

        class H:
            def __init__(self, cb, commands=None, filters=None):
                self.callback = cb
                if commands is not None:
                    self.commands = commands
                self.filters = filters

        class App:
            pass

        app = App()
        app.handlers = {
            -4: [H(start_link, commands=frozenset({'start'}), filters=Filt('filters.ChatType.GROUPS'))],
            -1: [H(start_screen, commands=frozenset({'start'}), filters=None)],
            0: [H(_zaglushka, commands=frozenset({'start'}))],
        }
        return app

    def test_groups_sorted_and_watch_located(self):
        out = remote.dump_handlers(self._app())
        self.assertEqual(out['group_keys'], [-4, -1, 0])
        self.assertEqual(out['watch_groups']['start_link'], [-4])
        self.assertEqual(out['watch_groups']['start_screen'], [-1])
        self.assertEqual(out['watch_groups']['_zaglushka'], [0])
        self.assertEqual(out['start_command_groups'], [-4, -1, 0])
        first = out['groups'][0]
        self.assertEqual(first['group'], -4)
        self.assertIn('GROUPS', first['handlers'][0]['chat_types'])
        self.assertIn('start_link', first['handlers'][0]['callback'])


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
    TASK = 'BOTHDUMP-20261209-R2'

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
                    return {'status': 'PASS', 'mode': mode,
                            'runtime': {'captured_strategy': 'start_safe_main', 'attempts': []}}

                def json(self, method, path):
                    return [] if path == 'always_on/' else {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=Api(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/bot_handler_dump_001/20261209-R2.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_RUNTIME_HANDLER_DUMP')


if __name__ == '__main__':
    unittest.main()
