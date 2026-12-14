"""The INFO-UK candidate from the live terms page, the site dictionary and ua_card_lang (fixtures)."""
from pathlib import Path
import re
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402
import info_uk  # noqa: E402


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.page = (HERE / 'fixtures' / 'info_live.html').read_bytes()
        self.deps = {cb.SCRIPT: (HERE / 'fixtures' / 'ua-site-languages.js').read_bytes(),
                     cb.LANG: (HERE / 'fixtures' / 'ua_card_lang.txt').read_bytes()}
        self.lang = cb.language_module(self.deps[cb.LANG])
        self.words = info_uk.dictionaries(self.deps[cb.SCRIPT].decode())

    def build(self, page):
        return cb.build({cb.PAGE: page}, self.deps)[cb.PAGE].decode()

    def test_page_text_becomes_ukrainian(self):
        new = self.build(self.page)
        self.assertIn('>Умови та гарантії<', new)
        for ru, uk in (('Цена в объявлении — итоговая, под ключ в Киеве', 'Ціна в оголошенні — остаточна, під ключ у Києві'),
                       ('Растаможка и все платежи', 'Розмитнення та всі платежі')):
            self.assertNotIn('>' + ru + '<', new)
            self.assertIn(uk, new)
        self.assertEqual(cb.TAGS.findall(new), cb.TAGS.findall(self.page.decode()))
        body = re.sub(r'<script.*?</script>|<style.*?</style>', '', new[new.index('<body'):], flags=re.S)
        self.assertIsNone(self.lang.RUSSIAN_ONLY.search(re.sub(r'<[^>]*>', ' ', body)))  # visible text only

    def test_phrases_without_a_way_back_keep_ru_and_ka(self):
        _, missing, pinned = info_uk.convert(self.page.decode(), self.words, self.lang)
        self.assertEqual(missing, [])
        self.assertIn('← На главную', pinned)
        new = self.build(self.page)
        self.assertIn('data-ru="← На главную"', new)
        for text in pinned:
            self.assertIn('data-ru="%s"' % text.replace('"', '&quot;'), new)

    def test_unchanged_elsewhere(self):
        new = self.build(self.page)
        head = lambda html: html[:html.index('<body')]
        self.assertEqual(head(new).count('<script'), head(self.page.decode()).count('<script'))
        self.assertIn('<html lang="uk">', new)
        self.assertIn('/video/ua-site-languages.js', new)

    def test_installed_page_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'INFO_ALREADY_UKRAINIAN'):
            self.build(self.build(self.page).encode())

    def test_unknown_phrase_is_refused(self):
        page = self.page.decode().replace('Растаможка и все платежи', 'Новая фраза без перевода, ещё')
        with self.assertRaisesRegex(ValueError, 'INFO_UNTRANSLATED'):
            self.build(page.encode())

    def test_other_page_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'INFO_PAGE_UNEXPECTED'):
            self.build(self.page.replace('<html lang="uk">'.encode(), b'<html lang="ru">'))

    def test_pin_needs_a_single_text_element(self):
        page = self.page.decode().replace('← На главную', '← На главную<b>!</b>', 1)
        with self.assertRaisesRegex(ValueError, 'PIN_NOT_SINGLE_TEXT'):
            info_uk.convert(page, self.words, self.lang)


if __name__ == '__main__':
    unittest.main()
