"""CABINET-FIX-001 (картинка 1): «👥 Люди», вход от лица с журналом, подписи «👑 Владелец» / «Управляющий», Олег без
автоподбора, страница без «Робочий Telegram» и «Статистика». Только временные файлы и подставные телефоны."""
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'cabinet_mirror_001'), str(HERE.parent / 'autosearch_006'),
                str(HERE.parent / 'autosearch_004'), str(HERE.parent / 'auction_no_deposit_001')]

import cabinet_manager  # noqa: E402
import cabinet_mirror  # noqa: E402
import page_strip  # noqa: E402
import ua_auction_clients as store  # noqa: E402
import ua_cab_people as cab  # noqa: E402
import ua_client_future as future  # noqa: E402
import ua_lot_alerts as alerts  # noqa: E402
import ua_lot_alerts_web as web  # noqa: E402
import ua_site_login_note as note  # noqa: E402
import ua_site_managers as managers  # noqa: E402
import ua_site_roles as roles  # noqa: E402

CLIENT, OWNER, OLEG = '+380000000055', '+380000000088', '+380000000077'
cars = types.ModuleType('ua_auction_cars')
cars.purchased = lambda phone: []
stats = types.ModuleType('ua_auction_stats')
stats.of_client = lambda phone: []
sys.modules.update({'ua_auction_cars': cars, 'ua_auction_stats': stats})
import ua_auction_web as site  # noqa: E402

ORIGIN = 'https://www.uaart.com.ua'


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for target, name, value in ((future, 'DB', root / 'f.db'), (store, 'DB', root / 'c.db'),
                                    (alerts, 'DB', root / 'a.db'), (roles, 'FOLDER', root),
                                    (roles, 'ADMINS', root / 'admins.json'), (roles, 'OWNERS', root / 'owners.json'),
                                    (roles, 'TELEGRAM', root / 'tg.json'), (managers, 'DB', root / 'm.db'),
                                    (note, 'LOGINS', root / 'l.json'), (roles, 'ISSUED', root / 'i.json'),
                                    (cab, 'ACT_AS', root / 'as.json'), (site, 'KEY_FILE', root / 'session.key')):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        roles.ADMINS.write_text(json.dumps([OWNER, OLEG]))
        roles.OWNERS.write_text(json.dumps([OWNER]))
        store.create('Петренко', 'Іван', CLIENT, 'c@example.com', 'Київ', 1)
        managers.create('Боровинский', 'Артем', OWNER, 'm@example.com', 'Київ', 1)
        managers.create('Жук', 'Олег', OLEG, 'm@example.com', 'Київ', 1)
        self.owner = dict(managers.get(OWNER), role='manager')
        self.oleg = dict(managers.get(OLEG), role='manager')
        self.app = site.AuctionApp(lambda e, s: [])

    def call(self, action, body=None, cookies='', method='POST'):
        data = json.dumps(body or {}).encode()
        environ = {'PATH_INFO': '/api/auction/' + action, 'REQUEST_METHOD': method, 'HTTP_ORIGIN': ORIGIN,
                   'CONTENT_TYPE': 'application/json', 'CONTENT_LENGTH': str(len(data)), 'wsgi.input': io.BytesIO(data),
                   'HTTP_COOKIE': cookies, 'REMOTE_ADDR': '127.0.0.1'}
        return self.app.handle(action, environ)

    def login(self, phone):
        key = site._key()
        user = managers.get(phone) and dict(managers.get(phone), role='manager') or store.get(phone)
        return '%s=%s' % (site.COOKIE, site.sign(phone, site._fingerprint(user), 2e9, key))


class RolesTests(Base):
    def test_labels_owner_managing_user_and_manager(self):
        self.assertEqual(roles.label(OWNER), '👑 Владелец')
        self.assertEqual(roles.label(OLEG), 'Управляющий')
        self.assertEqual(roles.label('+380000000011'), 'Менеджер')

    def test_refresh_writes_owners_only_among_managing_users(self):
        roles.TELEGRAM.write_text(json.dumps({OWNER: 11, OLEG: 22, CLIENT: 33}))
        self.assertEqual(roles.refresh(full_ids=[11, 22], owner_ids=[11, 33]), 2)
        self.assertEqual(json.loads(roles.OWNERS.read_text()), [OWNER])

    def test_refresh_keeps_owners_when_crm_is_unreadable(self):
        roles.TELEGRAM.write_text(json.dumps({OWNER: 11}))
        with patch.object(roles, '_owner_ids', return_value=None):
            roles.refresh(full_ids=[11])
        self.assertEqual(json.loads(roles.OWNERS.read_text()), [OWNER])


class PeopleTests(Base):
    def test_staff_first_owner_then_managing_user_without_blocked(self):
        managers.create('UA ART', 'Александр', '+380000000066', 'm@example.com', 'Київ', 1)
        managers.set_blocked('+380000000066', True)
        self.assertEqual([(p['name'], p['role']) for p in cab.staff()],
                         [('Боровинский Артем', '👑 Владелец'), ('Жук Олег', 'Управляющий')])

    def test_clients_with_group_mark(self):
        self.assertEqual(cab.clients(), [{'phone': CLIENT, 'name': 'Петренко Іван', 'group': False, 'blocked': False}])

    def test_journal_newest_first(self):
        cab.record(self.owner, self.oleg)
        cab.record(self.oleg, self.owner)
        self.assertEqual([(x['by'], x['to']) for x in cab.journal()],
                         [('Жук Олег', 'Боровинский Артем'), ('Боровинский Артем', 'Жук Олег')])


class ActAsTests(Base):
    def test_owner_enters_client_then_back(self):
        me = self.login(OWNER)
        status, body, headers = self.call('as', {'phone': CLIENT}, me)
        self.assertEqual((status, body), ('200 OK', {'acting': 'Петренко Іван'}))
        as_cookie = headers[0][1].split(';')[0]
        status, body, _ = self.call('me', cookies=me + '; ' + as_cookie, method='GET')
        self.assertEqual(body['client']['phone'], CLIENT)
        self.assertEqual(body['client']['acting'], {'name': 'Петренко Іван', 'by': 'Боровинский Артем'})
        self.assertEqual(cab.journal()[0]['to'], 'Петренко Іван')
        status, body, headers = self.call('as/end', {}, me + '; ' + as_cookie)
        self.assertIn('Max-Age=0', headers[0][1])

    def test_oleg_may_enter_the_owner(self):
        me = self.login(OLEG)
        status, _, headers = self.call('as', {'phone': OWNER}, me)
        self.assertEqual(status, '200 OK')
        user = site.current_client({'HTTP_COOKIE': me + '; ' + headers[0][1].split(';')[0]}, site._key())
        self.assertEqual((user['phone'], user['acting_by']['phone']), (OWNER, OLEG))

    def test_a_client_or_plain_manager_may_not(self):
        managers.create('Іваненко', 'Петро', '+380000000044', 'm@example.com', 'Київ', 1)
        for phone in (CLIENT, '+380000000044'):
            status, body, _ = self.call('as', {'phone': OWNER}, self.login(phone))
            self.assertEqual((status, body), ('403 Forbidden', {'error': 'admin'}))

    def test_cookie_of_another_user_is_ignored(self):
        _, _, headers = self.call('as', {'phone': CLIENT}, self.login(OWNER))
        user = site.current_client({'HTTP_COOKIE': self.login(OLEG) + '; ' + headers[0][1].split(';')[0]}, site._key())
        self.assertEqual(user['phone'], OLEG)
        self.assertNotIn('acting_by', user)

    def test_unknown_person(self):
        status, body, _ = self.call('as', {'phone': '+380000000099'}, self.login(OWNER))
        self.assertEqual((status, body), ('404 Not Found', {'error': 'person'}))


class RightsTests(Base):
    def test_only_the_owner_gets_autosearch(self):
        status, body = web.handle('alerts', {}, self.owner)
        self.assertTrue(body['autosearch'])
        self.assertEqual(body['role'], '👑 Владелец')
        self.assertIn('options', body)
        status, body = web.handle('alerts', {}, self.oleg)
        self.assertFalse(body['autosearch'])
        self.assertNotIn('options', body)
        self.assertNotIn('requests', body)
        self.assertNotIn('stats', body)
        self.assertNotIn('work_tg', body)
        self.assertEqual([p['role'] for p in body['admin']['staff']], ['👑 Владелец', 'Управляющий'])

    def test_oleg_may_not_create_search_even_as_owner(self):
        for user in (self.oleg, dict(self.owner, acting_by=self.oleg)):
            for action in web.OWNER_ONLY:
                self.assertEqual(web.handle(action, {'name': 'X', 'phone': CLIENT}, user),
                                 ('403 Forbidden', {'error': 'owner'}))

    def test_owner_as_oleg_sees_olegs_cabinet(self):
        status, body = web.handle('alerts', {}, dict(self.oleg, acting_by=self.owner))
        self.assertFalse(body['autosearch'])

    def test_future_only_from_inside_a_client_cabinet(self):
        client = store.get(CLIENT)
        self.assertEqual(web.handle('alerts/future', {'future': {'title': 'Kia K5'}}, self.owner)[0], '403 Forbidden')
        self.assertEqual(web.handle('alerts/future', {'future': {'title': 'Kia K5'}}, client)[0], '403 Forbidden')
        status, body = web.handle('alerts/future', {'future': {'title': 'Kia K5'}}, dict(client, acting_by=self.oleg))
        self.assertEqual((status, body['future']), ('200 OK', {'title': 'Kia K5'}))


class PageTests(unittest.TestCase):
    def setUp(self):
        live = (HERE / 'fixtures' / 'kabinet.html').read_text(encoding='utf-8')
        self.page = cabinet_mirror.apply(cabinet_manager.cabinet(page_strip.strip(live)))

    def test_old_parts_are_gone(self):
        for old in ('ua-manager-v5', 'ua-cab-mirror-v1', 'mr-wtg', 'Робочий Telegram', 'mr-stats', '📊',
                    'Клієнт: оберіть', 'Як бачить клієнт', 'alerts/mirror', 'Олександр'):
            self.assertNotIn(old, self.page, old)

    def test_new_parts_once(self):
        for new in ('id="ua-manager-v6"', 'id="ua-manager-v6-js"', 'id="ua-cab-mirror-v2"', 'id="ua-cab-mirror-v2-js"',
                    'id="mr-nav"', 'data-panel="people"', 'data-panel="auto"', 'data-panel="clients"', '/api/auction/as"',
                    'window.uaCabShow='):
            self.assertEqual(self.page.count(new), 1, new)

    def test_rest_of_the_page_kept(self):
        live = (HERE / 'fixtures' / 'kabinet.html').read_text(encoding='utf-8')
        for kept in ('ua-cab-head', 'ua-cab-back', '<div id="cab-bids"></div>', 'cab-login'):
            self.assertEqual(self.page.count(kept), live.count(kept), kept)


if __name__ == '__main__':
    unittest.main()
