#!/usr/bin/env python3
"""USA-TITLE: «Copart» and «IAAI» removed on a copy of the live usa.html (2026-12-11); the rest of the page unchanged."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402

LIVE = (HERE/'fixtures'/'usa_live.html').read_bytes()


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.page = cb.build({cb.PAGE: LIVE}, {})[cb.PAGE].decode('utf-8')

    def test_auction_names_gone(self):
        self.assertIsNone(cb.GONE.search(self.page))

    def test_new_wording(self):
        for kept in ('>🇺🇸 Аукціони США<', 'Аукціони США — авто під ключ | UA ART COMPANY',
                     'Авто з аукціонів США під ключ до Києва.', 'Аукционы США — авто под ключ | UA ART COMPANY',
                     'Авто с аукционов США под ключ до Киева.', '"name":"Аукціони США"',
                     'Авто з аукціонів Америки — під ключ', 'ua-cty', 'UA ART COMPANY'):
            self.assertIn(kept, self.page)
        self.assertEqual(self.page.count('<h1'), 1)

    def test_only_the_names_change(self):
        live = LIVE.decode('utf-8')
        for old, new, _ in cb.REPLACEMENTS:
            live = live.replace(old, '\0' + new)
        self.assertEqual(live.replace('\0', ''), self.page)
        self.assertEqual(self.page.count('\n'), LIVE.decode('utf-8').count('\n'))

    def test_refuses_a_changed_page(self):
        with self.assertRaisesRegex(ValueError, 'PAGE_SHAPE'):
            cb.page('<html><body>no names</body></html>')


if __name__ == '__main__':
    unittest.main()
