"""CABINET-MIRROR-001: «Ваш майбутній автомобіль» for the client; the managing users see the client's cabinet (the same
answer, the same block of the page) in a gold frame. Temporary files only; stand-in phones only."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'autosearch_008'), str(HERE.parent / 'autosearch_006'),
                str(HERE.parent / 'autosearch_004'), str(HERE.parent / 'auction_no_deposit_001')]

import cabinet_mirror  # noqa: E402
import ua_auction_clients as store  # noqa: E402
import ua_client_future as future  # noqa: E402
import ua_lot_alerts as alerts  # noqa: E402
import ua_lot_alerts_web as web  # noqa: E402
import ua_site_roles as roles  # noqa: E402
import ua_site_login_note as note  # noqa: E402
import ua_site_managers as managers  # noqa: E402

CLIENT, BOSS, PLAIN = '+380000000055', '+380000000088', '+380000000089'
cars = types.ModuleType('ua_auction_cars')
cars.purchased = lambda phone: []
stats = types.ModuleType('ua_auction_stats')
stats.of_client = lambda phone: []
sys.modules.update({'ua_auction_cars': cars, 'ua_auction_stats': stats})
import ua_auction_web as site  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for target, name, value in ((future, 'DB', root / 'f.db'), (store, 'DB', root / 'c.db'),
                                    (alerts, 'DB', root / 'a.db'), (roles, 'FOLDER', root),
                                    (roles, 'ADMINS', root / 'admins.json'), (managers, 'DB', root / 'm.db'),
                                    (note, 'LOGINS', root / 'l.json'), (roles, 'ISSUED', root / 'i.json')):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        roles.ADMINS.write_text(json.dumps([BOSS]))
        store.create('Петренко', 'Іван', CLIENT, 'c@example.com', 'Киев', 1)
        self.boss = {'phone': BOSS, 'name': 'Артём', 'surname': 'Бровинский', 'role': 'manager'}
        self.plain = dict(self.boss, phone=PLAIN, name='Пётр')


class FutureTests(Base):
    def test_clean_numbers_dates_and_photo(self):
        self.assertEqual(future.clean({'title': '  Kia   K5 ', 'price_usd': '18 900 $', 'km': '54,000',
                                       'contract_date': '2026-11-27', 'extra': 'x'}),
                         {'title': 'Kia K5', 'km': 54000, 'price_usd': 18900, 'contract_date': '2026-11-27'})
        for bad in ({'contract_date': '27.11.2026'}, {'photo': 'http://x/a.jpg'}, {'year': 'abc'}):
            with self.assertRaises(future.FutureError):
                future.clean(bad)

    def test_hidden_blocks_known_only_and_in_order(self):
        self.assertEqual(future.clean({'hidden': ['bids', 'future']}), {'hidden': ['future', 'bids']})
        for bad in ({'hidden': ['me']}, {'hidden': 'bids'}, {'hidden': ['x']}):
            with self.assertRaises(future.FutureError):
                future.clean(bad)

    def test_save_get_and_clear_with_who(self):
        future.save(CLIENT, {'title': 'Kia K5'}, 'Олег Олегов')
        self.assertEqual(future.get(CLIENT), {'title': 'Kia K5'})
        self.assertIsNone(future.save(CLIENT, {}, 'Олег Олегов'))
        self.assertIsNone(future.get(CLIENT))


class MirrorTests(Base):
    def test_the_boss_saves_and_sees_exactly_the_client_answer(self):
        status, body = web.handle('alerts/future', {'phone': CLIENT, 'future': {'title': 'Kia K5', 'price_usd': '18900'}},
                                  self.boss)
        self.assertEqual(status, '200 OK')
        own = site._cabinet(store.get(CLIENT))  # what the client's own «Мій кабінет» gets
        web.handle('alerts/future', {'phone': CLIENT, 'future': {'title': 'Kia K5', 'price_usd': '18900',
                                                                 'hidden': ['bids']}}, self.boss)
        self.assertEqual(site._cabinet(store.get(CLIENT))['future']['hidden'], ['bids'])
        web.handle('alerts/future', {'phone': CLIENT, 'future': {'title': 'Kia K5', 'price_usd': '18900'}}, self.boss)
        self.assertEqual(own['future'], {'title': 'Kia K5', 'price_usd': 18900})
        self.assertEqual(web.handle('alerts/mirror', {'phone': CLIENT}, self.boss), ('200 OK', own))
        self.assertEqual(body, own)

    def test_a_plain_manager_and_bad_input_are_refused(self):
        self.assertEqual(web.handle('alerts/mirror', {'phone': CLIENT}, self.plain)[0], '403 Forbidden')
        self.assertEqual(web.handle('alerts/mirror', {'phone': 'abc'}, self.boss), ('404 Not Found', {'error': 'client'}))
        self.assertEqual(web.handle('alerts/future', {'phone': CLIENT, 'future': {'contract_date': '27.11'}}, self.boss),
                         ('400 Bad Request', {'error': 'future_contract_date'}))
        self.assertEqual(web.handle('alerts/mirror', {'phone': CLIENT}, dict(self.boss, role='client'))[0], '403 Forbidden')

    def test_the_client_list_only_for_the_boss(self):
        with patch.object(web, 'sources', types.SimpleNamespace(lots=lambda: [])):
            mine = web.handle('alerts', {}, self.boss)[1]
            theirs = web.handle('alerts', {}, self.plain)[1]
        self.assertEqual(mine['admin']['clients'], [{'phone': CLIENT, 'name': 'Петренко Іван', 'blocked': False}])
        self.assertNotIn('admin', theirs)


class SearchTests(Base):
    def test_the_client_sees_his_requests_and_the_sent_cars(self):
        import ua_client_search as search
        import ua_lot_sources as sources
        contact, request = alerts.add_client(BOSS, 'Іван', CLIENT, None, {'maker': 'Kia', 'title': 'Kia K5',
                                                                         'auctions': ['korea']})
        alerts.record_posted(request, ['korea:k1', 'korea:gone'])
        lot = {'key': 'korea:k1', 'title': 'Kia K5', 'year': 2021, 'mileage_km': 54000, 'fuel': 'gasoline',
               'start_usd': 14200, 'day': '2026-12-03', 'photo': 'https://www.uaart.com.ua/video/korea/lots/k1.jpg',
               'url': 'https://www.uaart.com.ua/video/korea.html#lot-k1', 'country': 'korea'}
        with patch.object(sources, 'lots', lambda: [lot]):
            found = search.of_client(CLIENT)
            own = site._cabinet(store.get(CLIENT))
        self.assertEqual(found['requests'][0]['sent'], 2)
        self.assertIn('Kia K5', found['requests'][0]['uk'])
        self.assertEqual([x['title'] for x in found['lots']], ['Kia K5'])  # the car gone from the site is not shown
        self.assertEqual(own['search'], found)
        self.assertIsNone(search.of_client('+380000000099'))


class LimitTests(Base):
    def test_each_client_its_own_number_of_searches(self):
        for bad in ('0', '11', 'x'):
            with self.assertRaises(future.FutureError):
                future.clean({'search_limit': bad})
        self.assertEqual(future.search_limit(CLIENT), 10)  # not set: as before
        contact, _ = alerts.add_client(BOSS, 'Іван', CLIENT, None, {'maker': 'Kia', 'auctions': ['korea']})
        web.handle('alerts/future', {'phone': CLIENT, 'future': {'search_limit': '2'}}, self.boss)
        rule = {'maker': 'Kia', 'auctions': ['korea'], 'contact_id': contact}
        with patch.object(web, 'sources', types.SimpleNamespace(lots=lambda: [])):
            self.assertEqual(web.handle('alerts/add', rule, self.boss)[0], '200 OK')
            self.assertEqual(web.handle('alerts/add', rule, self.boss), ('400 Bad Request', {'error': 'limit'}))
        self.assertEqual(len(alerts.requests(contact_id=contact)), 2)


class PageTests(unittest.TestCase):
    PAGE = ('<html><head></head><body><main class="cab"><h1>x</h1><div id="cab-in">' + cabinet_mirror.CARS_H2
            + '</div></main><script>var data;function render(){' + cabinet_mirror.RENDER_END + cabinet_mirror.LOAD
            + ',{})}</script></body></html>')

    def test_each_place_once_and_not_twice(self):
        page = cabinet_mirror.apply(self.PAGE)
        for mark in ('id="cab-future"', 'window.uaCabShow=', 'CustomEvent("ua-cab-data"', 'ua-cab-mirror-v1"',
                     'ua-cab-mirror-v1-js'):
            self.assertEqual(page.count(mark), 1, mark)
        self.assertLess(page.index('id="cab-future"'), page.index('Мої авто'))
        with self.assertRaises(ValueError):
            cabinet_mirror.apply(page)

    def test_texts_from_the_mockup(self):
        for key, uk in (('future', '🚗 Ваш майбутній автомобіль'), ('frame', 'Як бачить клієнт'),
                        ('s5', 'Пором Корея → Грузія'), ('s6', 'Грузія → Київ, розмитнення, сертифікація')):
            self.assertEqual(cabinet_mirror.TEXT[key][0], uk)
        self.assertEqual([d for _, d in cabinet_mirror.STEPS], [0, 0, 10, 7, 60, 15, 1])  # korea.html FAQ

    def test_named_blocks(self):
        self.assertEqual(cabinet_mirror.BLOCKS, ('me', 'search', 'future', 'path', 'cars', 'bids'))
        self.assertEqual([cabinet_mirror.TEXT['b_' + k][0] for k in cabinet_mirror.BLOCKS],
                         ['Мої дані', 'Автопошук авто', 'Ваш майбутній автомобіль', 'Шлях вашого авто', 'Мої авто',
                          'Мої ставки'])
        self.assertEqual(cabinet_mirror.BLOCKS[1:], future.BLOCKS)  # «Мої дані» is always shown

    def test_script_parses(self):
        if not shutil.which('node'):
            self.skipTest('node is not installed')
        script = re.search(r'<script id="ua-cab-mirror-v1-js">(.*?)</script>', cabinet_mirror.SCRIPT, re.S).group(1)
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as handle:
            handle.write(script)
        self.addCleanup(os.unlink, handle.name)
        self.assertEqual(subprocess.run(['node', '--check', handle.name], capture_output=True).returncode, 0)


class NoPhoneTests(unittest.TestCase):
    def test_only_stand_in_phones_in_the_package(self):
        for path in HERE.glob('*.py'):
            for found in re.findall(r'380[\d\s()-]{9,16}', path.read_text(encoding='utf-8')):
                digits = re.sub(r'\D', '', found)[:12]
                self.assertTrue(digits.startswith('3800000000') or digits in ('380991112233', '380992222002'),
                                (path.name, digits))


if __name__ == '__main__':
    unittest.main()
