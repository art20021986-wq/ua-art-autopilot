#!/usr/bin/env python3
"""BINDDIAG: read-only report of bind state; no link_code/no write; PII-safe (ids/booleans only, no raw name/phone/code)."""
import datetime
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402
import transport as t  # noqa: E402

PHONE = '+380991112233'


class FakeAlerts:
    def __init__(self, chat_id, code='abc', welcomed=(False,)):
        self._chat_id, self._code, self._welcomed = chat_id, code, welcomed
        self.link_code_calls = 0

    def contacts(self):
        return [{'id': 7, 'phone': PHONE, 'name': 'Петренко Петро', 'chat_id': self._chat_id,
                 'code': self._code, 'code_until': '2099-01-01T00:00:00Z'}]

    def requests(self, contact_id=None):
        return [{'id': i, 'welcomed': w} for i, w in enumerate(self._welcomed)] if contact_id == 7 else []

    def link_code(self, cid):
        self.link_code_calls += 1  # MUST never be called by a read-only diagnostic
        return 'should-not-be-called'


class FakeWorkOff:
    BOT = 'UA_artcompany_LLC_bot'

    @staticmethod
    def _load():
        return {}


class FakeText:
    TEXT = {'bad_code': 'bad'}


class ReportTests(unittest.TestCase):
    def setUp(self):
        remote.PHONE_SHA256 = hashlib.sha256(PHONE.encode()).hexdigest()

    def test_never_calls_link_code_and_no_pii(self):
        fa = FakeAlerts(chat_id=None, code='abc', welcomed=(False,))
        out = remote.report(alerts=fa, work=FakeWorkOff(), text=FakeText())
        self.assertEqual(fa.link_code_calls, 0)          # read-only: never rotates the code
        self.assertEqual(out['remote_write_count'], 0)
        blob = json.dumps(out, ensure_ascii=False)
        self.assertNotIn('Петренко', blob)
        self.assertNotIn(PHONE, blob)
        self.assertNotIn('abc', blob)                    # raw code never returned

    def test_not_bound_flags(self):
        out = remote.report(alerts=FakeAlerts(chat_id=None), work=FakeWorkOff(), text=FakeText())
        self.assertFalse(out['had_group'])
        self.assertFalse(out['matches_target'])
        self.assertTrue(out['code_present'])
        self.assertTrue(out['code_valid'])

    def test_bound_basic_sign_matches(self):
        out = remote.report(alerts=FakeAlerts(chat_id=-5464248373, welcomed=(True,)), work=FakeWorkOff(), text=FakeText())
        self.assertTrue(out['had_group'])
        self.assertTrue(out['matches_target'])           # -id (basic group) recognised as the target
        self.assertEqual(out['request_welcomed'], [True])

    def test_bound_super_sign_matches(self):
        out = remote.report(alerts=FakeAlerts(chat_id=-(10**12 + 5464248373)), work=FakeWorkOff(), text=FakeText())
        self.assertTrue(out['matches_target'])           # -100…id (supergroup) recognised as the target


class ReplyIdentityTests(unittest.TestCase):
    TC = {'bad_code': 'Невірний код', 'welcome': 'Вітаємо, друже!'}
    CU = {'START_SCREEN': 'Ласкаво просимо до UA ART COMPANY — каталог нижче, тисніть кнопку.'}

    def test_bad_code_exact(self):
        tag = remote.reply_identity('Невірний код', self.TC, self.CU)
        self.assertEqual(tag.get('text_key_exact'), 'bad_code')

    def test_welcome_prefix(self):
        tag = remote.reply_identity('Вітаємо, Віталію!', self.TC, self.CU)
        self.assertTrue(tag.get('welcome_prefix'))

    def test_storefront_exact(self):
        tag = remote.reply_identity(self.CU['START_SCREEN'], self.TC, self.CU)
        self.assertEqual(tag.get('client_ui_exact'), 'START_SCREEN')

    def test_other_leaks_no_text(self):
        tag = remote.reply_identity('щось геть інше', self.TC, self.CU)
        self.assertNotIn('text_key_exact', tag)
        self.assertNotIn('щось', json.dumps(tag, ensure_ascii=False))  # only len + salted hash
        self.assertEqual(set(tag), {'len', 'sha8'})


class AlertsSourceAndHoldersTests(unittest.TestCase):
    def test_source_body_and_preclear(self):
        import shutil
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / 'ua_lot_alerts.py').write_text(
                "def link_code(contact_id, db=None):\n"
                "    code = secrets.token_urlsafe(12)\n"
                "    return code\n"
                "def link_group(code, chat_id, title, db=None):\n"
                "    with closing(_connect(db)) as connection, connection:\n"
                "        row = connection.execute('SELECT * FROM contacts WHERE code = ?').fetchone()\n"
                "        connection.execute('UPDATE contacts SET chat_id = NULL WHERE chat_id = ?', (int(chat_id),))\n"
                "    return contact(row['id'])\n")
            out = remote.read_alerts_source(home)
            self.assertTrue(out['present'])
            self.assertTrue(out['has_preclear'])
            self.assertTrue(any('link_group' in ln for ln in out['link_group']))
            self.assertTrue(any('link_code' in ln for ln in out['link_code']))

    def test_source_missing_preclear_detected(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / 'ua_lot_alerts.py').write_text(
                "def link_group(code, chat_id, title, db=None):\n"
                "    row = c.execute('SELECT * FROM contacts WHERE code = ?').fetchone()\n"
                "    c.execute('UPDATE contacts SET chat_id = ? WHERE id = ?', (int(chat_id), row['id']))\n")
            out = remote.read_alerts_source(home)
            self.assertFalse(out['has_preclear'])

    def test_chat_id_holders(self):
        KEEP = remote.KEEP_ID

        class A:
            def contacts(self):
                return [{'id': 1, 'phone': '+100', 'chat_id': -KEEP, 'code': None},
                        {'id': 2, 'phone': '+200', 'chat_id': -(10 ** 12 + KEEP), 'code': 'x'},
                        {'id': 3, 'phone': '+300', 'chat_id': None, 'code': None}]
        out = remote.scan_chat_id_holders(A())
        forms = sorted(h['form'] for h in out['holders'])
        self.assertEqual(forms, ['basic', 'super'])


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
                        now=datetime.datetime(2026, 12, 9, 19, 0, tzinfo=datetime.timezone.utc))
        self.assertEqual(out['status'], 'PASS')
        self.assertTrue(any(x == ('json', 'POST', 'schedule/') for x in calls))


class ControllerTests(unittest.TestCase):
    TASK = 'BINDDIAG-20261209'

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
                    return {'status': 'PASS', 'mode': mode, 'had_group': True, 'matches_target': True}

            receipt = c.execute(env, root=root, api=Api(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/group_bind_diag_001/20261209.json')
            self.assertEqual(receipt['tests_scope'], 'READ_ONLY_BIND_DIAG')


if __name__ == '__main__':
    unittest.main()
