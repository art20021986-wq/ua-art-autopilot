#!/usr/bin/env python3
"""ua_home_pk_link on a copy of the live home page (2026-12-02): one link block right after the heading, nothing else."""
from pathlib import Path
import unittest

import ua_home_pk_link as m

HOME = (Path(__file__).resolve().parent / 'fixtures/index.html').read_text(encoding='utf-8')


class LinkTests(unittest.TestCase):
    def test_home_gets_one_block_after_the_heading(self):
        html = m.apply(HOME)
        self.assertEqual(html.count('class="ua-pk-link"'), 1)
        heading = m.HEADING.search(html)
        self.assertEqual(html.index('<style id="ua-pk-link-style">'), heading.end())
        self.assertEqual(m.OLD.sub('', html), HOME)

    def test_links_and_languages(self):
        self.assertIn('href="/video/seo/ua/avto-z-korei-do-kyieva-pid-kluch.html">Авто з Кореї під ключ у Києві — ціни, '
                      'терміни, наявність →</a>', m.BLOCK)
        self.assertIn('href="/video/seo/ru/avto-iz-korei-v-kiev-pod-kluch.html">Авто из Кореи под ключ в Киеве — цены, сроки, '
                      'наличие →</a>', m.BLOCK)
        self.assertIn('html[lang="ka"] .ua-pk-link{display:none}', m.BLOCK)
        self.assertIn('html[lang="ru"] .ua-pk-link .ua-pk-uk{display:none}', m.BLOCK)
        self.assertIn('data-site-no-translate', m.BLOCK)

    def test_idempotent(self):
        once = m.apply(HOME)
        self.assertEqual(m.apply(once), once)

    def test_other_pages_unchanged(self):
        for page in ('<html><body><h2>Інше</h2></body></html>', '', None):
            self.assertIs(m.apply(page), page)


if __name__ == '__main__':
    unittest.main()
