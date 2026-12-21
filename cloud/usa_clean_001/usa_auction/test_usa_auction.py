#!/usr/bin/env python3
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from usa_auction import fetch, job, pages, selection, views  # noqa: E402

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)


def block(lot_id, year, damage, start, odo='48,000'):
    """As the live listing (27.11): each value in its item's title attribute, the label span only for some."""
    item = '<li class="data-list__item"><span class="data-list__value" title="%s: %s">%s</span></li>'
    return ('<div class="table-row"><a href="/VehicleDetail/%s~US"><img></a><h4><a href="/VehicleDetail/%s~US">'
            '%d TOYOTA RAV4 XLE</a></h4><ul><li class="data-list__item"><span class="data-list__label">Stock #: </span>'
            '<span class="data-list__value" title="Stock #: %s">%s</span></li>' % (lot_id, lot_id, year, lot_id, lot_id)
            + item % ('Title/Sale Doc', '', '') + item % ('Primary Damage', damage, damage)
            + item % ('Odometer', odo + ' mi (Actual)', odo) + item % ('Start Code', start, start) + '</ul></div>')


LISTING = ('<html><body>' + block('41000001', 2021, 'Minor Dent/Scratches', 'Run &amp; Drive')
           + block('41000002', 2019, 'Front End', 'Run &amp; Drive')
           + block('41000003', 2020, 'Normal Wear &amp; Tear', 'Stationary')
           + block('41000004', 2012, 'Hail', 'Run &amp; Drive') + '</body></html>')
LOT = ('<div>Primary Damage: Minor Dent/Scratches Title/Sale Doc: CLEAR (Texas) Start Code: Run &amp; Drive '
       'Odometer: 48,000 mi (Actual) Fuel Type: Gasoline Vehicle Location: Dallas (TX) '
       'Auction Date and Time: Wed Dec 2, 9:30am (CST) Lane/Run #: A - 12 Actual Cash Value: $24,900 USD '
       'Buy Now Price: $15,500</div><script>var u="https://vis.iaai.com/dimensions?imageKeys=41000001~SID~B1~S0~I1";</script>')
PHOTOS = {'keys': [{'K': '41000001~SID~B1~S0~I1~RW2592~H1944~TH0'}, {'K': '41000001~SID~B1~S0~I2~RW2592~H1944~TH0'}]}


class PagesTests(unittest.TestCase):
    def test_listing_one_lot_per_piece(self):
        lots = pages.listing(LISTING, 'TOYOTA', 'RAV4')
        self.assertEqual([l['id'] for l in lots], ['41000001', '41000002', '41000003', '41000004'])
        first = lots[0]
        self.assertEqual((first['year'], first['damage'], first['odometer_mi'], first['runs']),
                         (2021, 'Minor Dent/Scratches', 48000, True))
        self.assertFalse(lots[2]['runs'])

    def test_lot_page(self):
        lot = pages.lot(LOT, NOW)
        self.assertEqual(lot['auction_start'], '2026-12-02T15:30Z')
        self.assertEqual((lot['actual_cash_value_usd'], lot['buy_now_usd']), (24900, 15500))
        self.assertTrue(lot['photo_list'].startswith('https://vis.iaai.com/dimensions?imageKeys=41000001'))
        self.assertEqual(lot['title_type'], 'CLEAR (Texas)')

    def test_auction_year_rolls_over(self):
        self.assertEqual(pages.auction_start('Mon Jan 4, 10:00am (EST)', NOW), '2027-01-04T15:00Z')
        self.assertEqual(pages.auction_start('soon', NOW), '')

    def test_photo_urls(self):
        urls = pages.photo_urls(PHOTOS)
        self.assertEqual(len(urls), 2)
        self.assertTrue(urls[0].startswith('https://vis.iaai.com/resizer?imageKeys=41000001~SID~B1~S0~I1'))


class SelectionTests(unittest.TestCase):
    def test_keep_only_minimal_damage_running_recent_popular(self):
        lots = pages.listing(LISTING, 'TOYOTA', 'RAV4')
        # USA-MAX: «Front End» is kept now; «Stationary» does not run; 2012 is before MIN_YEAR (2013)
        self.assertEqual([l['id'] for l in lots if selection.keep(l)], ['41000001', '41000002'])
        self.assertTrue(selection.keep(dict(lots[0], year=2013)))
        self.assertFalse(selection.keep(dict(lots[0], year=2012)))

    def test_damage_list(self):
        """USA-MAX: the usual body, mechanical, electrical, vandalism and theft damage is kept; nothing NEVER names
        comes in through the wider words («side», «front», «rear»), in the primary, secondary damage or the title."""
        lot = pages.listing(LISTING, 'TOYOTA', 'RAV4')[0]
        for damage in ('Minor Dent/Scratches', 'Normal Wear & Tear', 'Hail', 'Front End', 'Rear End', 'Left Side',
                       'Right Side', 'Left Front', 'Right Rear', 'Side', 'Mechanical', 'Electrical', 'Vandalism',
                       'Theft'):
            self.assertTrue(selection.keep(dict(lot, damage=damage)), damage)
        for damage in ('Water/Flood', 'Fire/Burn', 'Rollover', 'Undercarriage', 'Frame Damage', 'All Over',
                       'Biohazard/Chemical', 'Stripped', 'Engine Damage', 'Top/Roof', 'Missing/Altered VIN', ''):
            self.assertFalse(selection.keep(dict(lot, damage=damage)), damage)
        for secondary in ('Undercarriage', 'Frame Damage', 'Water/Flood', 'Burn - Interior', 'Rollover'):
            self.assertFalse(selection.keep(dict(lot, damage='Left Side', secondary_damage=secondary)), secondary)
        self.assertFalse(selection.keep(dict(lot, damage='Rear End', title_type='Parts Only')))

    def test_never_flood(self):
        lot = dict(pages.listing(LISTING, 'TOYOTA', 'RAV4')[0], secondary_damage='Water/Flood')
        self.assertFalse(selection.keep(lot))

    def test_popular(self):
        self.assertTrue(selection.popular('TESLA', 'MODEL Y'))
        self.assertTrue(selection.popular('TESLA', 'MODEL-3'))
        self.assertTrue(selection.popular('TOYOTA', 'RAV4 HYBRID'))
        self.assertFalse(selection.popular('MAZDA', '323'))
        self.assertTrue(selection.popular('TOYOTA', 'TUNDRA'))  # USA-MAX: the wider list
        self.assertFalse(selection.popular('TOYOTA', 'YARIS'))

    def test_popular_short_words_as_iaai_writes_them(self):
        """USA-MAX: the new words of up to 2 characters match the model or the model's first word only (IAAI sitemap
        19.12: «ES 350», «IS F», «GL 550», «X 5», «MAZDA/3»), never a longer word that starts with them."""
        for make, model in (('LEXUS', 'ES 350'), ('LEXUS', 'ES'), ('LEXUS', 'IS F'), ('LEXUS', 'GS 350'),
                            ('LEXUS', 'UX 250H'), ('LEXUS', 'RC 350'), ('LEXUS', 'RX 350H - HYBRID'),
                            ('MERCEDES-BENZ', 'GL 550'), ('MERCEDES-BENZ', 'ML 350'), ('MERCEDES-BENZ', 'C 300'),
                            ('MERCEDES-BENZ', 'GLE 350'), ('Mercedes-Benz', 'EQS 450 '), ('BMW', 'X 5'),
                            ('BMW', 'IX'), ('BMW', 'I3'), ('BMW', 'I4 GRAN COUPE'), ('BMW', 'M3'), ('BMW', '330I'),
                            ('AUDI', 'S4'), ('AUDI', 'S5 SPORTBACK'), ('MAZDA', '3'), ('MAZDA', '6'),
                            ('LAND ROVER', 'RANGE ROVER SPORT'), ('Chevrolet', 'Suburban'), ('RAM', '1500 CLASSIC')):
            self.assertTrue(selection.popular(make, model), (make, model))
        for make, model in (('LEXUS', 'LS 460'), ('LEXUS', 'ISF'), ('LEXUS', 'ESX'), ('MERCEDES-BENZ', 'GLK 350'),
                            ('MERCEDES-BENZ', 'SL 550'), ('BMW', 'M340I'), ('BMW', 'IX3'), ('BMW', 'I8'),
                            ('AUDI', 'S8'), ('MAZDA', '323'), ('MAZDA', '626'), ('LAND ROVER', 'LR4'),
                            ('LEXUS', 'CAMRY'), ('TOYOTA', 'ES 350'), ('ROVER', 'RANGE ROVER')):
            self.assertFalse(selection.popular(make, model), (make, model))

    def test_choose_per_model(self):
        """USA-MAX: at most PER_MODEL (10, was 3) of one model; up to SIZE (1000, was 500) in all."""
        self.assertEqual((selection.PER_MODEL, selection.SIZE, selection.MIN_YEAR), (10, 1000, 2013))
        base = pages.listing(LISTING, 'TOYOTA', 'RAV4')[0]
        lots = [dict(base, id='%02d' % n, auction_start='2026-12-0%dT10:00Z' % (n % 9 + 1)) for n in range(14)]
        self.assertEqual(len(selection.choose(lots)), 10)
        many = [dict(base, id='%03d' % n, model='M%d' % (n // 12)) for n in range(1440)]  # 120 models of 12
        self.assertEqual(len(selection.choose(many, rule=bool)), 1000)
        self.assertEqual(len(selection.choose(many[:120], rule=bool)), 100)  # 10 models: 10 of each


class FixSixTests(unittest.TestCase):
    """USA-LOTS-FIX-006 (owner 28.11: the whole week shows, not only the nearest sale)."""
    def lots(self, days):
        base = pages.listing(LISTING, 'TOYOTA', 'RAV4')[0]
        out = []
        for day, count in days.items():
            out += [dict(base, id='%s%02d' % (day, n), model='M%s%d' % (day, n),
                         auction_start='2026-12-%sT15:30Z' % day) for n in range(count)]
        return out

    def test_choose_takes_one_of_each_model_in_turn(self):
        base = pages.listing(LISTING, 'TOYOTA', 'RAV4')[0]
        lots = [dict(base, id='1%02d' % n, model='RAV4', auction_start='') for n in range(5)]
        lots += [dict(base, id='9%02d' % n, model='CAMRY', auction_start='') for n in range(5)]
        chosen = selection.choose(lots, 4, selection.candidate)
        self.assertEqual([l['model'] for l in chosen], ['RAV4', 'CAMRY', 'RAV4', 'CAMRY'])

    def per_day(self, shown):
        out = {}
        for lot in shown:
            out[lot['auction_start'][8:10]] = out.get(lot['auction_start'][8:10], 0) + 1
        return out

    def test_spread_over_days(self):
        """Live 28.11: 18 lots on the nearest sale; now each day in turn, the thin days whole."""
        shown = selection.spread(self.lots({'01': 18, '02': 7, '03': 2, '04': 1, '07': 9}), 30)
        self.assertEqual(len(shown), 30)
        self.assertEqual(self.per_day(shown), {'01': 11, '02': 7, '03': 2, '04': 1, '07': 9})

    def test_spread_evenly_when_enough_days(self):
        shown = selection.spread(self.lots({'01': 18, '02': 9, '03': 9, '04': 9, '07': 9}), 30)
        self.assertEqual(self.per_day(shown), {'01': 6, '02': 6, '03': 6, '04': 6, '07': 6})
        # USA-MAX: by default (SIZE 500) every lot shows
        self.assertEqual(self.per_day(selection.spread(self.lots({'01': 18, '02': 9, '03': 9, '04': 9, '07': 9}))),
                         {'01': 18, '02': 9, '03': 9, '04': 9, '07': 9})

    def test_spread_one_day_soonest_first(self):
        shown = selection.spread(self.lots({'01': 40}), 30)
        self.assertEqual([l['id'] for l in shown], ['01%02d' % n for n in range(30)])
        self.assertEqual(len(selection.spread(self.lots({'01': 99}) * 12)), 1000)
        self.assertEqual(selection.spread([]), [])


class FixFiveTests(unittest.TestCase):
    def test_value_written_twice_is_kept_once(self):
        self.assertEqual(pages.once('Hail Hail'), 'Hail')
        self.assertEqual(pages.once('Normal Wear & Tear Normal Wear & Tear'), 'Normal Wear & Tear')
        self.assertEqual(pages.once('Front End'), 'Front End')
        lot = pages.lot(LOT.replace('Primary Damage: Minor Dent/Scratches', 'Primary Damage: Hail Hail'), NOW)
        self.assertEqual(lot['damage'], 'Hail')

    def test_names(self):
        self.assertEqual([views.model_name(m) for m in ('ROGUE', 'RAV4', 'CR-V', 'XC90', 'X3', 'MODEL Y', 'GRAND CHEROKEE')],
                         ['Rogue', 'RAV4', 'CR-V', 'XC90', 'X3', 'Model Y', 'Grand Cherokee'])
        self.assertEqual([views.make_name(m) for m in ('BMW', 'TOYOTA', 'MERCEDES-BENZ')], ['BMW', 'Toyota', 'Mercedes-Benz'])


class ViewsTests(unittest.TestCase):
    def test_view_and_feed(self):
        lot = dict(pages.listing(LISTING, 'TOYOTA', 'RAV4')[0], **pages.lot(LOT, NOW))
        value = views.build([lot], {'41000001': ['a.jpg', 'b.jpg']}, '2026-11-27T12:00Z')
        view = value['lots'][0]
        self.assertEqual((view['title'], view['maker'], view['mileage_km'], view['start_usd']),
                         ('Toyota RAV4', 'Toyota', 77200, 15500))
        self.assertEqual(views.feed(value['lots'], 'x')['items'][0]['photo'], '/video/usa/lots/a.jpg')
        self.assertEqual(views.build([lot], {}, 'x')['lots'], [])


class FakeClient:
    def __init__(self, answers, closed=()):
        self.answers, self.closed, self.requests, self.urls = answers, closed, 0, []

    def _get(self, url):
        self.requests += 1
        self.urls.append(url)
        if any(c in url for c in self.closed):
            raise fetch.Closed('HTTP_418')
        for part, answer in self.answers:
            if part in url:
                return answer
        raise OSError('404')

    page = json = photo = _get


SITEMAP_INDEX = '<sitemapindex><sitemap><loc>https://www.iaai.com/x/ms-sitemapMakeModel1.xml</loc></sitemap></sitemapindex>'
MAKE_MODEL = ('<urlset><url><loc>https://www.iaai.com/Vehiclelisting/TOYOTA/RAV4/</loc></url>'
              '<url><loc>https://www.iaai.com/Vehiclelisting/TOYOTA/YARIS/</loc></url></urlset>')


class JobTests(unittest.TestCase):
    def answers(self):
        return [('sitemap_index', SITEMAP_INDEX), ('MakeModel1', MAKE_MODEL), ('Vehiclelisting/TOYOTA/RAV4', LISTING),
                ('VehicleDetail/41000001', LOT), ('dimensions', PHOTOS), ('resizer', b'\xff\xd8jpeg')]

    def test_run_publishes_and_remembers(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / 'usa'
            data = {'models': {}, 'models_at': '', 'listings': {}, 'pages': {}}
            client = FakeClient(self.answers())
            report = job.run(client, data, NOW, folder)
            self.assertEqual((report['shown'], report['stop']), (1, ''))
            self.assertEqual(list(data['models']), ['toyota|rav4'])
            value = json.loads((folder / 'lots.json').read_text())
            self.assertEqual(value['lots'][0]['title'], 'Toyota RAV4')
            self.assertEqual(len(json.loads((folder / 'gallery/41000001.json').read_text())['photos']), 2)
            self.assertEqual(len(json.loads((folder / 'feed.json').read_text())['items']), 1)
            again = FakeClient(self.answers())
            job.run(again, data, NOW, folder)
            # listing fresh, page known, photos copied; only the unreadable lot pages are tried again
            self.assertEqual(again.urls, ['https://www.iaai.com/VehicleDetail/41000002~US',
                                          'https://www.iaai.com/VehicleDetail/41000003~US'])

    def test_refusal_keeps_published_lots(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / 'usa'
            data = {'models': {}, 'models_at': '', 'listings': {}, 'pages': {}}
            job.run(FakeClient(self.answers()), data, NOW, folder)
            data['listings']['toyota|rav4']['at'] = '2026-11-01T00:00Z'
            report = job.run(FakeClient([], closed=('iaai.com',)), data, NOW, folder)
            self.assertEqual((report['stop'], report['shown']), ('HTTP_418', 1))

    def test_one_unreadable_listing_is_skipped_not_a_stop(self):
        """USA-LOTS-FIX-003: one odd model page no longer stops every run (it waits its next turn)."""
        with tempfile.TemporaryDirectory() as temp:
            blank = LISTING.replace('Primary Damage', 'Something')
            data = {'models': {'toyota|rav4': 'https://www.iaai.com/Vehiclelisting/TOYOTA/RAV4/'},
                    'models_at': '2026-11-27T00:00Z', 'models_rule': job.MODELS_RULE,
                    'listings': {'toyota|rav4': {'at': '2026-11-27T11:00Z', 'lots': [{'id': '1', 'damage': ''}]}},
                    'pages': {}}
            client = FakeClient([('Vehiclelisting', blank)])
            report = job.run(client, data, NOW, Path(temp))
            self.assertEqual((report['stop'], client.requests), ('', 1))
            self.assertEqual(data['listings'], {'toyota|rav4': {'at': '2026-11-27T12:00Z', 'lots': []}})
            again = FakeClient([])
            job.run(again, data, NOW, Path(temp))
            self.assertEqual(again.requests, 0)  # it waits LISTING_HOURS, it is not read again every hour

    def test_every_listing_unreadable_stops(self):
        with tempfile.TemporaryDirectory() as temp:
            blank = LISTING.replace('Primary Damage', 'Something')
            models = {'toyota|%s' % m: 'https://www.iaai.com/Vehiclelisting/TOYOTA/%s/' % m.upper()
                      for m in ('rav4', 'camry', 'corolla')}
            data = {'models': models, 'models_at': '2026-11-27T00:00Z', 'models_rule': job.MODELS_RULE,
                    'listings': {}, 'pages': {}}
            report = job.run(FakeClient([('Vehiclelisting', blank)]), data, NOW, Path(temp))
            self.assertEqual(report['stop'], 'LISTING_UNREADABLE')

    def test_listing_that_does_not_answer_waits_its_turn(self):
        """USA-MAX: a listing answering 404 (or timing out) is skipped until its next turn; the run goes on."""
        with tempfile.TemporaryDirectory() as temp:
            models = {'toyota|tundra': 'https://www.iaai.com/Vehiclelisting/TOYOTA/TUNDRA/',
                      'toyota|rav4': 'https://www.iaai.com/Vehiclelisting/TOYOTA/RAV4/'}
            data = {'models': models, 'models_at': '2026-11-27T00:00Z', 'models_rule': job.MODELS_RULE,
                    'listings': {}, 'pages': {}}
            report = job.run(FakeClient(self.answers()), data, NOW, Path(temp))  # TUNDRA: 404
            self.assertEqual((report['stop'], report['shown']), ('', 1))
            self.assertEqual(data['listings']['toyota|tundra'], {'at': '2026-11-27T12:00Z', 'lots': []})

    def test_sitemap_addresses_with_spaces(self):
        """USA-MAX (IAAI sitemap 19.12): 752 of 1625 addresses have spaces («TESLA/MODEL 3/»); they were dropped."""
        sitemap = ('<urlset><url><loc>https://www.iaai.com/Vehiclelisting/TESLA/MODEL 3/</loc></url>'
                   '<url><loc>https://www.iaai.com/Vehiclelisting/JEEP/GRAND CHEROKEE/</loc></url>'
                   '<url><loc>https://www.iaai.com/Vehiclelisting/MERCEDES-BENZ/EQS 450+/</loc></url>'
                   '<url><loc>https://www.iaai.com/Vehiclelisting/LAND ROVER/RANGE ROVER/</loc></url>'
                   '<url><loc>https://www.iaai.com/Vehiclelisting/CHRYSLER/TOWN &amp; COUNTRY/</loc></url>'
                   '<url><loc>https://www.iaai.com/Vehiclelisting/Mercedes-Benz//</loc></url></urlset>')
        found = job.model_urls(FakeClient([('sitemap_index', SITEMAP_INDEX), ('MakeModel1', sitemap)]))
        self.assertEqual(found, {
            'tesla|model 3': 'https://www.iaai.com/Vehiclelisting/TESLA/MODEL%203/',
            'jeep|grand cherokee': 'https://www.iaai.com/Vehiclelisting/JEEP/GRAND%20CHEROKEE/',
            'mercedes-benz|eqs 450 ': 'https://www.iaai.com/Vehiclelisting/MERCEDES-BENZ/EQS%20450+/',
            'land rover|range rover': 'https://www.iaai.com/Vehiclelisting/LAND%20ROVER/RANGE%20ROVER/'})
        self.assertTrue(all(' ' not in url for url in found.values()))
        self.assertEqual(job.names(found['land rover|range rover']), ('LAND ROVER', 'RANGE ROVER'))

    def test_models_of_an_older_list_are_looked_up_again(self):
        """USA-MAX: the models found the day before under the shorter list (models_at fresh) are looked up again at once,
        once; an unanswered sitemap keeps them and the run goes on."""
        with tempfile.TemporaryDirectory() as temp:
            old = {'models': {'toyota|camry': 'https://www.iaai.com/Vehiclelisting/TOYOTA/CAMRY/'},
                   'models_at': '2026-11-27T07:00Z', 'listings': {}, 'pages': {}}
            silent = dict(old, models=dict(old['models']))
            report = job.run(FakeClient([]), silent, NOW, Path(temp) / 'a')  # sitemap 404, CAMRY 404
            self.assertEqual((report['stop'], list(silent['models']), silent.get('models_rule')),
                             ('', ['toyota|camry'], None))
            client = FakeClient(self.answers())
            job.run(client, old, NOW, Path(temp) / 'b')
            self.assertEqual((list(old['models']), old['models_rule']), (['toyota|rav4'], job.MODELS_RULE))
            again = FakeClient(self.answers())
            job.run(again, old, NOW, Path(temp) / 'b')
            self.assertFalse(any('sitemap' in u for u in again.urls))

    def test_request_limit_keeps_the_lot_pages_read(self):
        """USA-LOTS-FIX-003: a run that hits its limit while reading lot pages keeps them (live 28.11: it lost them
        every hour, so no lot page was ever kept)."""
        with tempfile.TemporaryDirectory() as temp:
            data = {'models': {}, 'models_at': '', 'listings': {}, 'pages': {}}
            client = FakeClient(self.answers())
            client.limit = 5  # sitemap, make-model sitemap, listing, one lot page and its photo list
            original = client._get

            def capped(url, _original=original):
                if client.requests >= client.limit:
                    raise fetch.Closed('REQUEST_CAP')
                return _original(url)
            client.page = client.json = client.photo = capped
            report = job.run(client, data, NOW, Path(temp))
            self.assertEqual(report['stop'], 'REQUEST_CAP')
            self.assertIn('41000001', data['pages'])

    def test_runs_from_lot_page_when_listing_has_no_start_code(self):
        """Live 27.11: the listing shows no start code; «runs» comes from the lot page, photos only then."""
        with tempfile.TemporaryDirectory() as temp:
            listing = LISTING.replace('Start Code', 'Something Else')
            data = {'models': {}, 'models_at': '', 'listings': {}, 'pages': {}}
            answers = [(p, listing if p.startswith('Vehiclelisting') else a) for p, a in self.answers()]
            answers.insert(0, ('VehicleDetail/41000003', LOT.replace('Run &amp; Drive', 'Stationary')))
            client = FakeClient(answers)
            report = job.run(client, data, NOW, Path(temp))
            self.assertEqual(report['shown'], 1)
            self.assertFalse(data['pages']['41000003']['runs'])
            self.assertEqual(data['pages']['41000003']['photos'], [])
            self.assertEqual(sum('dimensions' in u for u in client.urls), 1)

    def test_one_unreadable_lot_page_is_skipped(self):
        with tempfile.TemporaryDirectory() as temp:
            data = {'models': {}, 'models_at': '', 'listings': {}, 'pages': {}}
            report = job.run(FakeClient(self.answers()), data, NOW, Path(temp))  # 41000003's page: 404
            self.assertEqual((report['shown'], report['stop']), (1, ''))

    def test_lot_page_without_auction_date_is_skipped_not_a_crash(self):
        """Live 28.11: a lot page with no auction date made every run fail (KeyError: auction_start)."""
        with tempfile.TemporaryDirectory() as temp:
            undated = LOT.replace('Auction Date and Time: Wed Dec 2, 9:30am (CST)', 'Auction Date and Time: TBA')
            answers = [('VehicleDetail/41000001', undated)] + self.answers()
            data = {'models': {}, 'models_at': '', 'listings': {}, 'pages': {}}
            report = job.run(FakeClient(answers), data, NOW, Path(temp))
            self.assertEqual((report['shown'], report['stop']), (0, ''))
            self.assertEqual(data['pages']['41000001']['auction_start'], '')

    def test_main_reports_an_error_and_keeps_state(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with unittest.mock.patch.object(job, 'DATA', root / 'data'), \
                    unittest.mock.patch.object(job, 'OUT', root / 'usa'), \
                    unittest.mock.patch.object(job, 'LOCK', root / '.lock'), \
                    unittest.mock.patch.object(job, 'run', side_effect=TypeError('boom')):
                self.assertEqual(job.main(NOW), 0)
            report = json.loads((root / 'data' / 'last_run.json').read_text())
            self.assertEqual(report['error'], 'TypeError: boom')
            self.assertTrue((root / 'data' / 'state.json').exists())

    def test_past_auction_dropped(self):
        with tempfile.TemporaryDirectory() as temp:
            data = {'models': {}, 'models_at': '', 'listings': {}, 'pages': {}}
            report = job.run(FakeClient(self.answers()), data, datetime(2026, 12, 3, tzinfo=timezone.utc), Path(temp))
            self.assertEqual(report['shown'], 0)

    def test_gentle_limits(self):
        """USA-MAX: 240 requests a run (4 s apart, ~16 min), 80 of them kept for photos, 15 listings a run, each again
        after 24 h; the client and its pause are unchanged."""
        self.assertEqual((job.REQUESTS, job.PHOTO_RESERVE, job.LISTINGS_PER_RUN, job.LISTING_HOURS),
                         (240, 80, 15, 24))
        self.assertEqual((fetch.PAUSE, fetch.UA), (4, 'UAArtAutopilot/1.0 (+https://uaart.com.ua)'))

    def test_client_cap_and_pause(self):
        pauses = []
        client = fetch.Client(1, sleep=pauses.append)
        client.requests = 1
        with self.assertRaises(fetch.Closed):
            client.get('https://www.iaai.com/')
        self.assertEqual(fetch.UA.split('/')[0], 'UAArtAutopilot')



class FeedSizeTests(unittest.TestCase):
    def test_feed_keeps_thirty(self):
        import tempfile
        from pathlib import Path
        lots = [{'id': str(41000000 + n), 'make': 'TOYOTA', 'model': 'CAMRY', 'year': 2020, 'damage': 'Front End',
                 'runs': True, 'auction_start': '2026-12-2%dT15:00Z' % (n % 9), 'photos': []} for n in range(45)]
        copies = {l['id']: ['%s-a.jpg' % l['id']] for l in lots}
        with tempfile.TemporaryDirectory() as d:
            shown = job.publish(lots, copies, job.datetime(2026, 12, 19, tzinfo=job.timezone.utc), Path(d))
            feed = json.loads((Path(d) / 'feed.json').read_text())
        self.assertEqual(shown, 45)
        self.assertEqual(len(feed['items']), job.FEED_SIZE)


class ConditionTests(unittest.TestCase):
    """USA-MAX: the condition fields and Imperva's refusal page."""
    PAGE = ('<div>Loss Type: Collision Primary Damage: Front End Secondary Damage: Left Side Title/Sale Doc: SALVAGE (Ohio) '
            'Start Code: Run &amp; Drive Key: Present Odometer: 61,384 mi (Not Actual) Airbags: Intact '
            'Fuel Type: Gasoline Auction Date and Time: Wed Dec 2, 9:30am (CST) Actual Cash Value: $9,900 USD</div>')

    def test_lot_page_condition(self):
        lot = pages.lot(self.PAGE, NOW)
        self.assertEqual((lot['loss_type'], lot['damage'], lot['secondary_damage'], lot['keys'], lot['airbags'],
                          lot['start_code'], lot['odometer_status'], lot['title_type'], lot['runs']),
                         ('Collision', 'Front End', 'Left Side', 'Present', 'Intact', 'Run & Drive', 'Not Actual',
                          'SALVAGE (Ohio)', True))

    def test_condition_in_lots_json(self):
        lot = dict(pages.lot(self.PAGE, NOW), id='41000009', make='TOYOTA', model='RAV4', year=2020)
        view = views.lot_view(lot, ['41000009-a.jpg'])
        for key in ('secondary_damage', 'airbags', 'keys', 'loss_type', 'start_code', 'odometer_status', 'title_type'):
            self.assertIn(key, view)
        self.assertEqual((view['airbags'], view['keys']), ('Intact', 'Present'))

    def test_key_label_starts_a_word_and_odometer_words(self):
        lot = pages.lot('<div>Hotkey: F1 Primary Damage: Hail Key: Missing Odometer: 1 mi (TMU)</div>', NOW)
        self.assertEqual((lot['keys'], lot['damage'], lot['odometer_status']), ('Missing', 'Hail', 'TMU'))
        self.assertEqual([pages.odometer_status(v) for v in ('48,000 mi (Actual)', '9 mi (Exempt)',
                                                            '2 mi (Exceeds Mechanical Limits)', '5 mi', '')],
                         ['Actual', 'Exempt', 'Exceeds Mechanical Limits', '', ''])

    def test_live_condition_values_cleaned(self):
        """USA-MAX R5 (live 21.12): stored lots carried the next heading and the start code's explanation."""
        lot = dict(pages.lot(self.PAGE, NOW), id='41000009', make='TOYOTA', model='RAV4', year=2020,
                   airbags='Intact Vehicle Description VIN', start_code='Run & Drive: Upon arrival at t')
        view = views.lot_view(lot, [])
        self.assertEqual((view['airbags'], view['start_code']), ('Intact', 'Run & Drive'))
        self.assertEqual([views.airbags(v) for v in ('Deployed Vehicle Description V', 'Intact', '', 'Deployed VIN')],
                         ['Deployed', 'Intact', '', 'Deployed'])

    def test_missing_condition_is_empty(self):
        lot = pages.lot(LOT, NOW)
        self.assertEqual((lot['airbags'], lot['keys'], lot['loss_type'], lot['odometer_status']), ('', '', '', 'Actual'))

    def test_page_read_before_fields_is_read_again(self):
        client = unittest.mock.Mock(requests=0)
        client.page.return_value = self.PAGE
        client.json.return_value = PHOTOS
        known = {'41000001': {'runs': True, 'auction_start': '2026-12-02T15:30Z'}}
        job.read_lots(client, [{'id': '41000001'}], known, NOW)
        self.assertEqual(known['41000001']['start_code'], 'Run & Drive')
        client.page.reset_mock()
        job.read_lots(client, [{'id': '41000001'}], known, NOW)
        client.page.assert_not_called()

    def test_imperva_page_stops_the_run(self):
        answer = unittest.mock.MagicMock()
        answer.__enter__.return_value.headers.get.return_value = 'text/html'
        answer.__enter__.return_value.read.return_value = b'<html><title>Pardon Our Interruption</title></html>'
        with unittest.mock.patch.object(fetch.urllib.request, 'urlopen', return_value=answer):
            with self.assertRaises(fetch.Closed) as stop:
                fetch.Client(5, sleep=lambda s: None).page('https://www.iaai.com/VehicleDetail/1~US')
        self.assertEqual(str(stop.exception), 'CHALLENGE')

if __name__ == '__main__':
    unittest.main()
