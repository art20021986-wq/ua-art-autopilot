#!/usr/bin/env python3
"""CANADA-SWITCHER: korea.html and japan.html each gain the «Канада» pill in the ua-cty switcher; nothing else changes.
Built on copies of the live pages."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402

LIVE = {cb.KOREA: (HERE / 'fixtures' / 'korea_live.html').read_bytes(),
        cb.JAPAN: (HERE / 'fixtures' / 'japan_live.html').read_bytes()}


def _nav(html):
    start = html.index('<nav class="ua-cty"')
    return html[start:html.index('</nav>', start) + 6]


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.out = {name: cb.build(LIVE, {})[name].decode('utf-8') for name in cb.PAGES}

    def test_each_page_gets_canada_pill_in_order(self):
        for name in cb.PAGES:
            html = self.out[name]
            nav = _nav(html)
            self.assertEqual(html.count('/video/canada.html#lots'), 1, name)
            self.assertIn('>Канада</span></a>', nav)
            self.assertEqual(nav.count('<a href='), 4, name)
            order = [s for s in ('korea', 'japan', 'usa', 'canada') if ('/video/%s.html#lots' % s) in nav]
            self.assertEqual(order, ['korea', 'japan', 'usa', 'canada'], name)

    def test_only_the_pill_is_added(self):
        for name in cb.PAGES:
            before = LIVE[name].decode('utf-8')
            self.assertEqual(len(self.out[name]), len(before) + len(cb.PILL_CANADA), name)
            # removing the inserted pill restores the page byte-for-byte
            self.assertEqual(self.out[name].replace(cb.PILL_CANADA, '', 1), before, name)

    def test_current_pill_unchanged(self):
        # korea keeps korea aria-current; japan keeps japan aria-current
        self.assertIn('/video/korea.html#lots" aria-current="page"', _nav(self.out[cb.KOREA]))
        self.assertIn('/video/japan.html#lots" aria-current="page"', _nav(self.out[cb.JAPAN]))
        # the new Canada pill is not current
        for name in cb.PAGES:
            self.assertNotIn('/video/canada.html#lots" aria-current', self.out[name])

    def test_deterministic(self):
        again = cb.build(LIVE, {})
        for name in cb.PAGES:
            self.assertEqual(again[name].decode('utf-8'), self.out[name])

    def test_refuses_page_without_anchor(self):
        with self.assertRaisesRegex(ValueError, 'CANSW_SHAPE'):
            cb.switch_page('<html><body>no switcher</body></html>')

    def test_refuses_page_that_already_has_canada(self):
        once = cb.switch_page(LIVE[cb.KOREA].decode('utf-8'))
        with self.assertRaisesRegex(ValueError, 'CANSW_SHAPE'):
            cb.switch_page(once)  # the canada#lots pill is already present


if __name__ == '__main__':
    unittest.main()
