"""AUTOSEARCH-005: a site manager without CRM logs in with his phone and the shared password; the first correct login
creates his manager record once. A stand-in password and phone; the real list is checked for shape only, and the
package must not hold the phone in any form but the HMAC."""
import hashlib
import hmac
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'autosearch_006'), str(HERE.parent / 'autosearch_004'),
                str(HERE.parent / 'auction_no_deposit_001')]  # the installed ua_auction_web.py is AUTOSEARCH-006's

import ua_auction_clients as clients  # noqa: E402
import ua_site_managers as managers  # noqa: E402
import ua_site_managers_join as join  # noqa: E402
import ua_auction_web as site  # noqa: E402

PASSWORD, PHONE = 'Stand1nPass2', '+380000000088'
SALT = b'0123456789abcdef'


class PreapprovedTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        key = hmac.new(PASSWORD.encode(), PHONE.encode(), hashlib.sha256).hexdigest()
        for target, name, value in ((clients, 'DB', root / 'clients.db'), (managers, 'DB', root / 'managers.db'),
                                    (join, 'SALT', SALT), (join, 'PREAPPROVED', {key: 'Александр'}),
                                    (join, 'PASSWORD_HASH', hashlib.scrypt(PASSWORD.encode(), salt=SALT, n=2 ** 14, r=8,
                                                                           p=1, dklen=32))):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_first_login_creates_the_manager_once(self):
        self.assertIsNone(site._verify(PHONE, PASSWORD + 'x'))
        self.assertEqual(managers.all_managers(), [])
        first = site._verify('+380 (00) 000 00 88', PASSWORD)
        self.assertEqual((first['role'], first['name'], first['surname'], first['created_by']),
                         ('manager', 'Александр', 'UA ART', 0))
        self.assertEqual(site._verify(PHONE, PASSWORD)['role'], 'manager')
        self.assertEqual(len(managers.all_managers()), 1)
        self.assertIsNone(site._verify('+380000000089', PASSWORD))

    def test_a_client_phone_is_not_taken(self):
        clients.create('Клиент', 'Тест', PHONE, 'c@example.com', 'Киев', 1)
        self.assertIsNone(join.preapproved(PHONE, PASSWORD))


class RealListTests(unittest.TestCase):
    def test_only_an_hmac_and_a_name(self):
        import importlib
        real = importlib.reload(join).PREAPPROVED
        self.assertEqual(sorted(real.values()), ['Александр', 'Артём'])
        for key in real:
            self.assertRegex(key, r'^[0-9a-f]{64}$')
        import re
        for path in HERE.glob('*.py'):  # no Ukrainian phone number in the package but the test stand-ins
            for found in re.findall(r'380[\d\s()-]{9,16}', path.read_text(encoding='utf-8')):
                self.assertIn(re.sub(r'\D', '', found)[:12], ('380000000088', '380000000089'), path.name)


if __name__ == '__main__':
    unittest.main()
