"""CRM-THREE-BUTTONS-001: the edit on the exact live ua_crm_orders_view.py (the copy in cloud/lead_groups_001 has the hash
WHOLESALE-PROBE-20261129-R3 read): the «Клиенты» screen keeps the statistics, «Поиск клиента» and «← Назад»; the two
group buttons and «Кредиты и лизинг» are gone; the group and folder screens still work (the data stays)."""
import hashlib
import importlib
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
LIVE = HERE.parent / 'lead_groups_001' / 'ua_crm_orders_view.py'
sys.path.insert(0, str(HERE))
import candidate_builder  # noqa: E402
import edit_orders_view  # noqa: E402

ROWS = [[('Поиск клиента', 'search_start')], [('Кредиты и лизинг', 'finance:visits')], [('← Назад', 'menu')]]


class EditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = LIVE.read_bytes()
        assert hashlib.sha256(source).hexdigest() == candidate_builder.LIVE_SHA256['ua_crm_orders_view.py']
        cls.folder = tempfile.TemporaryDirectory()
        (Path(cls.folder.name) / 'ua_crm_orders_view.py').write_bytes(edit_orders_view.build(source))
        sys.path[:0] = [cls.folder.name, str(HERE.parent / 'lead_groups_001'), str(HERE.parent / 'lead_folders_001')]
        sys.modules.pop('ua_crm_orders_view', None)
        cls.view = importlib.import_module('ua_crm_orders_view')
        cls.folders = importlib.import_module('ua_lead_folders')

    @classmethod
    def tearDownClass(cls):
        sys.modules.pop('ua_crm_orders_view', None)
        cls.folder.cleanup()

    def test_only_search_and_back_are_left(self):
        screen = self.view.home([], 0, None, ROWS)
        self.assertEqual(screen['buttons'], [ROWS[0], ROWS[2]])
        self.assertTrue(screen['text'].startswith('<b>Клиенты</b>'))
        self.assertNotIn('co:g:', repr(screen))

    def test_the_group_and_folder_screens_stay(self):
        for group, members in self.folders.GROUPS.items():
            self.assertEqual(len(self.view.group_view(group, [])['buttons']), len(members) + 1)
            for folder in members:
                self.assertIn('К папкам', repr(self.view.list_view(folder, [])))

    def test_the_edit_is_exact_and_once(self):
        with self.assertRaisesRegex(ValueError, 'EDIT_TARGET'):
            edit_orders_view.build(b'def home(): pass\n')
        built = edit_orders_view.build(LIVE.read_bytes())
        with self.assertRaisesRegex(ValueError, 'EDIT_TARGET'):
            edit_orders_view.build(built)
        compile(built, 'ua_crm_orders_view.py', 'exec')


if __name__ == '__main__':
    unittest.main()
