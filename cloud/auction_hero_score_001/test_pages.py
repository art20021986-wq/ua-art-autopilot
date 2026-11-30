#!/usr/bin/env python3
"""AUCTION-HERO-SCORE: the page part of the candidate on copies of the live Korea, Japan and USA pages (2026-11-30)."""
from pathlib import Path
import re
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder  # noqa: E402
import release_constants  # noqa: E402

TEXT = lambda html: re.sub(r'<[^>]+>', ' ', html)


def live():
    pages = {name: (HERE/'fixtures'/(Path(name).stem + '_live.html')).read_bytes() for name in candidate_builder.PAGES}
    return {**pages, candidate_builder.LISTING: (HERE/'fixture_listing_installed.txt').read_bytes()}


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.source = live()
        self.files = {k: v.decode('utf-8') for k, v in candidate_builder.build(self.source, {}).items() if k.endswith('.html')}

    def test_only_the_three_pages_and_undo_gives_them_back(self):
        self.assertEqual(set(self.files), {'video/korea.html', 'video/japan.html', 'video/usa.html'})
        for name, page in self.files.items():
            self.assertEqual(candidate_builder.undo(page, name).encode('utf-8'), self.source[name])

    def test_strip_and_hero_gone_block_two_ways_stays(self):
        for name, page in self.files.items():
            self.assertNotIn('ua-korea-offer', page)
            self.assertNotIn('class="ua-us-offer"', page)
            self.assertNotIn('class="kr-hero"', page)
            self.assertNotIn('600 $ за договором', TEXT(page))
            self.assertEqual(page.count('id="kl-card"'), 1)
        for name in ('video/korea.html', 'video/japan.html'):
            self.assertIn('data-uk="Два способи купити авто з UA ART"', self.files[name])
            for gone in ('class="kr-kicker"', 'class="kr-next"', 'class="kr-live"'):
                self.assertNotIn(gone, self.files[name])
            before = self.source[name].decode('utf-8')  # the hero's «Дивитися аукціони»; the one lower down stays
            self.assertEqual(self.files[name].count('data-ua-kr-lots="1"'), before.count('data-ua-kr-lots="1"') - 1)

    def test_h1_and_paragraph_kept_first_in_lots_then_switcher(self):
        for name in ('video/korea.html', 'video/japan.html'):
            page, before = self.files[name], self.source[name].decode('utf-8')
            h1 = re.search(r'<h1 ([^>]*)>(.*?)</h1>', before)
            self.assertEqual(page.count('<h1'), 1)
            self.assertIn('<h1 class="ua-lots-h1" %s>%s</h1>' % h1.groups(), page)
            lots = page[page.index('id="lots">'):]
            self.assertTrue(lots.startswith('id="lots">' + candidate_builder.MARK))
            self.assertLess(lots.index('<h1'), lots.index('class="ua-lots-p"'))
            self.assertLess(lots.index('class="ua-lots-p"'), lots.index('<nav class="ua-cty"'))
        usa = self.files['video/usa.html']
        self.assertEqual(usa.count('<h1'), 1)
        self.assertIn('Авто з аукціонів Америки — під ключ</h1>', usa)  # the USA page has no picture hero
        self.assertIn('id="lots">' + candidate_builder.MARK, usa)

    def test_switcher_marks_its_own_country_in_three_languages(self):
        for name, page in self.files.items():
            nav = re.search(r'<nav class="ua-cty".*?</nav>', page).group(0)
            self.assertEqual(re.findall(r'href="/video/(\w+)\.html#lots"', nav), ['korea', 'japan', 'usa'])
            self.assertEqual(re.findall(r'href="/video/(\w+)\.html#lots" aria-current="page"', nav), [Path(name).stem])
            self.assertEqual(nav.count('data-ru='), 3)
            self.assertEqual(nav.count('data-ka='), 3)

    def test_refuses_twice_and_changed_pages(self):
        name = 'video/korea.html'
        with self.assertRaisesRegex(ValueError, 'ALREADY_APPLIED'):
            candidate_builder.build({**self.source, name: self.files[name].encode('utf-8')}, {})
        with self.assertRaisesRegex(ValueError, 'ANCHOR'):
            candidate_builder.build({**self.source, name: b'<html><main id="main-content"></main></html>'}, {})

    def test_health_checks_name_only_pages_that_exist_before_the_install(self):
        for url in release_constants.HEALTH_CHECKS:
            self.assertIn(url.rsplit('/', 1)[1], ('index.html', 'korea.html', 'japan.html', 'usa.html'))

    def test_listing_is_the_grade_release(self):
        files = candidate_builder.build(self.source, {})
        self.assertEqual(files[candidate_builder.LISTING], (HERE/'lauc_listing.py').read_bytes())
        with self.assertRaisesRegex(ValueError, 'LISTING_UNEXPECTED'):
            candidate_builder.build({**self.source, candidate_builder.LISTING: b'# other'}, {})


if __name__ == '__main__':
    unittest.main()
