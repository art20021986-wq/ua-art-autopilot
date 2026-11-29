"""CRM-CLIENTS-OFF: the edit on the exact live ua_menu_extra.py (fixture = the hash WHOLESALE-PROBE-20261129-R5 read):
«👤 Клиенты» no longer comes back into the main menu; «🤝 Оптовые клиенты» stands in its place for the roles that had it;
«👥 Сотрудники» is restored as before; a role without «👤 Клиенты» gets neither."""
import hashlib
import importlib.util
import shutil
from pathlib import Path
import sys
import tempfile
import types
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder  # noqa: E402
import edit_menu_extra  # noqa: E402

LIVE = (HERE / 'fixture_ua_menu_extra.txt').read_bytes()


class Button:
    def __init__(self, text, callback_data=None):
        self.text, self.callback_data = text, callback_data


class Markup:
    def __init__(self, rows):
        self.inline_keyboard = rows


def load(source):
    sys.modules['telegram'] = types.SimpleNamespace(InlineKeyboardButton=Button, InlineKeyboardMarkup=Markup)
    folder = tempfile.mkdtemp()
    path = Path(folder) / 'ua_menu_extra.py'
    path.write_bytes(source)
    spec = importlib.util.spec_from_file_location('menu_extra_under_test_%d' % len(source), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    shutil.rmtree(folder)
    return module


def menu(*data):
    return Markup([[Button(d, d)] for d in data])


def flat(markup):
    return [(b.text, b.callback_data) for row in markup.inline_keyboard for b in row]


class EditTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(sys.modules.pop, 'telegram', None)

    def test_the_fixture_is_the_live_file(self):
        self.assertEqual(hashlib.sha256(LIVE).hexdigest(), candidate_builder.LIVE_SHA256['ua_menu_extra.py'])

    def test_before_and_after(self):
        full = menu('cards_cars', 'cards_clients', 'staff_list')
        shown = menu('cards_cars', 'home_photo')
        before = flat(load(LIVE).with_buttons(full, shown))
        after = flat(load(edit_menu_extra.build(LIVE)).with_buttons(full, shown))
        self.assertEqual([d for _, d in before], ['cards_cars', 'home_photo', 'cards_clients', 'ac:home', 'staff_list'])
        self.assertEqual(after, [('cards_cars', 'cards_cars'), ('home_photo', 'home_photo'),
                                 ('🤝 Оптовые клиенты', 'ac:home'), ('staff_list', 'staff_list')])

    def test_manager_and_a_role_without_clients(self):
        built = load(edit_menu_extra.build(LIVE))
        self.assertEqual([d for _, d in flat(built.with_buttons(menu('cards_cars', 'cards_clients'), menu('cards_cars')))],
                         ['cards_cars', 'ac:home'])
        self.assertEqual([d for _, d in flat(built.with_buttons(menu('cards_cars'), menu('cards_cars')))], ['cards_cars'])

    def test_exact_once(self):
        with self.assertRaisesRegex(ValueError, 'EDIT_TARGET'):
            edit_menu_extra.build(edit_menu_extra.build(LIVE))
        with self.assertRaisesRegex(ValueError, 'EDIT_TARGET'):
            edit_menu_extra.build(b'x = 1\n')


if __name__ == '__main__':
    unittest.main()
