#!/usr/bin/env python3
"""GLOVIS-LOTTE-001 probe: one login attempt per account and site, no retry after a refusal, stop on a second step,
no login or password in the report."""
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402
import transport  # noqa: E402

LIST = ('<html><title>출품차량</title><form id="searchForm" action="/hp/auct/myp/entry/selectMypEntryList.do">'
        '<select name="searchAuctDt"><option>1</option><option>2</option></select><input name="searchCarNm"></form>'
        '<table><tr><th>출품번호</th><th>차명</th><th>연식</th></tr>'
        '<tr><td>1001</td><td>그랜저</td><td>2021</td></tr><tr><td>1002</td><td>K5 010-1234-5678</td><td>2020</td></tr>'
        '</table><script>$.ajax({url:"/hp/auct/myp/entry/selectMypEntryListAjax.do"})</script></html>')


class FakeAPI:
    def __init__(self, report):
        self.report = report

    def run(self, mode, run_id, bundle):
        return self.report


class ControllerTests(unittest.TestCase):
    TASK = 'AUCTION-PROBE-20261129'

    def env(self, root):
        request = root / 'tasks/requests' / (self.TASK + '.json')
        request.parent.mkdir(parents=True)
        request.write_text(json.dumps({'production_required': False}))
        return {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK,
                'UAART_REQUEST_SHA256': c.sha(request.read_bytes()), 'UAART_RUN_ID': '7'}

    def test_report_saved(self):
        with tempfile.TemporaryDirectory() as temp:
            receipt = c.execute(self.env(Path(temp)), root=temp, api=FakeAPI({'status': 'PASS'}), upload=lambda a: 'b' * 64)
        self.assertEqual((receipt['probe_status'], receipt['evidence_path']),
                         ('PASS', 'cloud/glovis_lotte_probe_001/20261129.json'))


class TransportTests(unittest.TestCase):
    def test_never_the_bot(self):
        api = transport.API('test-token')
        with patch.object(api, 'file', return_value=None), \
             patch.object(api, 'json', return_value={'id': transport.BOT_ID}):
            with self.assertRaisesRegex(transport.TransportError, 'TRIGGER_IDENTITY'):
                api.run('probe', '1', 'a' * 64)

    def test_own_server_prefix(self):
        for name in ('transport.py', 'bootstrap.py'):
            source = (Path(__file__).resolve().parent / name).read_text()
            self.assertIn('glprobe', source)
            self.assertNotIn('krhouseprobe', source)

    def test_bundle_names_pass_bootstrap_filter(self):
        for path in Path(__file__).resolve().parent.glob('*.py'):
            self.assertRegex(path.name, re.compile(r'[a-z_]+\.py'))


class FakeBrowser:
    """Scripted site: answers by path; records every request."""
    log = []
    answers = {}

    def __init__(self, base):
        self.base, self.requests = base, 0

    def fetch(self, path, data=None, ajax=False):
        self.requests += 1
        FakeBrowser.log.append((self.base, path, dict(data or ())))
        status, url, body = FakeBrowser.answers.get(path, (200, self.base + path, '<html><title>x</title></html>'))
        return status, url, body


class RemoteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.logins, self.sites = root / 'logins.json', root / 'sites.json'
        self.logins.write_text(json.dumps({'accounts': [{'login': 'owner-id', 'password': 'Secret#1'}]}))
        FakeBrowser.log = []
        FakeBrowser.answers = {
            remote.LOTTE_CHECK: (200, '', json.dumps({'resultCd': ''})),
            remote.LOTTE_LIST: (200, remote.LOTTE + remote.LOTTE_LIST, LIST)}
        patcher = patch.object(remote, 'Browser', FakeBrowser)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_report(self):
        return remote.report(self.logins, self.sites)

    def lotte_posts(self):
        return [entry for entry in FakeBrowser.log if entry[0] == remote.LOTTE and entry[2]]

    def test_login_then_list_read_without_secrets(self):
        value = self.run_report()
        self.assertEqual(value['status'], 'PASS')
        lotte = value['lotte'][0]
        self.assertEqual(lotte['account'], 'ow***')
        self.assertEqual(lotte['lotte']['status'], 'PASS')
        table = lotte['lotte']['list']['tables'][0]
        self.assertEqual((table['columns'], table['rows']), (['출품번호', '차명', '연식'], 2))
        self.assertIn('[PHONE]', json.dumps(table, ensure_ascii=False))
        self.assertIn('/hp/auct/myp/entry/selectMypEntryListAjax.do', lotte['lotte']['list']['calls'])
        report = json.dumps(value, ensure_ascii=False)
        self.assertNotIn('owner-id', report)
        self.assertNotIn('Secret#1', report)
        self.assertEqual([p[1] for p in self.lotte_posts()], [remote.LOTTE_CHECK, remote.LOTTE_LOGIN])
        self.assertEqual(json.loads(self.sites.read_text()), {remote.key('owner-id'): {'lotte': 'ok'}})
        self.assertEqual(self.sites.stat().st_mode & 0o777, 0o600)

    def test_glovis_only_reads_its_login_page(self):
        self.run_report()
        glovis = [entry for entry in FakeBrowser.log if entry[0] == remote.GLOVIS]
        self.assertEqual([(p, d) for _, p, d in glovis], [('/robots.txt', {}), ('/login.do', {})])

    def test_refusal_is_never_retried(self):
        FakeBrowser.answers[remote.LOTTE_CHECK] = (200, '', json.dumps({'resultCd': 'errUserAuth'}))
        first = self.run_report()
        self.assertEqual(first['lotte'][0]['lotte'], {'status': 'REFUSED', 'result_code': 'errUserAuth', 'requests': 2})
        FakeBrowser.log = []
        second = self.run_report()
        self.assertEqual(second['lotte'][0]['lotte']['status'], 'ALREADY_TRIED')
        self.assertEqual(self.lotte_posts(), [])

    def test_second_step_stops(self):
        FakeBrowser.answers[remote.LOTTE_LOGIN] = (200, '', '<p>보안문자를 입력하세요</p><div class="g-recaptcha"></div>')
        value = self.run_report()
        self.assertEqual(value['status'], 'STOPPED_SECOND_STEP')
        self.assertEqual(json.loads(self.sites.read_text())[remote.key('owner-id')], {'lotte': 'captcha'})
        FakeBrowser.log = []
        self.run_report()
        self.assertEqual(self.lotte_posts(), [])  # not tried again either

    def test_page_words_alone_do_not_stop(self):
        # R1: Lotte shows «인증번호» (remote-bidding sign-up) on its pages; that is not a login step
        FakeBrowser.answers[remote.LOTTE_LOGIN_PAGE] = (200, '', '<form id="loginForm"><input name="userId"></form>'
                                                                  '<p>원격경매 인증번호 발송</p>')
        self.assertEqual(self.run_report()['status'], 'PASS')

    def test_captcha_on_login_page_sends_nothing_and_is_not_an_attempt(self):
        FakeBrowser.answers[remote.LOTTE_LOGIN_PAGE] = (200, '', '<form id="loginForm"><div class="g-recaptcha"></div>'
                                                                  '</form>')
        value = self.run_report()
        self.assertEqual(value['status'], 'STOPPED_SECOND_STEP')
        self.assertIn('g-recaptcha', value['lotte'][0]['lotte']['mark'])
        self.assertEqual(self.lotte_posts(), [])
        self.assertFalse(self.sites.exists())

    def test_r1_stop_without_sending_is_tried_again(self):
        self.sites.write_text(json.dumps({remote.key('owner-id'): {'lotte': 'stopped'}}))
        self.assertEqual(self.run_report()['lotte'][0]['lotte']['status'], 'PASS')

    def test_working_login_reads_the_list_in_detail(self):
        self.run_report()
        FakeBrowser.log = []
        FakeBrowser.answers[remote.LOTTE_LIST] = (200, remote.LOTTE + remote.LOTTE_LIST, LIST.replace(
            '<html>', '<html><form id="listForm"><input type="hidden" name="pageIndex" value="1">'
                      '<select name="searchAuctDt"><option value="20261130" selected>11.30</option></select></form>'
                      '<p>총 출품대수 711대</p><img src="/img/car/1001.jpg"><a onclick="fnDetail(1001)">x</a>'))
        value = self.run_report()
        lotte = value['lotte'][0]['lotte']
        self.assertEqual(lotte['list_form'], [('pageIndex', '1'), ('searchAuctDt', '[N]')])
        self.assertEqual(self.lotte_posts()[-1][2], {'pageIndex': '1', 'searchAuctDt': '20261130'})
        self.assertIn('/img/car/1001.jpg', lotte['list_post']['detail']['images'])
        self.assertIn('fnDetail(1001)', lotte['list_post']['detail']['onclicks'])
        self.assertNotIn('Secret#1', json.dumps(value, ensure_ascii=False))

    def test_no_accounts_yet(self):
        self.logins.unlink()
        value = self.run_report()
        self.assertEqual(value['status'], 'NO_ACCOUNTS')
        self.assertEqual([e for e in FakeBrowser.log if e[0] == remote.LOTTE], [])

    def test_honest_client_name(self):
        self.assertTrue(remote.UA.startswith('UAART-'))
        self.assertNotIn('Mozilla', remote.UA)

    def test_clean(self):
        self.assertEqual(remote.clean('a@b.co 010-1234-5678 1234567 pw', ['pw']), '[EMAIL] [PHONE] [N] [SECRET]')


if __name__ == '__main__':
    unittest.main()
