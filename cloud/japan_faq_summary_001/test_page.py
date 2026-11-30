#!/usr/bin/env python3
"""JAPAN-FAQ-SUMMARY (page part): the block on a copy of the live Japan page (2026-11-30), the owner's schedule word for word."""
from pathlib import Path
import re
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402

LIVE = (HERE/'fixtures'/'japan_live.html').read_bytes()


class CandidateTests(unittest.TestCase):
    def setUp(self):
        installed = (HERE.parent/'search_home_b_001'/'ua_auction_summary.py').read_bytes()
        self.page = cb.build({cb.PAGE: LIVE, cb.MODULE: installed}, {})[cb.PAGE].decode('utf-8')

    def test_one_block_before_the_business_card_and_nothing_else(self):
        self.assertEqual(self.page.count(cb.MARK), 1)
        self.assertIn(cb.BLOCK + cb.ANCHOR, self.page)
        self.assertEqual(cb.unpage(self.page).encode('utf-8'), LIVE)
        self.assertEqual(self.page.count('id="kl-card"'), 1)

    def test_the_korea_faq_look(self):
        self.assertIn('<section class="kr-sec" id="faq"><style>#faq h3{color:#f0a63c;font-size:18px;margin:14px 0 4px}'
                      '#faq p{margin:0}</style><h2><span data-uk="Часті питання" data-ru="Частые вопросы">', cb.BLOCK)

    def test_the_owner_schedule(self):
        uk, ru = cb.A
        for piece in ('1 місяць', 'пором — 2 місяці', 'Грузія — 1 місяць', 'Грузія → Україна — 3 тижні', 'Близько 6 місяців'):
            self.assertIn(piece, uk)
        for piece in ('1 месяц', 'паром — 2 месяца', 'Грузия — 1 месяц', 'Грузия → Украина — 3 недели', 'Около 6 месяцев'):
            self.assertIn(piece, ru)
        terms = (HERE.parent/'terms_by_country.md').read_text(encoding='utf-8')
        self.assertIn('купівля → відправка 1 міс., пором 2 міс., Грузія 1 міс., Грузія → Україна 3 тижні', terms)

    def test_refuses_twice_and_other_pages(self):
        with self.assertRaisesRegex(ValueError, 'ALREADY_APPLIED'):
            cb.page(self.page)
        with self.assertRaisesRegex(ValueError, 'PAGE_SHAPE'):
            cb.page('<html><body>no card</body></html>')


if __name__ == '__main__':
    unittest.main()
