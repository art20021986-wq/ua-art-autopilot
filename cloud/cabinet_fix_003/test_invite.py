"""CABINET-FIX-001 этап 3 (картинки 3, 4; макет 83): приглашение клиента с опт/роздріб, вход через Google (подпись
RS256 проверяется), правка клиента в списке. Только временные файлы, подставные телефоны, свой тестовый ключ RSA."""
import base64
import hashlib
import io
import json
from pathlib import Path
import random
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'cabinet_fix_002'), str(HERE.parent / 'cabinet_fix_001'),
                str(HERE.parent / 'cabinet_mirror_001'), str(HERE.parent / 'autosearch_006'),
                str(HERE.parent / 'autosearch_004'), str(HERE.parent / 'auction_no_deposit_001')]

import ua_auction_clients as store  # noqa: E402
import ua_cab_people as cab  # noqa: E402
import ua_client_future as future  # noqa: E402
import ua_client_invite as invites  # noqa: E402
import ua_client_join as join  # noqa: E402
import ua_google_id as google  # noqa: E402
import ua_lot_alerts as alerts  # noqa: E402
import ua_lot_alerts_web as web  # noqa: E402
import ua_site_login_note as note  # noqa: E402
import ua_site_managers as managers  # noqa: E402
import ua_site_roles as roles  # noqa: E402
import ua_tg_nick as nicks  # noqa: E402
import ua_work_tg as work  # noqa: E402

for name in ('ua_auction_cars', 'ua_auction_stats'):
    module = sys.modules.setdefault(name, types.ModuleType(name))
sys.modules['ua_auction_cars'].purchased = lambda phone: []
sys.modules['ua_auction_stats'].of_client = lambda phone: []
import ua_auction_web as site  # noqa: E402

OWNER, OLEG, PLAIN, CLIENT = '+380000000088', '+380000000077', '+380000000066', '+380000000055'
AUD = '123456789012-abcdefghijklmnopqrstuvwxyz012345.apps.googleusercontent.com'
ORIGIN = 'https://www.uaart.com.ua'


def _prime(bits, rng):
    while True:
        n = rng.getrandbits(bits) | (1 << (bits - 1)) | 1
        if all(pow(a, n - 1, n) == 1 for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)):
            return n


def _key():
    rng, e = random.Random(51), 65537
    while True:
        p, q = _prime(512, rng), _prime(512, rng)
        phi = (p - 1) * (q - 1)
        if p != q and phi % e:
            return p * q, e, pow(e, -1, phi)


N, E, D = _key()


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def token(claims=None, kid='k1', key=(N, D)):
    now = int(time.time())
    body = dict({'iss': 'https://accounts.google.com', 'aud': AUD, 'sub': '1001', 'email': 'ivan@example.com',
                 'email_verified': True, 'name': 'Іван', 'iat': now, 'exp': now + 600}, **(claims or {}))
    head = _b64(json.dumps({'alg': 'RS256', 'kid': kid}).encode()) + '.' + _b64(json.dumps(body).encode())
    size = (key[0].bit_length() + 7) // 8
    digest = google.SHA256_PREFIX + hashlib.sha256(head.encode()).digest()
    block = b'\x00\x01' + b'\xff' * (size - len(digest) - 3) + b'\x00' + digest
    return head + '.' + _b64(pow(int.from_bytes(block, 'big'), key[1], key[0]).to_bytes(size, 'big'))


def certs():
    as64 = lambda n: _b64(n.to_bytes((n.bit_length() + 7) // 8, 'big'))  # noqa: E731
    return json.dumps({'keys': [{'kid': 'k1', 'alg': 'RS256', 'n': as64(N), 'e': as64(E)}]}).encode(), 3600


class GoogleTests(unittest.TestCase):
    def setUp(self):
        google._keys.update(until=0, keys={})

    def verify(self, value, **kw):
        return google.verify(value, AUD, fetch=certs, **kw)

    def test_good_token(self):
        self.assertEqual(self.verify(token()), {'subject': '1001', 'email': 'ivan@example.com', 'name': 'Іван'})

    def test_bad_tokens(self):
        other = (N, D - 2)
        for bad in (token({'aud': 'x.apps.googleusercontent.com'}), token({'iss': 'evil.example'}),
                    token({'exp': int(time.time()) - 3600}), token(kid='k9'), token(key=other),
                    token()[:-4] + 'AAAA', 'a.b', 'x'):
            with self.assertRaises(google.GoogleError, msg=bad[:30]):
                self.verify(bad)
        with self.assertRaisesRegex(google.GoogleError, 'google_email'):
            self.verify(token({'email_verified': False}))

    def test_off_without_client_id(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'id.txt'
            self.assertEqual(google.client_id(path), '')
            path.write_text(AUD + '\n')
            self.assertEqual(google.client_id(path), AUD)
            path.write_text('nonsense')
            self.assertEqual(google.client_id(path), '')
        with patch.object(google, 'client_id', return_value=''):
            with self.assertRaisesRegex(google.GoogleError, 'google_off'):
                google.verify(token(), fetch=certs)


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
                                    (invites, 'DB', root / 'inv.db'), (site, 'KEY_FILE', root / 'k'),
                                    (nicks, 'check', lambda nick: {'exists': True, 'name': nick}),
                                    (work, 'connected', lambda: False),
                                    (google, 'verify', lambda value, *a, **k: google_identity(value))):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        roles.ADMINS.write_text(json.dumps([OWNER, OLEG]))
        roles.OWNERS.write_text(json.dumps([OWNER]))
        for surname, name, phone in (('Боровинский', 'Артем', OWNER), ('Жук', 'Олег', OLEG), ('Іваненко', 'Петро', PLAIN)):
            managers.create(surname, name, phone, 'o@example.com', 'Київ', 1)
        self.owner, self.oleg, self.plain = (dict(managers.get(p), role='manager') for p in (OWNER, OLEG, PLAIN))

    def invite(self, user=None, **extra):
        data = dict({'surname': 'Петренко', 'name': 'Іван', 'phone': CLIENT, 'nick': '@ivan_petrenko', 'kind': 'wholesale',
                     'search_limit': 2}, **extra)
        return web.handle('alerts/invite', data, user or self.oleg)

    def code(self, answer):
        return answer[1]['invite']['url'].split('?i=')[1]


def google_identity(value):
    if value == 'bad':
        raise google.GoogleError('google_token')
    return {'subject': value, 'email': value + '@example.com', 'name': ''}


class InviteTests(Base):
    def test_oleg_and_owner_invite_a_plain_manager_may_not(self):
        answer = self.invite()
        self.assertEqual(answer[0], '200 OK')
        self.assertTrue(answer[1]['invite']['url'].startswith(ORIGIN + '/video/kabinet.html?i='))
        self.assertEqual(answer[1]['invite']['days'], 7)
        self.assertEqual([x['name'] for x in answer[1]['admin']['invites']], ['Іван'])
        self.assertEqual(self.invite(self.owner)[0], '200 OK')
        self.assertEqual(self.invite(self.plain), ('403 Forbidden', {'error': 'admin'}))

    def test_kind_and_fields_required(self):
        self.assertEqual(self.invite(kind=''), ('400 Bad Request', {'error': 'kind'}))
        self.assertEqual(self.invite(search_limit=11), ('400 Bad Request', {'error': 'search_limit'}))
        self.assertEqual(self.invite(surname=' '), ('400 Bad Request', {'error': 'surname'}))
        self.assertEqual(self.invite(phone='12'), ('400 Bad Request', {'error': 'phone'}))

    def test_join_makes_the_client_once(self):
        code = self.code(self.invite())
        client, extra = join.join(code, 'g-1')
        self.assertEqual((client['phone'], client['name'], client['email']), (CLIENT, 'Іван', 'g-1@example.com'))
        self.assertEqual(extra, {'made': False})
        self.assertEqual(future.search_limit(CLIENT), 2)
        contact = [c for c in alerts.contacts() if c['phone'] == CLIENT][0]
        self.assertEqual((contact['name'], contact['nick']), ('Іван Петренко', '@ivan_petrenko'))
        with self.assertRaisesRegex(invites.InviteError, 'invite'):
            join.join(code, 'g-1')  # one use
        self.assertEqual(join.login('g-1')['phone'], CLIENT)
        self.assertIsNone(join.login('g-2'))
        state = web.handle('alerts', {}, self.owner)[1]
        row = [c for c in state['clients'] if c['phone'] == CLIENT][0]
        self.assertEqual((row['kind'], row['limit']), ('wholesale', 2))
        self.assertEqual(state['admin']['invites'], [])

    def test_one_google_account_one_client(self):
        join.join(self.code(self.invite()), 'g-1')
        other = self.code(self.invite(phone='+380000000044'))
        with self.assertRaisesRegex(invites.InviteError, 'identity_taken'):
            join.join(other, 'g-1')

    def test_expired_invite(self):
        code = self.code(self.invite())
        with patch.object(invites, '_now', return_value='2099-01-01T00:00:00+00:00'):
            self.assertIsNone(invites.get(code))


class EditTests(Base):
    def test_kind_and_limit_from_the_list(self):
        join.join(self.code(self.invite()), 'g-1')
        status, body = web.handle('alerts/client_edit', {'phone': CLIENT, 'kind': 'retail', 'search_limit': 3}, self.oleg)
        row = [c for c in body['clients'] if c['phone'] == CLIENT][0]
        self.assertEqual((status, row['kind'], row['limit']), ('200 OK', 'retail', 3))
        self.assertEqual(web.handle('alerts/client_edit', {'phone': CLIENT, 'kind': 'x'}, self.oleg),
                         ('400 Bad Request', {'error': 'kind'}))
        self.assertEqual(web.handle('alerts/client_edit', {'phone': CLIENT, 'kind': 'retail'}, self.plain)[0],
                         '403 Forbidden')

    def test_from_inside_the_client_cabinet(self):
        join.join(self.code(self.invite()), 'g-1')
        client = store.get(CLIENT)
        status, body = web.handle('alerts/client_edit', {'kind': 'retail'}, dict(client, acting_by=self.oleg))
        self.assertEqual((status, body['kind']), ('200 OK', 'retail'))
        self.assertEqual(web.handle('alerts/client_edit', {'kind': 'retail'}, client)[0], '403 Forbidden')


class SiteTests(Base):
    def call(self, action, body=None, method='POST', cookie=''):
        data = json.dumps(body or {}).encode()
        return site.AuctionApp(lambda e, s: []).handle(action, {
            'PATH_INFO': '/api/auction/' + action, 'REQUEST_METHOD': method, 'HTTP_ORIGIN': ORIGIN,
            'CONTENT_TYPE': 'application/json', 'CONTENT_LENGTH': str(len(data)), 'wsgi.input': io.BytesIO(data),
            'HTTP_COOKIE': cookie, 'REMOTE_ADDR': '127.0.0.1'})

    def test_invite_page_google_sign_in_and_cookie(self):
        code = self.code(self.invite())
        with patch.object(google, 'client_id', return_value=AUD):
            self.assertEqual(self.call('invite/' + code, method='GET')[:2], ('200 OK', {'name': 'Іван', 'google': AUD}))
            self.assertEqual(self.call('google', method='GET')[:2], ('200 OK', {'google': AUD}))
        self.assertEqual(self.call('invite/nope', method='GET')[0], '404 Not Found')
        status, body, headers = self.call('google', {'credential': 'g-1', 'code': code})
        self.assertEqual((status, body['client']['phone']), ('200 OK', CLIENT))
        cookie = headers[0][1].split(';')[0]
        self.assertEqual(self.call('me', method='GET', cookie=cookie)[1]['client']['phone'], CLIENT)
        status, body, headers = self.call('google', {'credential': 'g-1'})
        self.assertEqual(status, '200 OK')
        self.assertEqual(self.call('google', {'credential': 'g-9'})[:2], ('401 Unauthorized', {'error': 'google_unknown'}))
        self.assertEqual(self.call('google', {'credential': 'bad'})[:2], ('400 Bad Request', {'error': 'google_token'}))


if __name__ == '__main__':
    unittest.main()
