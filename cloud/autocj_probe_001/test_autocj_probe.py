#!/usr/bin/env python3
"""AUTOCJ-PROBE: one attempt per account, stop on a second step, login never in the report, only its receipt written."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402

LOGIN, WORD = 'owner@example.com', 'pw-' + 'x' * 12


class FakeDriver:
    def __init__(self):
        self.quit_called = False

    def execute_script(self, script):
        return 'Chrome/131 HeadlessChrome'

    def quit(self):
        self.quit_called = True


class RemoteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        home = Path(self.temp.name)
        accounts = [{'login': LOGIN, 'password': WORD}, {'login': 'lotte@example.com', 'password': 'p2'},
                    {'login': 'third@example.com', 'password': 'p3'}]
        (home / 'auction_logins.json').write_text(json.dumps({'accounts': accounts}))
        (home / 'auction_login_sites.json').write_text(json.dumps({remote.key('lotte@example.com'): {'lotte': 'ok'}}))
        self.patches = [patch.object(remote, 'LOGINS', home / 'auction_logins.json'),
                        patch.object(remote, 'SITES', home / 'auction_login_sites.json')]
        for item in self.patches:
            item.start()
        self.driver = FakeDriver()

    def tearDown(self):
        for item in self.patches:
            item.stop()
        self.temp.cleanup()

    def run_report(self, results, pages=None):
        calls = []

        def sign_in(driver, account):
            calls.append(account['login'])
            return results[len(calls) - 1]
        page = lambda driver, url, secrets: {'text': remote.clean('Nissan Note NE12-212514 ' + LOGIN + ' ' + WORD, secrets)}
        with patch.object(remote, 'browser', return_value=self.driver), patch.object(remote, 'sign_in', sign_in), \
                patch.object(remote, 'page', page), patch.object(remote, 'note_page', return_value={'images': 30}):
            return remote.report(), calls

    def test_only_last_saved_account_once(self):
        value, calls = self.run_report(['ok'])
        self.assertEqual(calls, ['third@example.com'])
        self.assertEqual(value['candidates'], 1)
        self.assertTrue(value['note_in_list'])
        text = json.dumps(value)
        self.assertNotIn('third@example.com', text)
        self.assertEqual(value['attempts'], [{'login': 'th***', 'result': 'ok'}])
        self.assertTrue(self.driver.quit_called)

    def test_refused_no_retry(self):
        value, calls = self.run_report(['refused', 'ok'])
        self.assertEqual(calls, ['third@example.com'])
        self.assertEqual(value['status'], 'NOT_SIGNED_IN')

    def test_second_step_stops(self):
        value, calls = self.run_report(['second_step', 'ok'])
        self.assertEqual((calls, value['status']), (['third@example.com'], 'STOP_SECOND_STEP'))

    def test_no_logins_file(self):
        with patch.object(remote, 'LOGINS', Path(self.temp.name) / 'none.json'):
            self.assertEqual(remote.report()['status'], 'NO_ACCOUNT')

    def test_why_masks_and_keeps_api_status(self):
        class Page:
            current_url = 'https://autocj.co.jp/ru/autocom_login?callbackUrl=x'
            text = 'Invalid ID or password ' + LOGIN + ' ' + WORD

            def execute_script(self, script):
                return self.text

            def get_log(self, kind):
                event = {'method': 'Network.responseReceived',
                         'params': {'response': {'url': 'https://autocj.co.jp/api/v1/auth/login?x=1', 'status': 401}}}
                return [{'message': json.dumps({'message': event})}, {'message': 'bad'}]
        value = remote.why(Page(), (LOGIN, WORD))
        self.assertEqual(value['path'], '/ru/autocom_login')
        self.assertEqual(value['api'], ['401 /api/v1/auth/login'])
        self.assertNotIn(WORD, value['text'])
        self.assertNotIn(LOGIN, value['text'])

    def test_second_step_signs(self):
        class Page:
            def __init__(self, html, text):
                self.page_source, self.text = html, text

            def execute_script(self, script):
                return self.text
        self.assertFalse(remote.second_step(Page('<img src="/_next/image?url=%2Fassets%2Flogo.webp">', 'Sign in')))
        self.assertTrue(remote.second_step(Page('<script src="https://www.google.com/recaptcha/api.js">', '')))
        self.assertTrue(remote.second_step(Page('', 'Введите код подтверждения из письма')))
        self.assertTrue(remote.second_step(Page('', 'Enter your 2FA code')))

    def test_logins_file_never_written(self):
        source = (Path(__file__).resolve().parent / 'source_remote.py').read_text(encoding='utf-8')
        for word in ('LOGINS.write', 'SITES.write', "open(LOGINS", '/api/v1/auth/login', 'user-agent='):
            self.assertNotIn(word, source)

    def test_main_writes_only_its_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            with patch.object(remote, 'HERE', home / 'pkg'), patch.object(remote, 'report', return_value={'status': 'PASS'}), \
                    patch.object(remote.resource, 'setrlimit'), patch.object(sys, 'argv', ['x', '--run', '7']):
                self.assertEqual(remote.main(), 0)
            receipt = json.loads((home / 'pkg/runs/7/receipt-probe.json').read_text())
        self.assertEqual((receipt['status'], receipt['remote_write_count']), ('PASS', 0))


class ControllerTests(unittest.TestCase):
    TASK = 'AUTOCJ-PROBE-20261202-R2'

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
                    return {'status': 'PASS', 'mode': mode}

                def json(self, method, path):
                    return {}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/autocj_probe_001/20261202-R2.json')


if __name__ == '__main__':
    unittest.main()
