#!/usr/bin/env python3
"""GLOVIS-LOTTE-001 + AUCTION-AUTO-001: «🔑 Доступ к аукционам» — login, then password, each message deleted, file 600,
nothing logged; then «Принято, проверяю вход…», the check in the background and its result to everyone with full rights;
the button shows each login's state."""
import asyncio
import importlib.util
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
# lotte_auction as installed: the real accounts module, a scripted check
lotte = types.ModuleType('lotte_auction')
spec = importlib.util.spec_from_file_location('lotte_auction.accounts', Path(__file__).resolve().parent / 'lauc_accounts.py')
lotte_accounts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lotte_accounts)
lotte_check = types.ModuleType('lotte_auction.check')
lotte_check.run = lambda account: {'status': 'ok', 'cars': 711}
lotte.accounts, lotte.check = lotte_accounts, lotte_check
sys.modules.update({'lotte_auction': lotte, 'lotte_auction.accounts': lotte_accounts, 'lotte_auction.check': lotte_check})
import ua_auction_login as form  # noqa: E402

VALUES = ('glovis-user', 'g-secret-1')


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
        self.user_data, self.sent, self.tasks = {}, [], []
        modules = patch.dict(sys.modules, {'lotte_auction': lotte, 'lotte_auction.accounts': lotte_accounts,
                                           'lotte_auction.check': lotte_check})
        modules.start()
        self.addCleanup(modules.stop)
        for name, value in (('LOGINS', self.path), ('SITES', Path(self.temp.name) / 'sites.json')):
            patcher = patch.object(lotte_accounts, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def context(self):
        async def send_message(**kwargs):
            self.sent.append(kwargs['text'])
        def create_task(coroutine):
            self.tasks.append(coroutine)
            coroutine.close()
        return types.SimpleNamespace(user_data=self.user_data, bot=types.SimpleNamespace(send_message=send_message),
                                     application=types.SimpleNamespace(create_task=create_task))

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

    def test_login_then_password(self):
        self.assertEqual(self.press(form.START), ['Введите логин.'])
        with self.assertLogs(level='DEBUG') as logs:
            logging.getLogger().debug('start')
            for value in VALUES:
                self.assertEqual(self.send(value), (True, True))
        self.assertEqual(json.loads(self.path.read_text()), {'accounts': [{'login': VALUES[0], 'password': VALUES[1]}]})
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)
        self.assertEqual(self.sent[0], 'Введите пароль.')
        self.assertEqual(self.sent[1], 'Принято, проверяю вход…')
        self.assertEqual(len(self.tasks), 1)  # the check runs in the background
        for value in VALUES:  # neither shown back in full nor logged
            self.assertFalse(any(value in text for text in self.sent))
            self.assertFalse(any(value in line for line in logs.output))
        self.assertNotIn(form.WAIT, self.user_data)
        self.assertEqual(self.send('next message'), (False, False))  # the form is closed: normal processing

    def test_second_account_and_same_login(self):
        for pair in (VALUES, ('lotte-user', 'l-1'), (VALUES[0], 'new')):
            self.press(form.START)
            for value in pair:
                self.send(value)
        self.assertEqual(form.load()['accounts'], [{'login': 'lotte-user', 'password': 'l-1'},
                                                   {'login': VALUES[0], 'password': 'new'}])

    def run_verify(self, result):
        sent = []

        async def send_message(chat_id, text):
            sent.append((chat_id, text))
        with patch.object(lotte_check, 'run', lambda account: result):
            asyncio.run(form.verify(types.SimpleNamespace(send_message=send_message), {'login': 'owner-id', 'password': 'p'}))
        return sent

    def test_result_to_everyone_with_full_rights(self):
        sent = self.run_verify({'status': 'ok', 'cars': 711})
        self.assertEqual([c for c, _ in sent], [1, 2])
        self.assertIn('✅ Вход работает: Lotte (ow***). Видно 711 машин', sent[0][1])
        self.assertIn('❌ Логин ow*** не подошёл к Lotte', self.run_verify({'status': 'refused', 'cars': None})[0][1])
        self.assertIn('⏸ Lotte просит подтверждение', self.run_verify({'status': 'captcha', 'cars': None})[0][1])
        self.assertIn('уже не подошёл', self.run_verify({'status': 'already', 'result': 'refused', 'cars': None})[0][1])
        self.assertFalse(any('owner-id' in text or ' p ' in text for _, text in sent))

    def test_check_failure_still_answers(self):
        def boom(account):
            raise RuntimeError('x')
        sent = []

        async def send_message(chat_id, text):
            sent.append(text)
        with patch.object(lotte_check, 'run', boom):
            asyncio.run(form.verify(types.SimpleNamespace(send_message=send_message), {'login': 'owner-id', 'password': 'p'}))
        self.assertIn('⚠️', sent[0])

    def test_button_shows_each_login_state(self):
        self.path.write_text(json.dumps({'accounts': [{'login': 'owner-id', 'password': 'p'},
                                                      {'login': 'second', 'password': 'q'}]}))
        lotte_accounts.record({'login': 'owner-id', 'password': 'p'}, 'ok')
        status = Path(self.temp.name) / 'status.json'
        status.write_text(json.dumps({'status': 'ok', 'shown': 705, 'at': '2026-11-29T23:00+09:00'}))
        with patch.object(form, 'COLLECTOR', status):
            text = self.press(form.START)[0]
        self.assertEqual(text, 'ow*** — ✅ Lotte работает\nse*** — не проверен — введите его ещё раз\nLotte на сайте: 705 машин, обновлено 23:00'
                               '\n\nВведите логин.')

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
        self.assertFalse(self.path.exists())  # a login without its password is not kept
        self.press(form.START)
        self.user_data[form.WAIT] = (0, form.time.monotonic() - form.WAIT_SECONDS - 1, '')
        self.assertEqual(self.send(VALUES[0]), (True, True))
        self.assertIn(form.EXPIRED, self.sent[-1])

    def test_empty_answer_asks_again(self):
        self.press(form.START)
        self.assertEqual(self.send('   '), (True, True))
        self.assertEqual(self.user_data[form.WAIT][0], 0)
        self.assertFalse(self.path.exists())

    def test_write_failure(self):
        self.press(form.START)
        self.send(VALUES[0])
        with patch.object(form, 'store', side_effect=OSError('disk')):
            self.assertEqual(self.send(VALUES[1]), (True, True))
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
