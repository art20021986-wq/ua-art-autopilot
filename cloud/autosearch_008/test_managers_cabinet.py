"""AUTOSEARCH-008: the owner and Oleg («Управляющий») see «👥 Команда» and who issued logins; the other managers do not.
Every record goes to temporary files; stand-in phones only."""
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'autosearch_006'), str(HERE.parent / 'autosearch_004'),
                str(HERE.parent / 'auction_no_deposit_001')]

import ua_auction_clients as clients  # noqa: E402
import ua_lot_alerts as alerts  # noqa: E402
import ua_lot_alerts_web as web  # noqa: E402
import ua_site_login_note as note  # noqa: E402
import ua_site_managers as managers  # noqa: E402
import ua_site_managers_join as join  # noqa: E402
import ua_site_roles as roles  # noqa: E402

BOSS, OTHER = '+380000000088', '+380000000089'


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for target, name, value in ((clients, 'DB', root / 'clients.db'), (managers, 'DB', root / 'managers.db'),
                                    (alerts, 'DB', root / 'alerts.db'), (join, 'TELEGRAM', root / 't.json'),
                                    (roles, 'FOLDER', root), (roles, 'ADMINS', root / 'a.json'),
                                    (roles, 'ISSUED', root / 'i.json'), (roles, 'TELEGRAM', root / 't.json'),
                                    (note, 'LOGINS', root / 'l.json'), (note, 'FOLDER', root),
                                    (web.sources, 'lots', lambda: [])):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.root = root

    def user(self, phone):
        return dict(managers.get(phone), role='manager')


class RolesTests(Base):
    def test_full_access_telegram_makes_a_manager_boss(self):
        join.create(1, BOSS, 'Олег', 'Олегов', 'o@example.com', 77, None, 'Артём')
        join.create(1, OTHER, 'Пётр', 'Петров', 'p@example.com', 78, None, 'Олег')
        self.assertEqual(roles.refresh([77, 1001]), 1)
        self.assertTrue(roles.is_admin(BOSS))
        self.assertFalse(roles.is_admin(OTHER))
        self.assertEqual(os.stat(roles.ADMINS).st_mode & 0o777, 0o600)
        self.assertEqual(roles.refresh([]), 0)
        self.assertFalse(roles.is_admin(BOSS))

    def test_journal_newest_first_in_kyiv_time_without_passwords(self):
        moment = datetime.datetime(2026, 11, 29, 15, 20, tzinfo=datetime.timezone.utc)
        roles.issued('Артём', 'Олег Олегов', BOSS, 'new', moment)
        roles.issued('Артём', 'Олег Олегов', BOSS, 'password', moment + datetime.timedelta(days=1))
        self.assertEqual(roles.journal(), [{'by': 'Артём', 'to': 'Олег Олегов', 'kind': 'password', 'at': '30.11 · 17:20'},
                                           {'by': 'Артём', 'to': 'Олег Олегов', 'kind': 'new', 'at': '29.11 · 17:20'}])
        self.assertNotIn('password_hash', roles.ISSUED.read_text())

    def test_bot_creation_and_install_are_journalled(self):
        answer = join.create(1, BOSS, 'Олег', 'Олегов', 'o@example.com', 77, None, 'Артём')
        password = re.search(r'<code>(.+?)</code>', answer).group(1)
        join.personal(OTHER, 'Александр', 'UA ART')
        join.personal(OTHER, 'Александр', 'UA ART', by='Олег')
        self.assertEqual([(x['by'], x['to'], x['kind']) for x in roles.journal()],
                         [('Олег', 'Александр', 'password'), ('установка', 'Александр', 'new'),
                          ('Артём', 'Олег Олегов', 'new')])
        self.assertNotIn(password, roles.ISSUED.read_text())


class BothLoginsTests(Base):
    def test_a_client_number_gets_a_manager_login_too(self):
        import ua_auction_web as site
        _, client_password = clients.create('Клиент', 'Компания', BOSS, 'c@example.com', 'Киев', 1)
        manager_password = join.personal(BOSS, 'Артём', 'Бровинский', 1001)
        self.assertNotEqual(site._verify(BOSS, client_password).get('role'), 'manager')
        self.assertEqual(site._verify(BOSS, manager_password)['role'], 'manager')
        self.assertEqual(clients.get(BOSS)['name'], 'Компания')  # the client record is not touched


class WebTests(Base):
    def test_only_the_boss_gets_the_team(self):
        join.create(1, BOSS, 'Олег', 'Олегов', 'o@example.com', 77, None, 'Артём')
        join.create(1, OTHER, 'Пётр', 'Петров', 'p@example.com', 78, None, 'Олег')
        roles.refresh([77])
        alerts.add_client(OTHER, 'Иван', '+380000000077', None, {'maker': 'Kia', 'auctions': ['korea']})
        note.record({'phone': OTHER, 'name': 'Пётр'})
        status, mine = web.handle('alerts', {}, self.user(BOSS))
        self.assertEqual(status, '200 OK')
        team = {r['name']: r for r in mine['admin']['team']}
        self.assertEqual((team['Пётр Петров']['clients'], team['Пётр Петров']['requests'], team['Олег Олегов']['clients']),
                         (1, 1, 0))
        self.assertEqual(team['Пётр Петров']['login'], datetime.datetime.now(note.KYIV).strftime('%d.%m'))
        self.assertEqual([(x['by'], x['to']) for x in mine['admin']['issued']], [('Олег', 'Пётр Петров'),
                                                                                  ('Артём', 'Олег Олегов')])
        status, theirs = web.handle('alerts', {}, self.user(OTHER))
        self.assertNotIn('admin', theirs)


class CabinetTests(unittest.TestCase):
    def built(self):
        import cabinet_manager
        return cabinet_manager.cabinet('<html><head></head><body><div id="cab-bids"></div></body></html>')

    def test_blocks_from_the_mockup_once(self):
        page = self.built()
        for mark in ('id="mr-boss"', 'class="brand-mark mr-boss-logo"', 'data-uk="Управляющий"', 'id="mr-team"',
                     '👥 <span data-uk="Команда"', '🔑 <span data-uk="Хто кому видав вхід"',
                     'data-uk="Бачать тільки управляючі"', 'ua-manager-v5"', 'ua-manager-v5-js'):
            self.assertEqual(page.count(mark), 1, mark)
        self.assertNotIn('ua-manager-v4', page)
        self.assertNotIn('👑', page)  # owner: the logo instead of the crown
        self.assertLess(page.index('id="mr-boss"'), page.index('id="mr-team"'))
        self.assertLess(page.index('id="mr-team"'), page.index('📊'))

    def test_script_parses(self):
        if not shutil.which('node'):
            self.skipTest('node is not installed')
        script = re.search(r'<script id="ua-manager-v5-js">(.*?)</script>', self.built(), re.S).group(1)
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as handle:
            handle.write(script)
        self.addCleanup(os.unlink, handle.name)
        self.assertEqual(subprocess.run(['node', '--check', handle.name], capture_output=True).returncode, 0)


class NoPhoneTests(unittest.TestCase):
    def test_only_stand_in_phones_in_the_package(self):
        for path in HERE.glob('*.py'):
            for found in re.findall(r'380[\d\s()-]{9,16}', path.read_text(encoding='utf-8')):
                digits = re.sub(r'\D', '', found)[:12]
                self.assertTrue(digits.startswith('3800000000') or digits in ('380991112233', '380992222002'),  # the public company number
                                (path.name, digits))


if __name__ == '__main__':
    unittest.main()
