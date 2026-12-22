#!/usr/bin/env python3
"""CTY-RIBBON: the ua-cty country switcher becomes a left-right scrollable ribbon on korea/japan/usa/canada;
CSS layout only, nothing else changes. Built on copies of the live pages."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402

LIVE = {cb.KOREA: (HERE / 'fixtures' / 'korea_live.html').read_bytes(),
        cb.JAPAN: (HERE / 'fixtures' / 'japan_live.html').read_bytes(),
        cb.USA: (HERE / 'fixtures' / 'usa_live.html').read_bytes(),
        cb.CANADA: (HERE / 'fixtures' / 'canada_live.html').read_bytes()}


def _nav(html):
    start = html.index('<nav class="ua-cty"')
    return html[start:html.index('</nav>', start) + 6]


class CandidateTests(unittest.TestCase):
    def setUp(self):
        built = cb.build(LIVE, {})
        self.out = {name: built[name].decode('utf-8') for name in cb.PAGES}

    def test_all_four_pages_built(self):
        self.assertEqual(sorted(self.out), sorted(cb.PAGES))

    def test_each_page_becomes_a_ribbon(self):
        for name in cb.PAGES:
            html = self.out[name]
            before = LIVE[name].decode('utf-8')
            self.assertEqual(before.count(cb.RIBBON_MARK), 0, name)      # not a ribbon before
            self.assertEqual(html.count(cb.RIBBON_MARK), 1, name)        # a ribbon after
            self.assertIn(cb.CSS_NEW, html, name)
            self.assertIn(cb.A_NEW, html, name)
            self.assertIn('overflow-x:auto', _style_rule(html), name)

    def test_only_css_changes_and_is_reversible(self):
        for name in cb.PAGES:
            before = LIVE[name].decode('utf-8')
            after = self.out[name]
            self.assertEqual(len(after), len(before) + cb.DELTA, name)
            # reversing exactly the two rule edits restores the page byte-for-byte
            restored = after.replace(cb.CSS_NEW, cb.CSS_OLD, 1).replace(cb.A_NEW, cb.A_OLD, 1)
            self.assertEqual(restored, before, name)

    def test_switcher_markup_unchanged(self):
        # the nav (pills, links, order, aria-current, Канада) is byte-for-byte identical before and after
        for name in cb.PAGES:
            self.assertEqual(_nav(self.out[name]), _nav(LIVE[name].decode('utf-8')), name)
            self.assertEqual(self.out[name].count('/video/canada.html#lots'), 1, name)
            self.assertIn('>Канада</span></a>', _nav(self.out[name]), name)

    def test_deterministic(self):
        again = cb.build(LIVE, {})
        for name in cb.PAGES:
            self.assertEqual(again[name].decode('utf-8'), self.out[name], name)

    def test_refuses_page_without_switcher(self):
        with self.assertRaisesRegex(ValueError, 'RIBBON_SHAPE'):
            cb.switch_page('<html><body>no switcher here</body></html>')

    def test_refuses_page_already_a_ribbon(self):
        once = cb.switch_page(LIVE[cb.KOREA].decode('utf-8'))
        with self.assertRaisesRegex(ValueError, 'RIBBON_SHAPE'):
            cb.switch_page(once)  # the ribbon style is already present


def _style_rule(html):
    i = html.index('.ua-cty{')
    return html[i:i + 220]


if __name__ == '__main__':
    unittest.main()
