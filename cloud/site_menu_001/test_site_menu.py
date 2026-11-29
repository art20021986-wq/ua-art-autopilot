"""SITE-MENU-001: the menu module and the header chain on copies of live pages (29.11) — only the header changes."""
import importlib.util
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
FIX = HERE / 'fixtures'
# The installed neighbours: ua_logo_c (LOGO-001) and ua_header_nav (LOGO-CARD-001); the installed ua_brand_home (LOGO-001).
sys.path[:0] = [str(HERE), str(HERE.parent / 'logo_card_001'), str(HERE.parent / 'logo_site_001')]
import ua_site_menu as menu  # noqa: E402
import ua_korea_login as korea_login  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


NEW = load('ua_brand_home_new', HERE / 'ua_brand_home.py')
OLD = load('ua_brand_home_old', HERE.parent / 'logo_site_001' / 'ua_brand_home.py')
OLD_NAV = re.compile(r'<nav class="desktop-nav".*?</nav>', re.S)
PAGES = ('index', 'katalog', 'korea', 'ru_korea', 'podbor', 'ua_UA-0001', 'seo_ua_kia-k5-koreya-kyiv')


def site(*pages):
    """A fake video/ folder with these pages."""
    root = tempfile.mkdtemp()
    for page in pages:
        path = Path(root, page)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('x')
    return root


LIVE = ('index.html', 'katalog.html', 'podbor.html', 'info.html', 'kabinet.html', 'korea.html', 'japan.html',
        'usa.html', 'ru/korea.html')


class MenuTests(unittest.TestCase):
    def setUp(self):
        self.root = site(*LIVE)
        os.environ['UA_SITE_MENU_VIDEO'] = self.root
        menu.VIDEO = self.root

    def page(self, name):
        return (FIX / (name + '.html')).read_text(encoding='utf-8')

    def test_only_the_header_changes(self):
        for name in PAGES:
            with self.subTest(name):
                html = self.page(name)
                new, old = NEW.apply(html), OLD.apply(html)
                self.assertEqual(new.count(menu.START), 1)
                self.assertNotIn('class="desktop-nav"', new)
                # Without the menu block, the menu style and the old three-link nav: the same page as today.
                self.assertEqual(menu.remove(new).replace(menu.CSS, ''), OLD_NAV.sub('', old, count=1))

    def test_again_changes_nothing(self):
        for name in PAGES:
            with self.subTest(name):
                once = NEW.apply(self.page(name))
                self.assertEqual(NEW.apply(once), once)

    def test_card_before_the_switch_is_written(self):
        """A card as the writers have it (ua_lang_bar writes the switch later, before .svyaz): menu after the buttons."""
        out = NEW.apply(self.page('card_no_switch_UA-0001'))
        self.assertEqual(out.count(menu.START), 1)
        self.assertLess(out.find('<!--/UA-HEADER-NAV-V1-->'), out.find(menu.START))
        self.assertLess(out.find(menu.END), out.find("<div class='svyaz'>"))

    def test_menu_after_the_buttons_before_the_switch(self):
        for name in ('katalog', 'korea', 'podbor', 'ua_UA-0001', 'seo_ua_kia-k5-koreya-kyiv'):
            with self.subTest(name):
                out = NEW.apply(self.page(name))
                hnav, at = out.find('<!--/UA-HEADER-NAV-V1-->'), out.find(menu.START)
                self.assertEqual(at, hnav + len('<!--/UA-HEADER-NAV-V1-->'))
                self.assertTrue(re.match(r'<(?:div|nav) class="lang-toggle', out[out.find(menu.END) + len(menu.END):]))

    def test_home_page_menu_without_buttons(self):
        out = NEW.apply(self.page('index'))
        self.assertNotIn('UA-HEADER-NAV-V1', out)
        self.assertEqual(out.count(menu.START), 1)
        self.assertIn(menu.CSS, out)

    def test_page_without_brand_header_unchanged(self):
        html = self.page('privacy')
        self.assertEqual(menu.apply(html), html)

    def test_items_follow_the_pages(self):
        root = site('index.html', 'katalog.html', 'korea.html', 'kabinet.html')
        block = menu.render('uk', '', root)
        self.assertIn('/video/korea.html', block)
        self.assertNotIn('/video/japan.html', block)
        self.assertNotIn('/video/podbor.html', block)
        self.assertEqual(menu.state(root), {'items': ['home', 'auctions', 'katalog'], 'countries': ['korea'],
                                            'cabinet': True})
        root = site('index.html', 'katalog.html', 'europe.html')
        block = menu.render('uk', '', root)
        self.assertIn('/video/europe.html', block)
        self.assertNotIn('data-ua-login', block)
        self.assertNotIn('korea.html', block)
        self.assertEqual(menu.state(site('index.html'))['items'], ['home'])

    def test_current_page_and_language(self):
        out = menu.apply(self.page('ru_korea'))
        block = out[out.find(menu.START):out.find(menu.END)]
        self.assertIn('href="/video/ru/korea.html" aria-current="page"><span data-uk="Корея" data-ru="Корея" '
                      'data-ka="კორეა">Корея</span>', block)
        self.assertIn('>Личный кабинет</span>', block)
        self.assertIn('<details open>', block)
        self.assertIn('class="ua-sm-here"', block)
        out = menu.apply(self.page('podbor'))
        self.assertIn('href="/video/podbor.html" aria-current="page"', out)
        self.assertEqual(out.count('aria-current="page"'), 2)  # the row and the drawer

    def test_cabinet_first_and_login_link(self):
        block = menu.render('uk', '/video/katalog.html', self.root)
        drawer = block[block.find('<dialog'):]
        self.assertLess(drawer.find('data-ua-login'), drawer.find('<ul class="ua-sm-list">'))
        self.assertEqual(block.count('<a class="ua-sm-login'), 2)
        self.assertIn('href="/video/kabinet.html" data-ua-login', block)

    def test_labels_translate(self):
        block = menu.render('ka', '', self.root)
        self.assertIn('data-uk="Особистий кабінет" data-ru="Личный кабинет" data-ka="პირადი კაბინეტი">პირადი კაბინეტი<',
                      block)
        for key, href, uk, ru, ka, *_ in menu.ITEMS:
            self.assertTrue(uk and ru and ka)


class KoreaLoginTests(unittest.TestCase):
    def test_old_line_and_window_taken_out(self):
        html = (FIX / 'korea.html').read_text(encoding='utf-8')
        self.assertIn(korea_login.MARK, html)
        out = korea_login.apply(html)
        for gone in (korea_login.MARK, 'id="kc-bar"', 'id="kc-dialog"', 'Вхід для клієнтів'):
            self.assertNotIn(gone, out)
        self.assertEqual(out, html[:html.index(korea_login.MARK)] + html[html.index(korea_login.END)
                                                                        + len(korea_login.END):])
        self.assertEqual(korea_login.apply(out), out)
        other = (FIX / 'katalog.html').read_text(encoding='utf-8')
        self.assertEqual(korea_login.apply(other), other)

    def test_login_window_loaded_with_the_menu(self):
        root = site(*LIVE)
        self.assertEqual(menu.render('uk', '', root).count(menu.LOGIN_JS), 1)
        self.assertNotIn(menu.LOGIN_JS, menu.render('uk', '', site('index.html', 'korea.html')))
        js = load('ua_login_js_test', HERE / 'ua_login_js.py').JS
        for need in ('window.uaAuctionClient', '"ua-auction-client"', '/api/auction/me', '/api/auction/login',
                     'autocomplete="current-password"', 'PasswordCredential', '[data-ua-login]', 'Особистий кабінет'):
            self.assertIn(need, js)


class CabinetTests(unittest.TestCase):
    """The cabinet (51's page): only the «not logged in» card and the header change; 51's blocks stay byte for byte."""

    def setUp(self):
        menu.VIDEO = site(*LIVE)

    def test_cabinet(self):
        import candidate_builder
        html = (FIX / 'kabinet.html').read_text(encoding='utf-8')
        out = candidate_builder.page(candidate_builder.cabinet(html))
        self.assertEqual(out.count(candidate_builder.CABINET_BUTTON), 1)
        self.assertNotIn('Вхід для клієнтів', out)
        self.assertIn('"Ви ще не увійшли."', out)
        self.assertEqual(out.count(menu.START), 1)
        self.assertNotIn('class="desktop-nav"', out)
        self.assertEqual(out.count(menu.LOGIN_JS), 1)
        for mark in ('id="ua-cab-mirror-v1-js"', 'ua-cab-mirror-v1', 'id="ua-manager-v5-js"', 'id="cab-future"',
                     'id="cab-search"', 'id="cab-in"', '<main class="cab">', 'ua-cab-data', 'window.uaCabShow'):
            self.assertEqual(out.count(mark), html.count(mark), mark)
        main = html[html.index('<main class="cab">'):]
        self.assertEqual(out[out.index('<main class="cab">'):],
                         candidate_builder.cabinet(main))  # after the header: only the login card differs
        self.assertEqual(candidate_builder.cabinet(candidate_builder.cabinet(html)), candidate_builder.cabinet(html))


if __name__ == '__main__':
    unittest.main()
