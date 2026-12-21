#!/usr/bin/env python3
"""USA-LOTLIST: usa.html gains the standard Korea/Japan lot list wired to /video/usa/lots.json; nothing else changes."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402
import ua_usa_lots  # noqa: E402

LIVE = (HERE / 'fixtures' / 'usa_live.html').read_bytes()


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.before = LIVE.decode('utf-8')
        self.out = cb.build({cb.USA: LIVE}, {})[cb.USA].decode('utf-8')

    def test_standard_lot_list_present(self):
        for token in ('id="kl-grid"', 'id="kl-card"', '/video/usa/lots.json', 'kl-filters', 'kl-item'):
            self.assertIn(token, self.out, token)

    def test_amc_cards_and_switcher_kept(self):
        for token in ('Copart США', 'Manheim', '<nav class="ua-cty"', '/video/canada.html#lots'):
            self.assertIn(token, self.out, token)

    def test_single_lots_anchor(self):
        self.assertEqual(self.out.count('id="lots"'), 1)

    def test_reversible(self):
        self.assertEqual(ua_usa_lots.remove(self.out), self.before)

    def test_deterministic(self):
        again = cb.build({cb.USA: LIVE}, {})[cb.USA].decode('utf-8')
        self.assertEqual(again, self.out)

    def test_reapply_replaces_in_place(self):
        twice = ua_usa_lots.apply(self.out)
        self.assertEqual(twice, self.out)

    def test_refuses_page_without_anchor(self):
        with self.assertRaises(ValueError):
            cb.usa_page('<html><body>no amc anchor</body></html>')

    def test_update_over_already_installed_page(self):
        # The live page already carries an OLDER block (a previous install). Building again must replace it in
        # place, stay a single block, and be reversible to the SAME base — not raise USL_NOT_REVERSIBLE.
        old = self.out.replace('Лоти найближчих торгів', 'Лоти (стара версія)')
        self.assertIn(ua_usa_lots.MARK, old)
        self.assertNotEqual(old, self.out)
        rebuilt = cb.build({cb.USA: old.encode('utf-8')}, {})[cb.USA].decode('utf-8')
        self.assertEqual(rebuilt, self.out)
        self.assertEqual(rebuilt.count('id="lots"'), 1)
        self.assertEqual(ua_usa_lots.remove(rebuilt), ua_usa_lots.remove(old))
        self.assertEqual(ua_usa_lots.remove(rebuilt), self.before)


if __name__ == '__main__':
    unittest.main()
