#!/usr/bin/env python3
"""BID-CHAT-001: карточка, учёт ставок, «Поставил» → результат → следующая, план, напоминания, ответы (цена, видео)."""
import asyncio
import datetime
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent / 'bid_chat_001'))  # the installed bid chat modules
sys.path.insert(2, str(HERE.parent / 'cabinet_fix_003'))

# python-telegram-bot нет в раннере: минимальные заглушки того, что использует модуль
telegram = types.ModuleType('telegram')
telegram.InlineKeyboardButton = lambda label, url=None, callback_data=None: (label, url, callback_data)
telegram.InlineKeyboardMarkup = lambda rows: rows
error = types.ModuleType('telegram.error')


class TelegramError(Exception):
    pass


class BadRequest(TelegramError):
    pass


error.TelegramError, error.BadRequest = TelegramError, BadRequest
ext = types.ModuleType('telegram.ext')


class ApplicationHandlerStop(Exception):
    pass


ext.ApplicationHandlerStop = ApplicationHandlerStop
sys.modules.update({'telegram': telegram, 'telegram.error': error, 'telegram.ext': ext})

import ua_bid_chat as chat  # noqa: E402
import ua_bid_store as store  # noqa: E402
import ua_bid_text as text  # noqa: E402
import ua_lot_sources as sources  # noqa: E402

UTC = datetime.timezone.utc
NOW = datetime.datetime(2026, 12, 2, 20, 0, tzinfo=UTC)  # 03.12 05:00 Корея, 22:00 Киев


def lot(no, start='2026/12/03 13:00', key=None, **extra):
    value = {'country': 'korea', 'key': key or 'korea:2026113001%04d' % no, 'id': '2026113001%04d' % no,
             'lot_no': str(no), 'title': 'Kia K5', 'year': 2021, 'house': 'Kolon Auto Auction', 'score': 'AB',
             'mileage_km': 54000, 'engine_cc': 2000, 'fuel': 'gasoline', 'color': 'white', 'start_usd': 14200,
             'auction_start': start, 'photo': '', 'url': 'https://www.uaart.com.ua/video/korea.html#lot-1'}
    value.update(extra)
    return value


class Message:
    count = 100

    def __init__(self, chat_id, body=''):
        Message.count += 1
        self.message_id, self.chat, self.text = Message.count, types.SimpleNamespace(id=chat_id), body


class Bot:
    def __init__(self):
        self.sent, self.deleted, self.edited, self.pinned = [], [], [], []

    async def send_message(self, chat_id, body, **kw):
        self.sent.append((chat_id, body, kw.get('reply_markup')))
        return Message(chat_id, body)

    async def send_photo(self, chat_id, photo, caption=None, **kw):
        return await self.send_message(chat_id, caption, **kw)

    async def delete_message(self, chat_id, message_id):
        self.deleted.append(message_id)

    async def edit_message_text(self, body, chat_id=None, message_id=None, **kw):
        self.edited.append((message_id, body))

    async def pin_chat_message(self, chat_id, message_id, **kw):
        self.pinned.append(message_id)


class Query:
    def __init__(self, data, message, user='supplier1'):
        self.data, self.message = data, message
        self.from_user = types.SimpleNamespace(id=7, username=user, first_name='Ivan')
        self.answers, self.edits = [], []

    async def answer(self, body=''):
        self.answers.append(body)

    async def edit_message_text(self, body, **kw):
        self.edits.append(body)


def run(coro):
    return asyncio.run(coro)


class BidChatTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patcher = patch.object(store, 'DB', Path(folder.name) / 'bids.db')
        patcher.start()
        self.addCleanup(patcher.stop)
        self.request = {'id': 5, 'criteria': {'usd_max': 15000}}
        self.bot = Bot()

    def test_card_text(self):
        body = text.card(lot(1234), 15000)
        self.assertTrue(body.startswith('🔴 <b>СТАВКА НЕ ВЫШЕ: 15 000 $</b>'))
        self.assertIn('🇰🇷 <b>Kolon Auto Auction · Лот № 1234</b>', body)
        self.assertIn('🗓 Торги: чт 03.12 · 13:00 Корея / 06:00 Киев', body)
        self.assertIn('📊 Оценка AB · 54 000 км · 2.0 бензин · белый', body)
        self.assertIn('💵 Старт: 14 200 $', body)
        self.assertNotIn('Старт', text.card(lot(1, start_usd=0), 1))

    def test_legend_once_and_pinned(self):
        with patch.object(chat, '_korea', lambda now=None: (now or NOW).astimezone(text.zone(text.KOREA))):
            run(chat.send_card(self.bot, -1, self.request, lot(1)))
            run(chat.send_card(self.bot, -1, self.request, lot(2)))
        legends = [body for _, body, _ in self.bot.sent if body == text.LEGEND]
        self.assertEqual(len(legends), 1)
        self.assertEqual(len(self.bot.pinned), 1)
        self.assertIn('C — меняли наружные детали или рихтовали каркас', text.LEGEND)
        self.assertIn('F — 10 и больше деталей под ремонт', text.LEGEND)

    def test_eligible(self):
        rule = {'usd_max': 15000}
        self.assertTrue(chat.eligible(rule, lot(1), NOW))
        self.assertFalse(chat.eligible({'usd_max': 0}, lot(1), NOW))  # без «Ціна до» не отправлять
        self.assertFalse(chat.eligible(rule, lot(1, country='japan'), NOW))
        self.assertFalse(chat.eligible(rule, lot(1, start='2026/12/02 13:00'), NOW))  # торги прошли

    def test_put_result_next_and_plan(self):
        with patch.object(chat, '_korea', lambda now=None: (now or NOW).astimezone(text.zone(text.KOREA))):
            self.assertTrue(run(chat.send_card(self.bot, -1, self.request, lot(1234))))
            self.assertFalse(run(chat.send_card(self.bot, -1, self.request, lot(1234))))  # один раз
            run(chat.send_card(self.bot, -1, dict(self.request, criteria={'usd_max': 14500}), lot(1310)))
            self.assertEqual(run(chat.post_plans(self.bot, NOW + datetime.timedelta(hours=3))), 1)  # 08:00 Корея
            plan = self.bot.sent[-1][1]
            self.assertIn('Лот № 1234', plan)
            self.assertIn('Поставлено 0 из 2', plan)
            first = store.day(-1, '2026/12/03')[0]
            card = Message(-1)
            card.message_id = first['card_msg']
            query = Query('%s%d' % (text.PUT, first['id']), card)
            with self.assertRaises(ApplicationHandlerStop):
                run(chat.put(types.SimpleNamespace(callback_query=query), types.SimpleNamespace(bot=self.bot)))
            self.assertIn(first['card_msg'], self.bot.deleted)
            placed, following = self.bot.sent[-2][1], self.bot.sent[-1][1]
            self.assertIn('ставку поставил @supplier1', placed)
            self.assertIn('Следующая ставка', following)
            self.assertIn('Лот № 1310', following)
            self.assertIn('Поставлено 1 из 2', self.bot.edited[-1][1])
            with self.assertRaises(ApplicationHandlerStop):  # второй раз — «Уже отмечено»
                run(chat.put(types.SimpleNamespace(callback_query=query), types.SimpleNamespace(bot=self.bot)))
            self.assertEqual(query.answers[-1], 'Уже отмечено')
            won = Query('%s%d' % (text.WON, first['id']), Message(-1))
            with self.assertRaises(ApplicationHandlerStop):
                run(chat.outcome(types.SimpleNamespace(callback_query=won), types.SimpleNamespace(bot=self.bot)))
            self.assertIn('выиграли', won.edits[-1])
            self.assertEqual(store.get(first['id'])['status'], 'won')

    def test_replies_price_and_video(self):
        with patch.object(chat, '_korea', lambda now=None: (now or NOW).astimezone(text.zone(text.KOREA))):
            run(chat.send_card(self.bot, -1, self.request, lot(1)))
        bid = store.day(-1, '2026/12/03')[0]
        store.place(bid['id'], '@s', 7)
        store.set_result_msg(bid['id'], 555)
        store.result(bid['id'], True, '@s')
        replies = []

        class Reply:
            def __init__(self, body=None, video=None):
                self.chat = types.SimpleNamespace(id=-1)
                self.reply_to_message = types.SimpleNamespace(message_id=555)
                self.text, self.video, self.video_note = body, video, None

            async def reply_text(self, body):
                replies.append(body)

        context = types.SimpleNamespace(bot=self.bot)
        run(chat.replies(types.SimpleNamespace(effective_message=Reply(video=types.SimpleNamespace(file_id='V1'))), context))
        run(chat.replies(types.SimpleNamespace(effective_message=Reply('14 800 $')), context))
        saved = store.get(bid['id'])
        self.assertEqual((saved['video'], saved['price_usd']), ('V1', 14800))
        self.assertIn('выиграли</b> за 14 800 $', self.bot.edited[-1][1])
        self.assertEqual(replies, [text.VIDEO_SAVED, text.PRICE_SAVED % '14 800'])

    def test_remind_first_of_each_auction_once(self):
        with patch.object(chat, '_korea', lambda now=None: (now or NOW).astimezone(text.zone(text.KOREA))):
            for no in (7, 3):
                run(chat.send_card(self.bot, -1, self.request, lot(no)))
        at = datetime.datetime(2026, 12, 3, 3, 50, tzinfo=UTC)  # 12:50 Корея
        self.assertEqual(run(chat.remind(self.bot, at)), 1)
        self.assertIn('Лот № 3', self.bot.sent[-1][1])
        self.assertEqual(run(chat.remind(self.bot, at)), 0)

    def test_price_parse(self):
        self.assertEqual([text.price(x) for x in ('14 800', '$14,800', 'abc', '', '12000000')], [14800, 14800, None, None, None])

    def test_deliver_purchase_group_korea_with_cap_only(self):
        import ua_lot_alerts as alerts
        import ua_lot_alerts_bot as bot_module
        client = {'id': 1, 'chat_id': -1, 'name': 'Покупка', 'phone': '', 'nick': ''}
        requests = [{'id': 5, 'welcomed': 1, 'criteria': {'usd_max': 15000}},
                    {'id': 6, 'welcomed': 1, 'criteria': {'usd_max': 0}}]
        lots = [lot(1), lot(2, country='japan', key='japan:2')]
        posted = []
        with patch.object(alerts, 'requests', lambda contact_id=None: requests), \
             patch.object(alerts, 'matches', lambda rule, item: True), \
             patch.object(alerts, 'unposted', lambda request_id, keys: keys), \
             patch.object(alerts, 'record_posted', lambda request_id, keys: posted.append((request_id, keys))), \
             patch.object(chat, '_korea', lambda now=None: (now or NOW).astimezone(text.zone(text.KOREA))):
            async def no_sleep(seconds):
                return None
            run(bot_module.deliver(self.bot, client, lots, sleep=no_sleep))
        self.assertEqual(posted, [(5, ['korea:20261130010001'])])
        self.assertTrue(self.bot.sent[-1][1].startswith('🔴 <b>СТАВКА НЕ ВЫШЕ: 15 000 $</b>'))

    def test_sources_keep_lot_no(self):
        item = sources.lot('korea', {'id': 1, 'lot_no': '1234', 'engine_cc': 2000, 'auction_start': '2026/12/03 13:00'})
        self.assertEqual((item['lot_no'], item['engine_cc']), ('1234', 2000))


class DatabaseTests(unittest.TestCase):
    def test_own_database_not_the_site_bids(self):
        self.assertEqual(str(store.DB), '/home/Carix/auction_clients/bid_chat.db')


if __name__ == '__main__':
    unittest.main()
