#!/usr/bin/env python3
"""BOTPROC probe: extract lock/log paths from start_safe source, stat files, parse log tail for marker timestamps."""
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


class ExtractPathsTests(unittest.TestCase):
    def test_lock_and_log_names_extracted(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / 'start_safe.py').write_text(
                "import os, fcntl\nBASE='/home/Carix'\n"
                "def main():\n"
                "    s = open(os.path.join(BASE, 'start_safe.lock'), 'a', encoding='utf-8')\n"
                "    fcntl.flock(s.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
                "import logging\n"
                "logging.basicConfig(filename=os.path.join(BASE, 'bot.log'))\n")
            out = remote.extract_paths(home)
            self.assertIn('start_safe.lock', out['lock_names'])
            self.assertIn('bot.log', out['log_names'])


class StatAndScanTests(unittest.TestCase):
    def test_stat_and_dir_scan(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / 'start_safe.lock').write_text('')
            (home / 'bot.log').write_text('x')
            (home / 'notes.txt').write_text('ignore me')
            st = remote.stat_file(home / 'start_safe.lock')
            self.assertTrue(st['exists'])
            self.assertIn('mtime', st)
            names = {Path(e['path']).name for e in remote.scan_dir(home) if 'path' in e}
            self.assertIn('start_safe.lock', names)
            self.assertIn('bot.log', names)
            self.assertNotIn('notes.txt', names)

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as temp:
            st = remote.stat_file(Path(temp) / 'nope.lock')
            self.assertFalse(st['exists'])


class ParseLogTests(unittest.TestCase):
    def test_marker_timestamps_no_raw_text(self):
        with tempfile.TemporaryDirectory() as temp:
            log = Path(temp) / 'bot.log'
            log.write_text(
                "2026-12-09 08:48:26 INFO start_safe booting, singleton acquired\n"
                "2026-12-09 08:48:27 INFO apply_all done; patch_register_hook ok\n"
                "2026-12-09 08:48:28 INFO автопоиск: register handlers\n"
                "2026-12-09 08:48:29 INFO Updater start_polling SECRETNAME +380991112233\n")
            res = remote.parse_log(log)
            self.assertEqual(res['first_ts'], '2026-12-09T08:48:26Z')
            self.assertEqual(res['last_ts'], '2026-12-09T08:48:29Z')
            self.assertEqual(res['marker_last_ts']['startup'], '2026-12-09T08:48:26Z')
            self.assertEqual(res['marker_last_ts']['polling'], '2026-12-09T08:48:29Z')
            # PII-safe: no raw line content (names/phones) leaks into the result
            blob = json.dumps(res, ensure_ascii=False)
            self.assertNotIn('SECRETNAME', blob)
            self.assertNotIn('380991112233', blob)


class RecentFilesTests(unittest.TestCase):
    def test_recent_only_and_digits_masked(self):
        import os
        import time
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / 'client_99999.json').write_text('x')
            (home / 'stale.lock').write_text('')
            os.utime(home / 'stale.lock', (time.time() - 99999, time.time() - 99999))
            names = [e['name'] for e in remote.recent_files(home)]
            self.assertIn('client_<n>.json', names)   # digits masked
            self.assertNotIn('stale.lock', names)      # too old, excluded


class LogProbeTests(unittest.TestCase):
    def test_markers_keep_groups_mask_ids_and_identify_handler(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / 'zapusk_log.txt').write_text(
                "2026-12-09 08:48:10 register ua_lot_alerts start_link group=-4\n"
                "2026-12-09 08:48:10 client_ui start_screen group=-1 token=123456789012\n"
                "2026-12-09 08:48:11 noise line without markers\n")
            (home / 'vitrina_log.txt').write_text(
                "2026-12-09 09:20:19 vitrina answered /start from 987654321 'Привіт Віталій'\n")
            markers = remote.log_markers(home / 'zapusk_log.txt')['marker_lines']
            joined = '\n'.join(markers)
            self.assertIn('group=-4', joined)       # group numbers kept
            self.assertIn('start_link', joined)
            self.assertNotIn('123456789012', joined)  # 7+ digit id masked
            self.assertNotIn('noise line', joined)     # non-marker lines dropped
            wa = remote.who_answered_start(home)
            self.assertIn('vitrina_log.txt', wa['hits'])
            blob = json.dumps(wa, ensure_ascii=False)
            self.assertNotIn('Привіт', blob)           # no raw content, timestamp only
            self.assertNotIn('987654321', blob)


class WindowEventsTests(unittest.TestCase):
    def test_window_keywords_only_no_pii(self):
        with tempfile.TemporaryDirectory() as temp:
            log = Path(temp) / 'svyaz_log.txt'
            log.write_text(
                "2026-12-09 09:20:18 start_link привязка: неверный код bad_code, клиент Віталій 987654321\n"
                "2026-12-09 09:20:19 ApplicationHandlerStop\n"
                "2026-12-08 09:20:18 other day must be ignored\n")
            res = remote.window_events(log)
            self.assertEqual(len(res['events']), 2)   # only 2026-12-09 lines in window
            kws0 = res['events'][0]['kws']
            self.assertIn('code', kws0)
            self.assertIn('start_link', kws0)
            self.assertIn('stop', res['events'][1]['kws'])
            blob = json.dumps(res, ensure_ascii=False)
            self.assertNotIn('Віталій', blob)      # no name
            self.assertNotIn('987654321', blob)     # no id


class WindowContentTests(unittest.TestCase):
    def test_keeps_exception_class_masks_ids_and_quotes(self):
        with tempfile.TemporaryDirectory() as temp:
            log = Path(temp) / 'svyaz_log.txt'
            log.write_text(
                "2026-12-09 09:20:11 привязка не выполнена: OperationalError('database is locked') client 12345678\n"
                "2026-12-09 09:25:00 outside window\n")
            res = remote.window_content(log)
            self.assertEqual(len(res['lines']), 1)
            line = res['lines'][0]
            self.assertIn('OperationalError', line)   # exception class kept (diagnostic)
            self.assertNotIn('12345678', line)          # id masked
            self.assertNotIn('database is locked', line)  # quoted message masked


class TransportTests(unittest.TestCase):
    def test_run_uses_schedule(self):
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


class ControllerTests(unittest.TestCase):
    TASK = 'BOTPROC-20261209'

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
                    return {'status': 'PASS', 'mode': mode, 'lock_files': []}

                def json(self, method, path):
                    return [] if path == 'always_on/' else {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=Api(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/bot_proc_probe_001/20261209.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_PROCESS_LIVENESS')


if __name__ == '__main__':
    unittest.main()
