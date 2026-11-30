"""LOGINS-001: the edits on the exact live ua_site_managers_join.py (fixture hash 9f3ffecd): the invite goes once more
(mark 'v2:'), skips a Telegram that already has a site login, own number -> login at once without email, owners get a copy."""
import hashlib
import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import types
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder  # noqa: E402
import edit_join  # noqa: E402

LIVE = (HERE / 'fixture_join.txt').read_bytes()


def load(source):
    sys.modules['ua_site_managers'] = types.SimpleNamespace()
    folder = tempfile.mkdtemp()
    path = Path(folder) / 'ua_site_managers_join.py'
    path.write_bytes(source)
    spec = importlib.util.spec_from_file_location('join_under_test_%d' % len(source), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    shutil.rmtree(folder)
    return module


class EditTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(sys.modules.pop, 'ua_site_managers', None)

    def test_the_fixture_is_the_live_file(self):
        self.assertEqual(hashlib.sha256(LIVE).hexdigest(), candidate_builder.LIVE_SHA256['ua_site_managers_join.py'])

    def test_changes(self):
        built = edit_join.build(LIVE)
        text = built.decode('utf-8')
        self.assertIn("'v2:%d' % int(user_id)", text)
        self.assertIn('int(user_id) in mapped', text)
        self.assertIn('NO_EMAIL,\n', text)
        self.assertIn('async def _copy_to_owners', text)
        self.assertNotIn('и спросит почту', text)
        module = load(built)
        self.assertTrue(callable(module._copy_to_owners) and callable(module.register))

    def test_invite_marks_and_skips(self):
        module = load(edit_join.build(LIVE))
        with tempfile.TemporaryDirectory() as folder:
            module.INVITES = Path(folder) / 'i.json'
            module.TELEGRAM = Path(folder) / 't.json'
            module.TELEGRAM.write_text('{"+380000000088": 77}')
            module.INVITES.write_text('{"78": true}')  # the old mark does not stop the new invite
            module._full = lambda: [77, 78]
            module._has_login = lambda user_id: False
            sent = []

            class Bot:
                async def send_message(self, chat, text, **kwargs):
                    sent.append(chat)
            import asyncio
            sys.modules.setdefault('telegram', types.SimpleNamespace(KeyboardButton=lambda *a, **k: None,
                                                                     ReplyKeyboardMarkup=lambda *a, **k: None))
            sys.modules.setdefault('telegram.error', types.SimpleNamespace(TelegramError=Exception))
            self.addCleanup(sys.modules.pop, 'telegram', None)
            self.addCleanup(sys.modules.pop, 'telegram.error', None)
            asyncio.run(module.invite(types.SimpleNamespace(bot=Bot())))
            self.assertEqual(sent, [78])
            asyncio.run(module.invite(types.SimpleNamespace(bot=Bot())))
            self.assertEqual(sent, [78])

    def test_exact_once(self):
        with self.assertRaisesRegex(ValueError, 'EDIT_TARGET'):
            edit_join.build(edit_join.build(LIVE))


if __name__ == '__main__':
    unittest.main()
