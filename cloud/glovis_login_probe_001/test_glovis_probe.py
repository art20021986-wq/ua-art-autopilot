#!/usr/bin/env python3
"""GLOVIS-LOGIN-PROBE: AES as CryptoJS, one attempt, stop on a second-step code, the Lotte mark kept, no secret in the
report. A scripted site, no network."""
import base64
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import source_remote as s  # noqa: E402

V1, V2, IV = 'passphrase-16chr', 'k' * 32, 'abcdefghijklmnop'
ACCOUNTS = [{'login': '31007', 'password': 'Lotte#1'}, {'login': '13579', 'password': 'Glovis#2'}]


def enc_member(code):
    return base64.b64encode(s.cbc_encrypt(V2.encode(), IV.encode(), code.encode())).decode()


class FakeBrowser:
    def __init__(self, member='0120', check='000', token='000'):
        self.log, self.requests, self.token = [], 0, ''
        self.member, self.check, self.tokencd = member, check, token

    def fetch(self, path, body=None):
        self.requests += 1
        self.log.append((path, body))
        if path == '/login':
            return 200, '<script src="/_next/static/chunks/a.js"></script><script src="/_next/static/chunks/b.js"></script>'
        if path == '/_next/static/chunks/a.js':
            return 200, 'nothing'
        if path == '/_next/static/chunks/b.js':
            return 200, 'x={production:{naverClientId:"n",value1:"%s",value2:"%s",iv:"%s",firebaseKey:"f"}}' % (V1, V2, IV)
        if path == '/api/auth/checkMemberType.do':
            return 200, json.dumps({'statusinfo': {'returncd': self.check, 'membertype': enc_member(self.member)}})
        if path == '/api/auth/token.do':
            return 200, json.dumps({'statusinfo': {'returncd': self.tokencd}, 'accessToken': 'tok' if self.tokencd == '000' else ''})
        if path == '/api/autoauction/selectNextAuctionInfo.do':
            assert self.token == 'tok'
            return 200, json.dumps({'statusinfo': {'returncd': '000'}, 'data': {'auctId': 'A2612', 'auctDt': '20261202'}})
        if path.startswith('/api/autoauction/selectExhibitCarList.do?auctId=A2612'):
            return 200, json.dumps({'statusinfo': {'returncd': '000'}, 'data': {'list': [
                {'carNm': 'GRANDEUR', 'year': '2022', 'tel': '010-1234-5678', 'seller': '13579'}] * 5}})
        raise AssertionError(path)


class AesTests(unittest.TestCase):
    def test_fips_197_vector(self):
        block = s._block(list(bytes.fromhex('00112233445566778899aabbccddeeff')), s._keys(bytes(range(16))))
        self.assertEqual(block.hex(), '69c4e0d86a7b0430d8cdb78070b4c55a')

    def test_cryptojs_salted_format_round_trip(self):
        raw = base64.b64decode(s.cryptojs_encrypt('Secret#1', V1, salt=b'12345678'))
        self.assertEqual(raw[:16], b'Salted__12345678')
        material, block = b'', b''
        while len(material) < 48:
            block = hashlib.md5(block + V1.encode() + b'12345678').digest()
            material += block
        self.assertEqual(s.cbc_decrypt(material[:32], material[32:48], raw[16:]), b'Secret#1')


class ProbeTests(unittest.TestCase):
    def setUp(self):
        original = s.DIAGNOSE  # tests are deterministic regardless of the committed flag; opt-in tests set it True
        s.DIAGNOSE = False
        self.addCleanup(setattr, s, 'DIAGNOSE', original)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.logins, self.sites = Path(folder.name) / 'logins.json', Path(folder.name) / 'sites.json'
        self.logins.write_text(json.dumps({'accounts': ACCOUNTS}))
        self.sites.write_text(json.dumps({s.digest('31007'): {'lotte': 'ok', 'pw': s.digest('Lotte#1'), 'at': 1}}))

    def run_report(self, browser):
        return s.report(self.logins, self.sites, browser)

    def test_logs_in_once_reads_the_list_keeps_the_lotte_mark(self):
        browser = FakeBrowser()
        value = self.run_report(browser)
        self.assertEqual((value['status'], value['account']), ('PASS', '13***'))
        posts = [p for p, b in browser.log if b is not None]
        self.assertEqual(posts, ['/api/auth/checkMemberType.do', '/api/auth/token.do'])
        self.assertTrue(browser.log[3][1]['mbPwdEnc'].startswith('U2FsdGVkX1'))  # «Salted__», as CryptoJS
        rows = value['auction']['exhibit']['lists']['data.list']
        self.assertEqual((rows['count'], rows['keys']), (5, ['carNm', 'seller', 'tel', 'year']))
        report = json.dumps(value, ensure_ascii=False)
        for secret in ('13579', 'Glovis#2', '31007', 'Lotte#1', '010-1234-5678'):
            self.assertNotIn(secret, report)
        memory = json.loads(self.sites.read_text())
        self.assertEqual(memory[s.digest('31007')]['lotte'], 'ok')  # the Lotte collector's mark stays
        self.assertEqual(memory[s.digest('13579')]['glovis'], 'ok')
        self.assertEqual(self.sites.stat().st_mode & 0o777, 0o600)

    def test_no_auction_scheduled_skips_the_list_and_reports_the_fields(self):
        browser = FakeBrowser()
        base = browser.fetch

        def fetch(path, body=None):
            if path == '/api/autoauction/selectNextAuctionInfo.do':
                browser.requests += 1
                return 200, json.dumps({'statusinfo': {'returncd': '000'},
                                        'data': {'auctId': None, 'auctDt': '', 'auctStat': 'READY'}})
            return base(path, body)

        browser.fetch = fetch
        value = self.run_report(browser)
        self.assertEqual(value['status'], 'PASS')
        self.assertEqual(value['auction']['exhibit'], {'skipped': 'NO_AUCT_ID', 'auct_id': '', 'exhibit_count': None})
        self.assertEqual(value['auction']['next']['fields']['data.auctStat'], 'READY')
        self.assertNotIn('/api/autoauction/selectExhibitCarList.do', [p for p, _ in browser.log])

    def test_auction_with_no_cars_yet_is_reported_and_the_list_is_not_read(self):
        browser = FakeBrowser()
        base = browser.fetch

        def fetch(path, body=None):
            if path == '/api/autoauction/selectNextAuctionInfo.do':
                browser.requests += 1
                return 200, json.dumps({'statusinfo': {'returncd': '000'},
                                        'data': {'auctId': None, 'auctNo': '1159', 'auctYmd': '20261203',
                                                 'auctTime': '13:00', 'exhibitCount': 0}})
            return base(path, body)

        browser.fetch = fetch
        value = self.run_report(browser)
        self.assertEqual(value['auction']['exhibit'], {'skipped': 'NO_CARS_YET', 'auct_id': '1159', 'exhibit_count': 0})
        self.assertEqual(value['auction']['next']['exhibit_count'], 0)
        self.assertEqual(value['auction']['next']['auct_no'], '1159')
        self.assertNotIn('/api/autoauction/selectExhibitCarList.do', [p for p, _ in browser.log])

    def test_car_list_is_read_by_auct_no_when_cars_are_exhibited(self):
        browser = FakeBrowser()
        base = browser.fetch

        def fetch(path, body=None):
            if path == '/api/autoauction/selectNextAuctionInfo.do':
                browser.requests += 1
                return 200, json.dumps({'statusinfo': {'returncd': '000'},
                                        'data': {'auctId': None, 'auctNo': '1159', 'exhibitCount': 7}})
            if path.startswith('/api/autoauction/selectExhibitCarList.do?auctId=1159'):
                browser.requests += 1
                return 200, json.dumps({'statusinfo': {'returncd': '009'}, 'data': {'list': []}})  # auctId param: empty
            if path.startswith('/api/autoauction/selectExhibitCarList.do?auctNo=1159'):
                browser.requests += 1
                return 200, json.dumps({'statusinfo': {'returncd': '000'}, 'data': {'list': [
                    {'carNm': 'GRANDEUR', 'year': '2022', 'tel': '010-1234-5678', 'seller': '1159'}] * 7}})
            return base(path, body)

        browser.fetch = fetch
        value = self.run_report(browser)
        exhibit = value['auction']['exhibit']
        self.assertEqual(exhibit['param'], 'auctNo')  # the auctId param was empty, auctNo carried the cars
        self.assertEqual(exhibit['lists']['data.list']['count'], 7)
        report = json.dumps(value, ensure_ascii=False)
        self.assertNotIn('010-1234-5678', report)

    def test_discover_reads_the_upcoming_auction_schedule(self):
        browser = FakeBrowser()
        base = browser.fetch

        def fetch(path, body=None):
            if path == '/autoAuction':
                browser.requests += 1
                return 200, '<script src="/_next/static/chunks/sched.js"></script>'
            if path == '/_next/static/chunks/sched.js':
                browser.requests += 1
                return 200, 'x.get("/api/autoauction/selectAuctScheduleList.do")'
            if path == '/api/autoauction/selectAuctScheduleList.do':
                browser.requests += 1
                return 200, json.dumps({'statusinfo': {'returncd': '000'}, 'data': {'list': [
                    {'auctNo': '1159', 'auctYmd': '20261203', 'exhibitCount': 0},
                    {'auctNo': '1160', 'auctYmd': '20261206', 'exhibitCount': 12}]}})
            return base(path, body)

        browser.fetch = fetch
        disc = self.run_report(browser)['auction']['discover']
        self.assertEqual(disc['page'], '/autoAuction')
        self.assertIn('/api/autoauction/selectAuctScheduleList.do', disc['endpoints'])
        self.assertEqual(disc['schedule']['/api/autoauction/selectAuctScheduleList.do']['lists']['data.list']['count'], 2)

    def test_diagnose_chains_room_to_event_to_car_list(self):
        s.DIAGNOSE = True
        self.addCleanup(setattr, s, 'DIAGNOSE', False)
        browser = FakeBrowser()
        base = browser.fetch

        def fetch(path, body=None):
            if path == '/api/autoauction/selectNextAuctionInfo.do':
                browser.requests += 1
                return 200, json.dumps({'statusinfo': {'returncd': '000'},
                                        'data': {'auctId': None, 'auctNo': '1159', 'exhibitCount': 0}})
            if path == '/api/autoauction/selectAuctionHouseList.do':
                browser.requests += 1
                return 200, json.dumps({'statusinfo': {'returncd': '000'}, 'data': [{'auctId': '1100'}]})
            if path.startswith('/api/autoauction/selectAuctNoList.do?auctId=1100'):
                browser.requests += 1
                return 200, json.dumps({'statusinfo': {'returncd': '000'}, 'data': [{'auctNo': '1167', 'auctNoYmd': '2026-12-22'}]})
            if path.startswith('/api/autoauction/selectExhibitCarList.do?auctId=1100&auctNo=1167'):
                browser.requests += 1
                return 200, json.dumps({'statusinfo': {'returncd': '000'}, 'data': {'list': [
                    {'carNm': 'K5', 'year': '2020', 'tel': '010-1234-5678'}] * 5}})
            return base(path, body)

        browser.fetch = fetch
        diag = self.run_report(browser)['auction']['diagnose']
        self.assertEqual(diag['rooms'], ['1100'])
        self.assertEqual(diag['plan'], [['1100', '1167']])
        hit = [p for p in diag['probes'] if p.get('cars')]
        self.assertTrue(hit and hit[0]['cars']['data.list']['count'] == 5)
        self.assertNotIn('010-1234-5678', json.dumps(diag, ensure_ascii=False))

    def test_deep_finds_member_catalog_list_by_post(self):
        browser = FakeBrowser()

        def fetch(path, body=None):
            if path == '/autoAuction/auctionGate':
                return 200, '<script src="/_next/static/chunks/cat.js"></script>'
            if path == '/_next/static/chunks/cat.js':
                return 200, 'x.post("/api/autoauction/selectCatalogList.do")'
            if path == '/api/autoauction/selectCatalogList.do' and body is not None:
                return 200, json.dumps({'statusinfo': {'returncd': '000'}, 'data': {'list': [
                    {'carNm': 'SONATA', 'year': '2021', 'tel': '010-1234-5678'}] * 6}})
            raise AssertionError(path)

        browser.fetch = fetch
        deepres = s.deep(browser, {'auctNo': '1160'}, ())
        self.assertIsNotNone(deepres['found_list'])
        self.assertEqual(deepres['found_list']['endpoint'], '/api/autoauction/selectCatalogList.do')
        self.assertEqual(deepres['found_list']['lists']['data.list']['count'], 6)
        self.assertNotIn('010-1234-5678', json.dumps(deepres, ensure_ascii=False))

    def test_second_step_code_stops_before_token_and_is_not_retried(self):
        browser = FakeBrowser(member='0030')
        self.assertEqual(self.run_report(browser)['status'], 'STOPPED_SECOND_STEP')
        self.assertNotIn('/api/auth/token.do', [p for p, _ in browser.log])
        self.assertNotIn('/api/auth/sendOtp.do', [p for p, _ in browser.log])
        again = FakeBrowser()
        self.assertEqual(self.run_report(again)['status'], 'NO_ACCOUNT_TO_TRY')  # never the same twice
        self.assertEqual(again.log, [])  # and never the Lotte-working account (coordinator 30.11)

    def test_only_server_error_is_retried_ok_refused_captcha_are_not(self):
        # 2026-12-17: FORCE_RETRY=False (rule 29.11) — a proven/refused/second-step account is never tried again;
        # only a prior Glovis SERVER error ('error') is retried. The Lotte-working account is still never tried.
        lotte = {s.digest('31007'): {'lotte': 'ok'}}
        for mark in ('ok', 'refused', 'captcha'):
            self.sites.write_text(json.dumps(dict(lotte, **{s.digest('13579'): {'glovis': mark, 'at': 1}})))
            again = FakeBrowser()
            self.assertEqual(self.run_report(again)['status'], 'NO_ACCOUNT_TO_TRY')  # not retried after %s
            self.assertEqual(again.log, [])
        self.sites.write_text(json.dumps(dict(lotte, **{s.digest('13579'): {'glovis': 'error', 'at': 1}})))
        self.assertEqual(self.run_report(FakeBrowser())['status'], 'PASS')  # a server error may be retried once

    def test_refusal_is_one_attempt(self):
        browser = FakeBrowser(check='MBR4001')
        self.assertEqual(self.run_report(browser)['status'], 'REFUSED')
        self.assertEqual(json.loads(self.sites.read_text())[s.digest('13579')]['glovis'], 'refused')

    def test_no_config_sends_no_password(self):
        browser = FakeBrowser()
        browser.fetch = lambda path, body=None: (200, '<html></html>')
        value = self.run_report(browser)
        self.assertEqual((value['status'], value['reason']), ('STOPPED', 'CONFIG_NOT_FOUND'))
        self.assertNotIn('glovis', json.loads(self.sites.read_text()).get(s.digest('13579'), {}))

    def test_lotte_account_is_never_tried(self):
        self.logins.write_text(json.dumps({'accounts': [ACCOUNTS[0]]}))
        browser = FakeBrowser()
        self.assertEqual(self.run_report(browser)['status'], 'NO_ACCOUNT_TO_TRY')
        self.assertEqual(browser.log, [])

    def test_only_member_numbers(self):
        self.logins.write_text(json.dumps({'accounts': [{'login': 'owner-id', 'password': 'x'}]}))
        self.assertEqual(self.run_report(FakeBrowser())['status'], 'NO_ACCOUNT_TO_TRY')

    def test_honest_client_and_bundle_names(self):
        self.assertTrue(s.UA.startswith('UAART-'))
        for path in HERE.glob('*.py'):
            self.assertRegex(path.name, r'^[a-z_]+\.py$')
        for name in ('transport.py', 'bootstrap.py'):
            self.assertIn('glvprobe', (HERE / name).read_text())


if __name__ == '__main__':
    unittest.main()
