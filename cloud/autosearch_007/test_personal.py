"""AUTOSEARCH-007: each site manager has his own password (owner 29.11: «пусть будет у каждого пароль разный»).
The CRM bot gives a personal password once; personal() replaces it; no shared password is left. Stand-in phones only."""
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'autosearch_006'), str(HERE.parent / 'autosearch_004'),
                str(HERE.parent / 'auction_no_deposit_001')]

import ua_auction_clients as clients  # noqa: E402
import ua_site_managers as managers  # noqa: E402
import ua_site_managers_join as join  # noqa: E402
import ua_auction_web as site  # noqa: E402

PHONE, OTHER = '+380000000088', '+380000000089'


class PersonalTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for target, name, value in ((clients, 'DB', root / 'clients.db'), (managers, 'DB', root / 'managers.db'),
                                    (join, 'TELEGRAM', root / 't.json')):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_the_bot_gives_a_personal_password_once(self):
        answer = join.create(1, PHONE, 'Олег', 'Олегов', 'o@example.com', 77)
        password = re.search(r'<code>(.+?)</code>', answer).group(1)
        self.assertIn('Пароль показан один раз', answer)
        self.assertEqual(site._verify(PHONE, password)['role'], 'manager')
        self.assertIn('У вас уже есть вход', join.create(1, PHONE, 'Олег', 'Олегов', 'o@example.com', 77))
        other = join.create(1, OTHER, 'Пётр', '', 'p@example.com', None, join.TEXT['other_done'])
        self.assertNotEqual(re.search(r'<code>(.+?)</code>', other).group(1), password)

    def test_personal_creates_then_replaces(self):
        first = join.personal(PHONE, 'Артём', 'Бровинский', 1001)
        self.assertEqual(site._verify(PHONE, first)['name'], 'Артём')
        second = join.personal(PHONE, 'Артём', 'Бровинский')
        self.assertIsNone(site._verify(PHONE, first))
        self.assertEqual(site._verify(PHONE, second)['role'], 'manager')
        self.assertEqual(len(managers.all_managers()), 1)

    def test_no_shared_password_left(self):
        for name in ('SALT', 'PASSWORD_HASH', 'PREAPPROVED', 'preapproved'):
            self.assertFalse(hasattr(join, name), name)
        self.assertNotIn('preapproved', (HERE / 'ua_auction_web.py').read_text(encoding='utf-8'))

    def test_a_client_phone_is_not_taken(self):
        clients.create('Клиент', 'Тест', PHONE, 'c@example.com', 'Киев', 1)
        self.assertIn('занят', join.create(1, PHONE, 'Олег', 'Олегов', 'o@example.com', 77))


class NoPhoneTests(unittest.TestCase):
    def test_only_stand_ins_and_the_company_number(self):
        for path in HERE.glob('*.py'):  # the company number is public (the site); no private phone in the package
            for found in re.findall(r'380[\d\s()-]{9,16}', path.read_text(encoding='utf-8')):
                self.assertIn(re.sub(r'\D', '', found)[:12], ('380000000088', '380000000089', '380992222002'), path.name)


if __name__ == '__main__':
    unittest.main()
