"""Japan: the stray terms panel is removed; Korea, the 8-country selector and every other byte stay."""
from pathlib import Path
import unittest

import edit_home

HOME = (Path(__file__).resolve().parent / 'fixtures' / 'index_live.html').read_bytes()


class JapanSoonTests(unittest.TestCase):
    def test_only_japan_panel_removed(self):
        before = HOME.decode('utf-8')
        after = edit_home.build(HOME).decode('utf-8')
        # Nothing but the one Japan panel changes.
        self.assertEqual(after, before.replace(edit_home.OLD, '', 1))
        self.assertEqual(before.count(edit_home.OLD), 1)
        # Japan panel and its unique term are gone.
        for words in edit_home.GONE:
            self.assertIn(words, before)
            self.assertNotIn(words, after)
        # Korea untouched; the 8-country selector and the «coming soon» card stay; Japan stays clickable.
        for words in (edit_home.CHECK, 'data-hb-terms="korea"', 'class="ua-cc-other"',
                      'data-ua-country="japan"', 'data-ua-country="korea"', 'data-ua-country="georgia"'):
            self.assertIn(words, after)
        # Korea's own terms are not touched (its delivery term stays).
        self.assertIn('до 4 міс.', after)

    def test_already_removed_or_missing_changes_nothing(self):
        with self.assertRaisesRegex(ValueError, 'HOME_JAPAN_SOON_ANCHOR'):
            edit_home.build(edit_home.build(HOME))
        with self.assertRaisesRegex(ValueError, 'HOME_JAPAN_SOON_ANCHOR'):
            edit_home.build(HOME.replace(edit_home.OLD.encode(), b'', 1))


if __name__ == '__main__':
    unittest.main()
