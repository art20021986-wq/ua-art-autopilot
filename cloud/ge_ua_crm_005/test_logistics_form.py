"""Offline checks for the reworked delivery order form (GE-UA-CRM-005, Картинка 61).

No network, no server: the page is a static file and the candidate builder returns it verbatim. These assert the new
brand/model/year autocomplete is wired to the reused car-search component and shared catalog, that manual entry and a
plain-text fallback stay, that the VIN field and the unchanged order contract stay, and that the old single field and
any trade-company name are gone.
"""
from pathlib import Path
import re
import unittest

import candidate_builder

HERE = Path(__file__).resolve().parent
PAGE = (HERE / 'logistika.html').read_text(encoding='utf-8')


class CandidateTests(unittest.TestCase):
    def test_build_returns_the_page_verbatim_as_the_only_target(self):
        built = candidate_builder.build({'video/logistika.html': b'old'}, {})
        self.assertEqual(list(built), ['video/logistika.html'])
        self.assertEqual(built['video/logistika.html'], (HERE / 'logistika.html').read_bytes())
        self.assertEqual(candidate_builder.TARGETS, ('video/logistika.html',))
        self.assertTrue(candidate_builder.is_page('video/logistika.html'))


class FormHtmlTests(unittest.TestCase):
    def test_three_pickers_present(self):
        for token in ('id="fp_brand"', 'id="fp_model"', 'id="fp_year"', 'f_brand:[', 'f_model:[', 'f_year:['):
            self.assertIn(token, PAGE, token)

    def test_reuses_live_car_search_component(self):
        # The component is loaded from the live order path, not copied into the page.
        self.assertIn('/video/order/search-picker.js', PAGE)
        self.assertIn('searchPicker', PAGE)
        self.assertNotIn('function searchPicker', PAGE)  # reused, not re-implemented

    def test_reuses_shared_makes_catalog(self):
        self.assertIn('/api/orders/bootstrap', PAGE)
        self.assertRegex(PAGE, r'preferences')
        self.assertRegex(PAGE, r'\bmakes\b')
        self.assertIn('current_year', PAGE)

    def test_manual_entry_and_fallback_kept(self):
        self.assertIn('p_manual', PAGE)          # «Ввести вручну» offered in every picker
        self.assertIn('dirFail', PAGE)           # plain-text fallback when catalog/component unavailable
        self.assertIn('id="f_car"', PAGE)        # fallback text input id
        self.assertIn('new Function', PAGE)      # dynamic import kept behind a parse-safe guard

    def test_vin_field_and_order_contract_unchanged(self):
        self.assertIn('id="f_vin"', PAGE)
        self.assertIn('"order"', PAGE)
        self.assertIn('car:car', PAGE)
        self.assertIn('vin:F.vin', PAGE)
        self.assertIn('origin:F.origin', PAGE)
        self.assertIn('dest:F.dest', PAGE)

    def test_old_single_field_removed(self):
        self.assertNotIn('f_car:[', PAGE)                       # old translation key gone
        self.assertNotIn('Авто: марка, модель, год', PAGE)      # old ru label gone
        self.assertNotIn('Авто: марка, модель, рік', PAGE)      # old uk label gone
        self.assertNotIn("t(\"f_car\")", PAGE)                  # no label reads the old key

    def test_three_languages_for_new_labels(self):
        # Each new label has ru/uk/ka (the page has no Georgian fallback).
        for key in ('f_brand', 'f_model', 'f_year', 'p_manual', 'p_choose'):
            match = re.search(re.escape(key) + r':\[(.*?)\]', PAGE)
            self.assertIsNotNone(match, key)
            # three quoted strings in the array
            self.assertEqual(len(re.findall(r'"[^"]*"', match.group(1))), 3, key)
        for ka in ('მარკა', 'მოდელი', 'გამოშვების წელი'):
            self.assertIn(ka, PAGE)

    def test_only_logistics_api_and_no_trade_company(self):
        self.assertIn('/api/logistics/', PAGE)
        for leak in ('carix', 'carx', 'карикс'):
            self.assertNotIn(leak, PAGE.lower())

    def test_car_string_assembled_from_three_fields(self):
        # The submitted car is built from brand + model + year (picker) or the fallback text field.
        self.assertIn('function carString()', PAGE)
        self.assertIn('var car=(DIR&&PICK)?carString():(F.car||"")', PAGE)


if __name__ == '__main__':
    unittest.main()
