"""AUTOSEARCH-009: «🪪 Моя картка» — only after Google/Apple sign-in, no ИНН anywhere, a search/group only when ready().
Temporary files and made-up data only."""
import datetime
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ua_client_card as card  # noqa: E402

OWNER = '+380000000055'
GOOGLE = {'provider': 'google', 'subject': '1001'}


def form(**changes):
    value = {'surname': 'Петренко', 'name': 'Іван', 'patronymic': 'Олегович', 'birth': '1986-02-20',
             'email': 'ivan@example.com', 'city': 'Київ', 'phone': '+380 00 000 00 55', 'telegram': '@ivan_k5'}
    value.update(changes)
    return value


class CardTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patcher = patch.object(card, 'DB', Path(folder.name) / 'cards.db')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_every_field_is_required(self):
        for key in ('surname', 'name', 'patronymic', 'birth', 'email', 'city', 'phone', 'telegram'):
            with self.assertRaises(card.CardError):
                card.clean(form(**{key: ''}))

    def test_adults_only(self):
        with self.assertRaisesRegex(card.CardError, 'adult'):
            card.clean(form(birth='2010-05-05'), today=datetime.date(2026, 11, 29))

    def test_no_sign_in_no_card(self):
        for identity in (None, {}, {'provider': 'facebook', 'subject': '1'}, {'provider': 'google', 'subject': ''}):
            with self.assertRaisesRegex(card.CardError, 'identity'):
                card.save(OWNER, identity, form())

    def test_ready_only_with_the_card_and_the_same_account(self):
        with self.assertRaisesRegex(card.CardError, 'card'):
            card.ready(OWNER, GOOGLE, OWNER)
        shown = card.save(OWNER, GOOGLE, form())
        self.assertEqual(os.stat(card.DB).st_mode & 0o777, 0o600)
        self.assertTrue(card.ready(OWNER, GOOGLE, OWNER))
        with self.assertRaisesRegex(card.CardError, 'identity'):
            card.ready(OWNER, {'provider': 'apple', 'subject': '1001'}, OWNER)
        with self.assertRaisesRegex(card.CardError, 'identity'):
            card.ready(OWNER, None, OWNER)
        self.assertEqual((shown['self'], shown['provider'], shown['patronymic']), (True, 'google', 'Олегович'))

    def test_a_buyer_of_the_client(self):
        card.save(OWNER, GOOGLE, form())
        buyer = card.save(OWNER, GOOGLE, form(surname='Коваль', name='Ольга', phone='+380000000077'))
        self.assertFalse(buyer['self'])
        self.assertTrue(card.ready(OWNER, GOOGLE, '+380000000077'))
        self.assertEqual([x['name'] for x in card.of_owner(OWNER)], ['Іван', 'Ольга'])


class NoInnTests(unittest.TestCase):
    def test_no_inn_anywhere_in_the_package(self):
        for path in HERE.glob('*.py'):
            if path.name == 'test_card.py':
                continue
            text = path.read_text(encoding='utf-8')
            self.assertIsNone(re.search(r"'inn'|ІПН_|WEIGHTS|inn_birth", text), path.name)


if __name__ == '__main__':
    unittest.main()
