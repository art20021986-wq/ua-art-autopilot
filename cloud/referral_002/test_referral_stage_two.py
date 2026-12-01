#!/usr/bin/env python3
"""REFERRAL-001 этап 2: первый договор в CRM (только чтение), «чекає виплати», уведомление один раз, «виплачено»,
учёт владельца, вкладка «🎁 Рекомендації»."""
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for folder in ('referral_001', 'client_search_001', 'bid_chat_001', 'cabinet_fix_003', 'cabinet_mirror_001',
               'cabinet_fix_001', 'autosearch_004', 'auction_no_deposit_001'):
    sys.path.append(str(HERE.parent / folder))
telegram = types.ModuleType('telegram')
telegram.InlineKeyboardButton = lambda label, callback_data=None: (label, callback_data)
telegram.InlineKeyboardMarkup = lambda rows: rows
sys.modules['telegram'] = telegram
for name in ('telegram.error', 'telegram.ext'):
    sys.modules.setdefault(name, types.ModuleType(name))

import ua_auction_clients as clients  # noqa: E402
import ua_client_invite as invites  # noqa: E402
import ua_referrals as referrals  # noqa: E402

ME, FRIEND = '+380000000055', '+380991112233'


def crm(path, rows):
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE crm_orders (id INTEGER, phone TEXT, created_at TEXT, subject TEXT)')
        db.execute('CREATE TABLE crm_pay_car (order_id INTEGER, title TEXT, lot_url TEXT)')
        for row in rows:
            db.execute('INSERT INTO crm_orders VALUES (?,?,?,?)', row[:4])
            if len(row) > 4:
                db.execute('INSERT INTO crm_pay_car VALUES (?,?,?)', (row[0],) + row[4:])


class StageTwoTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for module, name in ((referrals, 'r.db'), (invites, 'i.db'), (clients, 'c.db')):
            patcher = patch.object(module, 'DB', self.root / name)
            patcher.start()
            self.addCleanup(patcher.stop)
        clients.create('Петренко', 'Іван', ME, 'i@example.com', '—', 0)
        referrals.invite(ME, {'surname': 'Бондар', 'name': 'Ігор', 'phone': FRIEND})

    def test_first_contract_due_notified_once_and_paid(self):
        path = self.root / 'crm.db'
        crm(path, [(2, '0991112233', '2026-12-02T10:00', 'договір', 'Kia K5', 'https://www.encar.com/x'),
                   (1, '+38 (099) 111-22-33', '2026-11-30T09:00', 'перший', 'Hyundai Tucson', 'https://glovis.net/y')])
        before = path.read_bytes()
        self.assertEqual(referrals.check_orders(path), 1)
        self.assertEqual(path.read_bytes(), before)  # crm.db — только чтение
        self.assertEqual(referrals.check_orders(path), 0)
        rows = referrals.unnotified()
        self.assertEqual((rows[0]['friend'], rows[0]['referrer'], rows[0]['order_model'], rows[0]['order_country']),
                         ('Ігор Бондар', 'Петренко Іван', 'Hyundai Tucson', '🇰🇷 Корея'))
        import ua_referrals_bot as bot
        self.assertEqual(bot.text(rows[0]), '🎁 <b>Ігор Бондар</b> оформив перше авто (🇰🇷 Корея · Hyundai Tucson), '
                                            'порекомендував <b>Петренко Іван</b> → <b>$100 до виплати</b> Петренко Іван')
        referrals.notified(rows[0]['id'])
        self.assertEqual(referrals.unnotified(), [])
        summary = referrals.owner_summary()
        self.assertEqual((summary['invited'], summary['ordered'], summary['due_usd']), (1, 1, 100))
        self.assertEqual(referrals.of_client(ME)['earned_usd'], 100)
        self.assertTrue(referrals.mark_paid(rows[0]['id'], 'Артем'))
        self.assertFalse(referrals.mark_paid(rows[0]['id'], 'Артем'))
        self.assertEqual(referrals.owner_summary()['due_usd'], 0)
        self.assertEqual(referrals.of_client(ME)['friends'][0]['status'], 'paid')

    def test_no_contract_nothing_due(self):
        path = self.root / 'crm.db'
        crm(path, [(1, '+380000000099', '2026-11-30', 'x')])
        self.assertEqual(referrals.check_orders(path), 0)
        self.assertEqual(referrals.owner_summary()['due_usd'], 0)

    def test_owner_only(self):
        import ua_lot_alerts_web as web
        self.assertIn('alerts/ref_paid', web.OWNER_ONLY)
        self.assertIn('alerts/ref_paid', web.POST)


class BidsBotHookTests(unittest.TestCase):
    def test_registered_from_bids_bot(self):
        source = (HERE / 'ua_auction_bids_bot.py').read_text(encoding='utf-8')
        self.assertIn('import ua_referrals_bot\n        ua_referrals_bot.register(app, group)', source)


class PageTests(unittest.TestCase):
    def test_build(self):
        import candidate_builder as builder
        page = builder.page((HERE / 'fixtures' / 'kabinet.html').read_text(encoding='utf-8'))
        for mark in ('id="ua-manager-v11-js"', 'data-tab="ref"', 'id="mr-ref"', 'id="ua-cab-ref-v1-js"',
                     'id="ua-cab-search-v1-js"', 'id="ua-cab-mirror-v4-js"', 'id="ua-cab-join-v2-js"'):
            self.assertEqual(page.count(mark), 1, mark)
        self.assertNotIn('ua-manager-v10', page)


if __name__ == '__main__':
    unittest.main()
