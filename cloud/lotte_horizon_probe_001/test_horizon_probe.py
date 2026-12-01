#!/usr/bin/env python3
"""LOTTE-HORIZON-PROBE: reads the exhibited-car count for the current auction and the next 7 days, keeps the collector
lock, writes no secret. The installed listing parser on crafted pages; no network."""
import datetime
import fcntl
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest

HERE = Path(__file__).resolve().parent
FIX = HERE.parent / 'lotte_fix_001'
sys.path.insert(0, str(HERE))
import source_remote  # noqa: E402

ACCOUNT = {'login': 'owner-id', 'password': 'Secret#1'}
TODAY = datetime.date(2026, 12, 1)
CARS = {'20261201': 3, '20261204': 5, '20261206': 2}  # current day + two future auction days with cars


def load(name):
    spec = importlib.util.spec_from_file_location('probe_lauc_' + name, FIX / ('lauc_%s.py' % name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


listing = load('listing')


def page_html(date):
    cars = CARS.get(date, 0)
    label = '<p>경매일 %s월 %s일 (월) 13시 일정</p>' % (date[4:6], date[6:])
    return ('<form id="listForm"><input name="searchAuctDt" value="%s"></form>%s'
            '<p class="exhibition-count">총 <strong>%d</strong> 대</p>' % (date, label, cars))


class FakeBrowser:
    def __init__(self):
        self.requests = 0


class FakeSite:
    def __init__(self):
        self.logins = []

    def Browser(self):
        return FakeBrowser()

    def login(self, browser, user, password):
        self.logins.append(user)

    def first_page(self, browser):
        return [('searchAuctDt', '20261201'), ('ab_maker', '')], page_html('20261201')

    def page(self, browser, values, number):
        browser.requests += 1
        return page_html(dict(values).get('searchAuctDt', ''))


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__('shutil').rmtree(self.folder))
        self.job = types.SimpleNamespace(LOCK=self.folder / '.lotte_auction_job.lock')
        self.accounts = types.SimpleNamespace(working=lambda: [ACCOUNT])
        self.site = FakeSite()

    def run_report(self):
        return source_remote.report(modules=(self.accounts, self.job, listing, self.site), today=TODAY)

    def test_reads_current_and_next_seven_days(self):
        value = self.run_report()
        self.assertEqual((value['status'], value['today']), ('PASS', '20261201'))
        self.assertEqual(value['current'], {'date': '20261201', 'cars': 3, 'label': '경매일 12월 01일 (월) 13시 일정'})
        self.assertEqual(len(value['horizon']), 8)  # today plus the next seven days
        by_date = {r['date']: r.get('cars') for r in value['horizon']}
        self.assertEqual((by_date['20261204'], by_date['20261206'], by_date['20261202']), (5, 2, 0))
        self.assertEqual(value['dates_with_cars'], 3)  # 01 (3), 04 (5), 06 (2)
        self.assertEqual(value['furthest_days'], 5)  # 06.12 is 5 days ahead of 01.12
        self.assertEqual(self.site.logins, ['owner-id'])
        report = json.dumps(value, ensure_ascii=False)
        self.assertNotIn('Secret#1', report)
        self.assertNotIn('owner-id', report)

    def test_waits_for_the_collector(self):
        with open(self.job.LOCK, 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertEqual(self.run_report(), {'status': 'COLLECTOR_BUSY'})

    def test_no_working_login(self):
        self.accounts.working = lambda: []
        self.assertEqual(self.run_report(), {'status': 'NO_WORKING_LOGIN'})

    def test_bundle_names_pass_bootstrap_filter(self):
        import re
        for path in HERE.glob('*.py'):
            self.assertRegex(path.name, r'^[a-z_]+\.py$')
        for name in ('transport.py', 'bootstrap.py'):
            self.assertIn('lhprobe', (HERE / name).read_text())


if __name__ == '__main__':
    unittest.main()
