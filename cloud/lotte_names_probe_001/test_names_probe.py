#!/usr/bin/env python3
"""LOTTE-NAMES-PROBE: reports the cars whose name stays empty, the unknown maker brackets, no secret; respects the
collector lock. The installed collector (cloud/lotte_fix_001 lauc_*.py) on a copy of the live list, no network."""
import fcntl
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import types
import unittest

HERE = Path(__file__).resolve().parent
FIX = HERE.parent / 'lotte_fix_001'
sys.path.insert(0, str(HERE))
import source_remote  # noqa: E402

LIST = (FIX / 'fixture_lotte_list.txt').read_text(encoding='utf-8')
ACCOUNT = {'login': 'owner-id', 'password': 'Secret#1'}


def load(name):
    spec = importlib.util.spec_from_file_location('probe_lauc_' + name, FIX / ('lauc_%s.py' % name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


listing = load('listing')


class FakeBrowser:
    def __init__(self, page):
        self.page, self.requests = page, 0


class FakeSite:
    def __init__(self, page):
        self.page_html, self.logins = page, []

    def Browser(self):
        return FakeBrowser(self.page_html)

    def login(self, browser, user, password):
        self.logins.append(user)

    def first_page(self, browser):
        return [('searchAuctDt', '20261130')], self.page_html

    def auction_start(self, html, values):
        return '2026/11/30 13:00'

    def page(self, browser, values, number):
        browser.requests += 1
        return self.page_html if number == 1 else '<html></html>'


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        self.job = types.SimpleNamespace(LOCK=self.folder / '.lotte_auction_job.lock', MAX_PAGES=15)
        self.accounts = types.SimpleNamespace(working=lambda: [ACCOUNT])

    def run_report(self, page):
        self.site = FakeSite(page)
        return source_remote.report(modules=(self.accounts, self.job, listing, self.site))

    def test_blank_cars_and_unknown_brackets_without_secrets(self):
        page = LIST.replace('[현대] 그랜저(GN7) 2.5 가솔린 프리미엄', '[현대상용] 포터2 일렉트릭')
        page = re.sub(r'(class="exhibition-car__sub"[^>]*>)[^<]*(GRANDEUR|GN7)[^<]*', r'\1', page)
        value = self.run_report(page)
        self.assertEqual((value['status'], value['cars'], value['total']), ('PASS', 3, 3))
        self.assertEqual(value['unknown_brackets'], {'현대상용': 1})
        self.assertEqual(self.site.logins, ['owner-id'])
        report = json.dumps(value, ensure_ascii=False)
        self.assertNotIn('Secret#1', report)
        self.assertNotIn('owner-id', report)
        for car in value['blank']:
            self.assertEqual(set(car), {'id', 'name', 'sub', 'meta', 'fields'})

    def test_named_list_reports_nothing_blank(self):
        value = self.run_report(LIST)
        self.assertEqual((value['blank_count'], value['unknown_brackets']), (0, {}))

    def test_waits_for_nobody_when_the_collector_runs(self):
        with open(self.job.LOCK, 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertEqual(self.run_report(LIST), {'status': 'COLLECTOR_BUSY'})

    def test_no_working_login_sends_nothing(self):
        self.accounts.working = lambda: []
        self.assertEqual(self.run_report(LIST), {'status': 'NO_WORKING_LOGIN'})

    def test_bundle_names_pass_bootstrap_filter(self):
        for path in HERE.glob('*.py'):
            self.assertRegex(path.name, r'^[a-z_]+\.py$')
        for name in ('transport.py', 'bootstrap.py'):
            self.assertIn('lnprobe', (HERE / name).read_text())


if __name__ == '__main__':
    unittest.main()
