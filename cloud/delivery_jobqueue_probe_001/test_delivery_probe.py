#!/usr/bin/env python3
"""DELIVPROBE read-only probe tests: delivery job_queue verdict, match audit, PII-safe reporting."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402


class FakeJob:
    def __init__(self, name):
        self.name = name


class FakeJobQueue:
    def __init__(self, names):
        self._names = list(names)

    def get_jobs_by_name(self, name):
        return [FakeJob(name)] if name in self._names else []

    def jobs(self):
        return [FakeJob(n) for n in self._names]


class FakeApp:
    def __init__(self, job_queue):
        self.job_queue = job_queue


class ReportTests(unittest.TestCase):
    def setUp(self):
        self._saved = {name: getattr(remote, name) for name in
                       ('_ptb_extra', '_bot_processes', '_log_scan', '_alwayson_log', '_code_state', '_match_audit')}
        remote._alwayson_log = lambda: {'status': 'read', 'file': 'alwayson-log-266084.log',
                                        'markers': {'scheduler_started': {'count': 1, 'last': '2026-12-21T03:08:00Z ...'}}}
        remote._ptb_extra = lambda: {'telegram_version': '22.8', 'jobqueue_importable': True, 'apscheduler_present': True}
        remote._bot_processes = lambda pid: []
        remote._log_scan = lambda: {'status': 'scanned', 'autopoisk_tail': [],
                                    'files': [{'file': 'avtoperedacha_log.txt', 'bytes': 10, 'tail_scanned': 10,
                                               'count_no_job_queue': 0, 'count_not_connected': 0, 'count_autopoisk': 0,
                                               'auto_sent': 0, 'auto_check_fail': 0}]}
        remote._code_state = lambda: {'ua_lot_alerts_bot.py': {'present': True, 'mtime_epoch': 100.0},
                                      'newest_code_mtime': '2026-12-20T00:00:00Z'}
        remote._match_audit = lambda: {'status': 'ok', 'published_lots': 50, 'linked_groups': 1,
                                       'groups': [{'chat_id': -5109741631, 'is_purchase': False,
                                                   'requests': [{'request_index': 0, 'welcomed': True,
                                                                 'found': 3, 'unposted': 3}]}]}

    def tearDown(self):
        for name, value in self._saved.items():
            setattr(remote, name, value)

    def test_job_queue_missing_is_the_root(self):
        out = remote.report(build=lambda: FakeApp(None))
        self.assertTrue(out['delivery_build']['build_ok'])
        self.assertTrue(out['delivery_build']['job_queue_is_none'])
        self.assertNotIn('job__ua-lot-alerts-004', out['delivery_build'])

    def test_job_queue_present_reads_both_jobs(self):
        out = remote.report(build=lambda: FakeApp(FakeJobQueue(['ua-lot-alerts-004', 'ua-lot-alerts-fresh-001'])))
        build = out['delivery_build']
        self.assertFalse(build['job_queue_is_none'])
        self.assertTrue(build['job__ua-lot-alerts-004'])
        self.assertTrue(build['job__ua-lot-alerts-fresh-001'])
        self.assertIn('ua-lot-alerts-004', build['scheduled_job_names'])

    def test_match_audit_surfaces_unposted_backlog(self):
        out = remote.report(build=lambda: FakeApp(None))
        group = out['match_audit']['groups'][0]
        self.assertEqual(group['chat_id'], -5109741631)
        self.assertEqual(group['requests'][0]['found'], 3)
        self.assertEqual(group['requests'][0]['unposted'], 3)

    def test_build_failure_is_captured_not_raised(self):
        def boom():
            raise RuntimeError('kaboom')
        out = remote.report(build=boom)
        self.assertFalse(out['delivery_build']['build_ok'])
        self.assertTrue(out['delivery_build']['build_error'].startswith('RuntimeError'))

    def test_report_carries_no_token_or_phone(self):
        text = json.dumps(remote.report(build=lambda: FakeApp(None)), ensure_ascii=False)
        self.assertNotRegex(text, r'\d{5,}:[A-Za-z0-9_-]{30,}')
        self.assertNotIn('+380', text)


class HelperTests(unittest.TestCase):
    def test_redact_masks_token_phone_email_keeps_timestamp(self):
        line = '2026-12-21 10:17:34 автопоиск: отправлено 123456789012 +380992222002 a@b.com 1234567890:AAH' + 'x' * 30
        red = remote._redact(line)
        self.assertIn('2026-12-21 10:17:34', red)          # timestamp preserved
        self.assertNotIn('+380992222002', red)
        self.assertNotIn('a@b.com', red)
        self.assertNotIn('992222002', red)

    def test_alwayson_log_markers_and_redaction(self):
        original = remote.ALWAYSON_LOG
        try:
            with tempfile.TemporaryDirectory() as home:
                log = Path(home) / 'alwayson-log-266084.log'
                log.write_text('2026-12-21 03:08:01 Scheduler started\n'
                               '2026-12-21 03:08:02 Application started\n'
                               '2026-12-21 05:00:00 автопоиск: группа подключена к клиенту 7 +380992222002\n',
                               encoding='utf-8')
                remote.ALWAYSON_LOG = log
                out = remote._alwayson_log()
            self.assertEqual(out['status'], 'read')
            self.assertEqual(out['markers']['scheduler_started']['count'], 1)
            self.assertIn('03:08:01', out['markers']['scheduler_started']['last'])
            self.assertEqual(out['markers']['bound']['count'], 1)
            self.assertNotIn('+380992222002', json.dumps(out, ensure_ascii=False))  # phone redacted
        finally:
            remote.ALWAYSON_LOG = original

    def test_alwayson_log_not_found(self):
        original = remote.ALWAYSON_LOG
        try:
            remote.ALWAYSON_LOG = Path('/no/such/alwayson.log')
            self.assertEqual(remote._alwayson_log()['status'], 'not_found')
        finally:
            remote.ALWAYSON_LOG = original

    def test_log_not_located_when_no_files(self):
        original = remote.HOME
        try:
            with tempfile.TemporaryDirectory() as empty:
                remote.HOME = Path(empty)
                out = remote._log_scan()
            self.assertEqual(out['status'], 'log_not_located')
        finally:
            remote.HOME = original

    def test_counts_strings_and_tails_autopoisk(self):
        original = remote.HOME
        try:
            with tempfile.TemporaryDirectory() as home:
                Path(home, 'avtoperedacha_log.txt').write_text(
                    'x\nавтопоиск: ' + remote.WARN_NO_JQ + '\n'
                    'автопоиск: отправлено сообщений 4\n'
                    'автопоиск: проверка не прошла: TimeoutError\n', encoding='utf-8')
                remote.HOME = Path(home)
                out = remote._log_scan()
            entry = out['files'][0]
            self.assertEqual(entry['count_no_job_queue'], 1)
            self.assertEqual(entry['count_autopoisk'], 3)
            self.assertEqual(entry['auto_sent'], 1)
            self.assertEqual(entry['auto_check_fail'], 1)
            self.assertTrue(any('автопоиск' in t['line'] for t in out['autopoisk_tail']))
        finally:
            remote.HOME = original


class ExecuteTests(unittest.TestCase):
    TASK = 'DELIVPROBE-20261221-R2'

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
                    return {'status': 'PASS', 'mode': mode, 'delivery_build': {'build_ok': True, 'job_queue_is_none': False}}

                def json(self, method, path):
                    if path == 'always_on/':
                        return []
                    if path == 'always_on/266084/':
                        return {'id': 266084, 'state': 'Running', 'command': 'python3.10 /home/Carix/start_safe.py'}
                    return {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'd' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/delivery_jobqueue_probe_001/20261221-R2.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_RUNTIME')
            ev = json.loads((root / 'cloud/delivery_jobqueue_probe_001/20261221-R2.json').read_text())
            self.assertEqual(ev['bot_task']['state'], 'Running')
            self.assertFalse(ev['delivery_build']['job_queue_is_none'])

    def test_execute_rejects_production_required(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            request = root / ('tasks/requests/%s.json' % self.TASK)
            request.parent.mkdir(parents=True)
            request.write_text(json.dumps({'production_required': True}))
            env = {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                   'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK, 'UAART_RUN_ID': '42',
                   'UAART_REQUEST_SHA256': c.sha(request.read_bytes())}
            with self.assertRaises(c.ProbeError):
                c.execute(env, root=root, api=object(), upload=lambda api: 'd' * 64)


if __name__ == '__main__':
    unittest.main()
