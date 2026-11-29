#!/usr/bin/env python3
"""LOGIN-LIST: the logins go only to Telegram (the owner and the managing admin), never into the receipt."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402

OWNER, OLEG = 1001, 1002


class RemoteTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        (self.home / 'auction_clients').mkdir()
        with sqlite3.connect(str(self.home / 'auction_clients/managers.db')) as db:
            db.execute('CREATE TABLE clients (phone, surname, name, blocked, created_by, salt, password_hash)')
            db.executemany('INSERT INTO clients VALUES (?, ?, ?, ?, ?, ?, ?)', [
                ('+380000000011', 'Бровинский', 'Артём', 0, OWNER, b'S', b'H'),
                ('+380000000022', 'Олегов', 'Олег', 0, OLEG, b'S', b'OTHER'),
                ('+380000000033', 'UA ART', 'Александр', 0, 0, b'S', b'H')])
        with sqlite3.connect(str(self.home / 'auction_clients/clients.db')) as db:
            db.execute('CREATE TABLE clients (phone, surname, name)')
            db.execute("INSERT INTO clients VALUES ('+380000000099', 'Клиент', 'Тест')")
        (self.home / 'auction_clients/manager_telegram.json').write_text(json.dumps({'+380000000099': OWNER}))
        (self.home / 'team_token.txt').write_text('123:stand-in\n')
        full = types.ModuleType('ua_full_access')
        full.ids = lambda primary=None: [OWNER, OLEG]
        patcher = patch.dict(sys.modules, {'ua_full_access': full})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.sent = []
        patcher = patch.object(remote, 'shared', lambda: (b'S', b'H'))
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = patch.object(remote, 'send', lambda token, chat, text: self.sent.append((chat, text)) or True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_each_gets_his_own_login_on_top_and_the_receipt_has_no_phone(self):
        with patch.object(remote, 'HOME', self.home):
            value = remote.report()
        self.assertEqual((value['status'], value['logins'], value['recipients']), ('PASS', 3, 2))
        self.assertNotIn('380', json.dumps(value))
        owner, oleg = dict(self.sent)[OWNER], dict(self.sent)[OLEG]
        self.assertIn('Ваш логин: <b>+380000000011</b>', owner)
        self.assertIn('Ваш логин: <b>+380000000022</b>', oleg)
        self.assertIn('• Александр — +380000000033', owner)
        self.assertNotIn('UA ART', owner)
        self.assertIn('Общий пароль на нём: ✅ да', owner)
        self.assertIn('Общий пароль на нём: ❌ нет', oleg)
        self.assertIn('⚠️ Номер +380000000099 записан на сайте как клиент', owner)
        self.assertEqual([(m['shared_password'], m['phone_is_client']) for m in value['messages']],
                         [(True, True), (False, False)])

    def test_no_own_login_says_how_to_make_one(self):
        with sqlite3.connect(str(self.home / 'auction_clients/managers.db')) as db:
            db.execute('DELETE FROM clients WHERE created_by = ?', (OWNER,))
        (self.home / 'auction_clients/manager_telegram.json').unlink()
        with patch.object(remote, 'HOME', self.home):
            remote.report()
        self.assertIn('отправьте этому боту свой контакт', dict(self.sent)[OWNER])

    def test_main_sends_once_per_run(self):
        with patch.object(remote, 'HOME', self.home), patch.object(remote, 'HERE', self.home / 'pkg'), \
             patch.object(remote.resource, 'setrlimit'), patch.object(sys, 'argv', ['x', '--run', '7']):
            remote.main()
            remote.main()
        self.assertEqual(len(self.sent), 2)
        receipt = (self.home / 'pkg/runs/7/receipt-probe.json').read_text()
        self.assertNotIn('380', receipt)


class ControllerTests(unittest.TestCase):
    TASK = 'LOGIN-LIST-20261129'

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
                    return {'daily_cpu_limit_seconds': 1}

            receipt = c.execute(env, root=root, api=FakeAPI(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/login_list_001/20261129.json')


if __name__ == '__main__':
    unittest.main()
