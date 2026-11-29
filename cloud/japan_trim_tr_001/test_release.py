#!/usr/bin/env python3
"""JAPAN-TRIM-TR-001: the dictionary and the candidate on copies of the live japan.html and views.py (2026-11-29)."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402
import release_constants  # noqa: E402
import trim_words  # noqa: E402

VIEWS = (HERE/'fixtures/views_live.txt').read_bytes()
JAPAN = (HERE/'fixtures/japan_live.html').read_bytes()


class DictionaryTests(unittest.TestCase):
    def test_owner_examples(self):
        self.assertEqual(trim_words.translate('ベースグレード'),
                         ('Базова комплектація', 'Базовая комплектация', 'საბაზო კომპლექტაცია'))
        self.assertEqual(trim_words.translate('グランスポーツ クーペ'), ('Gran Sport, купе', 'Gran Sport, купе', 'Gran Sport, კუპე'))
        self.assertEqual(trim_words.translate('ルビコン　４ドア'), ('Rubicon 4 двері', 'Rubicon 4 двери', 'Rubicon 4 კარი'))
        self.assertEqual(trim_words.translate('ターボ ハイブリッド'), ('Турбо, гібрид', 'Турбо, гибрид', 'ტურბო, ჰიბრიდი'))

    def test_latin_stays_and_unknown_is_not_shown(self):
        self.assertEqual(trim_words.translate('Ｓ５００Ｌ'), ('S500L',) * 3)
        for trim in ('グレード不明', '不明', '', None, '謎の車'):
            self.assertIsNone(trim_words.translate(trim))

    def test_no_japanese_letters_ever(self):
        for word in list(trim_words.WORDS) + list(trim_words.NAMES):
            value = trim_words.translate(word)
            self.assertTrue(value and not any(trim_words.JAPANESE.search(v) for v in value), word)


class CandidateTests(unittest.TestCase):
    def test_only_the_exact_edits(self):
        files = cb.build({cb.VIEWS: VIEWS, cb.JAPAN: JAPAN}, {})
        self.assertEqual(set(files), {cb.DICTIONARY, cb.VIEWS, cb.JAPAN})
        views = files[cb.VIEWS].decode('utf-8')
        compile(views, 'views.py', 'exec')
        self.assertIn('from . import money, trim_words\n', views)
        self.assertEqual(cb.unswap(cb.unswap(views, cb.FIELD), cb.IMPORT).encode('utf-8'), VIEWS)
        page = files[cb.JAPAN].decode('utf-8')
        self.assertEqual(page.count(cb.ROW[1]), 1)
        self.assertEqual(cb.unswap(page, cb.ROW).encode('utf-8'), JAPAN)

    def test_refuses_twice(self):
        with self.assertRaises(ValueError):
            cb.views(cb.views(VIEWS.decode('utf-8')))
        with self.assertRaises(ValueError):
            cb.page(cb.page(JAPAN.decode('utf-8')))

    def test_health_checks_are_existing_pages(self):
        self.assertEqual(release_constants.HEALTH_CHECKS, ('https://www.uaart.com.ua/video/index.html',
                                                           'https://www.uaart.com.ua/video/japan.html'))


class PageScriptTests(unittest.TestCase):
    """The trim row in a browser-like run of the page's own helpers (Node is not needed: the expression is checked)."""

    def test_row_shows_three_languages_and_hides_japanese(self):
        row = cb.ROW[1]
        for piece in ('data-uk="', 'data-ru="', 'data-ka="', 'esc(l.trim_tr[0])', '/[\\u3040-\\u30ff\\u3400-\\u9fff]/'):
            self.assertIn(piece, row)


if __name__ == '__main__':
    unittest.main()
