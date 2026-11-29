#!/usr/bin/env python3
"""GLOVIS-LOTTE-001: «🔑 Доступ к аукционам» — four steps in turn, each message deleted, file 600, nothing logged."""
import asyncio
import json
import logging
import os
from pathlib import Path
import stat
import sys
import tempfile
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
ext.filters = types.SimpleNamespace(TEXT=Filter(), COMMAND=Filter(), ChatType=types.SimpleNamespace(PRIVATE=Filter()))
tg = types.ModuleType('telegram')
tg.InlineKeyboardMarkup, tg.InlineKeyboardButton = Markup, Button
sys.modules['telegram'] = tg
sys.modules['telegram.ext'] = ext
full = types.ModuleType('ua_full_access')
full.ids = lambda primary=None: [1, 2]
sys.modules['ua_full_access'] = full
import ua_auction_login as form  # noqa: E402

VALUES = ('glovis-user', 'g-secret-1', 'lotte-user', 'l-secret-2')


class Message:
    def __init__(self, text):
        self.text, self.deleted, self.replies = text, False, []
        self.chat = types.SimpleNamespace(type='private')

    async def delete(self):
        self.deleted = True

    async def reply_text(self, text, **kwargs):
        self.replies.append(text)


class FormTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'auction_logins.json'
        patcher = patch.object(form, 'LOGINS_PATH', self.path)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.temp.cleanup)
        self.user_data, self.sent = {}, []

    def context(self):
        async def send_message(**kwargs):
            self.sent.append(kwargs['text'])
        return types.SimpleNamespace(user_data=self.user_data, bot=types.SimpleNamespace(send_message=send_message))

    def press(self, data, user=1):
        message = Message(None)

        async def answer(*a, **k):
            pass
        query = types.SimpleNamespace(answer=answer, message=message, from_user=types.SimpleNamespace(id=user), data=data)
        update = types.SimpleNamespace(callback_query=query)
        handler = form.start if data == form.START else form.cancel
        with self.assertRaises(Stop):
            asyncio.run(handler(update, self.context()))
        return message.replies

    def send(self, text, user=1, chat='private'):
        message = Message(text)
        update = types.SimpleNamespace(effective_message=message, effective_chat=types.SimpleNamespace(id=5, type=chat),
                                       effective_user=types.SimpleNamespace(id=user))
        try:
            asyncio.run(form.receive(update, self.context()))
            stopped = False
        except Stop:
            stopped = True
        return stopped, message.deleted

    def test_four_steps_in_turn(self):
        self.assertIn('логин Glovis', self.press(form.START)[0])
        with self.assertLogs(level='DEBUG') as logs:
            logging.getLogger().debug('start')
            for value in VALUES:
                self.assertEqual(self.send(value), (True, True))
        self.assertEqual(json.loads(self.path.read_text()), {'glovis': {'login': VALUES[0], 'password': VALUES[1]},
                                                            'lotte': {'login': VALUES[2], 'password': VALUES[3]}})
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)
        self.assertIn('Логин Glovis: gl*** ✅', self.sent[0])
        self.assertIn('пароль Glovis', self.sent[0])
        self.assertIn('Пароль Glovis: **** ✅', self.sent[1])
        self.assertIn('логин Lotte', self.sent[1])
        self.assertIn(form.DONE, self.sent[3])
        for value in (VALUES[1], VALUES[3]):  # passwords never shown back nor logged
            self.assertFalse(any(value in text for text in self.sent))
            self.assertFalse(any(value in line for line in logs.output))
        self.assertNotIn(form.WAIT, self.user_data)
        self.assertEqual(self.send('next message'), (False, False))  # the form is closed: normal processing

    def test_without_the_button_nothing_is_touched(self):
        self.assertEqual(self.send('hello'), (False, False))
        self.assertFalse(self.path.exists())

    def test_other_people_and_group_chats(self):
        self.assertIn(form.DENIED, self.press(form.START, user=9))
        self.assertNotIn(form.WAIT, self.user_data)
        self.press(form.START)
        self.assertEqual(self.send('x', user=9), (False, False))
        self.assertEqual(self.send('x', chat='group'), (False, False))
        self.assertFalse(self.path.exists())

    def test_cancel_and_expiry(self):
        self.press(form.START)
        self.send(VALUES[0])
        self.assertIn(form.CANCELLED, self.press(form.CANCEL))
        self.assertEqual(self.send('x'), (False, False))
        self.assertEqual(form.load(), {'glovis': {'login': VALUES[0]}})
        self.press(form.START)
        self.user_data[form.WAIT] = (0, form.time.monotonic() - form.WAIT_SECONDS - 1)
        self.assertEqual(self.send(VALUES[0]), (True, True))
        self.assertIn(form.EXPIRED, self.sent[-1])

    def test_empty_answer_asks_again(self):
        self.press(form.START)
        self.assertEqual(self.send('   '), (True, True))
        self.assertEqual(self.user_data[form.WAIT][0], 0)
        self.assertFalse(self.path.exists())

    def test_write_failure(self):
        self.press(form.START)
        with patch.object(form, 'store', side_effect=OSError('disk')):
            self.assertEqual(self.send(VALUES[0]), (True, True))
        self.assertIn(form.FAILED, self.sent[-1])
        self.assertNotIn(form.WAIT, self.user_data)

    def test_menu_button_only_for_full_rights(self):
        owner, manager = Markup([[Button('a', 'cards_cars')], [Button('s', 'staff_list')]]), Markup([[Button('a', 'cards_cars')]])
        menu = form.with_button(owner, owner)
        self.assertEqual(menu.inline_keyboard[-1][0].callback_data, form.START)
        self.assertIs(form.with_button(owner, menu), menu)  # never twice
        self.assertIs(form.with_button(manager, manager), manager)

    def test_runs_before_every_other_handler(self):
        self.assertLess(form.GROUP, -10001)


if __name__ == '__main__':
    unittest.main()
