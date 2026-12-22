#!/usr/bin/env python3
"""IAAI-CARDS: usa.html gets an «IAAI США» card and canada.html an «IAAI Канада» card in the auction section;
one kr-card per page, nothing else changes. Built on copies of the live pages."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402

LIVE = {cb.USA: (HERE / 'fixtures' / 'usa_live.html').read_bytes(),
        cb.CANADA: (HERE / 'fixtures' / 'canada_live.html').read_bytes()}


class CandidateTests(unittest.TestCase):
    def setUp(self):
        built = cb.build(LIVE, {})
        self.out = {name: built[name].decode('utf-8') for name in cb.PAGES}

    def test_both_pages_built(self):
        self.assertEqual(sorted(self.out), sorted(cb.PAGES))

    def test_each_page_gets_its_card_inside_the_grid(self):
        titles = {cb.USA: '<b>IAAI США</b>', cb.CANADA: '<b>IAAI Канада</b>'}
        for name in cb.PAGES:
            html = self.out[name]
            before = LIVE[name].decode('utf-8')
            self.assertEqual(before.count(cb.CARD[name]), 0, name)
            self.assertEqual(html.count(cb.CARD[name]), 1, name)
            self.assertIn(titles[name], html, name)
            g = html.find('<div class="kr-grid">')
            self.assertTrue(g != -1 and g < html.find(cb.CARD[name]) < html.find('</section>', g), name)

    def test_only_the_card_is_added_and_reversible(self):
        for name in cb.PAGES:
            before = LIVE[name].decode('utf-8')
            after = self.out[name]
            self.assertEqual(len(after), len(before) + len(cb.CARD[name]), name)
            self.assertEqual(after.replace(cb.CARD[name], '', 1), before, name)

    def test_existing_cards_untouched(self):
        self.assertIn('<b>Copart США</b>', self.out[cb.USA])
        self.assertIn('<b>Manheim</b>', self.out[cb.USA])
        self.assertIn('<b>Copart Canada</b>', self.out[cb.CANADA])
        # the right card went to the right page, not swapped
        self.assertNotIn('IAAI Канада', self.out[cb.USA])
        self.assertNotIn('IAAI США', self.out[cb.CANADA])

    def test_deterministic(self):
        again = cb.build(LIVE, {})
        for name in cb.PAGES:
            self.assertEqual(again[name].decode('utf-8'), self.out[name], name)

    def test_refuses_page_without_anchor(self):
        with self.assertRaisesRegex(ValueError, 'IAAI_SHAPE'):
            cb.switch_page('<html><body>no auction grid here</body></html>')

    def test_refuses_page_already_having_the_card(self):
        once = cb.switch_page(LIVE[cb.USA].decode('utf-8'))
        with self.assertRaisesRegex(ValueError, 'IAAI_SHAPE'):
            cb.switch_page(once)  # the IAAI card / anchor is already consumed


if __name__ == '__main__':
    unittest.main()
