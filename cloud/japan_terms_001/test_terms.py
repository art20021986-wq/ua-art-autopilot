#!/usr/bin/env python3
"""JAPAN-TERMS-001: Japanese cars count 111 / 21 days, Korean cars keep 75 / 15 and every text."""
import datetime
import importlib.util
from pathlib import Path
import re
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import edit_terms  # noqa: E402
import ua_country_terms as terms  # noqa: E402

FILES = {'stranica.py': 'stranica', 'master_card.py': 'master_card', 'catalog_design_guard.py': 'catalog_design_guard'}


def fixture(name):
    """The snapshot (26.11) with probe-masked lines replaced by «pass» so it compiles."""
    lines = (HERE / 'fixtures' / (FILES[name] + '.txt')).read_text(encoding='utf-8').split('\n')
    for n, line in enumerate(lines):
        if line.strip() == '[REDACTED]':
            following = next((l for l in lines[n + 1:] if l.strip()), '')
            lines[n] = following[:len(following) - len(following.lstrip())] + 'pass'
    return '\n'.join(lines).encode('utf-8')


def country_site(mapping):
    value = types.ModuleType('ua_country_site')
    value.country = lambda row: mapping.get(row.get('id'), 'korea')
    return value


class TermsTests(unittest.TestCase):
    def test_numbers_and_words(self):
        with patch.dict(sys.modules, {'ua_country_site': country_site({7: 'japan'})}):
            self.assertEqual((terms.sea_days({'id': 7}), terms.georgia_days({'id': 7})), (111, 21))
            self.assertEqual((terms.sea_days({'id': 1}), terms.georgia_days({'id': 1})), (75, 15))
        self.assertEqual(terms.georgia_days({'id': 7}), 15)  # no country module: Korea
        self.assertEqual(terms.calendar_days(21, 'ru'), '21 календарного дня')
        self.assertEqual(terms.days(21, 'uk'), '21 день')

    def test_every_place_is_edited_once(self):
        for name in FILES:
            source = fixture(name)
            after = edit_terms.build(name, source).decode('utf-8')
            for _, new in edit_terms.PAIRS[name]:
                self.assertEqual(after.count(new), 1, name)
            self.assertNotIn('days=75', after)
            self.assertNotIn('days=15)', after)
            with self.assertRaisesRegex(ValueError, 'EDIT_ANCHOR'):
                edit_terms.build(name, after.encode('utf-8'))  # an edited file is refused

    def test_stage_texts_for_both_countries(self):
        source = edit_terms.build('stranica.py', fixture('stranica.py')).decode('utf-8')
        start = source.index('def _ua068_eta(')
        end = source.index('\ndef ', start + 10)
        body = source[start:end]
        header = ('import datetime as _ua068_dt\n'
                  'def _ua068_date(value):\n    return _ua068_dt.date.fromisoformat(value) if value else None\n'
                  'def _ua068_pretty(value):\n    return (value.isoformat(), value.isoformat())\n')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'eta_part.py'
            path.write_text(header + body + '\n', encoding='utf-8')
            spec = importlib.util.spec_from_file_location('eta_part', path)
            part = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(part)
        names = vars(part)
        with patch.dict(sys.modules, {'ua_country_site': country_site({7: 'japan'})}):
            korea = names['_ua068_eta']({'id': 1}, 3)
            japan = names['_ua068_eta']({'id': 7}, 3)
            sea_korea = names['_ua068_eta']({'id': 1, 'sea_date_out': '2030-01-01'}, 2)
            sea_japan = names['_ua068_eta']({'id': 7, 'sea_date_out': '2030-01-01'}, 2)
        self.assertEqual(korea[0], 'После внесения предоплаты 500 $ автомобиль прибудет в Киев в течение 15 календарных '
                                   'дней.')
        self.assertIn('в течение 21 календарного дня', japan[0])
        self.assertIn('протягом 21 календарного дня', japan[1])
        self.assertIn('2030-03-17', sea_korea[0])   # +75
        self.assertIn('2030-04-22', sea_japan[0])   # +111

    def test_short_form_for_japan(self):
        long_ru = ('После внесения предоплаты 500 $ автомобиль прибудет в Киев в течение 21 календарного дня. '
                   'Точная дата появится после внесения предоплаты.')
        self.assertEqual(terms.short_texts(long_ru),
                         'До Киева — до 21 календарного дня после бронирования за 500 $. Точную дату укажем после '
                         'отправки.')
        korean_short = 'До Киева — до 15 календарных дней после бронирования за 500 $. Точную дату укажем после отправки.'
        self.assertEqual(terms.short_texts(korean_short), korean_short)


if __name__ == '__main__':
    unittest.main()
