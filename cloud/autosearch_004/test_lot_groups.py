"""AUTOSEARCH-004: one cabinet for all site managers, a client and the first request in one step, auctions of Korea,
Japan and the USA, the client's Telegram group linked by a one-time startgroup code, branded once, the greeting pinned
first and each car once.

Telegram is a stand-in; every record goes to temporary databases and lot folders.
"""
import asyncio
import datetime
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'auction_no_deposit_001')]


class Stop(Exception):
    """telegram.ext.ApplicationHandlerStop"""


class TelegramError(Exception):
    pass


class BadRequest(TelegramError):
    pass


class Forbidden(TelegramError):
    pass


class ChatMigrated(TelegramError):
    def __init__(self, new_chat_id):
        super().__init__('migrated')
        self.new_chat_id = new_chat_id


telegram = types.ModuleType('telegram')
telegram.InlineKeyboardButton = lambda text, callback_data=None, url=None: (text, url or callback_data)
telegram.InlineKeyboardMarkup = lambda rows: rows
telegram_ext = types.ModuleType('telegram.ext')
telegram_ext.ApplicationHandlerStop = Stop
telegram_error = types.ModuleType('telegram.error')
for error in (TelegramError, BadRequest, Forbidden, ChatMigrated):
    setattr(telegram_error, error.__name__, error)
sys.modules.update({'telegram': telegram, 'telegram.ext': telegram_ext, 'telegram.error': telegram_error})

import cabinet_manager  # noqa: E402
import ua_lot_alerts as alerts  # noqa: E402
import ua_lot_alerts_bot as bot  # noqa: E402
import ua_lot_alerts_telegram as tg  # noqa: E402
import ua_lot_alerts_web as web  # noqa: E402
import ua_lot_sources as sources  # noqa: E402
import ua_lot_ai as ai  # noqa: E402
import ua_tg_nick as nicks  # noqa: E402

FIX = HERE / 'fixtures'

OWNER, OLEG = '+380990000011', '+380990000022'
RULE = {'maker': 'Kia', 'title': 'Kia K5', 'year_from': '2020', 'km_max': '100000', 'usd_max': '15000',
        'auctions': ['korea', 'usa']}


def korea(i, **extra):
    value = {'id': 'k%d' % i, 'title': 'Kia K5', 'maker': 'Kia', 'year': 2021, 'mileage_km': 54000, 'fuel': 'gasoline',
             'color': 'white', 'transmission': 'AT', 'house': 'AutoPlus', 'auction_start': '2026/12/03 12:00',
             'start_usd': 14200, 'photos': ['/video/korea/lots/k%d.jpg' % i]}
    value.update(extra)
    return value


def usa(i, **extra):
    value = {'id': '4100%d' % i, 'title': 'Kia K5', 'maker': 'Kia', 'year': 2022, 'mileage_km': 31000,
             'fuel': 'Gasoline', 'auction': 'IAAI', 'auction_start': '2026-12-05T15:30Z', 'start_usd': 0,
             'photos': ['/video/usa/lots/u%d.jpg' % i]}
    value.update(extra)
    return value


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.db = self.root / 'alerts.db'
        self.video = self.root / 'video'
        for name, value in (('DB', self.db),):
            patcher = patch.object(alerts, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch.object(sources, 'VIDEO', self.video)
        patcher.start()
        self.addCleanup(patcher.stop)
        sources._cache.clear()

    def lots(self, country, items):
        path = self.video / country / 'lots.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({'generated_at': 'x', 'lots': items}))
        sources._cache.clear()


class SourcesTests(Base):
    def test_three_countries_in_one_shape(self):
        self.lots('korea', [korea(1)])
        self.lots('usa', [usa(1, fuel='Flexible Fuel'), usa(2, fuel='Hybrid Engine', auction_start='2026-12-01T10:00Z')])
        found = sources.lots()
        self.assertEqual([lot['key'] for lot in found], ['usa:41002', 'korea:k1', 'usa:41001'])
        first = found[1]
        self.assertEqual((first['country'], first['day'], first['fuel']), ('korea', '2026-12-03', 'gasoline'))
        self.assertEqual(first['url'], 'https://www.uaart.com.ua/video/korea.html#lot-k1')
        self.assertEqual(first['photo'], 'https://www.uaart.com.ua/video/korea/lots/k1.jpg')
        self.assertEqual((found[0]['fuel'], found[2]['fuel']), ('hybrid', 'gasoline'))
        self.assertEqual(found[2]['url'], 'https://www.uaart.com.ua/video/usa.html#lot-41001')
        self.assertEqual(sources.lots(('japan',)), [])  # no Japan file: nothing, no error


class RecordsTests(Base):
    def test_client_and_request_in_one_step(self):
        client, request = alerts.add_client(OWNER, 'Иван', '', '@ivan_k5', RULE)
        self.assertEqual((alerts.contact(client)['nick'], alerts.contact(client)['phone']), ('@ivan_k5', None))
        self.assertEqual(alerts.requests()[0]['criteria']['auctions'], ['korea', 'usa'])
        with self.assertRaisesRegex(alerts.AlertError, 'client_exists'):
            alerts.add_client(OLEG, 'Иван 2', '', 'ivan_k5', RULE)  # one base for all managers
        self.assertEqual(alerts.add_request(OLEG, client, dict(RULE, auctions=['japan'])), request + 1)
        self.assertEqual(alerts.add_client(OLEG, 'Петро', '+380 99 123 45 67', '@petro_ua', RULE)[0], client + 1)
        self.assertEqual((alerts.contact(client + 1)['phone'], alerts.contact(client + 1)['nick']),
                         ('+380991234567', '@petro_ua'))
        with self.assertRaisesRegex(alerts.AlertError, 'client_exists'):
            alerts.add_client(OLEG, 'Петро 2', '+380991234567', '', RULE)

    def test_bad_input(self):
        for data, code in ((dict(RULE, auctions=[]), 'auctions'), (dict(RULE, auctions=['china']), 'auctions'),
                           (dict(RULE, maker='', title=''), 'maker')):
            with self.assertRaisesRegex(alerts.AlertError, code):
                alerts.add_client(OWNER, 'Иван', '', '@ivan_k5', data)
        for phone, nick, code in (('', '@ab', 'nick'), ('12', '', 'phone'), ('', '', 'contact')):
            with self.assertRaisesRegex(alerts.AlertError, code):
                alerts.add_client(OWNER, 'Иван', phone, nick, RULE)
        self.assertEqual(alerts.contacts(), [])

    def test_matching_respects_auctions(self):
        rule = alerts.criteria(RULE)
        self.lots('korea', [korea(1), korea(2, year=2018), korea(3, start_usd=16000)])
        self.lots('japan', [dict(korea(9), id='j9')])
        self.lots('usa', [usa(1)])
        self.assertEqual([lot['key'] for lot in sources.lots() if alerts.matches(rule, lot)], ['korea:k1', 'usa:41001'])

    def test_group_code_once_and_in_time(self):
        client, _ = alerts.add_client(OWNER, 'Иван', '', '@ivan_k5', RULE)
        code = alerts.link_code(client)
        self.assertRegex(code, r'^[A-Za-z0-9_-]{16}$')
        self.assertEqual(alerts.link_group(code, -100, 'Группа')['chat_id'], -100)
        self.assertIsNone(alerts.link_group(code, -200, 'Другая'))  # used
        late = alerts.link_code(client)
        with sqlite3.connect(str(self.db)) as db:
            db.execute("UPDATE contacts SET code_until = '2000-01-01T00:00:00+00:00'")
        self.assertIsNone(alerts.link_group(late, -300, 'x'))  # expired
        alerts.move_group(-100, -1001)
        self.assertEqual(alerts.linked()[0]['chat_id'], -1001)
        self.assertEqual(alerts.unlink_group(-1001), 1)
        self.assertEqual(alerts.linked(), [])

    def test_schema_4_drops_old_clients_keeps_views(self):
        with sqlite3.connect(str(self.db)) as db:
            db.executescript("CREATE TABLE contacts (id, manager_phone, name, phone, created_at);"
                             "INSERT INTO contacts VALUES (1, 'm', 'old', '+1', 'x');"
                             "CREATE TABLE requests (id); CREATE TABLE posted (request_id);"
                             "CREATE TABLE views (phone TEXT NOT NULL, lot_id TEXT NOT NULL, title TEXT NOT NULL,"
                             " count INTEGER NOT NULL, last_at TEXT NOT NULL, PRIMARY KEY (phone, lot_id));"
                             "INSERT INTO views VALUES ('+380', 'k1', 'Kia', 2, 'x'); PRAGMA user_version = 3;")
        self.assertEqual(alerts.contacts(), [])
        self.assertEqual(alerts.views('+380')[0]['count'], 2)
        with sqlite3.connect(str(self.db)) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 4)


class WebTests(Base):
    def user(self, phone, name):
        return {'phone': phone, 'surname': 'S', 'name': name, 'role': 'manager'}

    def setUp(self):
        super().setUp()
        managers = types.ModuleType('ua_site_managers')
        managers.all_managers = lambda: [{'phone': OWNER, 'name': 'Артём'}, {'phone': OLEG, 'name': 'Олег'}]
        patcher = patch.dict(sys.modules, {'ua_site_managers': managers})
        patcher.start()
        self.addCleanup(patcher.stop)
        pages = {'@ivan_k5': (FIX / 'tme_exists.html').read_text()}
        patcher = patch.object(nicks, '_fetch', lambda nick: pages.get(nick, (FIX / 'tme_free.html').read_text()))
        patcher.start()
        self.addCleanup(patcher.stop)
        nicks._cache.clear()
        self.lots('korea', [korea(1)])

    def test_both_managers_see_one_base(self):
        status, body = web.handle('alerts/client', dict(RULE, name='Иван', nick='@ivan_k5'), self.user(OWNER, 'Артём'))
        self.assertEqual(status, '200 OK')
        self.assertRegex(body['link']['url'], r'^https://t\.me/UA_artcompany_LLC_bot\?startgroup=[A-Za-z0-9_-]{16}'
                                              r'&admin=change_info\+pin_messages\+invite_users$')
        status, seen = web.handle('alerts', {}, self.user(OLEG, 'Олег'))
        self.assertEqual(status, '200 OK')
        self.assertEqual([(c['name'], c['added_by'], c['group']) for c in seen['clients']], [('Иван', 'Артём', '')])
        self.assertEqual(seen['options']['auctions'], ['korea'])
        self.assertEqual(seen['stats'], {'clients': 1, 'with_group': 0, 'requests': 1, 'idle': 0, 'top': ['Kia K5', 1],
                                         'sent': 0, 'sent_week': 0, 'likes': 0, 'likes_week': 0, 'questions': 0, 'open': 0})
        self.assertEqual((seen['clients'][0]['nick'], seen['clients'][0]['sent'], seen['clients'][0]['last']),
                         ('@ivan_k5', 0, ''))
        status, body = web.handle('alerts/add', dict(RULE, contact_id=body['link']['id']), self.user(OLEG, 'Олег'))
        self.assertEqual(len(body['requests']), 2)
        status, body = web.handle('alerts/delete', {'id': body['requests'][0]['id']}, self.user(OLEG, 'Олег'))
        self.assertEqual(len(body['requests']), 1)
        status, body = web.handle('alerts/group', {'id': body['clients'][0]['id']}, self.user(OLEG, 'Олег'))
        self.assertIn('startgroup=', body['link']['url'])

    def test_nick_must_exist_and_ai_fills_the_form(self):
        owner = self.user(OWNER, 'Артём')
        self.assertEqual(web.handle('alerts/check', {'nick': 'ivan_k5'}, owner),
                         ('200 OK', {'nick': '@ivan_k5', 'exists': True, 'name': 'BotFather'}))
        self.assertFalse(web.handle('alerts/check', {'nick': '@nobody_here'}, owner)[1]['exists'])
        self.assertEqual(web.handle('alerts/client', dict(RULE, name='Х', nick='@nobody_here'), owner),
                         ('400 Bad Request', {'error': 'nick_missing'}))
        self.assertEqual(web.handle('alerts/client', dict(RULE, name='Т', phone='+380991112233'), owner)[0], '200 OK')
        self.assertEqual(web.handle('alerts/ai', {'text': 'кроссовер'}, owner), ('400 Bad Request', {'error': 'ai_key'}))
        key = self.root / 'key.txt'
        key.write_text('sk-ant-test')
        answer = {'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': json.dumps(
            {'maker': 'Kia', 'title': 'Kia K5', 'year_from': 2020, 'year_to': 0, 'km_max': 90000, 'usd_max': 15000,
             'fuel': 'gasoline', 'color': 'pink', 'note': 'Седан'})}]}
        sent = []
        with patch.object(ai, 'KEY', key), patch.object(ai, '_call', lambda body: sent.append(body) or answer):
            status, body = web.handle('alerts/ai', {'text': 'седан киа', 'photo': 'data:image/jpeg;base64,'
                                                    + __import__('base64').b64encode(b'\xff\xd8\xff').decode()}, owner)
        self.assertEqual(status, '200 OK')
        self.assertEqual(body['suggest'], {'maker': 'Kia', 'title': 'Kia K5', 'year_from': 2020, 'year_to': 0,
                                           'km_max': 90000, 'usd_max': 15000, 'fuel': 'gasoline', 'color': '',
                                           'note': 'Седан'})
        request = sent[0]
        self.assertEqual((request['model'], request['output_config']['format']['type']), ('claude-opus-5-5', 'json_schema'))
        self.assertEqual(request['messages'][0]['content'][0]['type'], 'image')
        self.assertIn('Kia: Kia K5', request['system'])

    def test_client_login_and_errors(self):
        self.assertEqual(web.handle('alerts', {}, {'phone': '+380', 'role': 'client'})[0], '403 Forbidden')
        self.assertEqual(web.handle('alerts/client', dict(RULE, name='Иван', nick='@x'), self.user(OWNER, 'А')),
                         ('400 Bad Request', {'error': 'nick'}))
        self.assertEqual(web.handle('alerts/group', {'id': 99}, self.user(OWNER, 'А')),
                         ('400 Bad Request', {'error': 'client'}))


class FakeBot:
    def __init__(self, fail=None):
        self.calls, self.fail = [], fail or {}

    def _do(self, method, *args, **kwargs):
        self.calls.append((method, args, kwargs))
        if method in self.fail:
            raise self.fail.pop(method)
        return types.SimpleNamespace(message_id=len(self.calls), invite_link='https://t.me/+Inv1234567')

    def __getattr__(self, name):
        async def call(*args, **kwargs):
            return self._do(name, *args, **kwargs)
        return call


def run(coroutine):
    return asyncio.run(coroutine)


async def no_sleep(seconds):
    return None


class BotTests(Base):
    def setUp(self):
        super().setUp()
        self.client, _ = alerts.add_client(OWNER, 'Иван', '', '@ivan_k5', RULE)
        alerts.link_group(alerts.link_code(self.client), -100, 'новая группа')
        self.lots('korea', [korea(i) for i in range(1, 13)])
        self.lots('usa', [usa(1)])

    def names(self, fake):
        return [name for name, _, _ in fake.calls]

    def test_greeting_pinned_then_each_car_once(self):
        fake = FakeBot()
        sent = run(bot.deliver(fake, alerts.contact(self.client), sources.lots(), sleep=no_sleep))
        self.assertEqual(self.names(fake)[:3], ['send_message', 'pin_chat_message', 'send_message'])
        welcome = fake.calls[0][1][1]
        self.assertIn('Здравствуйте, Иван!', welcome)
        self.assertIn('Корея · США', welcome)
        self.assertIn('команда UA ART company', welcome)
        self.assertIn('13 подходящих авто', fake.calls[2][1][1])
        self.assertEqual(self.names(fake).count('send_photo'), bot.SHOWN)
        self.assertEqual(sent, 1 + bot.SHOWN)
        photo = next(c for c in fake.calls if c[0] == 'send_photo')
        self.assertEqual(photo[1][1], 'https://www.uaart.com.ua/video/korea/lots/k1.jpg')
        self.assertEqual(photo[2]['reply_markup'][0][0], ('🔎 Подробнее на сайте',
                                                         'https://www.uaart.com.ua/video/korea.html#lot-k1'))
        again = FakeBot()
        run(bot.deliver(again, alerts.contact(self.client), sources.lots(), sleep=no_sleep))
        self.assertEqual(self.names(again), ['send_photo'] * 3)  # the rest, no greeting
        last = FakeBot()
        self.assertEqual(run(bot.deliver(last, alerts.contact(self.client), sources.lots(), sleep=no_sleep)), 0)

    def test_second_request_short_greeting_not_pinned(self):
        run(bot.deliver(FakeBot(), alerts.contact(self.client), [], sleep=no_sleep))
        alerts.add_request(OLEG, self.client, dict(RULE, title='', maker='Kia', auctions=['japan']))
        fake = FakeBot()
        run(bot.deliver(fake, alerts.contact(self.client), [], sleep=no_sleep))
        self.assertEqual(self.names(fake), ['send_message'])
        self.assertIn('добавили ещё один запрос', fake.calls[0][1][1])

    def test_photo_failure_sends_text(self):
        fake = FakeBot(fail={'send_photo': BadRequest('wrong file')})
        run(bot.deliver(fake, alerts.contact(self.client), sources.lots()[:1], sleep=no_sleep))
        self.assertIn(('send_message'), self.names(fake)[3:])

    def test_moved_and_removed_groups(self):
        run(bot._deliver_safe(FakeBot(fail={'send_message': ChatMigrated(-100777)}), alerts.contact(self.client), []))
        self.assertEqual(alerts.contact(self.client)['chat_id'], -100777)
        run(bot._deliver_safe(FakeBot(fail={'send_message': Forbidden('kicked')}), alerts.contact(self.client), []))
        self.assertIsNone(alerts.contact(self.client)['chat_id'])

    def test_brand_sets_title_photo_link_and_survives_no_rights(self):
        fake = FakeBot(fail={'set_chat_photo': TelegramError('not enough rights')})
        import group_photo
        photo = self.root / 'ua_lot_alerts_photo.jpg'
        photo.write_bytes(group_photo.PHOTO)
        with patch.object(bot, 'PHOTO', photo):
            run(bot.brand(fake, alerts.contact(self.client)))
        self.assertEqual(self.names(fake), ['set_chat_title', 'set_chat_photo', 'set_chat_description',
                                            'create_chat_invite_link'])
        self.assertEqual(fake.calls[0][1][1], 'Автоподбор авто · UA ART · Иван')
        client = alerts.contact(self.client)
        self.assertEqual((client['chat_title'], client['invite_link']),
                         ('Автоподбор авто · UA ART · Иван', 'https://t.me/+Inv1234567'))

    def test_start_link_bad_code(self):
        update = types.SimpleNamespace(effective_chat=types.SimpleNamespace(id=-5, title='g'),
                                       effective_message=types.SimpleNamespace(reply_text=None))
        replies = []

        async def reply(textual):
            replies.append(textual)
        update.effective_message.reply_text = reply
        context = types.SimpleNamespace(args=['A' * 16], bot=FakeBot())
        with self.assertRaises(Stop):
            run(bot.start_link(update, context))
        self.assertIn('устарела', replies[0])

    def test_like_once_and_quiet_night(self):
        run(bot.deliver(FakeBot(), alerts.contact(self.client), sources.lots()[:1], sleep=no_sleep))
        request = alerts.requests()[0]['id']
        replies, answers = [], []

        async def reply(textual, **kwargs):
            replies.append(textual)

        async def answer(textual=None, **kwargs):
            answers.append(textual)
        markup = tg.buttons(sources.lots()[0], request)
        data = markup[1][0][2]
        self.assertEqual(data, 'la:like:%d:korea:k1' % request)
        query = types.SimpleNamespace(data=data, answer=answer, from_user=types.SimpleNamespace(first_name='Иван'),
                                      message=types.SimpleNamespace(caption='🚗 Kia K5 2021\n🇰🇷 Корея', text=None,
                                                                    reply_text=reply))
        update = types.SimpleNamespace(callback_query=query)
        for _ in range(2):
            with self.assertRaises(Stop):
                run(bot.like(update, None))
        self.assertEqual(answers, ['Спасибо! Менеджер увидит', 'Уже отмечено'])
        self.assertEqual(replies, ['👍 Иван: интересно — Kia K5 2021. Менеджер свяжется с вами здесь.'])
        self.assertEqual(alerts.likes(), {request: ['Kia K5 2021']})
        import re
        self.assertTrue(re.match(r'^la:like:\d+:[a-z]+:[\w-]+$', data))
        night = datetime.datetime(2026, 12, 1, 21, 30, tzinfo=datetime.timezone.utc)  # 23:30 в Киеве
        day = datetime.datetime(2026, 12, 1, 7, 0, tzinfo=datetime.timezone.utc)  # 09:00 в Киеве
        self.assertTrue(tg.quiet(night))
        self.assertFalse(tg.quiet(day))
        fake = FakeBot()
        self.assertEqual(run(bot.check(fake, now=night)), 0)
        self.assertEqual(fake.calls, [])

    def test_questions_answers_and_stats(self):
        run(bot.deliver(FakeBot(), alerts.contact(self.client), sources.lots()[:2], sleep=no_sleep))
        alerts.ask(-100, 501)  # the client asks
        alerts.answer(-100, 501)  # his own next message is no answer
        self.assertEqual(alerts.cabinet_stats()['open'], 1)
        self.assertEqual(alerts.answer(-100, 777), 1)  # the manager writes
        alerts.ask(-999, 1)  # a group that is not linked: nothing
        request = alerts.requests()[0]['id']
        alerts.record_like(request, 'korea:k1', 'Kia K5 2021')
        stats = alerts.cabinet_stats()
        mine = stats['clients'][self.client]
        self.assertEqual((mine['sent'], mine['likes'], mine['questions'], mine['open']), (2, 1, 1, 0))
        self.assertTrue(mine['last'])
        self.assertEqual((stats['sent'], stats['sent_week'], stats['likes'], stats['questions'], stats['open']),
                         (2, 2, 1, 1, 0))
        with sqlite3.connect(str(self.db)) as db:
            db.execute("UPDATE requests SET created_at = '2000-01-01T00:00:00+00:00'")
        alerts.add_request(OLEG, self.client, dict(RULE, auctions=['japan']))
        with sqlite3.connect(str(self.db)) as db:
            db.execute("UPDATE requests SET created_at = '2000-01-01T00:00:00+00:00'")
        self.assertEqual(alerts.cabinet_stats()['idle_requests'], [request + 1])  # the first one has cars

    def test_review_every_15_cars_or_monthly_with_3_cars_until_clicked(self):
        import datetime as dt
        now = dt.datetime.now(dt.timezone.utc)
        self.assertIsNone(alerts.review_due(self.client))  # nothing sent yet
        request = alerts.requests()[0]['id']
        alerts.record_posted(request, ['korea:a', 'korea:b'])
        self.assertIsNone(alerts.review_due(self.client, now + dt.timedelta(days=40)))  # a month, only 2 cars
        alerts.record_posted(request, ['korea:k%d' % i for i in range(12)])
        self.assertIsNone(alerts.review_due(self.client, now + dt.timedelta(days=29)))  # 14 cars, under a month
        self.assertEqual(alerts.review_due(self.client, now + dt.timedelta(days=30)), 14)  # a month, ≥3 cars
        alerts.record_posted(request, ['korea:k14'])
        self.assertEqual(alerts.review_due(self.client), 15)  # 15 cars, today
        fake = FakeBot()
        run(bot.deliver(fake, alerts.contact(self.client), [], sleep=no_sleep))
        review = fake.calls[-1]
        self.assertEqual(review[0], 'send_message')
        self.assertIn('Мы уже подобрали для вас 15 автомобилей', review[1][1])
        button = review[2]['reply_markup'][0][0]
        self.assertEqual(button[0], '⭐ Оставить отзыв в Google')
        token = button[1].rsplit('/', 1)[1]
        self.assertTrue(button[1].startswith('https://www.uaart.com.ua/api/auction/r/'))
        self.assertIsNone(alerts.review_due(self.client, now + dt.timedelta(days=30)))  # no new cars since
        alerts.record_posted(request, ['korea:k15', 'korea:k16'])
        self.assertIsNone(alerts.review_due(self.client, now + dt.timedelta(days=45)))  # a month, 2 new cars
        alerts.record_posted(request, ['korea:k17'])
        self.assertEqual(alerts.review_due(self.client, now + dt.timedelta(days=31)), 18)  # a month, 3 new cars
        self.assertEqual(web.review_redirect(token), ('302 Found', {}, [('Location', web.REVIEW)]))
        self.assertIsNone(alerts.review_due(self.client, now + dt.timedelta(days=60)))  # clicked: never again
        self.assertEqual(alerts.contact(self.client)['review_asks'], 1)
        self.assertFalse(alerts.review_clicked('../etc'))

    def test_site_route_for_the_review_link(self):
        import ua_auction_web as site
        app = site.AuctionApp(lambda environ, start: [b''], key_path=self.root / 'session.key')
        with patch.object(web, 'review_redirect', lambda token: ('302 Found', {}, [('Location', token)])):
            self.assertEqual(app.handle('r/AbCdEfGhIjKlMnOp', {'REQUEST_METHOD': 'GET'}),
                             ('302 Found', {}, [('Location', 'AbCdEfGhIjKlMnOp')]))

    def test_start_pattern(self):
        import re
        self.assertTrue(re.match(bot.START, '/start@UA_artcompany_LLC_bot AbCdEfGh_jKl-mNo'))
        self.assertFalse(re.match(bot.START, '/start'))


class AITests(unittest.TestCase):
    MAKERS = {'Kia': ['Kia K5', 'Kia Sorento'], 'Hyundai': ['Hyundai Tucson']}

    def test_clean_keeps_only_known_values(self):
        value = ai.clean({'maker': 'BMW', 'title': 'Hyundai Tucson', 'year_from': -3, 'year_to': 2022, 'km_max': 'x',
                          'usd_max': 10**9, 'fuel': 'steam', 'color': 'white', 'note': 'a ' * 400}, self.MAKERS)
        self.assertEqual((value['maker'], value['title'], value['year_from'], value['year_to'], value['usd_max'],
                          value['fuel'], value['color'], len(value['note'])),
                         ('Hyundai', 'Hyundai Tucson', 0, 2022, 0, '', 'white', 300))

    def test_limits_and_bad_photo(self):
        with self.assertRaisesRegex(ai.AIError, 'ai_photo'):
            ai.photo('data:text/html;base64,AAAA')
        with self.assertRaisesRegex(ai.AIError, 'ai_empty'):
            ai.suggest('+1', '  ', '', self.MAKERS)
        ai._used.clear()
        with patch.object(ai, 'available', lambda: True), patch.object(ai, 'DAILY', 1):
            ai.suggest('+1', 'x', '', self.MAKERS, call=lambda body: {'stop_reason': 'end_turn', 'content': [
                {'type': 'text', 'text': json.dumps(dict.fromkeys(ai.SCHEMA['required'], ''))}]})
            with self.assertRaisesRegex(ai.AIError, 'ai_limit'):
                ai.suggest('+1', 'x', '', self.MAKERS, call=lambda body: {})
        with patch.object(ai, 'available', lambda: True):
            with self.assertRaisesRegex(ai.AIError, 'ai_failed'):
                ai.suggest('+2', 'x', '', self.MAKERS, call=lambda body: {'stop_reason': 'refusal', 'content': []})


class NickTests(unittest.TestCase):
    def test_live_pages(self):
        self.assertEqual(nicks.parse((FIX / 'tme_exists.html').read_text()), 'BotFather')
        self.assertIsNone(nicks.parse((FIX / 'tme_free.html').read_text()))
        with self.assertRaisesRegex(alerts.AlertError, 'nick'):
            nicks.check('@ab', fetch=lambda n: '')


class KeyTests(unittest.TestCase):
    def test_owner_key_saved_and_deleted(self):
        import ua_ai_key as key
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'k.txt'
            deleted, replies = [], []

            async def delete():
                deleted.append(1)

            async def send_message(chat_id, text):
                replies.append(text)
            message = types.SimpleNamespace(text='sk-ant-api03-' + 'A' * 40, delete=delete)
            update = types.SimpleNamespace(effective_message=message, effective_chat=types.SimpleNamespace(type='private', id=7),
                                           effective_user=types.SimpleNamespace(id=7))
            context = types.SimpleNamespace(bot=types.SimpleNamespace(send_message=send_message))
            with patch.object(key, 'KEY_PATH', path), patch.object(key, 'is_full', lambda uid: uid == 7):
                with self.assertRaises(Stop):
                    run(key.on_message(update, context))
                self.assertEqual(path.read_text().strip(), 'sk-ant-api03-' + 'A' * 40)
                self.assertEqual(oct(path.stat().st_mode & 0o777), '0o600')
                update.effective_user.id = 8  # not full rights: ignored, nothing saved
                path.unlink()
                self.assertIsNone(run(key.on_message(update, context)))
                self.assertFalse(path.exists())
            self.assertEqual((deleted, replies[0][:16]), ([1], 'Ключ ИИ сохранён'))
            self.assertIn('(…AAAA)', replies[0])
            self.assertNotIn('A' * 5, replies[0])


class TextTests(unittest.TestCase):
    def test_wish_in_greeting(self):
        rule = alerts.criteria(dict(RULE, wish='светлый салон'))
        self.assertIn('💬 <b>Пожелание:</b> светлый салон', tg.welcome('Иван', rule))
        self.assertNotIn('Пожелание', tg.welcome('Иван', alerts.criteria(RULE)))

    def test_caption(self):
        lot = sources.lot('usa', usa(1))
        text = tg.caption(lot)
        self.assertIn('🇺🇸 США · IAAI · торги <b>сб 05.12</b>', text)
        self.assertIn('31 000 км · ⛽ бензин', text)
        self.assertIn('цена уточняется', text)
        self.assertIn('≈ <b>14 200 $</b>', tg.caption(sources.lot('korea', korea(1))))
        self.assertIn('&lt;b&gt;', tg.caption(sources.lot('korea', korea(1, title='<b>'))))

    def test_title_limit(self):
        self.assertEqual(len(tg.title('Я' * 300)), 128)


class JoinTests(unittest.TestCase):
    """Owner and managing admin: own number by the contact button, then e-mail, then the shared password works."""

    def setUp(self):
        import hashlib
        import ua_auction_clients as clients
        import ua_site_managers as managers
        import ua_site_managers_join as join
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.join, self.managers = join, managers
        salt = b'0123456789abcdef'
        for target, name, value in ((clients, 'DB', root / 'clients.db'), (managers, 'DB', root / 'managers.db'),
                                    (join, 'INVITES', root / 'invites.json'), (join, 'SALT', salt),
                                    (join, 'TELEGRAM', root / 'telegram.json'),
                                    (join, 'PASSWORD_HASH', hashlib.scrypt(b'Shared2026xy', salt=salt, n=2 ** 14, r=8,
                                                                           p=1, dklen=32))):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        full = types.ModuleType('ua_full_access')
        full.ids = lambda: [7, 8]
        patcher = patch.dict(sys.modules, {'ua_full_access': full})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_shared_password_login(self):
        answer = self.join.create(7, '+380 99 000 0011', 'Артём', '', 'a@example.com')
        self.assertIn('Логин: +380990000011', answer)
        self.assertIsNotNone(self.managers.verify('+380990000011', 'Shared2026xy'))
        self.assertIsNone(self.managers.verify('+380990000011', 'wrong'))
        self.assertIn('уже есть вход', self.join.create(7, '+380990000011', 'Артём', '', 'a@example.com'))
        self.assertEqual(self.managers.get('+380990000011')['surname'], 'Артём')

    def test_live_constants_shape(self):
        import importlib
        fresh = importlib.reload(self.join)
        self.assertEqual((len(fresh.SALT), len(fresh.PASSWORD_HASH)), (16, 32))

    def test_invite_once_and_own_number_only(self):
        sent = []

        class Bot:
            async def send_message(self, chat, textual, **kwargs):
                sent.append(chat)
        context = types.SimpleNamespace(bot=Bot(), user_data={})
        keyboard = types.SimpleNamespace()
        telegram.KeyboardButton = lambda label, request_contact=False: (label, request_contact)
        telegram.ReplyKeyboardMarkup = lambda rows, **kwargs: rows
        telegram.ReplyKeyboardRemove = lambda: None
        run(self.join.invite(context))
        run(self.join.invite(context))
        self.assertEqual(sent, [7, 8])
        replies = []

        async def reply(textual, **kwargs):
            replies.append(textual)
        telegram.InlineKeyboardButton = lambda label, callback_data=None, url=None: (label, callback_data or url)
        telegram.InlineKeyboardMarkup = lambda rows: rows
        message = types.SimpleNamespace(contact=types.SimpleNamespace(user_id=99, phone_number='+380990000033',
                                                                      first_name='Александр', last_name=''),
                                        reply_text=reply, text='')
        update = types.SimpleNamespace(effective_user=types.SimpleNamespace(id=7), effective_message=message)
        with self.assertRaises(Stop):  # the owner sends another person's contact
            run(self.join.contact(update, context))
        self.assertIn('Создать вход менеджера на сайте для Александр (+380990000033)?', replies[-1])
        message.text = 'alex@example.com'
        self.assertIsNone(run(self.join.text(update, context)))  # not confirmed yet: the text goes on
        answers = []

        async def answer(*args, **kwargs):
            answers.append(args)
        query = types.SimpleNamespace(data='smj:ok', answer=answer, message=message)
        press = types.SimpleNamespace(effective_user=types.SimpleNamespace(id=7), callback_query=query)
        with self.assertRaises(Stop):
            run(self.join.button(press, context))
        self.assertIn('почту Александр', replies[-1])
        with self.assertRaises(Stop):
            run(self.join.text(update, context))
        self.assertIn('Вход для Александр готов', replies[-1])
        self.assertIsNotNone(self.managers.verify('+380990000033', 'Shared2026xy'))
        self.assertEqual(json.loads((self.join.TELEGRAM).read_text()), {'+380990000033': 99})
        stranger_press = types.SimpleNamespace(effective_user=types.SimpleNamespace(id=5), callback_query=query)
        with self.assertRaises(Stop):
            run(self.join.button(stranger_press, context))
        message.contact = types.SimpleNamespace(user_id=7, phone_number='+380990000011', first_name='X', last_name='')
        with self.assertRaises(Stop):
            run(self.join.contact(update, context))
        message.text = 'nomail'
        with self.assertRaises(Stop):
            run(self.join.text(update, context))
        message.text = 'a@example.com'
        with self.assertRaises(Stop):
            run(self.join.text(update, context))
        self.assertIn('Вход готов', replies[-1])
        stranger = types.SimpleNamespace(effective_user=types.SimpleNamespace(id=5), effective_message=message)
        self.assertIsNone(run(self.join.contact(stranger, context)))


class CabinetTests(unittest.TestCase):
    def test_once_and_no_old_section(self):
        page = '<html><head></head><body><div id="cab-bids"></div></body></html>'
        built = cabinet_manager.cabinet(page)
        for mark in ('id="mr"', 'ua-manager-v3"', 'ua-manager-v3-js', 'name="mr-auction" value="usa"'):
            self.assertEqual(built.count(mark), 1, mark)
        self.assertNotIn('WhatsApp', built)
        self.assertIn('🔎 <span data-uk="Автопошук для клієнтів" data-ru="Автопоиск для клиентов"', built)
        with self.assertRaises(ValueError):
            cabinet_manager.cabinet(built)


if __name__ == '__main__':
    unittest.main()
