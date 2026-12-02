#!/usr/bin/env python3
"""HOME-BLOCKS-002: the modules on copies of the live home page and catalogue (29.11) and the candidate."""
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder  # noqa: E402
import ua_home_blocks  # noqa: E402
import ua_own_strip  # noqa: E402

# The auction strip package as installed (korea_auction: catalog, collect, ticker), from the latest USA-LOTS package.
KOREA = HERE.parent/'usa_lots_fix_005'


def home():
    return (HERE/'fixtures/index_live.html').read_text(encoding='utf-8')


class HomeSectionsTests(unittest.TestCase):
    def setUp(self):
        self.before = home()
        self.page = ua_home_blocks.apply(self.before)

    def test_six_headings_in_order_and_once(self):
        page = self.page
        self.assertEqual(page.count('class="hb-head hb-'), 6)
        lower = ['id="razdil-own"', 'id="razdil-fin"', 'id="kredyt-lizynh"', 'id="razdil-how"',
                 '<section class="ua-how section-frame"', 'data-hb-terms="korea"', 'id="razdil-rev"', 'id="vidguky"',
                 '<footer']
        self.assertEqual([page.index(k) for k in lower], sorted(page.index(k) for k in lower))
        order = ['class="hb-head hb-auc"', 'class="ua-kr-auc"', 'class="hb-head hb-ord"', 'class="hero ua-order-first"',
                 'class="hb-head hb-own"', 'id="stages"', 'class="stage-list"', 'id="ua-own-strip"',
                 'class="outline-cta"']
        self.assertEqual([page.index(k) for k in order], sorted(page.index(k) for k in order))
        self.assertEqual(ua_home_blocks.apply(page), page)

    def test_h1_moved_without_the_countries(self):
        self.assertEqual(self.page.count('<h1'), 1)
        self.assertIn('data-uk="Авто під замовлення" data-ru="Авто под заказ"', self.page)
        self.assertNotIn('УКРАЇНА ТА ГРУЗІЯ</h1>', self.page)
        self.assertLess(self.page.index('<h1'), self.page.index('class="hero ua-order-first"'))

    def test_photo_gives_way_to_the_strip_slot(self):
        self.assertIn('<!--UA-HOME-PHOTO-V1-->', self.before)
        self.assertNotIn('<!--UA-HOME-PHOTO-V1-->', self.page)
        self.assertIn("fetch('/video/home/own.html'", self.page)

    def test_old_style_replaced_and_rest_of_page_kept(self):
        self.assertNotIn('<!--UA-HOME-BLOCKS-V1-->', self.page)
        self.assertEqual(self.page.count('<!--UA-HOME-BLOCKS-V2-->'), 1)
        self.assertEqual(self.page.count('<!--UA-SEARCH-HOME-V1-->'), 1)
        tail = self.before[self.before.index('<footer'):]
        self.assertTrue(self.page.endswith(tail))  # the footer and below unchanged (styled only)
        start = self.before.index('<section id="stages"')
        stages = self.before[start:self.before.index('<a class="outline-cta"') - len('</div>')]
        self.assertIn(stages, self.page)  # the stage cards themselves unchanged (only styled as a strip)

    def test_rollback_gives_the_page_back(self):
        self.assertEqual(ua_home_blocks.remove(self.page, self.before), self.before)
        newer = self.before.replace('</main>', '<p>new</p></main>', 1)  # a CRM edit after the install
        self.assertEqual(ua_home_blocks.remove(ua_home_blocks.apply(newer), self.before), newer)

    def test_terms_by_country_from_the_terms_file(self):
        korea = self.page[self.page.index('data-hb-terms="korea"'):self.page.index('data-hb-terms="japan"')]
        japan = self.page[self.page.index('data-hb-terms="japan"'):]
        japan = japan[:japan.index('</div></div>') + 12]
        for text in ('600 $', 'до 4 міс.', '1 000 $', 'дорожче — +100 $ за кожні наступні 10 000 $'):
            self.assertIn(text, korea)
        for text in ('≈ 6 міс.', 'пором 2 міс.', 'до України 3 тиж.', 'дорожче — +100 $ за кожні наступні 10 000 $'):
            self.assertIn(text, japan)
        self.assertIn('data-hb-terms="japan" hidden', self.page)
        self.assertNotIn('data-hb-terms="usa"', self.page)  # no figures in cloud/terms_by_country.md — no card

    def test_other_pages_unchanged(self):
        card = '<html><head></head><body><h1 class="eyebrow">x</h1><section id="stages"></section></body></html>'
        self.assertEqual(ua_home_blocks.apply(card), card)


class StripTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root/'video').mkdir()
        (self.root/'video/katalog.html').write_bytes((HERE/'fixtures/katalog_live.html').read_bytes())
        (self.root/'korea_auction').symlink_to(KOREA/'korea_auction')

    def test_strip_lists_our_cars_by_stage_with_links(self):
        value = ua_own_strip.build(self.root)
        self.assertEqual(value.count('class="kt-item kt-own"'), 18)
        stages = ['у Києві', 'у Грузії', 'на поромі', 'викуплено']
        first = [value.index(s) for s in stages]
        self.assertEqual(first, sorted(first))
        self.assertIn('href="https://www.uaart.com.ua/video/UA-', value)
        self.assertIn("#ua-own-strip .korea-ticker", value)  # its own slider, bound to this strip only
        self.assertNotIn("querySelectorAll('.korea-ticker')", value)
        self.assertEqual(value.count('<img loading="lazy" '), 18)  # photos load when they near the screen
        self.assertEqual(value.count('class="kt-where kt-where-'), 18)  # where each car is, on its photo
        self.assertIn('data-uk="⛴ На поромі"', value)
        self.assertNotIn('<button', value)  # no back/forward arrows (owner 2026-12-02)
        self.assertNotIn("querySelector('.kt-prev')", value)

    def test_written_once_and_empty_catalogue_empty_file(self):
        value = ua_own_strip.build(self.root)
        self.assertTrue(ua_own_strip.write(value, self.root))
        self.assertFalse(ua_own_strip.write(value, self.root))
        (self.root/'video/katalog.html').write_text('<html></html>')
        self.assertEqual(ua_own_strip.build(self.root), '')


class CandidateTests(unittest.TestCase):
    CARS_UI = ("import logging\nlog = logging.getLogger(__name__)\n\n\ndef with_stats_button(markup):\n    return markup\n\n\n"
               "def register(app):\n    pass\n")
    LATER = ("\n\n# LEAD-FOLDERS-001: orders.\n_ua_crm_orders_register = register\n\n\ndef register(app):\n"
             "    _ua_crm_orders_register(app)\n")

    def test_cars_ui_loses_only_the_photo_block(self):
        installed = self.CARS_UI.rstrip('\n') + '\n' + candidate_builder.PHOTO_BLOCK
        installed = installed.rstrip('\n') + '\n' + self.LATER
        result = candidate_builder.edit_cars_ui(installed.encode()).decode()
        self.assertNotIn('ua_home_photo', result)
        self.assertEqual(result, self.CARS_UI.rstrip('\n') + '\n' + self.LATER)
        compile(result, 'cars_ui.py', 'exec')
        self.assertEqual(candidate_builder.edit_cars_ui(result.encode()), result.encode())  # already taken out

    def source(self):
        installed = (self.CARS_UI.rstrip('\n') + '\n' + candidate_builder.PHOTO_BLOCK).encode()
        return {'cars_ui.py': installed, 'ua_home_blocks.py': b'# V1', 'video/index.html': home().encode(),
                'ua_search_home.py': (HERE.parent/'search_home_b_001/ua_search_home.py').read_bytes(),
                'korea_auction/country_tabs.py': (KOREA/'korea_auction/country_tabs.py').read_bytes()}

    def test_build(self):
        result = candidate_builder.build(self.source(), {})
        self.assertEqual(sorted(result), ['cars_ui.py', 'korea_auction/country_tabs.py', 'ua_home_blocks.py',
                                          'ua_own_strip.py', 'ua_search_home.py', 'video/index.html'])
        self.assertNotIn(b'sh-form', result['video/index.html'])
        self.assertEqual(result['ua_home_blocks.py'], (HERE/'ua_home_blocks.py').read_bytes())
        self.assertEqual(candidate_builder.page(result['video/index.html'].decode()), result['video/index.html'].decode())
        self.assertEqual(candidate_builder.rewind(result['video/index.html'].decode(), home()), home())

    def test_other_module_changed_is_refused(self):
        source = self.source()
        source['korea_auction/country_tabs.py'] += b'# newer'
        with self.assertRaisesRegex(ValueError, 'OTHER_MODULE_CHANGED:korea_auction/country_tabs.py'):
            candidate_builder.build(source, {})


class UpdateTests(unittest.TestCase):
    """HOME-BLOCKS-002 update (owner 2026-12-01: the steps follow the auction country) over the installed version."""

    def test_only_the_module_and_the_page_change(self):
        live = (HERE/'fixtures/index_live_v2.html').read_text(encoding='utf-8')  # the live page 30.11, built by V2
        cars_ui = CandidateTests.CARS_UI.encode()
        source = {'cars_ui.py': cars_ui, 'ua_home_blocks.py': b'# installed V2', 'video/index.html': live.encode(),
                  'ua_search_home.py': (HERE/'ua_search_home.py').read_bytes(),
                  'korea_auction/country_tabs.py': (HERE/'country_tabs.py').read_bytes(),
                  'ua_own_strip.py': (HERE/'ua_own_strip.py').read_bytes()}
        result = candidate_builder.build(source, {})
        self.assertEqual(sorted(result), ['ua_home_blocks.py', 'video/index.html'])
        page = result['video/index.html'].decode()
        self.assertIn("e.target.closest('#ua-korea-ticker [role=tab]')", page)  # the steps follow the auction country
        self.assertEqual(candidate_builder.page(page), page)
        self.assertEqual(candidate_builder.rewind(page, live), live)
        newer = page.replace('</main>', '<p>new</p></main>', 1)
        self.assertEqual(candidate_builder.rewind(newer, live), live.replace('</main>', '<p>new</p></main>', 1))


class AuctionTileTests(unittest.TestCase):
    def test_tile_counts_all_countries_and_find(self):
        import datetime
        import country_tabs
        value = country_tabs.wrap('<span class="kt-wd">KOREA</span>', datetime.datetime(2026, 11, 30, tzinfo=datetime.timezone.utc))
        self.assertEqual(value.count('role="tab"'), 4)
        self.assertEqual([value.index('id="kt-tab-%s"' % k) for k in ('all', 'korea', 'usa', 'japan')],
                         sorted(value.index('id="kt-tab-%s"' % k) for k in ('all', 'korea', 'usa', 'japan')))
        self.assertIn('id="kt-tab-korea" aria-controls="kt-panel-korea" aria-selected="true"', value)
        self.assertIn('id="kt-panel-all" aria-labelledby="kt-tab-all" hidden', value)
        self.assertIn('<a class="kt-find" href="korea.html#lots">', value)
        self.assertIn('data-kt-page="usa.html"', value)
        for key in ('total', 'all', 'korea', 'usa', 'japan'):
            self.assertIn('data-kt-n="%s"' % key, value)
        self.assertIn('KOREA', value)
        self.assertNotIn('kt-cty-h', value)  # «Розклад торгів · оберіть країну» gives way to «Зараз на торгах»

    def test_search_block_keeps_only_the_title(self):
        import ua_search_home
        page = ua_search_home.apply(home())
        self.assertNotIn('sh-form', page)
        self.assertNotIn('sh-today', page)
        self.assertIn('Пошук авто на аукціонах світу', page)
        self.assertEqual(ua_search_home.apply(page), page)
        self.assertEqual(ua_search_home.remove(page, home()), home())


if __name__ == '__main__':
    unittest.main()
