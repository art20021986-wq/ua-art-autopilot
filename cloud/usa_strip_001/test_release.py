#!/usr/bin/env python3
"""USA-STRIP: the US info block removed on a copy of the live usa.html (2026-12-01); the heading and lots kept."""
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

    def test_block_calculator_and_seo_sentence_gone(self):
        for gone in ('Обираєте авто на Copart', 'Выбираете авто на Copart', 'Що входить', 'Что входит',
                     'Скільки коштує', 'Сколько стоит под ключ', 'usa-calc', 'Залишити заявку на авто зі США',
                     'Оставить заявку на авто из США', 'Порахуйте доставку за хвилину', 'Посчитайте доставку за минуту'):
            self.assertNotIn(gone, self.page)

    def test_heading_lots_header_kept(self):
        for kept in ('🇺🇸 Аукціони США · Copart · IAAI', 'Авто з аукціонів Америки — під ключ',
                     'Авто с аукционов Америки — под ключ', 'id="lots"', 'id="kl-card"', 'UA ART COMPANY'):
            self.assertIn(kept, self.page)
        self.assertEqual(self.page.count('<h1'), 1)

    def test_refuses_a_changed_page(self):
        with self.assertRaisesRegex(ValueError, 'PAGE_SHAPE'):
            cb.page('<html><body>no block</body></html>')

    def test_meta_description_still_valid(self):
        self.assertIn('Авто з аукціонів Copart та IAAI під ключ до Києва.', self.page)
        self.assertNotIn('Порахуйте доставку', self.page)


if __name__ == '__main__':
    unittest.main()
