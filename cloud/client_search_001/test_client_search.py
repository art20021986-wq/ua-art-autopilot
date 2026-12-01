#!/usr/bin/env python3
"""CLIENT-SEARCH-001: цвета (крім / тільки), поиски клиента в пределах лимита, приветствие с расшифровкой оценки,
«Очікуйте…» без подходящих авто, страница (палитра у управляющих, форма клиента)."""
import asyncio
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for folder in ('bid_chat_001', 'cabinet_fix_003', 'cabinet_mirror_001', 'cabinet_fix_001', 'autosearch_004',
               'auction_no_deposit_001'):
    sys.path.append(str(HERE.parent / folder))

telegram = types.ModuleType('telegram')
telegram.InlineKeyboardButton = lambda label, url=None, callback_data=None: (label, url, callback_data)
telegram.InlineKeyboardMarkup = lambda rows: rows
error = types.ModuleType('telegram.error')
error.TelegramError = error.BadRequest = error.ChatMigrated = error.Forbidden = type('E', (Exception,), {})
ext = types.ModuleType('telegram.ext')
ext.ApplicationHandlerStop = type('Stop', (Exception,), {})
sys.modules.update({'telegram': telegram, 'telegram.error': error, 'telegram.ext': ext})

import ua_lot_alerts as alerts  # noqa: E402
import ua_lot_alerts_telegram as text  # noqa: E402

BASE = {'maker': 'Kia', 'title': 'K5', 'auctions': ['korea']}


class ColorTests(unittest.TestCase):
    def test_modes(self):
        rule = alerts.criteria(dict(BASE, color_mode='except', colors=['yellow', 'red']))
        self.assertEqual((rule['color_mode'], rule['colors']), ('except', ['red', 'yellow']))
        lot = {'country': 'korea', 'maker': 'Kia', 'title': 'K5', 'color': 'red'}
        self.assertFalse(alerts.matches(rule, lot))
        self.assertTrue(alerts.matches(rule, dict(lot, color='white')))
        only = alerts.criteria(dict(BASE, color_mode='only', colors=['white']))
        self.assertTrue(alerts.matches(only, dict(lot, color='white')))
        self.assertFalse(alerts.matches(only, lot))
        self.assertEqual(alerts.criteria(dict(BASE, color_mode='except', colors=[]))['color_mode'], 'all')
        with self.assertRaises(alerts.AlertError):
            alerts.criteria(dict(BASE, color_mode='never', colors=['red']))
        with self.assertRaises(alerts.AlertError):
            alerts.criteria(dict(BASE, color_mode='only', colors=['pink']))

    def test_old_requests_still_match(self):
        old = {'maker': 'Kia', 'title': '', 'year_from': 0, 'year_to': 0, 'km_max': 0, 'usd_max': 0, 'fuel': '',
               'color': '', 'auctions': ['korea'], 'grades': {}}
        self.assertTrue(alerts.matches(old, {'country': 'korea', 'maker': 'Kia', 'color': 'red'}))

    def test_describe(self):
        rule = alerts.criteria(dict(BASE, color_mode='except', colors=['red', 'yellow']))
        self.assertIn('кроме красного и желтого', alerts.describe(rule, 1))
        self.assertIn('крім червоного та жовтого', alerts.describe(rule, 0))
        only = alerts.criteria(dict(BASE, color_mode='only', colors=['white', 'black', 'gray']))
        self.assertIn('белый, черный или серый', alerts.describe(only, 1))


class WelcomeTests(unittest.TestCase):
    def test_grade_meanings(self):
        rule = alerts.criteria(dict(BASE, grades={'korea': {'first': ['A', 'B'], 'second': ['A']}}))
        body = text.welcome('Іван', rule)
        self.assertIn('📊 <b>Оценка (аварии):</b> A — без аварий, детали не менялись; B — рихтовали наружные детали', body)
        self.assertIn('📊 <b>Оценка (внешний вид сейчас):</b> A — ремонт не нужен', body)
        self.assertNotIn('Оценка', text.welcome('Іван', alerts.criteria(BASE)))


class WebTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patcher = patch.object(alerts, 'DB', Path(folder.name) / 'a.db')
        patcher.start()
        self.addCleanup(patcher.stop)
        self.contact = alerts.add_contact('+380000000088', 'Іван Петренко', '+380000000055', '')

    def handle(self, action, data, user):
        import ua_lot_alerts_web as web
        site = types.ModuleType('ua_auction_web')
        site._cabinet = lambda client: {'search': [r['id'] for r in alerts.requests(contact_id=self.contact)]}
        future = types.ModuleType('ua_client_future')
        future.search_limit = lambda phone: 2
        with patch.dict(sys.modules, {'ua_auction_web': site, 'ua_client_future': future}):
            return web.handle(action, data, user)

    def test_client_adds_within_limit_and_deletes_own(self):
        client = {'phone': '+380000000055'}
        status, body = self.handle('alerts/my_add', dict(BASE), client)
        self.assertEqual(status, '200 OK')
        self.handle('alerts/my_add', dict(BASE), client)
        status, body = self.handle('alerts/my_add', dict(BASE), client)
        self.assertEqual((status, body), ('400 Bad Request', {'error': 'limit'}))
        first = alerts.requests(contact_id=self.contact)[0]['id']
        self.assertEqual(self.handle('alerts/my_delete', {'id': first}, client)[0], '200 OK')
        self.assertEqual(len(alerts.requests(contact_id=self.contact)), 1)
        self.assertEqual(alerts.requests(contact_id=self.contact)[0]['manager_phone'], '+380000000088')

    def test_refused(self):
        self.assertEqual(self.handle('alerts/my_add', dict(BASE), {'phone': '+380000000011'})[1], {'error': 'no_group'})
        self.assertEqual(self.handle('alerts/my_add', dict(BASE), {'phone': '+380000000055', 'role': 'manager'})[0],
                         '403 Forbidden')
        other = alerts.add_contact('+380000000088', 'Інший', '+380000000044', '')
        alerts.add_request('+380000000088', other, dict(BASE))
        foreign = alerts.requests(contact_id=other)[0]['id']
        self.assertEqual(self.handle('alerts/my_delete', {'id': foreign}, {'phone': '+380000000055'})[0], '403 Forbidden')


class BotTests(unittest.TestCase):
    def test_wait_when_nothing_matches_and_not_for_purchase(self):
        import ua_lot_alerts_bot as bot_module
        sent = []

        class Bot:
            async def send_message(self, chat, body, **kw):
                sent.append((body, kw.get('reply_markup')))
                return types.SimpleNamespace(message_id=1)

            async def pin_chat_message(self, *a, **k):
                return True

        rows = [{'id': 5, 'welcomed': 0, 'criteria': alerts.criteria(BASE)}]
        client = {'id': 1, 'chat_id': -1, 'name': 'Іван', 'phone': '+380000000055', 'nick': ''}

        async def no_sleep(seconds):
            return None
        with patch.object(alerts, 'requests', lambda contact_id=None: rows), \
             patch.object(alerts, 'mark_welcomed', lambda request_id: None), \
             patch.object(alerts, 'unposted', lambda request_id, keys: keys), \
             patch.object(alerts, 'review_due', lambda contact_id: 0):
            asyncio.run(bot_module.deliver(Bot(), client, [], sleep=no_sleep))
        self.assertEqual(sent[-1], (text.WAIT, [[(text.CHANGE_BUTTON, text.CHANGE_URL, None)]]))
        self.assertEqual(text.WAIT, "⏳ Очікуйте, щойно з'явиться — надішлемо.")


class PageTests(unittest.TestCase):
    def test_build_from_live_page(self):
        import candidate_builder as builder
        page = builder.page((HERE / 'fixtures' / 'kabinet.html').read_text(encoding='utf-8'))
        for mark in ('id="ua-manager-v10-js"', 'id="ua-cab-mirror-v4-js"', 'id="ua-cab-join-v1-js"',
                     'id="ua-cab-search-v1-js"', '<div id="mr-color"></div>', 'function uaPalette('):
            self.assertGreaterEqual(page.count(mark), 1, mark)
        self.assertNotIn('ua-manager-v9', page)
        self.assertNotIn('<select id="mr-color">', page)
        self.assertEqual(page.count('id="ua-cab-search-v1-js"'), 1)


if __name__ == '__main__':
    unittest.main()
