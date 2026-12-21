#!/usr/bin/env python3
"""DELIVPROBE read-only probe tests: delivery job_queue verdict and PII-safe reporting."""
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
        self._saved = (remote._ptb_extra, remote._bot_processes, remote._log_scan, remote._group_posted)
        remote._ptb_extra = lambda: {'telegram_version': '21.0', 'jobqueue_importable': True, 'apscheduler_present': True}
        remote._bot_processes = lambda pid: [{'pid': 266084, 'cmdline': 'python3.10 /home/Carix/start_safe.py',
                                              'start': '2026-12-20T00:00:00Z', 'start_epoch': 1.0}]
        remote._log_scan = lambda: {'status': 'scanned', 'files': [
            {'file': 'bot.log', 'bytes': 10, 'tail_scanned': 10, 'count_no_job_queue': 3, 'count_not_connected': 0}]}
        remote._group_posted = lambda: {'status': 'ok', 'linked_groups': 1,
                                        'groups': [{'chat_id': -5109741631, 'requests': 2, 'posted_total': 0}]}

    def tearDown(self):
        remote._ptb_extra, remote._bot_processes, remote._log_scan, remote._group_posted = self._saved

    def test_job_queue_missing_is_the_root(self):
        out = remote.report(build=lambda: FakeApp(None))
        self.assertTrue(out['delivery_build']['build_ok'])
        self.assertTrue(out['delivery_build']['job_queue_is_none'])
        # no delivery-job keys when the queue is absent
        self.assertNotIn('job__ua-lot-alerts-004', out['delivery_build'])
        self.assertTrue(out['bot_running'])
        self.assertEqual(out['log_scan']['files'][0]['count_no_job_queue'], 3)
        self.assertEqual(out['groups']['groups'][0]['posted_total'], 0)

    def test_job_queue_present_reads_both_jobs(self):
        queue = FakeJobQueue(['ua-lot-alerts-004', 'ua-lot-alerts-fresh-001'])
        out = remote.report(build=lambda: FakeApp(queue))
        build = out['delivery_build']
        self.assertFalse(build['job_queue_is_none'])
        self.assertTrue(build['job__ua-lot-alerts-004'])
        self.assertTrue(build['job__ua-lot-alerts-fresh-001'])
        self.assertIn('ua-lot-alerts-004', build['scheduled_job_names'])

    def test_present_queue_missing_fresh_job_flagged_false(self):
        out = remote.report(build=lambda: FakeApp(FakeJobQueue(['ua-lot-alerts-004'])))
        self.assertTrue(out['delivery_build']['job__ua-lot-alerts-004'])
        self.assertFalse(out['delivery_build']['job__ua-lot-alerts-fresh-001'])

    def test_build_failure_is_captured_not_raised(self):
        def boom():
            raise RuntimeError('kaboom')
        out = remote.report(build=boom)
        self.assertFalse(out['delivery_build']['build_ok'])
        self.assertTrue(out['delivery_build']['build_error'].startswith('RuntimeError'))

    def test_report_carries_no_token_or_pii_patterns(self):
        out = remote.report(build=lambda: FakeApp(None))
        text = json.dumps(out, ensure_ascii=False)
        self.assertNotRegex(text, r'\d{5,}:[A-Za-z0-9_-]{30,}')  # no bot token
        self.assertNotIn('+380', text)                            # no phone


class LogScanTests(unittest.TestCase):
    def test_log_not_located_when_no_files(self):
        original = remote.HOME
        try:
            with tempfile.TemporaryDirectory() as empty:
                remote.HOME = Path(empty)
                out = remote._log_scan()
            self.assertEqual(out['status'], 'log_not_located')
        finally:
            remote.HOME = original

    def test_counts_target_strings_without_emitting_lines(self):
        original = remote.HOME
        try:
            with tempfile.TemporaryDirectory() as home:
                Path(home, 'bot.log').write_text(
                    'x\nавтопоиск: ' + remote.WARN_NO_JQ + '\nok\n' + remote.WARN_NOT_CONNECTED + ': ImportError\n',
                    encoding='utf-8')
                remote.HOME = Path(home)
                out = remote._log_scan()
            entry = out['files'][0]
            self.assertEqual(entry['count_no_job_queue'], 1)
            self.assertEqual(entry['count_not_connected'], 1)
            self.assertNotIn('автопоиск', json.dumps(out, ensure_ascii=False))  # counts only, no lines
        finally:
            remote.HOME = original


class ExecuteTests(unittest.TestCase):
    TASK = 'DELIVPROBE-20261221'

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
                    return {'status': 'PASS', 'mode': mode, 'delivery_build': {'build_ok': True, 'job_queue_is_none': True}}

                def json(self, method, path):
                    return [] if path == 'always_on/' else {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'd' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/delivery_jobqueue_probe_001/20261221.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_RUNTIME')
            self.assertEqual(receipt['production_required'], False)
            ev = json.loads((root / 'cloud/delivery_jobqueue_probe_001/20261221.json').read_text())
            self.assertTrue(ev['delivery_build']['job_queue_is_none'])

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
