"""GE-UA-CRM-001: путь машины от заявки до «Закрыть маршрут», права клиента и менеджера, файлы, тексты Telegram."""
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest

sys.path.insert(0, str(Path(__file__).parent))
import ua_logistics as store  # noqa: E402

JPG = b'\xff\xd8\xff\xe0' + b'0' * 200
MP4 = b'\x00\x00\x00\x18ftypmp42' + b'0' * 200
VIN = ['JTDBR32E%09d' % n for n in range(1, 9)]
CLIENTS = {'c1': {'phone': 'c1', 'name': 'Иван', 'surname': 'Петренко'},
           'c2': {'phone': 'c2', 'name': 'Андрей', 'surname': 'Мельник'},
           'm1': {'phone': 'm1', 'name': 'Олег', 'surname': '', 'role': 'manager'}}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / 'l.db'
        store.DB = self.db

    def tearDown(self):
        self.tmp.cleanup()

    def order(self, phone='c1', n=0, dest='kyiv'):
        return store.create_order(phone, 'Иван Петренко', {'car': 'Toyota Camry 2021', 'vin': VIN[n], 'origin': 'Поти',
                                                           'dest': dest}, phone)

    def media(self, stage, order=None, container=None):
        for kind in ('photo', 'video'):
            store.add_media(stage, kind, '', 'f.' + kind, 10, '', 'm1', order_id=order, container_id=container)

    def accepted(self, n, phone='c1'):
        oid = self.order(phone, n)
        store.confirm_payment(oid, 'half', 'm1')
        self.media(1, order=oid)
        store.accept_car(oid, 'm1')
        return oid


class StoreTest(Base):
    def test_route_number_after_payment_in_payment_order(self):
        a, b = self.order(n=0), self.order(n=1)
        self.assertIsNone(store.order(a)['route_no'])
        store.confirm_payment(b, 'full', 'm1')
        store.confirm_payment(a, 'half', 'm1')
        self.assertEqual(store.route_label(store.order(b)['route_no']), 'UA-0001')
        self.assertEqual(store.route_label(store.order(a)['route_no']), 'UA-0002')

    def test_payment_has_time_and_halves(self):
        a = self.order()
        first = store.confirm_payment(a, 'half', 'm1')
        self.assertEqual(first['amount'], 850)
        self.assertRegex(first['at'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d')
        with self.assertRaises(store.Refused):
            store.confirm_payment(a, 'half', 'm1')
        self.assertEqual(store.confirm_payment(a, 'second', 'm1')['amount'], 850)
        with self.assertRaises(store.Refused):
            store.confirm_payment(a, 'second', 'm1')

    def test_bad_vin_and_twice(self):
        with self.assertRaises(store.Refused):
            store.create_order('c1', 'x', {'car': 'Car', 'vin': 'ABC', 'origin': 'Поти', 'dest': 'kyiv'}, 'c1')
        self.order(n=0)
        with self.assertRaises(store.Refused):
            self.order(n=0)

    def test_accept_needs_photo_and_video(self):
        a = self.order()
        store.confirm_payment(a, 'half', 'm1')
        store.add_media(1, 'photo', '', 'f', 1, '', 'm1', order_id=a)
        with self.assertRaises(store.Refused):
            store.accept_car(a, 'm1')
        store.add_media(1, 'video', '', 'v', 1, '', 'm1', order_id=a)
        store.accept_car(a, 'm1')

    def test_unpaid_car_cannot_be_accepted(self):
        a = self.order()
        self.media(1, order=a)
        with self.assertRaises(store.Refused):
            store.accept_car(a, 'm1')

    def test_container_only_in_queue_order_and_max_seats(self):
        ids = [self.accepted(n) for n in range(7)]
        with self.assertRaises(store.Refused):
            store.form_container([9999], 'm1')  # не из очереди
        with self.assertRaises(store.Refused):
            store.form_container(ids[:6], 'm1')  # больше 5
        number = store.form_container(ids[:5], 'm1')
        self.assertEqual(store.container_label(number), '№ 001')
        self.assertEqual([o['id'] for o in store.queue()], ids[5:])

    def test_full_route_to_close(self):
        a, b = self.accepted(0), self.accepted(1)
        cid = store.form_container([a, b], 'm1')
        with self.assertRaises(store.Refused):
            store.stage_done(cid, 3, 'm1')  # только следующий
        with self.assertRaises(store.Refused):
            store.stage_done(cid, 2, 'm1')  # нет обязательных фото и видео
        for stage in range(2, 9):
            if stage in store.MANDATORY:
                self.media(stage, container=cid)
            store.stage_done(cid, stage, 'm1')
        with self.assertRaises(store.Refused):
            store.close_route(cid, 'm1')  # машины ещё не готовы
        for oid in (a, b):
            with self.assertRaises(store.Refused):
                store.car_ready(oid, 'm1')
            self.media(9, order=oid)
            store.car_ready(oid, 'm1')
        store.close_route(cid, 'm1')
        stats = store.stats('2000-01-01', '2100-01-01')
        self.assertEqual((stats['total'], stats['closed'], stats['open'], stats['cars']), (1, 1, 0, 2))

    def test_gps_stage_without_photo(self):
        cid = store.form_container([self.accepted(0)], 'm1')
        store.stage_done(cid, 2, 'gps', via='gps')
        self.assertEqual(store.staff_view()['containers'][0]['stage'], 2)

    def test_gps_number_and_todo(self):
        cid = store.form_container([self.accepted(0)], 'm1')
        self.assertEqual(store.staff_view()['todo']['gps'], [cid])
        with self.assertRaises(store.Refused):
            store.attach_gps(cid, '<script>')
        store.attach_gps(cid, '357 210 058')
        self.assertEqual(store.staff_view()['todo']['gps'], [])

    def test_client_sees_only_own_and_no_staff_names(self):
        a = self.accepted(0, 'c1')
        self.accepted(1, 'c2')
        view = store.client_view('c1')
        self.assertEqual([c['id'] for c in view['cars']], [a])
        text = json.dumps(view)
        self.assertNotIn('"m1"', text)
        self.assertNotIn('confirmed_by', text)

    def test_media_visibility(self):
        a, b = self.accepted(0, 'c1'), self.accepted(1, 'c2')
        cid = store.form_container([a], 'm1')
        mine = store.media(store.add_media(1, 'photo', '', 'x', 1, '', 'm1', order_id=a))
        route = store.media(store.add_media(2, 'photo', '', 'y', 1, '', 'm1', container_id=cid))
        self.assertTrue(store.may_see_media('c1', mine))
        self.assertTrue(store.may_see_media('c1', route))
        self.assertFalse(store.may_see_media('c2', mine))
        self.assertFalse(store.may_see_media('c2', route))
        del b


class WebTest(Base):
    def setUp(self):
        super().setUp()
        self.who = 'c1'
        site = types.ModuleType('ua_auction_web')
        site._key = lambda path=None: b'k'
        site.current_client = lambda environ, key: CLIENTS.get(self.who)
        site.real_user = lambda environ, key: CLIENTS.get(self.who)
        sys.modules['ua_auction_web'] = site
        alerts = types.ModuleType('ua_lot_alerts')
        alerts.contact_of = lambda phone: {'chat_id': -100} if phone == 'c1' else None
        sys.modules['ua_lot_alerts'] = alerts
        import ua_logistics_web as web
        self.web = web
        web.MEDIA = Path(self.tmp.name) / 'media'
        self.sent = []
        web._bot = lambda method, fields, files=None, token=None: self.sent.append((method, fields, files)) or True
        self.app = web.LogisticsApp(lambda environ, start: [b'site'])

    def call(self, method, path, body=None, raw=None, origin='https://www.uaart.com.ua', query=''):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else b'')
        environ = {'PATH_INFO': '/api/logistics/' + path, 'REQUEST_METHOD': method, 'HTTP_ORIGIN': origin,
                   'CONTENT_TYPE': 'application/json' if raw is None else 'image/jpeg',
                   'CONTENT_LENGTH': str(len(data)), 'wsgi.input': io.BytesIO(data), 'QUERY_STRING': query}
        out = {}
        chunks = self.app(environ, lambda status, headers: out.update(status=status, headers=dict(headers)))
        payload = b''.join(chunks)
        try:
            return out['status'], json.loads(payload)
        except ValueError:
            return out['status'], payload

    def test_other_paths_go_to_site(self):
        environ = {'PATH_INFO': '/video/kabinet.html'}
        self.assertEqual(self.app(environ, None), [b'site'])

    def test_login_needed(self):
        self.who = None
        self.assertTrue(self.call('GET', 'my')[0].startswith('401'))

    def test_client_cannot_use_staff_actions(self):
        self.assertTrue(self.call('GET', 'board')[0].startswith('404'))
        self.assertTrue(self.call('POST', 'pay', {'id': 1, 'part': 'half'})[0].startswith('403'))
        self.assertTrue(self.call('POST', 'upload', raw=JPG, query='order=1&stage=1')[0].startswith('403'))

    def test_foreign_origin_refused(self):
        status, _ = self.call('POST', 'order', {'car': 'Car', 'vin': VIN[0], 'origin': 'Поти', 'dest': 'kyiv'},
                              origin='https://evil.example')
        self.assertTrue(status.startswith('403'))

    def test_whole_path_through_web_with_telegram_texts(self):
        status, body = self.call('POST', 'order', {'car': 'Toyota Camry 2021', 'vin': VIN[0], 'origin': 'Поти',
                                                   'dest': 'kyiv'})
        self.assertTrue(status.startswith('200'), body)
        oid = body['id']
        self.assertIn('Вітаємо, Иван!', self.sent[0][1]['text'])
        self.who = 'm1'
        self.assertTrue(self.call('POST', 'pay', {'id': oid, 'part': 'half'})[0].startswith('200'))
        self.assertIn('UA-0001', self.sent[-1][1]['text'])
        for raw in (JPG, MP4):
            status, body = self.call('POST', 'upload', raw=raw, query='order=%d&stage=1&label=спереди' % oid)
            self.assertTrue(status.startswith('200'), body)
        self.call('POST', 'accept', {'id': oid})
        methods = [s[0] for s in self.sent]
        self.assertIn('sendPhoto', methods)
        self.assertIn('sendVideo', methods)
        status, body = self.call('POST', 'form', {'ids': [oid]})
        cid = body['container']
        self.assertTrue(self.call('POST', 'gps', {'id': cid, 'number': '357 210 058'})[0].startswith('200'))
        for stage in range(2, 9):
            if stage in store.MANDATORY:
                for raw in (JPG, MP4):
                    self.call('POST', 'upload', raw=raw, query='container=%d&stage=%d' % (cid, stage))
            status, body = self.call('POST', 'stage', {'id': cid, 'stage': stage})
            self.assertTrue(status.startswith('200'), (stage, body))
        for raw in (JPG, MP4):
            self.call('POST', 'upload', raw=raw, query='order=%d&stage=9' % oid)
        self.assertTrue(self.call('POST', 'ready', {'id': oid})[0].startswith('200'))
        self.assertIn('готове до відправки в Київ', self.sent[-3][1]['text'] if self.sent[-1][0] != 'sendMessage'
                      else self.sent[-1][1]['text'])
        self.assertTrue(self.call('POST', 'close', {'id': cid})[0].startswith('200'))
        self.who = 'c1'
        status, view = self.call('GET', 'my')
        car = view['cars'][0]
        self.assertEqual((car['route'], car['stage'], car['paid']), ('UA-0001', 9, 850))
        self.assertTrue(view['feed'])
        texts = ' '.join(s[1].get('text', '') for s in self.sent)
        for word in ('Carix', 'CARIX', 'CarX'):
            self.assertNotIn(word, texts)
        self.assertNotIn('Carix', json.dumps(view, ensure_ascii=False))

    def test_media_only_for_owner_of_car(self):
        oid = self.order()
        self.who = 'm1'
        self.call('POST', 'pay', {'id': oid, 'part': 'half'})
        _, body = self.call('POST', 'upload', raw=JPG, query='order=%d&stage=1' % oid)
        self.who = 'c2'
        self.assertTrue(self.call('GET', 'media/%d' % body['id'])[0].startswith('404'))
        self.who = 'c1'
        status, payload = self.call('GET', 'media/%d' % body['id'])
        self.assertTrue(status.startswith('200'))
        self.assertEqual(payload, JPG)

    def test_rejects_non_media_files(self):
        oid = self.order()
        self.who = 'm1'
        self.call('POST', 'pay', {'id': oid, 'part': 'half'})
        status, _ = self.call('POST', 'upload', raw=b'<html>' + b'0' * 50, query='order=%d&stage=1' % oid)
        self.assertTrue(status.startswith('409'))
        self.assertEqual(list((Path(self.tmp.name) / 'media').glob('*')), [])

    def test_no_group_no_telegram(self):
        self.who = 'c2'
        self.call('POST', 'order', {'car': 'Kia K5', 'vin': VIN[3], 'origin': 'Батуми', 'dest': 'odesa'})
        self.assertEqual(self.sent, [])


class PagesTest(unittest.TestCase):
    HERE = Path(__file__).parent

    def test_no_trade_company_on_pages(self):  # владелец 14.12: торговую компанию клиентам не показывать
        for name in ('logistika.html', 'logistika_work.html'):
            text = (self.HERE / name).read_text(encoding='utf-8').lower()
            for word in ('carix', 'carx', 'карикс'):
                self.assertNotIn(word, text, name)

    def test_pages_use_only_logistics_api(self):
        for name in ('logistika.html', 'logistika_work.html'):
            text = (self.HERE / name).read_text(encoding='utf-8')
            self.assertIn('/api/logistics/', text)
            self.assertNotIn('http://', text)

    def test_work_page_is_built_from_mockup(self):
        proto = self.HERE.parent / 'ge_ua_route_001' / 'proto' / 'kabinet_vladelca.html'
        if not proto.exists():
            self.skipTest('mockup not in this checkout')
        import work_page
        built = work_page.PAGE % (work_page.css(), work_page.EXTRA, work_page.JS)
        self.assertEqual(built, (self.HERE / 'logistika_work.html').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
