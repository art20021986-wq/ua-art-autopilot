"""AUTOSEARCH-009: «🪪 Моя картка» — ІПН check, birth date from the ІПН, nothing secret goes out. Temporary files and
made-up numbers only."""
import datetime
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ua_client_card as card  # noqa: E402

OWNER = '+380000000055'


def inn(birth, middle='1234'):
    head = '%05d' % (birth - card.EPOCH).days + middle
    return head + str(sum(int(d) * w for d, w in zip(head, card.WEIGHTS)) % 11 % 10)


def form(**changes):
    value = {'surname': 'Петренко', 'name': 'Іван', 'birth': '1986-02-20', 'inn': inn(datetime.date(1986, 2, 20)),
             'email': 'ivan@example.com', 'city': 'Київ', 'phone': '+380 00 000 00 55', 'telegram': '@ivan_k5'}
    value.update(changes)
    return value


class InnTests(unittest.TestCase):
    def test_birth_date_and_check_digit(self):
        self.assertEqual(card.inn_birth(inn(datetime.date(1986, 2, 20))), datetime.date(1986, 2, 20))
        self.assertEqual(card.inn_birth(inn(datetime.date(1900, 1, 1))), datetime.date(1900, 1, 1))
        good = inn(datetime.date(1990, 7, 1))
        for bad in (good[:9] + str((int(good[9]) + 1) % 10), good[:9], 'abcdefghij', ''):
            with self.assertRaises(card.CardError):
                card.inn_birth(bad)


class CardTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patcher = patch.object(card, 'DB', Path(folder.name) / 'cards.db')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_every_field_is_required(self):
        for key in ('surname', 'name', 'birth', 'inn', 'email', 'city', 'phone', 'telegram'):
            with self.assertRaises(card.CardError):
                card.clean(form(**{key: ''}))

    def test_the_birth_date_must_match_the_inn(self):
        with self.assertRaisesRegex(card.CardError, 'birth_inn'):
            card.clean(form(birth='1986-02-21'))

    def test_adults_only(self):
        young = datetime.date(2010, 5, 5)
        with self.assertRaisesRegex(card.CardError, 'adult'):
            card.clean(form(birth=young.isoformat(), inn=inn(young)), today=datetime.date(2026, 11, 29))

    def test_the_inn_and_birth_date_never_go_out(self):
        shown = card.save(OWNER, form())
        self.assertEqual(os.stat(card.DB).st_mode & 0o777, 0o600)
        secret = form()['inn']
        for value in (shown, card.of_owner(OWNER), card.every()):
            self.assertNotIn(secret, repr(value))
            self.assertNotIn('1986', repr(value))
        self.assertEqual((shown['inn_ok'], shown['birth_ok'], shown['checked'], shown['self']), (True, True, False, True))

    def test_the_check_button_and_a_change_resets_it(self):
        shown = card.save(OWNER, form())
        self.assertTrue(card.check(shown['id'], 'Олег'))
        self.assertTrue(card.of_owner(OWNER)[0]['checked'])
        card.save(OWNER, form(city='Львів'))
        self.assertFalse(card.of_owner(OWNER)[0]['checked'])
        self.assertFalse(card.check(999, 'Олег'))

    def test_a_buyer_of_the_client(self):
        other = datetime.date(1979, 3, 3)
        card.save(OWNER, form())
        buyer = card.save(OWNER, form(surname='Коваль', name='Ольга', birth=other.isoformat(), inn=inn(other),
                                      phone='+380000000077'))
        self.assertFalse(buyer['self'])
        self.assertEqual([x['name'] for x in card.of_owner(OWNER)], ['Іван', 'Ольга'])


if __name__ == '__main__':
    unittest.main()
