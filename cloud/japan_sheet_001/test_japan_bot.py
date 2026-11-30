#!/usr/bin/env python3
"""JAPAN-SHEET-001: country choice, album -> draft, ❌ removes a line, save -> card, photos, «укажите цену» to both."""
import asyncio
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


class Stop(Exception):
    pass


class Filter:
    def __and__(self, other):
        return self

    __or__ = __and__

    def __invert__(self):
        return self


class Markup:
    def __init__(self, rows):
        self.inline_keyboard = rows


class Button:
    def __init__(self, text, callback_data):
        self.text, self.callback_data = text, callback_data


ext = types.ModuleType('telegram.ext')
ext.ApplicationHandlerStop = Stop
ext.MessageHandler = lambda *a: ('message', a)
ext.CallbackQueryHandler = lambda *a, **k: ('callback', a, k)
ext.filters = types.SimpleNamespace(TEXT=Filter(), COMMAND=Filter(), PHOTO=Filter(),
                                    Document=types.SimpleNamespace(IMAGE=Filter()))
tg = types.ModuleType('telegram')
tg.InlineKeyboardMarkup, tg.InlineKeyboardButton = Markup, Button
tg.InputMediaPhoto = lambda data: ('photo', data)
sys.modules['telegram'], sys.modules['telegram.ext'] = tg, ext


def module(name, **values):
    value = types.ModuleType(name)
    value.__dict__.update(values)
    sys.modules[name] = value
    return value


module('db', get_staff=lambda user_id: {'active': 1, 'user_id': 100 + user_id})
module('ua_full_access', ids=lambda primary=None: [1, 2])
SAVED = {}
CARD = types.SimpleNamespace(
    Exists=type('Exists', (Exception,), {}),
    save=lambda draft, actor: SAVED.update(draft=draft, actor=actor) or (31, 'UA-0031'),
    add_photos=lambda card_id, items, actor: SAVED.setdefault('photos', []).extend(items) or len(items))
import test_sheet  # noqa: E402  (the Nissan Note sheet)
import ua_car_photo  # noqa: E402
import ua_sheet_ai  # noqa: E402
import ua_japan_bot as bot  # noqa: E402
import ua_new_car_bot as new  # noqa: E402


class Message:
    count = 500

    def __init__(self, text=None, photo=None):
        Message.count += 1
        self.text, self.photo, self.document, self.message_id, self.chat_id = text, photo, None, Message.count, 9
        self.replies = []

    async def reply_text(self, text, **kwargs):
        self.replies.append((text, kwargs.get('reply_markup')))
        return Message(text)

    async def edit_text(self, text, **kwargs):
        self.text, self.markup = text, kwargs.get('reply_markup')


class Query:
    def __init__(self, data, message):
        self.data, self.message, self.answers = data, message, []
        self.from_user = types.SimpleNamespace(id=1)

    async def answer(self, *args, **kwargs):
        self.answers.append(args)


class Jobs:
    def __init__(self):
        self.jobs = []

    def get_jobs_by_name(self, name):
        return []

    def run_once(self, callback, delay, **kwargs):
        self.jobs.append((callback, kwargs))


class File:
    def __init__(self, file_id):
        self.file_id = file_id

    async def download_as_bytearray(self):
        return bytearray(self.file_id.encode())


class Bot:
    def __init__(self):
        self.sent, self.media = [], []

    async def send_message(self, chat, text, **kwargs):
        self.sent.append((chat, text, kwargs.get('reply_markup')))
        return Message(text)

    async def get_file(self, file_id):
        return File(file_id)

    async def send_media_group(self, chat, media):
        self.media.append(media)
        return [Message(photo=[types.SimpleNamespace(file_id='tg%d' % n, file_unique_id='u%d' % n)])
                for n, _ in enumerate(media)]


def run(coroutine):
    try:
        asyncio.run(coroutine)
    except Stop:
        pass


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.user_data, self.jobs, self.bot = {}, Jobs(), Bot()
        self.context = types.SimpleNamespace(user_data=self.user_data, job_queue=self.jobs, bot=self.bot,
                                             application=types.SimpleNamespace(user_data={1: self.user_data}))
        self.answers = []
        modules = patch.dict(sys.modules, {'ua_japan_card': CARD})
        modules.start()
        self.addCleanup(modules.stop)
        original = ua_sheet_ai.read
        ua_sheet_ai.read = lambda photos, call=None: original(
            photos, call=lambda body: self.answers.append(photos) or test_sheet.reply(test_sheet.NOTE))
        self.addCleanup(setattr, ua_sheet_ai, 'read', original)
        prepare = ua_car_photo.prepare
        ua_car_photo.prepare = lambda data, strip: b'prepared:' + data
        self.addCleanup(setattr, ua_car_photo, 'prepare', prepare)

    def update(self, query=None, message=None):
        return types.SimpleNamespace(callback_query=query, effective_message=message,
                                     effective_user=types.SimpleNamespace(id=1))

    def test_whole_flow(self):
        menu = Message()
        run(new.start(self.update(Query(new.START, menu)), self.context))
        countries = menu.replies[0][1].inline_keyboard[0]
        self.assertEqual([(b.text, b.callback_data) for b in countries],
                         [('🇰🇷 Корея', new.KOREA), ('🇯🇵 Япония', new.JAPAN)])
        run(new.japan(self.update(Query(new.JAPAN, menu)), self.context))
        self.assertEqual(menu.replies[-1][0], bot.PROMPT)
        for name in ('sheet', 'car1', 'car2', 'car3'):
            photo = Message(photo=[types.SimpleNamespace(file_id=name, file_unique_id='u' + name)])
            with self.assertRaises(Stop):  # the photo never reaches the CRM's own photo intake
                asyncio.run(bot.on_photo(self.update(message=photo), self.context))
        callback, kwargs = self.jobs.jobs[-1]
        job_context = types.SimpleNamespace(bot=self.bot, application=self.context.application,
                                            job=types.SimpleNamespace(user_id=1, chat_id=9))
        asyncio.run(callback(job_context))
        self.assertEqual([data for _, data in self.answers[0]], [b'sheet', b'car1', b'car2', b'car3'])
        draft = self.user_data[bot.STATE]['draft']
        self.assertEqual(len(self.bot.media), 1)  # the prepared photos are shown before saving
        self.assertEqual(draft['card']['vin'], 'NE12-212514')
        run(bot.on_button(self.update(Query(bot.PREFIX + 'x:lot_ref', menu)), self.context))
        self.assertNotIn('lot_ref', draft['extra'])
        save_message = Message()
        run(bot.on_button(self.update(Query(bot.PREFIX + 'save', save_message)), self.context))
        self.assertEqual(SAVED['actor'], 101)
        self.assertEqual(self.bot.media[0], [('photo', b'prepared:car%d' % n) for n in (1, 2, 3)])
        self.assertEqual([item[0] for item in SAVED['photos']], ['tg0', 'tg1', 'tg2'])
        notices = [(chat, text) for chat, text, _ in self.bot.sent if 'укажите цену' in text]
        self.assertEqual([chat for chat, _ in notices], [1, 2])
        price = [b.callback_data for b in self.bot.sent[-1][2].inline_keyboard[0]]
        self.assertEqual(price, ['car_setf:31:price_uah', 'car_open:31'])
        self.assertNotIn(bot.STATE, self.user_data)
        self.assertEqual(self.user_data['car_last'], 31)

    def test_required_field_blocks_save_until_typed(self):
        self.user_data[bot.STATE] = {'at': 1e12, 'photos': [], 'busy': False, 'wait': None, 'cars': [],
                                     'draft': {'card': {'brand': 'Nissan', 'model': 'Note', 'vin': 'NE12-1',
                                                        'year': 2018, 'mileage_km': 1}, 'extra': {}}}
        query = Query(bot.PREFIX + 'save', Message())
        run(bot.on_button(self.update(query), self.context))
        self.assertIn('Цвет', query.answers[-1][0])
        run(bot.on_button(self.update(Query(bot.PREFIX + 'e:color', Message())), self.context))
        typed = Message('серый')
        run(bot.on_text(self.update(message=typed), self.context))
        self.assertEqual(self.user_data[bot.STATE]['draft']['card']['color'], 'серый')

    def test_photos_pass_when_no_japan_input(self):
        photo = Message(photo=[types.SimpleNamespace(file_id='x', file_unique_id='ux')])
        self.assertIsNone(asyncio.run(bot.on_photo(self.update(message=photo), self.context)))


if __name__ == '__main__':
    unittest.main()
