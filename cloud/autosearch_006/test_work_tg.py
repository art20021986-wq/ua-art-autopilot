"""AUTOSEARCH-006: the work Telegram account (connected by code in the cabinet, creates the client's group with the site
managers, the client and the bot, then the bot links it by code), and the CRM bot's «🔑 Вход…» notice.

Telegram (Telethon and the bot) is a stand-in; every record goes to temporary files and databases. Only stand-in phones.
"""
import asyncio
import datetime
import io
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
sys.path[:0] = [str(HERE), str(HERE.parent / 'autosearch_004'), str(HERE.parent / 'auction_no_deposit_001')]

OWNER, OLEG, SASHA, WORK, CLIENT = ('+380000000011', '+380000000022', '+380000000033', '+380000000044',
                                    '+380000000055')


# --- a stand-in Telethon: the names ua_work_tg uses, and a client that records what it is asked ---

class RPCError(Exception):
    pass


ERRORS = {name: type(name, (RPCError,), {}) for name in (
    'SessionPasswordNeededError', 'PhoneNumberInvalidError', 'PhoneNumberBannedError', 'PhoneCodeInvalidError',
    'PhoneCodeExpiredError', 'PasswordHashInvalidError', 'FloodWaitError', 'UsernameNotOccupiedError')}
telethon = types.ModuleType('telethon')
telethon.errors = types.SimpleNamespace(RPCError=RPCError, **ERRORS)
telethon.functions = types.SimpleNamespace(
    contacts=types.SimpleNamespace(ImportContactsRequest=lambda contacts: ('import', contacts)),
    messages=types.SimpleNamespace(
        CreateChatRequest=lambda users, title: ('create', users, title),
        EditChatAdminRequest=lambda chat_id, user_id, is_admin: ('admin', chat_id, user_id, is_admin),
        ExportChatInviteRequest=lambda peer, title=None: ('invite', peer, title)))
telethon.types = types.SimpleNamespace(
    InputPhoneContact=lambda client_id, phone, first_name, last_name: types.SimpleNamespace(
        client_id=client_id, phone=phone, first_name=first_name, last_name=last_name),
    PeerChat=lambda chat_id: ('chat', chat_id), InputPeerChat=lambda chat_id: ('chat', chat_id))
telethon_errors = types.ModuleType('telethon.errors')
for _name, _kind in ERRORS.items():
    setattr(telethon_errors, _name, _kind)
sys.modules.update({'telethon': telethon, 'telethon.errors': telethon_errors})

import ua_lot_alerts as alerts  # noqa: E402
import ua_lot_alerts_web as web  # noqa: E402
import ua_site_login_note as note  # noqa: E402
import ua_tg_nick as nicks  # noqa: E402
import ua_work_tg as work  # noqa: E402


def user(user_id, first, phone=None, username=None):
    return types.SimpleNamespace(id=user_id, first_name=first, last_name=None, username=username, phone=phone)


class FakeClient:
    """TelegramClient: the phone book (number -> user), who refuses to be added, what was sent."""
    log = []
    book = {OWNER: user(11, 'Артём'), OLEG: user(22, 'Олег'), WORK: user(44, 'UA ART')}
    nicks = {'@ivan_k5': user(55, 'Иван', username='ivan_k5')}
    refuse = set()
    password = None  # the cloud password, if set
    code = '12345'

    def __init__(self, session=''):
        self.session = types.SimpleNamespace(save=lambda: 'S:' + (session or 'new'))
        self.authorized = bool(session) and session != 'S:lost'

    async def connect(self):
        FakeClient.log.append('connect')

    async def disconnect(self):
        FakeClient.log.append('disconnect')

    async def send_code_request(self, phone):
        FakeClient.log.append(('code', phone))
        return types.SimpleNamespace(phone_code_hash='HASH')

    async def sign_in(self, phone=None, code=None, password=None, phone_code_hash=None):
        if password is not None:
            if password != FakeClient.password:
                raise ERRORS['PasswordHashInvalidError']()
            return user(44, 'UA ART', WORK)
        if (code, phone_code_hash) != (FakeClient.code, 'HASH'):
            raise ERRORS['PhoneCodeInvalidError']()
        if FakeClient.password:
            raise ERRORS['SessionPasswordNeededError']()
        return user(44, 'UA ART', WORK)

    async def is_user_authorized(self):
        return self.authorized

    async def get_me(self):
        return user(44, 'UA ART', WORK)

    async def get_entity(self, nick):
        if nick not in FakeClient.nicks:
            raise ValueError('No user has "%s" as username' % nick)
        return FakeClient.nicks[nick]

    async def get_input_entity(self, name):
        return ('bot', name)

    async def send_message(self, peer, text):
        FakeClient.log.append(('send', peer, text))

    async def __call__(self, request):
        FakeClient.log.append(request[:1] + tuple(request[1:]))
        if request[0] == 'import':
            found = [(c.client_id, FakeClient.book[c.phone]) for c in request[1] if c.phone in FakeClient.book]
            return types.SimpleNamespace(imported=[types.SimpleNamespace(client_id=i, user_id=u.id) for i, u in found],
                                         users=[u for _, u in found])
        if request[0] == 'create':
            missing = [types.SimpleNamespace(user_id=u.id) for u in request[1]
                       if getattr(u, 'id', None) in FakeClient.refuse]
            return types.SimpleNamespace(updates=types.SimpleNamespace(chats=[types.SimpleNamespace(id=777)]),
                                         missing_invitees=missing)
        if request[0] == 'invite':
            return types.SimpleNamespace(link='https://t.me/+StandIn')
        return True


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / 'api.txt').write_text('12345\n' + '0' * 32 + '\n')
        managers = types.ModuleType('ua_site_managers')
        managers.all_managers = lambda: [
            {'phone': OWNER, 'name': 'Артём', 'surname': 'Бровинский', 'blocked': 0},
            {'phone': OLEG, 'name': 'Олег', 'surname': 'Олегов', 'blocked': 0},
            {'phone': SASHA, 'name': 'Александр', 'surname': 'UA ART', 'blocked': 0},
            {'phone': WORK, 'name': 'Старый', 'surname': 'Менеджер', 'blocked': 1}]
        for target, name, value in ((work, 'STORE', self.root / 'work.json'), (work, 'API_FILE', self.root / 'api.txt'),
                                    (work, 'TelegramClient', None), (alerts, 'DB', self.root / 'alerts.db')):
            patcher = patch.object(target, name, value, create=True)
            patcher.start()
            self.addCleanup(patcher.stop)
        for patcher in (patch.object(work, '_client', FakeClient), patch.object(work, '_telethon', lambda: telethon),
                        patch.dict(sys.modules, {'ua_site_managers': managers})):
            patcher.start()
            self.addCleanup(patcher.stop)
        FakeClient.log, FakeClient.refuse, FakeClient.password = [], set(), None

    def connect(self):
        work.send_code('+380 (00) 000 00 44')
        return work.sign_in('12 345')


class ConnectTests(Base):
    def test_code_then_connected_and_the_file_is_private(self):
        self.assertEqual(work.status(), {'connected': False, 'name': '', 'pending': False, 'password': False})
        self.assertTrue(work.send_code('+380 (00) 000 00 44')['pending'])
        self.assertIn(('code', WORK), FakeClient.log)
        self.assertEqual(os.stat(work.STORE).st_mode & 0o777, 0o600)
        self.assertEqual(work.sign_in('12 345'), {'connected': True, 'name': 'UA ART', 'pending': False,
                                                  'password': False})
        stored = json.loads(work.STORE.read_text())
        self.assertEqual((stored['session'], stored['phone'], 'pending' in stored), ('S:S:new', WORK, False))
        self.assertEqual(os.stat(work.STORE).st_mode & 0o777, 0o600)
        self.assertEqual(FakeClient.log.count('connect'), FakeClient.log.count('disconnect'))

    def test_cloud_password_after_the_code(self):
        FakeClient.password = 'cloud-secret'
        work.send_code(WORK)
        with self.assertRaisesRegex(work.WorkError, '^tg_password$'):
            work.sign_in('12345')
        self.assertTrue(work.status()['password'])
        with self.assertRaisesRegex(work.WorkError, '^tg_password_bad$'):
            work.sign_in('', 'wrong')
        self.assertTrue(work.sign_in('', 'cloud-secret')['connected'])
        self.assertNotIn('cloud-secret', work.STORE.read_text())

    def test_refusals(self):
        with self.assertRaisesRegex(work.WorkError, '^tg_phone$'):
            work.send_code('abc')
        with self.assertRaisesRegex(work.WorkError, '^tg_expired$'):
            work.sign_in('12345')
        work.send_code(WORK)
        with self.assertRaisesRegex(work.WorkError, '^tg_code$'):
            work.sign_in('11111')
        stored = json.loads(work.STORE.read_text())
        stored['pending']['until'] = 1
        work.STORE.write_text(json.dumps(stored))
        with self.assertRaisesRegex(work.WorkError, '^tg_expired$'):
            work.sign_in('12345')
        self.assertFalse(work.connected())

    def test_a_hung_telegram_is_cut(self):
        async def forever():
            await asyncio.sleep(5)
        with patch.object(work, 'TIMEOUT', 0.05), self.assertRaisesRegex(work.WorkError, '^tg_failed$'):
            work._run(forever)


class GroupTests(Base):
    def client(self, **extra):
        value = {'id': 1, 'name': 'Иван', 'phone': None, 'nick': '@ivan_k5'}
        value.update(extra)
        return value

    def test_group_with_managers_client_and_bot_then_the_start_code(self):
        self.connect()
        FakeClient.log = []
        FakeClient.refuse = {22}  # Олег allows only contacts to add him
        made = work.create_group(self.client(), 'CODE16CHARSxxxxx')
        self.assertEqual(made, {'title': 'Автоподбор авто · UA ART · Иван', 'invite': 'https://t.me/+StandIn',
                                'missing': ['Александр', 'Олег Олегов']})
        imported = next(x for x in FakeClient.log if x[0] == 'import')[1]
        self.assertEqual([(c.phone, c.first_name) for c in imported],
                         [(OWNER, 'Артём Бровинский'), (OLEG, 'Олег Олегов'), (SASHA, 'Александр')])  # not the blocked
        created = next(x for x in FakeClient.log if x[0] == 'create')
        self.assertEqual([getattr(u, 'id', u) for u in created[1]], [11, 22, 55, ('bot', 'UA_artcompany_LLC_bot')])
        self.assertEqual(created[2], 'Автоподбор авто · UA ART · Иван')
        self.assertIn(('admin', 777, ('bot', 'UA_artcompany_LLC_bot'), True), FakeClient.log)
        self.assertIn(('send', ('chat', 777), '/start@UA_artcompany_LLC_bot CODE16CHARSxxxxx'), FakeClient.log)
        self.assertLess(FakeClient.log.index(('admin', 777, ('bot', 'UA_artcompany_LLC_bot'), True)),
                        FakeClient.log.index(('send', ('chat', 777), '/start@UA_artcompany_LLC_bot CODE16CHARSxxxxx')))

    def test_client_by_phone_and_the_work_account_itself_is_not_invited(self):
        self.connect()
        FakeClient.book[CLIENT] = user(66, 'Пётр')
        self.addCleanup(FakeClient.book.pop, CLIENT)
        with patch.dict(sys.modules['ua_site_managers'].__dict__, {'all_managers': lambda: [
                {'phone': WORK, 'name': 'UA ART', 'surname': 'Рабочий', 'blocked': 0}]}):
            made = work.create_group(self.client(name='Пётр', phone=CLIENT, nick=None), 'C' * 16)
        created = next(x for x in FakeClient.log if x[0] == 'create')
        self.assertEqual([getattr(u, 'id', u) for u in created[1]], [66, ('bot', 'UA_artcompany_LLC_bot')])
        self.assertEqual(made['missing'], [])

    def test_gone_nick_is_missing_not_a_failure(self):
        self.connect()
        made = work.create_group(self.client(name='Нет', nick='@renamed_x'), 'C' * 16)
        self.assertIn('Нет', made['missing'])

    def test_not_connected_or_ended_session(self):
        with self.assertRaisesRegex(work.WorkError, '^tg_off$'):
            work.create_group(self.client(), 'C' * 16)
        work.STORE.write_text(json.dumps({'session': 'S:lost', 'name': 'UA ART'}))
        with self.assertRaisesRegex(work.WorkError, '^tg_lost$'):
            work.create_group(self.client(), 'C' * 16)
        self.assertFalse(work.status()['connected'])  # the block shows again in the cabinet


class WebTests(Base):
    RULE = {'maker': 'Kia', 'title': 'Kia K5', 'auctions': ['korea']}
    ME = {'phone': OWNER, 'surname': 'Бровинский', 'name': 'Артём', 'role': 'manager'}

    def setUp(self):
        super().setUp()
        fixtures = HERE.parent / 'autosearch_004' / 'fixtures'
        pages = {'@ivan_k5': (fixtures / 'tme_exists.html').read_text()}
        for patcher in (patch.object(nicks, '_fetch', lambda n: pages.get(n, (fixtures / 'tme_free.html').read_text())),
                        patch.object(web.sources, 'lots', lambda: [])):
            patcher.start()
            self.addCleanup(patcher.stop)
        nicks._cache.clear()

    def test_without_the_work_account_the_link_stays(self):
        status, body = web.handle('alerts/client', dict(self.RULE, name='Иван', nick='@ivan_k5'), self.ME)
        self.assertEqual(status, '200 OK')
        self.assertIn('startgroup=', body['link']['url'])
        self.assertNotIn('made', body)
        self.assertEqual(body['work_tg'], {'connected': False, 'name': '', 'pending': False, 'password': False})

    def test_connected_account_creates_the_group_and_the_code_links_it(self):
        self.connect()
        seen = {}

        def create(client, code):
            seen.update(client=client['name'], code=code)
            return {'title': 'Автоподбор авто · UA ART · Иван', 'invite': 'https://t.me/+StandIn', 'missing': []}
        with patch.object(work, 'create_group', create):
            status, body = web.handle('alerts/client', dict(self.RULE, name='Иван', nick='@ivan_k5'), self.ME)
        self.assertEqual((status, 'link' in body, body['made']['missing']), ('200 OK', False, []))
        self.assertEqual(body['work_tg']['name'], 'UA ART')
        linked = alerts.link_group(seen['code'], -777, 'Автоподбор авто · UA ART · Иван')  # what the bot does on /start
        self.assertEqual(linked['name'], 'Иван')

    def test_group_failure_falls_back_to_the_link(self):
        self.connect()
        with patch.object(work, 'create_group', side_effect=work.WorkError('tg_flood')):
            status, body = web.handle('alerts/client', dict(self.RULE, name='Иван', nick='@ivan_k5'), self.ME)
        self.assertEqual((status, body['made_error']), ('200 OK', 'tg_flood'))
        self.assertIn('startgroup=', body['link']['url'])

    def test_code_and_login_actions(self):
        self.assertEqual(web.handle('alerts/tgcode', {'phone': 'abc'}, self.ME), ('400 Bad Request', {'error': 'tg_phone'}))
        self.assertEqual(web.handle('alerts/tglogin', {'code': '1'}, self.ME), ('400 Bad Request', {'error': 'tg_expired'}))
        status, body = web.handle('alerts/tgcode', {'phone': WORK}, self.ME)
        self.assertEqual((status, body['work_tg']['pending']), ('200 OK', True))
        status, body = web.handle('alerts/tglogin', {'code': '12345', 'password': ''}, self.ME)
        self.assertEqual((status, body['work_tg']['connected']), ('200 OK', True))
        self.assertEqual(web.handle('alerts/tgcode', {'phone': WORK}, dict(self.ME, role='client'))[0], '403 Forbidden')


class LoginNoteTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for name, value in (('FOLDER', root), ('LOGINS', root / 'l.json'), ('NOTES', root / 'n.json'),
                            ('TELEGRAM', root / 't.json')):
            patcher = patch.object(note, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        (root / 't.json').write_text(json.dumps({OWNER: 1001, OLEG: 1002}))
        full = types.ModuleType('ua_full_access')
        full.ids = lambda primary=None: [1001, 1002]
        patcher = patch.dict(sys.modules, {'ua_full_access': full})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.now = datetime.datetime(2026, 11, 29, 13, 42, tzinfo=datetime.timezone.utc).timestamp()

    def test_once_an_hour_per_person(self):
        sasha = {'phone': SASHA, 'name': 'Александр', 'surname': 'UA ART'}
        note.record(sasha, self.now)
        self.assertEqual(note.due(self.now + 30), [(SASHA, 'Александр', self.now)])
        self.assertEqual(note.due(self.now + 90), [])  # the same login is told once
        note.record(sasha, self.now + 600)
        self.assertEqual(note.due(self.now + 630), [])  # a second login within the hour
        note.record(sasha, self.now + 3700)
        self.assertEqual(len(note.due(self.now + 3730)), 1)
        note.record({'phone': OLEG, 'name': 'Олег'}, self.now)
        self.assertEqual(note.due(self.now + 7300), [])  # the bot was down for 2 hours: an old login is not told
        self.assertEqual(os.stat(note.LOGINS).st_mode & 0o777, 0o600)

    def test_not_about_your_own_login(self):
        self.assertEqual(note.recipients(OWNER), [1002])
        self.assertEqual(note.recipients(OLEG), [1001])
        self.assertEqual(note.recipients(SASHA), [1001, 1002])

    def test_text_in_kyiv_time(self):
        self.assertEqual(note.text('Александр', self.now, self.now + 60),
                         '🔑 Вход в «🔎 Автопошук для клієнтів»\nАлександр · сегодня 15:42')
        self.assertEqual(note.text('Олег', self.now, self.now + 86400), '🔑 Вход в «🔎 Автопошук для клієнтів»\nОлег · 29.11 15:42')

    def test_the_job_sends_to_both_but_not_to_the_one_who_logged_in(self):
        telegram_error = types.ModuleType('telegram.error')
        telegram_error.TelegramError = type('TelegramError', (Exception,), {})
        sent = []

        async def send_message(chat, text):
            sent.append((chat, text.splitlines()[1].split(' · ')[0]))
        context = types.SimpleNamespace(bot=types.SimpleNamespace(send_message=send_message))
        note.record({'phone': OLEG, 'name': 'Олег'})
        with patch.dict(sys.modules, {'telegram.error': telegram_error}):
            asyncio.run(note.job(context))
        self.assertEqual(sent, [(1001, 'Олег')])

    def test_the_site_notes_a_manager_login_only(self):
        import ua_auction_web as site
        app = site.AuctionApp(lambda e, s: [], key_path=Path(note.FOLDER) / 'session.key')
        body = json.dumps({'phone': OLEG, 'password': 'x'}).encode()
        environ = {'REQUEST_METHOD': 'POST', 'HTTP_ORIGIN': site.ORIGIN, 'CONTENT_TYPE': 'application/json',
                   'CONTENT_LENGTH': str(len(body)), 'REMOTE_ADDR': '1.2.3.4'}
        for role, told in (('manager', True), (None, False)):
            person = {'phone': OLEG, 'name': 'Олег', 'surname': 'О', 'email': 'o@x', 'city': 'Киев'}
            if role:
                person['role'] = role
            with patch.object(site, '_verify', return_value=person), \
                 patch.object(site, '_fingerprint', return_value='f'), patch.object(note, 'record') as record:
                status, _, _ = app.handle('login', dict(environ, **{'wsgi.input': io.BytesIO(body)}))
            self.assertEqual((status, record.called), ('200 OK', told))


class CabinetTests(unittest.TestCase):
    def built(self):
        import cabinet_manager
        return cabinet_manager.cabinet('<html><head></head><body><div id="cab-bids"></div></body></html>')

    def test_block_from_the_mockup_once(self):
        page = self.built()
        for mark in ('id="mr-wtg"', 'ua-manager-v4"', 'ua-manager-v4-js', '📱 <span data-uk="Робочий Telegram"',
                     '📨 <span data-uk="Надіслати код"', 'data-uk="Хмарний пароль (якщо встановлений)"',
                     '✅ <span data-uk="Підключити"', 'data-uk="Код прийде в Telegram робочого акаунта', 'id="mr-wtg-code"'):
            self.assertEqual(page.count(mark), 1, mark)
        self.assertNotIn('ua-manager-v3', page)
        self.assertLess(page.index('id="mr-wtg"'), page.index('📊'))  # at the top of the cabinet

    def test_script_parses(self):
        if not shutil.which('node'):
            self.skipTest('node is not installed')
        script = re.search(r'<script id="ua-manager-v4-js">(.*?)</script>', self.built(), re.S).group(1)
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as handle:
            handle.write(script)
        self.addCleanup(os.unlink, handle.name)
        self.assertEqual(subprocess.run(['node', '--check', handle.name], capture_output=True).returncode, 0)


class NoPhoneTests(unittest.TestCase):
    def test_only_stand_in_phones_in_the_package(self):
        allowed = {OWNER, OLEG, SASHA, WORK, CLIENT, '+380000000088', '+380000000089'}
        for path in HERE.glob('*.py'):
            for found in re.findall(r'380[\d\s()-]{9,16}', path.read_text(encoding='utf-8')):
                digits = '+' + re.sub(r'\D', '', found)[:12]
                self.assertTrue(digits in allowed or digits == '+380991112233', (path.name, digits))


if __name__ == '__main__':
    unittest.main()
