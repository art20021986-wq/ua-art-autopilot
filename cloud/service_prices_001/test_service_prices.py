"""SERVICE-PRICES-001: the purchase rule, the wholesale price, Korea's logistics from/to the home page file, Japan empty
until set, notes; the screens. Temporary files only."""
import datetime
import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def _store():
    folder = tempfile.mkdtemp()
    path = Path(folder) / 'ua_kr_prices_store.py'
    path.write_bytes((HERE / 'fixture_kr_prices_store.txt').read_bytes())
    spec = importlib.util.spec_from_file_location('ua_kr_prices_store', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    shutil.rmtree(folder)
    return module


sys.modules['ua_kr_prices_store'] = _store()
import ua_service_prices as prices  # noqa: E402
import ua_kr_prices_bot as bot  # noqa: E402

TODAY = datetime.date(2026, 11, 30)


class PricesTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for target, name, value in ((prices, 'PATH', root / 's.json'), (prices.korea, 'PATH', root / 'logistics.json')):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_purchase_rule_and_wholesale(self):
        self.assertEqual([prices.purchase_price(600, x) for x in (0, 15000, 24999, 25000, 34999, 35000, 60000)],
                         [600, 600, 600, 700, 700, 800, 1000])
        self.assertEqual(prices.wholesale(600), 480)

    def test_korea_from_the_home_page_numbers_and_japan_empty(self):
        kr = prices.prices('kr', TODAY)
        self.assertEqual([kr[k] for k, _ in prices.STEPS], [600, 600, 4800, 250, 1100, 150, 150])
        self.assertEqual(set(prices.prices('jp', TODAY).values()), {None})

    def test_a_korea_logistics_change_goes_to_the_home_page_file(self):
        prices.set_price('kr', 'truck', '1 200 $', TODAY)
        self.assertEqual(prices.korea.load(prices.korea.PATH)['2026-11']['truck'], 1200)
        self.assertEqual(prices.korea.load(prices.korea.PATH)['2026-11']['fob'], 600)
        self.assertFalse(prices.PATH.exists())
        prices.set_price('kr', 'purchase', '700', TODAY)
        prices.set_price('jp', 'fob', '900', TODAY)
        self.assertEqual((prices.prices('kr', TODAY)['purchase'], prices.prices('jp', TODAY)['fob']), (700, 900))
        self.assertEqual(oct(prices.PATH.stat().st_mode & 0o777), '0o600')

    def test_bad_input_and_notes(self):
        for bad in ('abc', '1.5', '', '1000001'):
            with self.assertRaises(prices.PriceError):
                prices.set_price('kr', 'fob', bad, TODAY)
        with self.assertRaises(prices.PriceError):
            prices.set_price('us', 'fob', '1', TODAY)
        prices.set_note('kr', 'purchase', '  выкуп,   торги ')
        self.assertEqual(prices.notes('kr')['purchase'], 'выкуп, торги')
        prices.set_note('kr', 'purchase', '')
        self.assertEqual(prices.notes('kr')['purchase'], '')


class ScreenTests(unittest.TestCase):
    def test_country_list_from_the_mockup(self):
        values = dict(zip([k for k, _ in prices.STEPS], [600, 600, 4800, 250, 1100, 150, 150]))
        screen = bot.country_screen('kr', values, {'purchase': 'выкуп'})
        for text in ('1. <b>Покупка авто</b> — <b>600 $</b> · опт <b>480 $</b>', '+100 $ за каждые 10 000 $ сверх 15 000 $',
                     '1 200 $ за авто', '7. <b>Сертификация</b> — <b>150 $</b>', 'Входит: выкуп'):
            self.assertIn(text, screen['text'])
        self.assertEqual(sum(len(row) for row in screen['buttons']), 8)
        self.assertTrue(all(len(d.encode()) <= 64 for row in screen['buttons'] for _, d in row))
        self.assertIn('уточнить', bot.country_screen('jp', dict.fromkeys(values), {})['text'])
        self.assertEqual(bot.BUTTON, '💵 Цены услуг')
        self.assertEqual(bot.HOME, 'krp:home')


if __name__ == '__main__':
    unittest.main()
