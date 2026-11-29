import asyncio
import importlib.util
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import edit_crm_orders  # noqa: E402

STAGES = ('contract', 'bought', 'korea_port', 'transit', 'georgia', 'truck', 'ukraine', 'delivered')
ORDERS = '''"""orders"""
import logging
log = logging.getLogger(__name__)
CALLS = []
def _book():
    return BOOK
def _screen(parts, actor):
    if action == 'next':
        pass
async def callback(update, context):
    parts = update.callback_query.data.split(':')
    CALLS.append(parts)
    if parts[1] == 'next':
        BOOK.advance(int(parts[2]), parts[3], update.effective_user.id)
    raise RuntimeError('stop')
def register(app):
    app.add_handler(CallbackQueryHandler(callback, pattern=r'^co:'), group=group)
'''


class Book:
    def __init__(self, stage):
        self.stage = stage

    def get(self, order_id):
        return {'id': order_id, 'name': 'Іван', 'contract_no': 'A-1', 'stage': self.stage, 'created_by': 400}

    def advance(self, order_id, expected, actor):
        if self.stage == expected and expected != 'delivered':
            self.stage = STAGES[STAGES.index(expected) + 1]


class Bot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat, text, **kw):
        self.sent.append((chat, text))


class ReviewLinkTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        database = Path(folder.name) / 'crm.db'
        db = types.ModuleType('db')
        db.connect = lambda: sqlite3.connect(database, isolation_level=None)
        db.ROLE_OWNER = 'owner'
        db.staff_ids_by_role = lambda role: [100, 200]
        db.get_staff = lambda staff_id: {'active': staff_id != 500}
        book = types.ModuleType('ua_order_book')
        book.next_stage = lambda stage: STAGES[STAGES.index(stage) + 1] if stage in STAGES[:-1] else None
        for name, module in (('db', db), ('ua_order_book', book)):
            sys.modules[name] = module
            self.addCleanup(sys.modules.pop, name, None)
        sys.modules.pop('ua_review_link', None)
        path = Path(folder.name) / 'ua_crm_orders_t.py'
        path.write_bytes(edit_crm_orders.build(ORDERS.encode()))
        spec = importlib.util.spec_from_file_location('ua_crm_orders_t', path)
        self.orders = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.orders)

    def tap(self, book, data, user=200):
        self.orders.BOOK = book
        bot = Bot()
        update = types.SimpleNamespace(callback_query=types.SimpleNamespace(data=data),
                                       effective_user=types.SimpleNamespace(id=user))
        with self.assertRaises(RuntimeError):
            asyncio.run(self.orders.callback(update, types.SimpleNamespace(bot=bot)))
        return bot.sent

    def test_sent_once_to_actor_and_owners(self):
        book = Book('ukraine')
        sent = self.tap(book, 'co:next:7:ukraine', user=300)
        self.assertEqual(sorted(chat for chat, _ in sent), [100, 200, 300, 400])  # actor, owners, order manager
        self.assertIn('https://g.page/r/CWGxIufFnrBdEBM/review', sent[0][1])
        self.assertIn('Іван', sent[0][1])
        self.assertEqual(self.tap(book, 'co:next:7:ukraine', user=300), [])  # second tap: nothing

    def test_mirrored_chats_not_doubled(self):
        self.assertEqual(len(self.tap(Book('ukraine'), 'co:next:8:ukraine', user=400)), 3)

    def test_inactive_manager_left_out(self):
        book = Book('ukraine')
        book.get = lambda order_id: {'id': order_id, 'name': 'Іван', 'stage': book.stage, 'created_by': 500}
        self.assertEqual(sorted(c for c, _ in self.tap(book, 'co:next:6:ukraine', user=100)), [100, 200])

    def test_other_stages_and_actions_send_nothing(self):
        self.assertEqual(self.tap(Book('georgia'), 'co:next:9:georgia'), [])
        self.assertEqual(self.tap(Book('delivered'), 'co:o:9'), [])

    def test_base_callback_runs_unchanged(self):
        self.tap(Book('transit'), 'co:next:5:transit')
        self.assertEqual(self.orders.CALLS, [['co', 'next', '5', 'transit']])

    def test_edit_refused_twice_or_other_shape(self):
        once = edit_crm_orders.build(ORDERS.encode())
        with self.assertRaises(ValueError):
            edit_crm_orders.build(once)
        with self.assertRaises(ValueError):
            edit_crm_orders.build(b'def other(): pass\n')


if __name__ == '__main__':
    unittest.main()
