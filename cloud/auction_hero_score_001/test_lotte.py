#!/usr/bin/env python3
"""AUCTION-AUTO-001: the Lotte collector (lauc_*.py, installed as lotte_auction/) — list reading, the login rule (one
attempt per login, password and site), the bot's check and the published files. No network: a scripted site."""
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta, timezone

HERE = Path(__file__).resolve().parent
PACKAGE = tempfile.mkdtemp(prefix='lotte-test-')
(Path(PACKAGE) / 'lotte_auction').mkdir()
(Path(PACKAGE) / 'lotte_auction' / '__init__.py').write_text('')
for name in ('listing', 'site', 'accounts', 'check', 'job'):
    shutil.copy(HERE / ('lauc_%s.py' % name), Path(PACKAGE) / 'lotte_auction' / ('%s.py' % name))
sys.path.insert(0, PACKAGE)

# korea_auction as installed: atomic write, NBU cross rate, maker spelling and gearbox words (stubs with the same API)
korea = types.ModuleType('korea_auction')
korea_job = types.ModuleType('korea_auction.job')


def _write(path, data, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    path.chmod(mode)


korea_job.write = _write
nbu = types.ModuleType('korea_auction.nbu')
nbu.krw_to_usd = lambda krw, rates: round(krw * rates['KRW'] / rates['USD'])
nbu.fetch_rates = lambda: {'USD': 41.0, 'KRW': 0.0287, 'date': '30.11.2026'}
names = types.ModuleType('korea_auction.names')
names.make = lambda n: {'KG Mobility (SsangYong)': 'KG Mobility (SsangYong)'}.get(n, n)
names.gear = lambda c: ('автомат', 'автомат', 'ავტომატიკა') if c == 'AT' else None
korea.job, korea.nbu, korea.names = korea_job, nbu, names
sys.modules.update({'korea_auction': korea, 'korea_auction.job': korea_job, 'korea_auction.nbu': nbu,
                    'korea_auction.names': names})

for loaded in [m for m in sys.modules if m == 'lotte_auction' or m.startswith('lotte_auction.')]:
    del sys.modules[loaded]  # another test file may have put a stand-in there
from lotte_auction import accounts, check, job, listing, site  # noqa: E402

LIST = (HERE / 'fixture_lotte_list.txt').read_text(encoding='utf-8')
ACCOUNT = {'login': 'owner-id', 'password': 'Secret#1'}


class FakeBrowser:
    """The site as the probes saw it; answers by path, records every request."""

    def __init__(self, check='', login_page='<form id="loginForm"><input name="userId"></form>', pages=None):
        self.log, self.requests = [], 0
        self.check, self.login_page = check, login_page
        self.pages = pages or [LIST]

    def fetch(self, path, data=None, ajax=False):
        self.requests += 1
        self.log.append((path, dict(data or ())))
        if path == site.LOGIN_PAGE:
            return site.BASE + path, self.login_page
        if path == site.CHECK:
            return site.BASE + path, json.dumps({'resultCd': self.check})
        if path == site.LOGIN:
            return site.BASE + '/hp/pub/cmm/viewMain.do', '<html>main</html>'
        if path == site.LIST:
            number = int(dict(data or ()).get('pageIndex', '1'))
            return site.BASE + path, self.pages[number - 1] if number <= len(self.pages) else '<html></html>'
        raise AssertionError(path)


class ListingTests(unittest.TestCase):
    def test_cars_read_in_site_keys(self):
        lots = listing.parse(LIST, '2026/11/30 13:00')
        self.assertEqual(len(lots), 3)
        first = lots[0]
        self.assertEqual(first['id'], '7120261028001221')
        self.assertEqual((first['title'], first['maker'], first['year'], first['mileage_km']),
                         ('KG Mobility (SsangYong) Actyon', 'KG Mobility (SsangYong)', 2025, 33608))
        self.assertEqual((first['fuel'], first['engine_cc'], first['transmission'], first['color'], first['score']),
                         ('gasoline', 1500, 'AT', 'other', 'AC'))  # LOTTE-SCORE-001: like the Korea lots
        self.assertEqual((first['trim'], first['lot_no'], first['start_krw'], first['house']), ('1.5T S7 2WD', '1', 20200000, ''))
        self.assertEqual(first['photo_url'], 'https://imgmk.lotteautoauction.net/AU_CAR_IMG_ORG_HP/202611/SA20261028001221.JPG')
        self.assertEqual([(l['id'][:2], l['maker'], l['fuel'], l['color']) for l in lots[1:]],
                         [('72', 'Hyundai', 'gasoline', 'black'), ('71', 'Kia', 'diesel', 'white')])
        for lot in lots:  # nothing Korean reaches the page
            self.assertFalse(any('가' <= ch <= '힣' for value in lot.values() for ch in str(value)), lot)

    def test_live_list_of_29_11_names(self):
        # AUCTION-AUTO-FIX: makers by model, Korean words in Latin or dropped, the year before the model skipped
        cases = [('[쉐보레(GM대우)] 더 뉴 말리부', '더 뉴 MALIBU (G)1.35T LT 5인 2WD AT',
                  ('Chevrolet', 'The New Malibu', 'gasoline', 1350, '1.35T LT 2WD', 'AT')),
                 ('[르노코리아(삼성)] 뉴 QM6', 'NEW QM6 (L)2.0 LPe RE 5인 2WD CVT',
                  ('Renault Korea', 'New QM6', 'lpg', 2000, '2.0 LPe RE 2WD', 'CVT')),
                 ('[알수없음] 스파크', 'THE NEXT SPARK (G)1.0 LT AT', ('Chevrolet', 'The Next Spark', 'gasoline', 1000, '1.0 LT', 'AT')),
                 ('[KG모빌리티(쌍용)] 티볼리', '2023 TIVOLI (G) 1.5 에어 A5 2WD AT',
                  ('KG Mobility (SsangYong)', 'Tivoli', 'gasoline', 1500, '1.5 Air A5 2WD', 'AT')),
                 ('[현대] 팰리세이드', 'PALISADE (D)2.2 프레스티지 4WD AT', ('Hyundai', 'Palisade', 'diesel', 2200, '2.2 Prestige 4WD', 'AT')),
                 ('[폴스타] 폴스타2', '24MY POLESTAR 2 LONG RANGE SINGLE MOTOR',
                  ('Polestar', 'Polestar 2 Long Range Single Motor', None, 0, '', ''))]
        for name, sub, expected in cases:
            model, fuel, cc, trim, gear = listing.english(sub)
            self.assertEqual((listing.maker(name, model), model, fuel, cc, trim, gear), expected, sub)
            self.assertFalse(listing.HANGUL.search(model + trim))

    def test_names_without_bracket_or_english_line_of_30_11(self):
        # AUCTION-AUTO-FIX2 (probe LOTTE-NAMES-PROBE-20261130): the name is the English line
        cases = [('K8 (G) 2.5 노블레스', ('Kia', 'K8', 'gasoline', 2500, '2.5 Noblesse', '')),
                 ('GENESIS GV80 (D) 3.0 4WD 5인승', ('Genesis', 'GV80', 'diesel', 3000, '3.0 4WD', '')),
                 ('THE ALL NEW GENESIS G80 (G) 3.5T', ('Genesis', 'The All New Genesis G80', 'gasoline', 3500, '3.5T', '')),
                 ('MUSSO (E) 블랙 엣지 2WD AT', ('KG Mobility (SsangYong)', 'Musso', 'electric', 0, 'Black 2WD', 'AT')),
                 ('GRANDEUR GN7 (H)1.6T 익스클루시브 2WD AT', ('Hyundai', 'Grandeur GN7', 'hybrid', 1600, '1.6T Exclusive 2WD', 'AT')),
                 ('BENZ NEW E250 EXCLUSIVE (G) 2.0', ('Mercedes-Benz', 'New E250 Exclusive', 'gasoline', 2000, '2.0', '')),
                 ('SPORTAGE NQ5 (D) 2.0 프레스티지', ('Kia', 'Sportage NQ5', 'diesel', 2000, '2.0 Prestige', ''))]
        for name, expected in cases:
            self.assertEqual(listing.read_name(name, ''), expected, name)
        self.assertEqual(listing.read_name('[현대] 팰리세이드', 'PALISADE (D)2.2 프레스티지 4WD AT')[:2], ('Hyundai', 'Palisade'))
        self.assertEqual(listing.text('19&#034;A'), '19"A')
        page = LIST.replace('[현대] 그랜저(GN7) 2.5 가솔린 프리미엄', 'K8 (G) 2.5 노블레스')
        page = re.sub(r'(class="exhibition-car__sub"[^>]*>)[^<]*GRANDEUR[^<]*', r'\1', page)
        titles = [lot['title'] for lot in listing.parse(page, '2026/11/30 13:00')]
        self.assertIn('Kia K8', titles)

    def test_total_and_auction_start(self):
        self.assertEqual(listing.total(LIST), 3)
        values = site.form_values(LIST)
        self.assertIn(('searchAuctDt', '20261130'), values)
        self.assertEqual(site.auction_start(LIST, values), '2026/11/30 13:00')

    def test_ids_never_look_like_korea_ids(self):
        self.assertEqual(len(listing.lot_id('SA', 'SA20261028001221')), 16)
        self.assertTrue(listing.lot_id('ZZ', 'ZZ1').startswith('79'))


class LoginTests(unittest.TestCase):
    def test_two_steps(self):
        browser = FakeBrowser()
        site.login(browser, 'u', 'p')
        self.assertEqual([p for p, _ in browser.log], [site.LOGIN_PAGE, site.CHECK, site.LOGIN])

    def test_refusal_captcha_and_page_words(self):
        with self.assertRaisesRegex(site.LoginError, 'refused'):
            site.login(FakeBrowser(check='errUserAuth'), 'u', 'p')
        browser = FakeBrowser(login_page='<form id="loginForm"><div class="g-recaptcha"></div></form>')
        with self.assertRaisesRegex(site.LoginError, 'captcha'):
            site.login(browser, 'u', 'p')
        self.assertEqual([p for p, _ in browser.log], [site.LOGIN_PAGE])  # nothing sent
        site.login(FakeBrowser(login_page='<form id="loginForm"></form><p>원격경매 인증번호</p>'), 'u', 'p')

    def test_honest_client(self):
        self.assertTrue(site.UA.startswith('UAART-'))


class AccountTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.logins, self.sites = self.dir / 'logins.json', self.dir / 'sites.json'
        self.logins.write_text(json.dumps({'accounts': [ACCOUNT]}))

    def test_one_attempt_per_password(self):
        memory = {}
        self.assertFalse(accounts.tried(memory, ACCOUNT))
        accounts.record(ACCOUNT, 'refused', path=self.sites, clock=lambda: 1)
        memory = accounts.sites(self.sites)
        self.assertTrue(accounts.tried(memory, ACCOUNT))
        self.assertFalse(accounts.tried(memory, {'login': 'owner-id', 'password': 'new'}))
        self.assertEqual(self.sites.stat().st_mode & 0o777, 0o600)

    def test_probe_memory_of_29_11(self):
        key = accounts.digest('owner-id')
        self.sites.write_text(json.dumps({key: {'lotte': 'ok'}}))
        self.assertEqual(accounts.working(self.logins, self.sites), [ACCOUNT])
        self.sites.write_text(json.dumps({key: {'lotte': 'refused'}}))  # the probe's refusal was a server error
        self.assertFalse(accounts.tried(accounts.sites(self.sites), ACCOUNT))

    def test_check_records_and_never_repeats(self):
        browser = FakeBrowser()
        result = check.run(ACCOUNT, sites=self.sites, browser=browser)
        self.assertEqual(result, {'status': 'ok', 'cars': 3})
        again = FakeBrowser()
        self.assertEqual(check.run(ACCOUNT, sites=self.sites, browser=again)['status'], 'already')
        self.assertEqual(again.log, [])
        other = {'login': 'x2', 'password': 'bad'}
        self.assertEqual(check.run(other, sites=self.sites, browser=FakeBrowser(check='errUserAuth'))['status'], 'refused')
        self.assertEqual(accounts.entry(accounts.sites(self.sites), other)['lotte'], 'refused')


class JobTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)

    def test_collect_reads_pages_until_the_total(self):
        browser = FakeBrowser()
        lots, total, requests = job.collect(ACCOUNT, browser)
        self.assertEqual((len(lots), total), (3, 3))
        posts = [d for p, d in browser.log if p == site.LIST and d]
        self.assertEqual(posts[0]['searchPageUnit'], '100')
        self.assertEqual(posts[0]['searchAuctDt'], '20261130')

    def test_photos_and_published_files(self):
        lots = listing.parse(LIST, '2026/11/30 13:00')
        fetched = []
        copies = job.copy_photos(lots, self.dir / 'lots', fetch=lambda url: fetched.append(url) or b'jpg')
        self.assertEqual(len(copies), 3)
        (self.dir / 'lots' / 'gone-000000000000.jpg').write_bytes(b'x')
        job.copy_photos(lots, self.dir / 'lots', fetch=lambda url: fetched.append(url) or b'jpg')
        self.assertEqual(len(fetched), 3)  # copied once
        self.assertFalse((self.dir / 'lots' / 'gone-000000000000.jpg').exists())
        now = datetime(2026, 11, 29, 23, 0, tzinfo=timezone(timedelta(hours=9)))
        shown = job.publish(lots, nbu.fetch_rates(), copies, now, folder=self.dir)
        self.assertEqual(shown, 3)
        value = json.loads((self.dir / 'lots.json').read_text())
        first = value['lots'][0]
        self.assertEqual(first['photos'], ['/video/lotte/lots/' + copies[first['id']]])
        self.assertEqual(first['start_usd'], round(20200000 * 0.0287 / 41.0))
        self.assertEqual(first['gear_tr'][0], 'автомат')
        self.assertNotIn('photo_url', first)
        self.assertEqual(json.loads((self.dir / 'gallery' / (first['id'] + '.json')).read_text()),
                         {'photos': first['photos']})

    def test_no_working_login_does_nothing(self):
        saved = (job.OUT, job.LOCK, job.STATUS, accounts.LOGINS, accounts.SITES)
        job.OUT, job.LOCK, job.STATUS = self.dir / 'out', self.dir / 'lock', self.dir / 'status.json'
        accounts.LOGINS, accounts.SITES = self.dir / 'none.json', self.dir / 'sites.json'
        try:
            self.assertEqual(job.main(datetime(2026, 11, 29, 3, 0, tzinfo=job.KST)), 0)
            self.assertEqual(json.loads(job.STATUS.read_text())['status'], 'no_login')
            self.assertFalse(job.OUT.exists())
        finally:
            job.OUT, job.LOCK, job.STATUS, accounts.LOGINS, accounts.SITES = saved

    def test_runs_every_three_hours_or_when_nothing_published(self):
        kst = job.KST
        self.assertTrue(job.due(datetime(2026, 11, 29, 14, 5, tzinfo=kst), True))
        self.assertFalse(job.due(datetime(2026, 11, 29, 15, 5, tzinfo=kst), True))
        self.assertTrue(job.due(datetime(2026, 11, 29, 15, 5, tzinfo=kst), False))


if __name__ == '__main__':
    unittest.main()
