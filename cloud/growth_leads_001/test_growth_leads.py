#!/usr/bin/env python3
"""GROWTH-LEADS: read-only; no personal data leaves the server; a failed read is never «no enquiries»."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402
import transport  # noqa: E402


def lead(**changes):
    value = {'key': 'or:9', 'folder': 'stock', 'created_at': 1798740592, 'name': 'Іван Петренко', 'phone': '+380671234567',
             'telegram': '@ivan_p', 'subject': 'UA-0001', 'source': 'x', 'detail': 'секретный текст'}
    value.update(changes)
    return SimpleNamespace(**value)


ENQUIRY = {'id': 9, 'number': 'OR-000009', 'data': {'customer_name': 'Іван Петренко', 'source_path': '/video/ua/UA-0001.html',
                                                    'attribution': {'utm_source': 'instagram', 'utm_medium': 'social'}}}


class RowTests(unittest.TestCase):
    def test_no_personal_data(self):
        state = {'status': 'in_work', 'note': 'позвонить Ивану', 'changed_at': 1798800000}
        row = remote.public_row(lead(), state, ENQUIRY)
        text = json.dumps(row, ensure_ascii=False)
        for secret in ('Іван', 'Петренко', '671234567', 'ivan_p', 'секретный', 'позвонить'):
            self.assertNotIn(secret, text)
        self.assertEqual((row['number'], row['status'], row['ad_source'], row['has_note'], row['test_mark']),
                         ('OR-000009', 'in_work', 'instagram', True, False))
        self.assertEqual(row['created_at'], '2026-12-31T18:09:52Z')

    def test_new_without_state_and_bot_lead(self):
        row = remote.public_row(lead(key='bot:ab12'), None, None)
        self.assertEqual((row['number'], row['status'], row['from'], row['page']), ('bot:ab12', 'new', 'client_bot', None))

    def test_free_text_is_cleaned(self):
        for text in ('BMW X5 +38 067 123 45 67', 'BMW X5 @ivan_p', 'BMW X5 a@b.com', 'BMW X5 t.me/ivan'):
            self.assertEqual(remote.safe(text), 'BMW X5 …')
        self.assertEqual(remote.safe('Hyundai Tucson 2021'), 'Hyundai Tucson 2021')
        self.assertIsNone(remote.safe_path('/video/?phone=380671234567'))

    def test_test_mark(self):
        self.assertTrue(remote.is_test(lead(name='ТЕСТ реклама')))
        self.assertTrue(remote.is_test(lead(phone='099 222 20 02')))
        self.assertFalse(remote.is_test(lead(phone='')))


class ReadTests(unittest.TestCase):
    def test_states_read_only(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'crm.db'
            con = sqlite3.connect(path)
            con.execute('CREATE TABLE lead_state (lead_key TEXT, status TEXT, note TEXT, changed_by INTEGER, changed_at INTEGER)')
            con.execute("INSERT INTO lead_state VALUES ('or:9', 'in_work', 'n', 1, 5)")
            con.commit()
            con.close()
            self.assertEqual(remote.read_states(path), {'or:9': {'status': 'in_work', 'note': 'n', 'changed_at': 5}})

    def test_repeats_then_fails(self):
        calls = []

        def step():
            calls.append(1)
            if len(calls) < 3:
                raise OSError
            return 'ok'
        self.assertEqual(remote.repeated(step, sleep=lambda s: None), 'ok')
        with self.assertRaises(OSError):
            remote.repeated(lambda: (_ for _ in ()).throw(OSError()), sleep=lambda s: None)

    def test_failed_read_reports_type_only(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(remote, 'HERE', Path(temp)), \
             patch.object(remote, 'report', side_effect=ValueError('Іван +380671234567')), \
             patch.object(sys, 'argv', ['x', '--run', '7']):
            remote.main()
            text = (Path(temp) / 'runs/7/receipt-probe.json').read_text()
        self.assertEqual((json.loads(text)['status'], json.loads(text)['error']), ('FAIL', 'ValueError'))
        self.assertNotIn('380', text)


class FakeAPI:
    def run(self, mode, run_id, bundle):
        return {'status': 'PASS', 'leads': []}


class DeliveryTests(unittest.TestCase):
    TASK = 'GROWTH-LEADS-20270102'

    def test_report_saved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            request = root / 'tasks/requests' / (self.TASK + '.json')
            request.parent.mkdir(parents=True)
            request.write_text(json.dumps({'production_required': False}))
            env = {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                   'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK,
                   'UAART_REQUEST_SHA256': c.sha(request.read_bytes()), 'UAART_RUN_ID': '7'}
            receipt = c.execute(env, root=temp, api=FakeAPI(), upload=lambda a: 'b' * 64)
        self.assertEqual(receipt['evidence_path'], 'cloud/growth_leads_001/20270102.json')

    def test_never_the_bot(self):
        api = transport.API('test-token')
        with patch.object(api, 'file', return_value=None), patch.object(api, 'json', return_value={'id': transport.BOT_ID}):
            with self.assertRaisesRegex(transport.TransportError, 'TRIGGER_IDENTITY'):
                api.run('probe', '1', 'a' * 64)


if __name__ == '__main__':
    unittest.main()
