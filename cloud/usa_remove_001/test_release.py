#!/usr/bin/env python3
"""USA-REMOVE: the lots block removed on a copy of the live usa.html (2026-12-09); heading and country switcher kept."""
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

    def test_lots_gone_in_every_language(self):
        for gone in cb.GONE + ('ახლა ვაჭრობაზე აშშ-ში', 'kl-filters', 'Показати ще'):
            self.assertNotIn(gone, self.page)

    def test_heading_switcher_and_page_kept(self):
        for kept in ('🇺🇸 Аукціони США · Copart · IAAI', 'Авто з аукціонів Америки — під ключ',
                     'href="/video/korea.html#lots"', 'href="/video/japan.html#lots"',
                     'href="/video/usa.html#lots" aria-current="page"', 'id="lots"', 'ua-auction-hero-v1',
                     'UA-SITE-MENU-V1', '<footer class="site-footer"', 'rel="canonical"'):
            self.assertIn(kept, self.page)
        self.assertEqual(self.page.count('<h1'), 1)

    def test_only_the_lots_block_changes(self):
        live = LIVE.decode('utf-8')
        a, b = live.index(cb.LOTS_START), live.index(cb.LOTS_END) + len(cb.LOTS_END)
        self.assertTrue(self.page.startswith(live[:a]))
        self.assertTrue(self.page.endswith(live[b:]))

    def test_refuses_a_changed_page(self):
        with self.assertRaisesRegex(ValueError, 'PAGE_SHAPE'):
            cb.page('<html><body>no block</body></html>')

    def test_removal_lists(self):
        self.assertEqual(cb.DELETE_FILES, ('usa_costs.py', 'usa_tariffs_sync.py', 'usa_ticker_job.py'))
        self.assertEqual(cb.DELETE_FOLDERS, ('video/usa', 'usa_auction', 'usa_auction_data'))
        self.assertEqual(cb.JOB_COMMANDS, ('python3.10 /home/Carix/usa_tariffs_sync.py',
                                           'python3.10 /home/Carix/usa_ticker_job.py'))


if __name__ == '__main__':
    unittest.main()
