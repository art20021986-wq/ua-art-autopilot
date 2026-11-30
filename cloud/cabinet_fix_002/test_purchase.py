"""CABINET-FIX-001 этап 2 (картинки 2, 77, 78): группа автопокупки владельца, оценка по странам, Lotte в поиске, без себя
в «👥 Люди». Только временные файлы и подставные телефоны; Telegram не вызывается."""
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'cabinet_fix_001'), str(HERE.parent / 'cabinet_mirror_001'),
                str(HERE.parent / 'autosearch_006'), str(HERE.parent / 'autosearch_004'),
                str(HERE.parent / 'auction_no_deposit_001')]

import ua_auction_clients as store  # noqa: E402
import ua_cab_people as cab  # noqa: E402
import ua_client_future as future  # noqa: E402
import ua_lot_alerts as alerts  # noqa: E402
import ua_lot_alerts_telegram as text  # noqa: E402
import ua_lot_alerts_web as web  # noqa: E402
import ua_lot_sources as sources  # noqa: E402
import ua_site_login_note as note  # noqa: E402
import ua_site_managers as managers  # noqa: E402
import ua_site_roles as roles  # noqa: E402
import ua_tg_nick as nicks  # noqa: E402
import ua_work_tg as work  # noqa: E402

for name in ('ua_auction_cars', 'ua_auction_stats'):
    sys.modules.setdefault(name, types.ModuleType(name))

OWNER, OLEG, CLIENT = '+380000000088', '+380000000077', '+380000000055'
CAR = {'group': 'Автоподбор UA ART · Kia K5', 'nicks': ['@supplier_one', 'supplier_two', ''], 'maker': 'Kia',
       'auctions': ['korea', 'japan'], 'grades': {'korea': {'first': ['B', 'A'], 'second': ['A']}, 'japan': ['4.5']}}


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for target, name, value in ((future, 'DB', root / 'f.db'), (store, 'DB', root / 'c.db'),
                                    (alerts, 'DB', root / 'a.db'), (roles, 'FOLDER', root),
                                    (roles, 'ADMINS', root / 'ad.json'), (roles, 'OWNERS', root / 'ow.json'),
                                    (managers, 'DB', root / 'm.db'), (note, 'LOGINS', root / 'l.json'),
                                    (roles, 'ISSUED', root / 'i.json'), (cab, 'ACT_AS', root / 'as.json'),
                                    (nicks, 'check', lambda nick: {'exists': nick != '@nobody_here', 'name': nick}),
                                    (work, 'connected', lambda: False)):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        roles.ADMINS.write_text(json.dumps([OWNER, OLEG]))
        roles.OWNERS.write_text(json.dumps([OWNER]))
        managers.create('Боровинский', 'Артем', OWNER, 'o@example.com', 'Київ', 1)
        managers.create('Жук', 'Олег', OLEG, 'o@example.com', 'Київ', 1)
        self.owner = dict(managers.get(OWNER), role='manager')
        self.oleg = dict(managers.get(OLEG), role='manager')


class GradeTests(unittest.TestCase):
    def rule(self, grades, auctions=('korea', 'japan', 'usa')):
        return alerts.criteria({'maker': 'Kia', 'auctions': list(auctions), 'grades': grades})

    def lot(self, country, **extra):
        return dict({'country': country, 'maker': 'Kia', 'title': ''}, **extra)

    def test_korea_two_letters_and_k_car_digit(self):
        rule = self.rule({'korea': {'first': ['A'], 'second': ['A', 'B']}})
        self.assertEqual([alerts.matches(rule, self.lot('korea', score=s)) for s in ('AB', 'AC', 'CA', 'A3', '')],
                         [True, False, False, True, False])

    def test_japan_scores(self):
        rule = self.rule({'japan': ['4.5', 'R']})
        self.assertEqual([alerts.matches(rule, self.lot('japan', score=s)) for s in ('4.5', 'R', '4', '')],
                         [True, True, False, False])

    def test_usa_runs_and_damage(self):
        rule = self.rule({'usa': {'runs': True, 'damage': ['minor', 'hail']}})
        self.assertEqual([alerts.matches(rule, self.lot('usa', runs=r, damage=d)) for r, d in (
            (True, 'Normal Wear & Tear'), (True, 'Hail'), (True, 'Front End'), (False, 'Hail'))],
            [True, True, False, False])

    def test_no_choice_any_grade_and_old_requests(self):
        rule = self.rule({})
        self.assertEqual(rule['grades'], {})
        old = dict(rule)
        old.pop('grades')
        self.assertTrue(alerts.matches(old, self.lot('korea', score='FF')))

    def test_bad_grades_refused(self):
        for bad in ({'korea': {'first': ['Z']}}, {'japan': ['7']}, {'usa': {'damage': ['x']}}, {'china': []}, 'A'):
            with self.assertRaises(alerts.AlertError):
                self.rule(bad)

    def test_order_kept_and_text(self):
        rule = self.rule({'korea': {'first': ['B', 'A'], 'second': []}, 'japan': ['R', '6']})
        self.assertEqual(rule['grades'], {'korea': {'first': ['A', 'B'], 'second': []}, 'japan': ['6', 'R']})
        self.assertIn('оценка 🇰🇷 A,B/*', alerts.describe(rule))


class PurchaseTests(Base):
    def test_owner_makes_a_group_with_members_and_adds_cars_without_limit(self):
        status, body = web.handle('alerts/buy', CAR, self.owner)
        self.assertEqual(status, '200 OK')
        self.assertIn('startgroup=', body['link']['url'])
        group = body['groups'][0]
        self.assertEqual((group['title'], group['members']), (CAR['group'], ['@supplier_one', '@supplier_two']))
        for i in range(alerts.MAX_REQUESTS + 1):
            status, body = web.handle('alerts/add', {'contact_id': group['id'], 'maker': 'Hyundai', 'auctions': ['korea']},
                                      self.owner)
            self.assertEqual(status, '200 OK')
        self.assertEqual(len(body['groups'][0]['cars']), alerts.MAX_REQUESTS + 2)
        self.assertEqual(body['clients'], [])  # a purchase group is not a client

    def test_oleg_alone_refused_as_owner_allowed(self):
        self.assertEqual(web.handle('alerts/buy', CAR, self.oleg), ('403 Forbidden', {'error': 'owner'}))
        self.assertEqual(web.handle('alerts/buy', CAR, dict(self.owner, acting_by=self.oleg))[0], '200 OK')
        self.assertFalse(web.handle('alerts', {}, dict(self.oleg, acting_by=self.owner))[1]['autosearch'])

    def test_unknown_nick_and_too_many(self):
        status, body = web.handle('alerts/buy', dict(CAR, nicks=['@nobody_here']), self.owner)
        self.assertEqual((status, body), ('400 Bad Request', {'error': 'nick_missing', 'nicks': ['@nobody_here']}))
        status, body = web.handle('alerts/buy', dict(CAR, nicks=['@abcde%d' % i for i in range(6)]), self.owner)
        self.assertEqual((status, body), ('400 Bad Request', {'error': 'members'}))

    def test_group_title_needed(self):
        self.assertEqual(web.handle('alerts/buy', dict(CAR, group=' '), self.owner), ('400 Bad Request', {'error': 'name'}))

    def test_client_limit_still_holds(self):
        client, _ = alerts.add_client(OWNER, 'Іван', CLIENT, '', {'maker': 'Kia', 'auctions': ['korea']})
        for _ in range(alerts.MAX_REQUESTS - 1):
            alerts.add_request(OWNER, client, {'maker': 'Kia', 'auctions': ['korea']})
        with self.assertRaisesRegex(alerts.AlertError, 'limit'):
            alerts.add_request(OWNER, client, {'maker': 'Kia', 'auctions': ['korea']})

    def test_bot_texts_for_the_purchase_group(self):
        rule = alerts.criteria({'maker': 'Kia', 'auctions': ['korea']})
        message = text.welcome(CAR['group'], rule, True, purchase=True)
        self.assertIn('UA ART company', message)
        self.assertNotIn('Здравствуйте', message)
        self.assertTrue(alerts.is_purchase({'phone': None, 'nick': None}))
        self.assertFalse(alerts.is_purchase({'phone': CLIENT, 'nick': None}))


class PeopleTests(Base):
    def test_nobody_sees_himself_and_staff_are_not_clients(self):
        store.create('Боровинский', 'Артем', OWNER, 'c@example.com', 'Київ', 1)
        store.create('Петренко', 'Іван', CLIENT, 'c@example.com', 'Київ', 1)
        admin = web.handle('alerts', {}, self.owner)[1]['admin']
        self.assertEqual([p['name'] for p in admin['staff']], ['Жук Олег'])
        self.assertEqual([p['name'] for p in admin['people']], ['Петренко Іван'])
        admin = web.handle('alerts', {}, self.oleg)[1]['admin']
        self.assertEqual([p['name'] for p in admin['staff']], ['Боровинский Артем'])


class SourceTests(unittest.TestCase):
    def test_lotte_is_korea_with_house_and_score(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, item in (('korea', {'id': 1, 'maker': 'Kia', 'score': 'AB', 'house': 'Kolon Auto Auction'}),
                               ('lotte', {'id': 7100, 'maker': 'Kia', 'score': 'AC'}),
                               ('usa', {'id': 9, 'maker': 'Kia', 'runs': True, 'damage': 'Hail'})):
                (root / name).mkdir()
                (root / name / 'lots.json').write_text(json.dumps({'lots': [item]}))
            found = {item['id']: item for item in sources.lots(root=root)}
        self.assertEqual((found['7100']['country'], found['7100']['house'], found['7100']['score']),
                         ('korea', 'Lotte Auto Auction', 'AC'))
        self.assertTrue(found['7100']['url'].endswith('/video/korea.html#lot-7100'))
        self.assertEqual((found['9']['runs'], found['9']['damage']), (True, 'Hail'))


if __name__ == '__main__':
    unittest.main()
