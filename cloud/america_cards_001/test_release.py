#!/usr/bin/env python3
"""AMERICA-CARDS ①: usa.html gains the cards and the Канада pill; canada.html is a new, Canada-only cards page.
Built on a copy of the live usa.html; cards only, no live lots, no terms."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402

LIVE = (HERE / 'fixtures' / 'usa_live.html').read_bytes()


class CandidateTests(unittest.TestCase):
    def setUp(self):
        out = cb.build({cb.USA: LIVE}, {})
        self.usa = out[cb.USA].decode('utf-8')
        self.canada = out[cb.CANADA].decode('utf-8')

    def test_usa_has_cards_and_pill(self):
        for token in ('Copart США', 'Manheim', 'kr-card', 'Аукціони, до яких ви отримуєте доступ'):
            self.assertIn(token, self.usa)
        self.assertEqual(self.usa.count('/video/canada.html#lots'), 1)
        self.assertIn('class="ey"', self.usa)
        self.assertEqual(self.usa.count('<h1'), 1)
        self.assertIn('ua-cty', self.usa)
        self.assertIn('Авто з аукціонів США — під ключ', self.usa)

    def test_usa_keeps_its_identity(self):
        for kept in ('Аукціони США — авто під ключ | UA ART COMPANY',
                     'Авто з аукціонів США під ключ до Києва.',
                     'canonical" href="https://www.uaart.com.ua/video/usa.html"'):
            self.assertIn(kept, self.usa)

    def test_canada_is_canada_only(self):
        for token in ('Copart Canada', 'Авто з аукціонів Канади — під ключ', '🇨🇦 Аукціони Канади',
                      'canonical" href="https://www.uaart.com.ua/video/canada.html"',
                      'ua-sm-on" href="/video/canada.html"', 'Аукціони Канади — авто під ключ'):
            self.assertIn(token, self.canada)
        self.assertEqual(self.canada.count('<h1'), 1)
        self.assertIn('/video/canada.html#lots" aria-current="page"', self.canada)

    def test_canada_has_no_usa_identity_but_keeps_usa_links(self):
        for bad in ('аукціонів США', 'Аукціони США', 'Аукционы США', 'аукціонів Америки', 'Copart США', 'Manheim'):
            self.assertNotIn(bad, self.canada)
        # the USA switcher pill and the USA menu flag tile still point at the USA page
        self.assertIn('/video/usa.html#lots', self.canada)
        self.assertIn('ua-sm-on" href="/video/usa.html"', self.canada)

    def test_no_live_lot_feed(self):
        for token in ('/video/korea/ticker.html', 'ua-korea-ticker', 'Лоти найближчих торгів'):
            self.assertNotIn(token, self.canada)
            self.assertNotIn(token, self.usa)

    def test_deterministic(self):
        again = cb.build({cb.USA: LIVE}, {})
        self.assertEqual(again[cb.USA].decode('utf-8'), self.usa)
        self.assertEqual(again[cb.CANADA].decode('utf-8'), self.canada)

    def test_refuses_a_changed_page(self):
        with self.assertRaisesRegex(ValueError, 'AMC_SHAPE'):
            cb.usa_page('<html><body>no anchors</body></html>')


if __name__ == '__main__':
    unittest.main()
