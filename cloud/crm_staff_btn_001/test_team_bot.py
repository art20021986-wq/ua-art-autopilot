"""CRM-STAFF-BTN-OFF: the edit on team_bot.py (fixture = the copy rebuilt from cloud/staff_crm_owner_001; the live file
has the same four lines at 1086–1089, WHOLESALE-PROBE-20261129-R5): both «➕ Добавить…» buttons go, nothing else."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import edit_team_bot  # noqa: E402

LIVE = (HERE / 'fixture_team_bot.txt').read_bytes()


class EditTests(unittest.TestCase):
    def test_only_the_two_buttons_go(self):
        before, after = LIVE.decode('utf-8'), edit_team_bot.build(LIVE).decode('utf-8')
        self.assertNotIn('Добавить администратора', after)
        self.assertNotIn('Добавить менеджера', after)
        self.assertEqual(after.count('invite:'), before.count('invite:') - 2)
        removed = set(before.splitlines()) - set(after.splitlines())
        self.assertEqual(len(removed), 4)
        self.assertEqual(len(before.splitlines()) - len(after.splitlines()), 3)

    def test_exact_once(self):
        with self.assertRaisesRegex(ValueError, 'EDIT_TARGET'):
            edit_team_bot.build(edit_team_bot.build(LIVE))


if __name__ == '__main__':
    unittest.main()
