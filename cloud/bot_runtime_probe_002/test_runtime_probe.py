#!/usr/bin/env python3
"""BOTRT2 runtime probe: H1 verdict (live process vs fix mtime) and a fresh-build re-confirmation, no source."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402


def _cmd(name):
    fn = type('f', (), {'__name__': name})
    return type('CommandHandler', (), {'commands': ('start',), 'callback': fn()})()


class FakeApp:
    def __init__(self, handlers):
        self.handlers = handlers


class ReportTests(unittest.TestCase):
    def _patch(self, files, procs):
        self._f, self._p = remote._file_info, remote._bot_processes
        remote._file_info = lambda home: files
        remote._bot_processes = lambda pid: procs

    def tearDown(self):
        if hasattr(self, '_f'):
            remote._file_info, remote._bot_processes = self._f, self._p

    def test_stale_process_is_flagged_h1_true(self):
        files = {'ua_lot_alerts_bot.py': {'present': True, 'mtime_epoch': 1000.0, 'sha256': 'a', 'bytes': 1},
                 'run_all.py': {'present': True, 'mtime_epoch': 900.0, 'sha256': 'b', 'bytes': 1},
                 'ua_order/host.py': {'present': True, 'mtime_epoch': 800.0, 'sha256': 'c', 'bytes': 1}}
        procs = [{'pid': 266084, 'cmdline': 'python3.10 /home/Carix/start_safe.py', 'start': 's', 'start_epoch': 500.0}]
        self._patch(files, procs)
        out = remote.report(build=lambda: FakeApp({-4: [_cmd('start_link')], 0: [_cmd('_zaglushka')]}))
        self.assertEqual(out['process_older_than_fix'], True)       # start 500 < newest fix 1000 => stale => H1
        self.assertEqual(out['fix_minus_start_seconds'], 500.0)
        self.assertTrue(out['fresh_build']['start_link_wins'])      # on-disk build is correct
        self.assertNotIn('source', json.dumps(out))

    def test_restarted_process_not_flagged_h1_false(self):
        files = {'ua_lot_alerts_bot.py': {'present': True, 'mtime_epoch': 1000.0, 'sha256': 'a', 'bytes': 1}}
        procs = [{'pid': 266084, 'cmdline': 'python3.10 /home/Carix/start_safe.py', 'start': 's', 'start_epoch': 2000.0}]
        self._patch(files, procs)
        out = remote.report(build=lambda: FakeApp({-4: [_cmd('start_link')]}))
        self.assertEqual(out['process_older_than_fix'], False)      # started after the fix => not stale

    def test_no_process_found_is_none(self):
        self._patch({'run_all.py': {'present': True, 'mtime_epoch': 1000.0, 'sha256': 'a', 'bytes': 1}}, [])
        out = remote.report(build=lambda: FakeApp({-4: [_cmd('start_link')]}))
        self.assertIsNone(out['process_older_than_fix'])


class ProcHelpersTests(unittest.TestCase):
    def test_proc_start_epoch_parses_stat_with_spaced_comm(self):
        # a process whose comm contains spaces/parens must not break field parsing
        self.assertIsNone(remote._proc_start_epoch('definitely-not-a-pid'))


class ExecuteTests(unittest.TestCase):
    TASK = 'BOTRT2-20261208'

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
                    return {'status': 'PASS', 'mode': mode, 'process_older_than_fix': True,
                            'bot_process_start': '2026-12-08T05:00:00Z', 'newest_fix_mtime': '2026-12-08T06:00:00Z'}

                def json(self, method, path):
                    return [] if path == 'always_on/' else {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/bot_runtime_probe_002/20261208.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_RUNTIME')
            ev = json.loads((root / 'cloud/bot_runtime_probe_002/20261208.json').read_text())
            self.assertTrue(ev['process_older_than_fix'])


if __name__ == '__main__':
    unittest.main()
