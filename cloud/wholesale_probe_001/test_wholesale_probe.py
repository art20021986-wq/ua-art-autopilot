#!/usr/bin/env python3
"""WHOLESALE-PROBE: finds the «Клиенты аукциона» lines in installed code, writes only its receipt."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402


class RemoteTests(unittest.TestCase):
    def test_lines_and_nothing_written(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            (home / 'ua_auction_clients_view.py').write_text("TITLE = '🔨 Клиенты аукциона'\nx = 1\n", encoding='utf-8')
            (home / 'ua_order').mkdir()
            (home / 'ua_order/a.py').write_text("# список клиентов аукциона +380991112233\n", encoding='utf-8')
            (home / 'other.py').write_text('y = 2\n')
            (home / 'cars_ui.py').write_text("B = ('📋 Индивидуальный заказ · 0', 'x')\n", encoding='utf-8')
            before = {p: p.read_bytes() for p in home.rglob('*') if p.is_file()}
            with patch.object(remote, 'HOME', home):
                value = remote.report()
            self.assertEqual(value['files']['ua_auction_clients_view.py']['lines'], [[1, "TITLE = '🔨 Клиенты аукциона'"]])
            self.assertEqual(value['files']['ua_order/a.py']['lines'], [[1, '# список клиентов аукциона [N]']])
            self.assertNotIn('other.py', value['files'])
            self.assertEqual(value['files']['cars_ui.py']['lines'][0][0], 1)
            self.assertEqual(before, {p: p.read_bytes() for p in home.rglob('*') if p.is_file()})

    def test_menu_files_report_every_button(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            (home / 'ua_menu_extra.py').write_text("AFTER = 'x'\nrows = [('📋 Ещё', 'more')]\ny = 1\n", encoding='utf-8')
            (home / 'other.py').write_text("rows = [('📋 Ещё', 'more')]\n", encoding='utf-8')
            with patch.object(remote, 'HOME', home):
                value = remote.report()
            self.assertEqual([n for n, _ in value['files']['ua_menu_extra.py']['lines']], [1, 2])
            self.assertNotIn('other.py', value['files'])


class OwnerLoginTests(unittest.TestCase):
    def test_yes_no_only(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            logins = home / 'auction_clients'
            logins.mkdir()
            (logins / 'site_admins.json').write_text(json.dumps([remote.OWNER_PHONE]))
            (logins / 'manager_telegram.json').write_text(json.dumps({remote.OWNER_PHONE: 77}))
            (logins / 'manager_issue_log.json').write_text(json.dumps([{'by': 'установка', 'to': 'Артём', 'phone':
                                                                        remote.OWNER_PHONE, 'kind': 'new', 'at': '29.11'}]))
            connection = sqlite3.connect(str(logins / 'managers.db'))
            connection.execute('CREATE TABLE clients (phone TEXT, password_hash BLOB)')
            connection.execute('INSERT INTO clients VALUES (?, ?)', (remote.OWNER_PHONE, b'secret'))
            connection.commit()
            connection.close()
            before = {p: p.read_bytes() for p in home.rglob('*') if p.is_file()}
            with patch.object(remote, 'HOME', home), patch.object(remote, 'LOGINS', logins):
                value = remote.owner_login()
            self.assertEqual({k: value[k] for k in ('admin', 'admins_count', 'telegram_known', 'manager_login', 'client_login')},
                             {'admin': True, 'admins_count': 1, 'telegram_known': True, 'manager_login': True,
                              'client_login': None})
            self.assertEqual(value['issued_to_owner'], [{'by': 'установка', 'kind': 'new', 'at': '29.11'}])
            self.assertNotIn('secret', json.dumps(value))
            self.assertNotIn('77', json.dumps(value))
            self.assertEqual(before, {p: p.read_bytes() for p in home.rglob('*') if p.is_file()})


class MenuTests(unittest.TestCase):
    def test_menu_runs_without_writes_and_reports_errors(self):
        self.assertIn('RLIMIT_FSIZE, (0, 0)', remote.MENU)
        self.assertIn('SIGXFSZ', remote.MENU)
        self.assertNotIn('open(', remote.MENU)
        import types
        with patch.object(remote.subprocess if hasattr(remote, 'subprocess') else __import__('subprocess'), 'run',
                          return_value=types.SimpleNamespace(returncode=1, stdout='', stderr='boom +380991112233')):
            self.assertEqual(remote.main_menu(), {'error': 'boom [N]'})
        with patch('subprocess.run', return_value=types.SimpleNamespace(returncode=0, stdout='x\n{"ROLE_OWNER": []}', stderr='')):
            self.assertEqual(remote.main_menu(), {'ROLE_OWNER': []})


class StaffTests(unittest.TestCase):
    def test_no_writes_no_phones(self):
        self.assertIn('RLIMIT_FSIZE, (0, 0)', remote.STAFF)
        self.assertIn('mode=ro', remote.STAFF)
        self.assertNotIn("'phone':", remote.STAFF)


class ControllerTests(unittest.TestCase):
    TASK = 'WHOLESALE-PROBE-20261129'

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
            self.assertEqual(receipt['evidence_path'], 'cloud/wholesale_probe_001/20261129.json')


if __name__ == '__main__':
    unittest.main()
