"""Client login on the site for the Korea online auctions (JPAUTO-KOREA-001, owner 2026-11-10).

A WSGI wrapper: only /api/auction/* is handled here, every other request goes on to the site unchanged.
  POST /api/auction/login   {"phone", "password"} -> sets the login cookie, returns the client's name
  GET  /api/auction/me      -> the logged-in client, or 401
  POST /api/auction/logout  -> clears the cookie
  POST /api/auction/bid     {"lot", "krw"} -> a logged-in client's bid, checked and recorded as a request; a person
                            places it on the auction themselves (variant А, owner 2026-11-12; ua_auction_bids)
  GET  /api/auction/my      -> the logged-in client's page «Мій кабінет»: their data, bids and bought cars
  GET/POST /api/auction/alerts… -> a site manager's clients and search requests, and a logged-in client's lot views
                            (AUTOSEARCH-003, owner 2026-11-17; ua_lot_alerts_web)
A site manager (ua_site_managers, created in the CRM bot like a client) logs in with the same form: the login is checked
against the clients first, then the managers; the manager's record carries role «manager» and may not bid.
«Мій кабінет» also gives the client's future car (ua_client_future, CABINET-MIRROR-001); a managing user sees any client's
cabinet the same way through ua_lot_alerts_web «alerts/mirror».
A manager's correct login is noted for the CRM bot («🔑 Вход…» to the owner and the managing admin, AUTOSEARCH-006).
The cookie holds the phone, an expiry and the current password fingerprint, signed with HMAC-SHA256 by a server-only
key; a new password or a block ends the session at once. POSTs need the site's own Origin and JSON.
Logins are limited per address and per phone. Standard library only.
A managing user may enter anyone's cabinet as that person sees it (CABINET-FIX-001, owner 30.11, picture 1):
  POST /api/auction/as      {"phone"} -> a second signed cookie «who → whom»; every request then acts as that person,
                            with `acting_by` = the real user; each entry is written to the journal (ua_cab_people)
  POST /api/auction/as/end  -> back to oneself
A client invited by a managing user signs in with Google (CABINET-FIX-001 stage 3, ua_client_join):
  GET  /api/auction/invite/<code> -> {"name", "google": Client ID} for a valid invite, else 404
  POST /api/auction/google  {"credential", "code"?} -> with a code: the invite is used and the client made; without:
                            a returning client by the bound Google account; then the same login cookie
The second cookie is valid only together with the real user's own login and only while that user is a managing user.
"""
import base64
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import threading
import time

import ua_auction_clients as store

PREFIX = '/api/auction/'
ORIGIN = 'https://www.uaart.com.ua'
COOKIE = 'ua_auction'
AS_COOKIE = 'ua_as'  # CABINET-FIX-001: «👁 Ви дивитеся як»
AS_SECONDS = 12 * 3600
KEY_FILE = Path('/home/Carix/auction_clients/session.key')
SESSION_SECONDS = 7 * 24 * 3600
MAX_BODY = 4096  # a Google ID token is ~1.2 KB
AI_BODY = 600 * 1024  # «ИИ-пошук» only: a wish and one photo reduced in the browser (AUTOSEARCH-004)
# (limit, seconds) for login attempts per remote address and per phone, and bids per client
LIMITS = {'addr': (10, 60), 'phone': (5, 900), 'bid': (5, 60), 'alerts': (60, 60)}


class Limiter:
    """Login attempts in a sliding window, per key, in this process."""

    def __init__(self, limit, seconds):
        self.limit, self.seconds, self.hits, self.lock = limit, seconds, {}, threading.Lock()

    def allow(self, key, now=None):
        now = time.monotonic() if now is None else now
        with self.lock:
            recent = [t for t in self.hits.get(key, ()) if now - t < self.seconds]
            if len(self.hits) > 10000:
                self.hits.clear()
            allowed = len(recent) < self.limit
            if allowed:
                recent.append(now)
            self.hits[key] = recent
            return allowed


def _key(path=None):
    path = path or KEY_FILE
    if not path.exists():
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            with open(path, 'xb') as handle:
                handle.write(secrets.token_bytes(32))
            path.chmod(0o600)
        except FileExistsError:
            pass
    return path.read_bytes()


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def sign(phone, fingerprint, expires, key):
    body = _b64(json.dumps([phone, fingerprint, int(expires)], separators=(',', ':')).encode())
    return body + '.' + _b64(hmac.new(key, body.encode(), hashlib.sha256).digest())


def unsign(value, key, now=None):
    """(phone, fingerprint) of a valid, unexpired cookie, else None."""
    try:
        body, mac = value.split('.')
        if not hmac.compare_digest(_b64(hmac.new(key, body.encode(), hashlib.sha256).digest()), mac):
            return None
        phone, fingerprint, expires = json.loads(base64.urlsafe_b64decode(body + '=' * (-len(body) % 4)))
    except (ValueError, TypeError):
        return None
    return (phone, fingerprint) if expires > (time.time() if now is None else now) else None


def _cookie(environ, name=COOKIE):
    for part in environ.get('HTTP_COOKIE', '').split(';'):
        key, _, value = part.strip().partition('=')
        if key == name:
            return value
    return ''


def current_client(environ, key):
    """The person this request acts as: the logged-in user, or — for a managing user who entered someone's cabinet —
    that person with `acting_by` (the real user). None without a valid login."""
    user = real_user(environ, key)
    if user is None or user.get('role') != 'manager':
        return user
    found = unsign(_cookie(environ, AS_COOKIE), key)
    if not found or found[1] != user['phone'] or not found[0].startswith('as:'):
        return user
    import ua_cab_people as people
    import ua_site_roles as roles
    target = people.find(found[0][3:]) if roles.is_admin(user['phone']) else None
    return user if target is None or target['phone'] == user['phone'] else dict(target, acting_by=user)


def real_user(environ, key):
    """The logged-in, active client (or site manager, role «manager») of this request, or None."""
    found = unsign(_cookie(environ), key)
    if not found:
        return None
    if store.session_key(found[0]) == found[1]:
        return store.get(found[0])
    import ua_site_managers as managers
    if managers.session_key(found[0]) == found[1]:
        return dict(managers.get(found[0]), role='manager')
    return None


def _verify(phone, password):
    """A client for a correct client login, else a site manager (role «manager»), else None."""
    client = store.verify(phone, password)
    if client is not None:
        return client
    import ua_site_managers as managers
    manager = managers.verify(phone, password)  # each manager has a personal password (AUTOSEARCH-007)
    return None if manager is None else dict(manager, role='manager')


def _fingerprint(user):
    if user.get('role') == 'manager':
        import ua_site_managers as managers
        return managers.session_key(user['phone'])
    return store.session_key(user['phone'])


def _public(client):
    value = {'name': client['name'], 'surname': client['surname'], 'phone': client['phone']}
    if client.get('acting_by'):  # CABINET-FIX-001: «👁 Ви дивитеся як: …» and «← До себе»
        import ua_cab_people as people
        value['acting'] = {'name': people.full_name(client), 'by': people.full_name(client['acting_by'])}
    return value


BID_FIELDS = ('lot_id', 'title', 'vin', 'krw', 'usd', 'status', 'created_at')


def _cabinet(client):
    """«Мій кабінет»: the client's own data, bids (newest first) and bought cars — nothing about other clients."""
    import ua_auction_cars as cars
    import ua_auction_stats as stats
    import ua_client_future as future  # CABINET-MIRROR-001: «Ваш майбутній автомобіль» (before and right after the purchase)
    import ua_client_search as search  # CABINET-MIRROR-001: «🔎 Автопошук авто» — the client's search requests and cars
    return {'client': dict(_public(client), deposit_usd=client['deposit_usd']),
            'bids': [{k: row.get(k) for k in BID_FIELDS} for row in stats.of_client(client['phone'])],
            'cars': cars.purchased(client['phone']), 'future': future.get(client['phone']),
            'search': search.of_client(client['phone']),
            **({'kind': _kind(client['phone'])} if client.get('acting_by') else {})}  # «✏ Змінити»: опт/роздріб


def _kind(phone):
    import ua_client_invite as invites
    return invites.kinds().get(phone, '')


def _set_cookie(value, max_age, name=COOKIE):
    return ('Set-Cookie', '%s=%s; Path=/; Max-Age=%d; Secure; HttpOnly; SameSite=Strict' % (name, value, max_age))


class AuctionApp:
    def __init__(self, application, key_path=None):
        self.application, self.key_path = application, key_path
        self.limits = {name: Limiter(*value) for name, value in LIMITS.items()}

    def __call__(self, environ, start_response):
        path = environ.get('PATH_INFO', '')
        if not path.startswith(PREFIX):
            return self.application(environ, start_response)
        status, body, headers = self.handle(path[len(PREFIX):], environ)
        data = json.dumps(body, ensure_ascii=False).encode('utf-8')
        start_response(status, [('Content-Type', 'application/json; charset=utf-8'), ('Cache-Control', 'no-store'),
                                ('Content-Length', str(len(data)))] + headers)
        return [data]

    def handle(self, action, environ):
        key = _key(self.key_path)
        method = environ.get('REQUEST_METHOD', 'GET')
        if action in ('me', 'my') and method == 'GET':
            client = current_client(environ, key)
            if client is None:
                return '401 Unauthorized', {'error': 'login'}, []
            return '200 OK', (_cabinet(client) if action == 'my' else {'client': _public(client)}), []
        import ua_lot_alerts_web as alerts_web
        if method == 'GET' and action == 'google':  # CABINET-FIX-001 stage 3: is Google sign-in on (its Client ID)
            import ua_google_id as google
            return '200 OK', {'google': google.client_id()}, []
        if method == 'GET' and action.startswith('invite/'):  # CABINET-FIX-001 stage 3: the invite page
            import ua_client_invite as invites
            import ua_google_id as google
            if not self.limits['addr'].allow(environ.get('REMOTE_ADDR', '')):
                return '429 Too Many Requests', {'error': 'too_many'}, []
            invite = invites.get(action[len('invite/'):])
            if invite is None:
                return '404 Not Found', {'error': 'invite'}, []
            return '200 OK', {'name': invite['name'], 'google': google.client_id()}, []
        if method == 'GET' and action.startswith('r/'):  # «⭐ Оставить отзыв в Google» from a client group (AUTOSEARCH-004)
            return alerts_web.review_redirect(action[2:])
        if action in alerts_web.GET and method == 'GET':
            client = current_client(environ, key)
            if client is None:
                return '401 Unauthorized', {'error': 'login'}, []
            return alerts_web.handle(action, {}, client) + ([],)
        if method != 'POST' or action not in ('login', 'logout', 'bid', 'as', 'as/end', 'google') + alerts_web.POST:
            return '404 Not Found', {'error': 'not_found'}, []
        if environ.get('HTTP_ORIGIN') != ORIGIN or not environ.get('CONTENT_TYPE', '').startswith('application/json'):
            return '403 Forbidden', {'error': 'origin'}, []
        if action == 'logout':
            return '200 OK', {'ok': True}, [_set_cookie('', 0), _set_cookie('', 0, AS_COOKIE)]
        if action == 'as/end':
            return '200 OK', {'ok': True}, [_set_cookie('', 0, AS_COOKIE)]
        if action == 'as':
            return self.act_as(environ, key)
        if action == 'google':
            return self.google(environ, key)
        if action == 'bid':
            return self.bid(environ, key)
        if action in alerts_web.POST:
            return self.alerts(environ, key, action, alerts_web)
        try:
            length = int(environ.get('CONTENT_LENGTH') or 0)
            if not 0 < length <= MAX_BODY:
                raise ValueError
            data = json.loads(environ['wsgi.input'].read(length))
            phone, password = str(data['phone']), str(data['password'])
        except (ValueError, KeyError, TypeError):
            return '400 Bad Request', {'error': 'request'}, []
        if not (self.limits['addr'].allow(environ.get('REMOTE_ADDR', '')) and self.limits['phone'].allow(phone[-10:])):
            return '429 Too Many Requests', {'error': 'too_many'}, []
        client = _verify(phone, password)
        if client is None:
            return '401 Unauthorized', {'error': 'login'}, []
        if client.get('role') == 'manager':  # AUTOSEARCH-006: CRM-бот напишет владельцу и управляющему, кто зашёл
            import ua_site_login_note
            ua_site_login_note.record(client)
        value = sign(client['phone'], _fingerprint(client), time.time() + SESSION_SECONDS, key)
        return '200 OK', {'client': _public(client)}, [_set_cookie(value, SESSION_SECONDS), _set_cookie('', 0, AS_COOKIE)]

    def bid(self, environ, key):
        """A logged-in client's bid: checked (step, minimum, day limit), then recorded as a request for the staff."""
        import ua_auction_bids as bids
        client = current_client(environ, key)
        if client is None:
            return '401 Unauthorized', {'error': 'login'}, []
        if client.get('role') == 'manager':  # a site manager does not bid (AUTOSEARCH-003)
            return '403 Forbidden', {'error': 'manager'}, []
        try:
            lot, krw = _bid_request(environ)
        except (ValueError, KeyError, TypeError):
            return '400 Bad Request', {'error': 'request'}, []
        if not self.limits['bid'].allow(client['phone']):
            return '429 Too Many Requests', {'error': 'too_many'}, []
        try:
            bid = bids.check(client, lot, krw)
        except bids.BidError as error:
            return '400 Bad Request', {'error': str(error)}, []
        bids.request(client, bid)
        return '200 OK', {'status': 'requested', 'krw': bid['krw'], 'usd': bid['usd']}, []


    def google(self, environ, key):
        """«Увійти через Google»: by an invite (first time) or by the bound account (CABINET-FIX-001 stage 3)."""
        import ua_client_invite as invites
        import ua_client_join as join
        import ua_google_id as google
        if not self.limits['addr'].allow(environ.get('REMOTE_ADDR', '')):
            return '429 Too Many Requests', {'error': 'too_many'}, []
        try:
            data = _json_body(environ)
            token, code = str(data['credential']), str(data.get('code') or '')
        except (ValueError, KeyError, TypeError):
            return '400 Bad Request', {'error': 'request'}, []
        extra = {}
        try:
            if code:
                client, extra = join.join(code, token)
            else:
                client = join.login(token)
        except (invites.InviteError, google.GoogleError) as error:
            return '400 Bad Request', {'error': str(error)}, []
        if client is None:
            return '401 Unauthorized', {'error': 'google_unknown'}, []
        value = sign(client['phone'], _fingerprint(client), time.time() + SESSION_SECONDS, key)
        return '200 OK', dict({'client': _public(client)}, **extra), [_set_cookie(value, SESSION_SECONDS),
                                                                     _set_cookie('', 0, AS_COOKIE)]

    def act_as(self, environ, key):
        """A managing user enters `phone`'s cabinet: journal entry and the «who → whom» cookie (CABINET-FIX-001)."""
        import ua_cab_people as people
        import ua_site_roles as roles
        user = real_user(environ, key)
        if user is None:
            return '401 Unauthorized', {'error': 'login'}, []
        if user.get('role') != 'manager' or not roles.is_admin(user['phone']):
            return '403 Forbidden', {'error': 'admin'}, []
        try:
            data = _json_body(environ)
            target = people.find(str(data['phone']))
        except (ValueError, KeyError, TypeError):
            return '400 Bad Request', {'error': 'request'}, []
        if target is None:
            return '404 Not Found', {'error': 'person'}, []
        if target['phone'] == user['phone']:
            return '200 OK', {'ok': True}, [_set_cookie('', 0, AS_COOKIE)]
        if not self.limits['alerts'].allow(user['phone']):
            return '429 Too Many Requests', {'error': 'too_many'}, []
        people.record(user, target)
        value = sign('as:' + target['phone'], user['phone'], time.time() + AS_SECONDS, key)
        return '200 OK', {'acting': people.full_name(target)}, [_set_cookie(value, AS_SECONDS, AS_COOKIE)]

    def alerts(self, environ, key, action, alerts_web):
        """A logged-in user's automatic search request (AUTOSEARCH-002), limited per login."""
        client = current_client(environ, key)
        if client is None:
            return '401 Unauthorized', {'error': 'login'}, []
        try:
            data = _json_body(environ, AI_BODY if action == 'alerts/ai' else MAX_BODY)
        except (ValueError, TypeError):
            return '400 Bad Request', {'error': 'request'}, []
        if not isinstance(data, dict):
            return '400 Bad Request', {'error': 'request'}, []
        if not self.limits['alerts'].allow(client['phone']):
            return '429 Too Many Requests', {'error': 'too_many'}, []
        return alerts_web.handle(action, data, client) + ([],)


def _json_body(environ, limit=MAX_BODY):
    length = int(environ.get('CONTENT_LENGTH') or 0)
    if not 0 < length <= limit:
        raise ValueError
    return json.loads(environ['wsgi.input'].read(length))


def _bid_request(environ):
    length = int(environ.get('CONTENT_LENGTH') or 0)
    if not 0 < length <= MAX_BODY:
        raise ValueError
    data = json.loads(environ['wsgi.input'].read(length))
    return str(data['lot']), data['krw']


def mount(application):
    """The site's WSGI application with the auction client endpoints in front of it."""
    return AuctionApp(application)
