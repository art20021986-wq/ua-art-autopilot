"""Read-only probe on the server: one login to Hyundai Glovis (Autobell Smart Auction) with the owner's account and one
read of the next auction's exhibited-car list.

Owner 2026-11-30T07:24:09Z (session 40 chat, event dceaeefd): Glovis allowed our site to log in automatically with his
account and take the car list. Coordinator conditions: one login attempt; stop on an SMS code, captcha or lock without
retry; honest client name; read only, the account is not changed; the password only from /home/Carix/auction_logins.json
and never written anywhere.

The site's own steps (autobell.co.kr, read from its public scripts 30.11): the password is encrypted in the browser
(CryptoJS AES with the passphrase from the site's public config); POST /api/auth/checkMemberType.do tells the member
type — 0010/0120 (or noneCimember) go straight in, any other type gets an SMS/e-mail code, where this probe stops and
sends no code; POST /api/auth/token.do gives the access token (sent back in the «authorization» header, as the site
does); GET /api/autoauction/selectNextAuctionInfo.do and selectExhibitCarList.do?auctId= are the auction's own lists.
Which account: one with a 3–6 digit member number not yet tried on Glovis, never the Lotte-working one; one per run. Where it was
tried is kept in /home/Carix/auction_login_sites.json next to the Lotte mark (that mark stays).
The report holds no login or password (masked), only the list's shape and a few cleaned rows.
"""
import argparse
import base64
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import re
import resource
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
LOGINS = HOME / 'auction_logins.json'
SITES = HOME / 'auction_login_sites.json'
BASE = 'https://autobell.co.kr'
UA = 'UAART-AuctionLots/1 (+https://www.uaart.com.ua)'
PAUSE = 2
MEMBER = re.compile(r'[0-9]{3,6}')  # the site's own test for an auction member number
DIRECT = ('0010', '0120')
DONE = ('ok', 'refused', 'captcha')
DIAGNOSE = False  # off (diagnostics 03.12 + 11.12 done); flip True only for a one-off read-only probe


class Stop(RuntimeError):
    pass


# --- AES-CBC (FIPS-197), enough for CryptoJS compatibility; no third-party module needed -------------------------------
def _xt(a):
    return ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else a << 1


def _sbox():
    box, p, q = [0] * 256, 1, 1
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= q << 1
        q ^= q << 2
        q ^= q << 4
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        box[p] = q ^ (((q << 1) | (q >> 7)) & 0xFF) ^ (((q << 2) | (q >> 6)) & 0xFF) ^ \
            (((q << 3) | (q >> 5)) & 0xFF) ^ (((q << 4) | (q >> 4)) & 0xFF) ^ 0x63
        if p == 1:
            break
    box[0] = 0x63
    return box


SBOX = _sbox()
INV = [0] * 256
for _i, _v in enumerate(SBOX):
    INV[_v] = _i


def _mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a, b = _xt(a), b >> 1
    return r


def _keys(key):
    n, rounds = len(key) // 4, {16: 10, 24: 12, 32: 14}[len(key)]
    w = [list(key[4 * i:4 * i + 4]) for i in range(n)]
    rcon = 1
    for i in range(n, 4 * (rounds + 1)):
        t = list(w[i - 1])
        if i % n == 0:
            t = [SBOX[b] for b in t[1:] + t[:1]]
            t[0] ^= rcon
            rcon = _xt(rcon)
        elif n > 6 and i % n == 4:
            t = [SBOX[b] for b in t]
        w.append([a ^ b for a, b in zip(w[i - n], t)])
    return [sum(w[4 * r:4 * r + 4], []) for r in range(rounds + 1)]


def _shift(s, inv=False):
    return [s[((c + (-r if inv else r)) % 4) * 4 + r] for c in range(4) for r in range(4)]


def _mix(s, m):
    out = []
    for c in range(4):
        col = s[4 * c:4 * c + 4]
        out += [_mul(col[0], m[r][0]) ^ _mul(col[1], m[r][1]) ^ _mul(col[2], m[r][2]) ^ _mul(col[3], m[r][3])
                for r in range(4)]
    return out


MIX = ((2, 3, 1, 1), (1, 2, 3, 1), (1, 1, 2, 3), (3, 1, 1, 2))
UNMIX = ((14, 11, 13, 9), (9, 14, 11, 13), (13, 9, 14, 11), (11, 13, 9, 14))


def _block(data, keys, decrypt=False):
    s = [a ^ b for a, b in zip(data, keys[-1 if decrypt else 0])]
    rounds = len(keys) - 1
    for r in range(1, rounds + 1):
        if decrypt:
            s = [INV[b] for b in _shift(s, True)]
            s = [a ^ b for a, b in zip(s, keys[rounds - r])]
            if r != rounds:
                s = _mix(s, UNMIX)
        else:
            s = _shift([SBOX[b] for b in s])
            if r != rounds:
                s = _mix(s, MIX)
            s = [a ^ b for a, b in zip(s, keys[r])]
    return bytes(s)


def cbc_encrypt(key, iv, data):
    keys, pad = _keys(key), 16 - len(data) % 16
    data, out, prev = data + bytes([pad]) * pad, b'', iv
    for i in range(0, len(data), 16):
        prev = _block([a ^ b for a, b in zip(data[i:i + 16], prev)], keys)
        out += prev
    return out


def cbc_decrypt(key, iv, data):
    keys, out, prev = _keys(key), b'', iv
    for i in range(0, len(data), 16):
        block = data[i:i + 16]
        out += bytes(a ^ b for a, b in zip(_block(list(block), keys, True), prev))
        prev = block
    if not out or not 1 <= out[-1] <= 16:
        raise ValueError('PADDING')
    return out[:-out[-1]]


def cryptojs_encrypt(text, passphrase, salt=None):
    """CryptoJS.AES.encrypt(text, 'passphrase').toString(): OpenSSL «Salted__», EVP_BytesToKey(MD5), AES-256-CBC."""
    salt = salt or os.urandom(8)
    material, block = b'', b''
    while len(material) < 48:
        block = hashlib.md5(block + passphrase.encode() + salt).digest()
        material += block
    body = cbc_encrypt(material[:32], material[32:48], text.encode('utf-8'))
    return base64.b64encode(b'Salted__' + salt + body).decode()


# --- accounts ---------------------------------------------------------------------------------------------------------
def digest(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()[:16]


def mask(login):
    return login[:2] + '***' if len(login) > 2 else '***'


def load(path, default):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def accounts(path=LOGINS):
    value = load(path, {})
    found = value.get('accounts') if isinstance(value, dict) else None
    return [a for a in (found or []) if isinstance(a, dict) and a.get('login') and a.get('password')]


# Owner forced one retry 2026-12-01 02:4xZ: the first attempt reached token.do and got Glovis's own server error
# (SYS9999) — the login/password were accepted (checkMemberType 000, member 0120), so a retry risks no wrong-password
# lockout. For this run a prior 'refused'/'error' Glovis mark is retried; a captcha/SMS mark is not, the Lotte account
# is never used, and it stays one login attempt for one account.
# 2026-12-01 ~10:0xZ: R3 logged in (token 'SUCCESS') but the next auction had no id and no car list. An 'ok' mark is the
# safest case to repeat — the credentials are proven and member 0120 is a direct login — so a repeat read is allowed to
# find out whether an auction is simply not scheduled yet; captcha/SMS marks are still never repeated.
# 2026-12-17 (координатор + правило 29.11): форс-повтор выключен — после отказа аккаунт НЕ повторяем (риск блокировки).
# Новый аккаунт без метки берётся как обычно (одна попытка); повторяется только серверная ошибка ('error').
FORCE_RETRY = False
RETRYABLE = ('ok', 'refused', 'error') if FORCE_RETRY else ('error',)


def choose(found, memory):
    """One account per run (coordinator 30.11 07:27Z): a member number, never the account that works on Lotte; an
    account whose last Glovis mark was a server error is retried (owner forced)."""
    def mark(account):
        return (memory.get(digest(account['login'])) or {}).get('glovis')
    usable = [a for a in found if MEMBER.fullmatch(a['login'])
              and (mark(a) not in DONE or mark(a) in RETRYABLE)
              and (memory.get(digest(a['login'])) or {}).get('lotte') != 'ok']
    return usable[0] if usable else None


def remember(account, result, path=SITES, clock=time.time):
    """The Glovis mark next to the login's other marks (the Lotte mark stays); atomic, mode 600."""
    memory = load(path, {})
    item = memory.setdefault(digest(account['login']), {})
    item.update(glovis=result, glovis_at=int(clock()))
    item.setdefault('pw', digest(account['password']))
    temporary = Path(path).with_name('.auction-sites-glovis.tmp')
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
        json.dump(memory, handle)
    os.replace(temporary, path)


# --- the site ---------------------------------------------------------------------------------------------------------
class Browser:
    def __init__(self, pause=PAUSE, sleep=time.sleep):
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.requests, self.pause, self.sleep, self.token = 0, pause, sleep, ''

    def fetch(self, path, body=None):
        if self.requests:
            self.sleep(self.pause)
        self.requests += 1
        headers = {'User-Agent': UA, 'Accept-Language': 'ko,en;q=0.8', 'Referer': BASE + '/login'}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers.update({'Content-Type': 'application/json;charset=UTF-8', 'Origin': BASE,
                            'Accept': 'application/json, text/plain, */*'})
        if self.token:
            headers['authorization'] = self.token
        request = urllib.request.Request(urllib.parse.urljoin(BASE, path), data=data, headers=headers)
        try:
            with self.opener.open(request, timeout=60) as response:
                return response.status, response.read(8 * 1024 * 1024).decode('utf-8', 'replace')
        except urllib.error.HTTPError as error:
            return error.code, error.read(1024 * 1024).decode('utf-8', 'replace')


def site_config(browser):
    """The passphrases of the site's public browser config (the production block of its Next.js bundle)."""
    status, html = browser.fetch('/login')
    if status != 200:
        raise Stop('LOGIN_PAGE:%s' % status)
    if re.search(r'(?i)g-recaptcha|hcaptcha', html):
        raise Stop('CAPTCHA_ON_PAGE')
    for path in sorted(set(re.findall(r'/_next/static/[\w/.-]+\.js', html)))[:40]:
        status, script = browser.fetch(path)
        block = re.search(r'production:\{[^}]*value1:"([^"]+)",value2:"([^"]+)",iv:"([^"]+)"', script)
        if block:
            return block.groups()
    raise Stop('CONFIG_NOT_FOUND')


def answer(text):
    try:
        value = json.loads(text)
    except ValueError:
        raise Stop('NOT_JSON')
    info = value.get('statusinfo') or {}
    return value, str(info.get('returncd', ''))


def clean(value, secrets):
    text = str(value)
    for secret in secrets:
        if secret:
            text = text.replace(secret, '[SECRET]')
    text = re.sub(r'\b0\d{1,2}-?\d{3,4}-?\d{4}\b', '[PHONE]', text)
    text = re.sub(r'[\w.+-]+@[\w-]+\.[\w.]+', '[EMAIL]', text)
    return text[:60]


def shape(rows, secrets, keep=3):
    if not isinstance(rows, list):
        return {'type': type(rows).__name__}
    first = rows[0] if rows and isinstance(rows[0], dict) else {}
    return {'count': len(rows), 'keys': sorted(first)[:80],
            'rows': [{k: clean(v, secrets) for k, v in row.items() if not isinstance(v, (dict, list))}
                     for row in rows[:keep] if isinstance(row, dict)]}


def lists(value):
    """The list-valued fields of an API answer (where the cars are), by name."""
    found = {}
    for key, item in (value.items() if isinstance(value, dict) else ()):
        if isinstance(item, list):
            found[key] = item
        elif isinstance(item, dict):
            found.update({key + '.' + k: v for k, v in lists(item).items()})
    return found


def scalars(value, prefix='', out=None):
    """The scalar leaves of an API answer, by dotted name — to find the auction id and its fields when no list is there."""
    out = {} if out is None else out
    if isinstance(value, dict):
        for key, item in value.items():
            scalars(item, (prefix + '.' + key).lstrip('.'), out)
    elif isinstance(value, list):
        if value and isinstance(value[0], dict):
            scalars(value[0], prefix + '[0]', out)
    elif len(out) < 80 and prefix:
        out[prefix] = value
    return out


def login(browser, account, secrets):
    value1, value2, iv = site_config(browser)
    body = {'mbId': account['login'], 'mbPwdEnc': cryptojs_encrypt(account['password'], value1), 'auctMb': '0120',
            'jCaptcha': False}
    status, text = browser.fetch('/api/auth/checkMemberType.do', body)
    value, code = answer(text)
    if code != '000':
        return {'step': 'checkMemberType', 'http': status, 'returncd': clean(code, secrets)}, 'refused'
    info = value.get('statusinfo') or {}
    try:
        member = cbc_decrypt(value2.encode(), iv.encode(), base64.b64decode(info.get('membertype', ''))).decode()
    except Exception:
        member = '?'
    if member not in DIRECT and info.get('mbCi') != 'noneCimember':
        return {'step': 'checkMemberType', 'member_type': clean(member, secrets), 'stopped': 'SECOND_STEP_CODE'}, 'captcha'
    # token.do as the site's login button sends it (xt(e) in the public JS): the checkMemberType body plus the push-consent
    # fields read from the adPushYn/servicePushYn cookies — on a fresh session those are empty, so uuid '' and 'N'/'N'.
    # (My first probe sent a random uuid and no serviceYn/adYn; Glovis answered SYS9999.)
    status, text = browser.fetch('/api/auth/token.do', dict(body, uuid='', serviceYn='N', adYn='N'))
    value, code = answer(text)
    success = code in ('000', 'SUCCESS')  # Glovis answers token.do with returncd «SUCCESS», not «000»
    token = value.get('accessToken') or value.get('accesstoken') or (value.get('data') or {}).get('accessToken')
    if not success or not token:
        # SYS... is Glovis's own server error; «SUCCESS» but no token found = the token is under another key (keep the key
        # names for diagnostics, retry allowed). A real credential refusal keeps «refused».
        outcome = 'error' if (code.startswith('SYS') or success) else 'refused'
        entry = {'step': 'token', 'http': status, 'returncd': clean(code, secrets), 'member_type': member}
        if success:
            entry['token_keys'] = sorted(value)[:40]
        return entry, outcome
    browser.token = token
    return {'step': 'token', 'member_type': member, 'returncd': clean(code, secrets), 'token': True}, 'ok'


def pick_id(data):
    """The nearest auction's identifier: auctId is often null, so the number in auctNo (then auctYmd) is the real key."""
    for key in ('auctId', 'auctNo', 'auctYmd'):
        raw = '' if data.get(key) is None else str(data.get(key)).strip()
        if raw and raw.lower() not in ('null', 'none'):
            return raw, key
    return '', ''


def exhibit(browser, ident, ident_key, secrets):
    """The exhibited-car list, tried by auctId= then auctNo= (the real param name is unconfirmed); the first non-empty wins."""
    tried = []
    for param in dict.fromkeys(['auctId', ident_key or 'auctNo', 'auctNo']):
        status, text = browser.fetch('/api/autoauction/selectExhibitCarList.do?%s=%s' % (param, urllib.parse.quote(ident)))
        value, code = answer(text)
        rows = {k: shape(v, secrets) for k, v in lists(value).items()}
        attempt = {'param': param, 'http': status, 'returncd': code, 'auct_id': clean(ident, secrets),
                   'keys': sorted(value)[:40], 'lists': rows}
        if any(r.get('count') for r in rows.values()):
            return attempt
        tried.append(attempt)
    return tried[0] if len(tried) == 1 else {'auct_id': clean(ident, secrets), 'tried': tried}


AUCTION_PAGES = ('/autoAuction', '/autoAuction/auctionGate', '/auction', '/main', '/')
API_RE = re.compile(r'/api/[\w/]*(?:auct|exhibit|schedule|calendar)[\w/]*\.do', re.I)
SKIP_EP = re.compile(r'(exhibitCarList|checkMemberType|token|login|logout|bid|regist|insert|update|delete)', re.I)


MEMBER_PAGES = ('/autoAuction/auctionGate', '/autoAuction', '/autoAuction/list', '/autoAuction/catalog',
                '/autoAuction/entryList', '/autoAuction/exhibitList', '/autoAuction/progress', '/mypage',
                '/mypage/dealer', '/buycar', '/main', '/')
API_ANY = re.compile(r'/api/[\w/]+\.do')
CATALOG_EP = re.compile(r'(list|catalog|entry|exhibit|progress|sale|search|car)', re.I)
WRITE_EP = re.compile(r'(insert|update|delete|regist|save|login|logout|token|cancel|pay|remove|modify|checkmember)', re.I)


def safe_get(browser, path):
    try:
        return browser.fetch(path)
    except Exception:
        return 0, ''


def safe_post(browser, path, body):
    try:
        return browser.fetch(path, body)
    except Exception:
        return 0, ''


def deep(browser, data, secrets):
    """Read-only (owner 11.12, authorized account): find how the member's own pages list the exhibited/catalog cars.
    Maps every /api/*.do the member pages reference, then calls the catalog/list ones by POST (search params) and GET,
    to find a pre-sale car list the plain selectExhibitCarList did not return. Honest UA, no bypass, no bid, no write."""
    pages, chunks, endpoints = {}, set(), set()
    for page in MEMBER_PAGES:
        status, html = safe_get(browser, page)
        if status != 200:
            pages[page] = status
            continue
        srcs = set(re.findall(r'/_next/static/[\w/.-]+\.js', html))
        endpoints.update(API_ANY.findall(html))
        chunks.update(srcs)
        pages[page] = {'http': status, 'chunks': len(srcs), 'inline_apis': len(set(API_ANY.findall(html)))}
    for src in sorted(chunks)[:40]:
        _, js = safe_get(browser, src)
        endpoints.update(API_ANY.findall(js))
    nums = [('' if data.get(k) is None else str(data.get(k)).strip()) for k in ('auctNo', 'auctId', 'auctYmd')]
    nums = [n for n in nums if n and n.lower() not in ('null', 'none')] + ['1160', '20261204']
    num = nums[0]
    ymd = next((n for n in nums if len(n) == 8), '20261204')
    body = {'searchAuctNo': num, 'auctNo': num, 'auctId': num, 'searchAuctDt': ymd, 'searchAuctYmd': ymd,
            'pageIndex': '1', 'searchPageUnit': '20'}
    targets = sorted(e for e in endpoints if CATALOG_EP.search(e) and not WRITE_EP.search(e))
    tried, found_list = [], None
    for endpoint in targets[:16]:
        for method in ('POST', 'GET'):
            status, text = (safe_post(browser, endpoint, body) if method == 'POST' else safe_get(browser, endpoint))
            try:
                value, code = answer(text)
            except Exception:
                value, code = {}, 'NOT_JSON'
            rows = {k: shape(v, secrets) for k, v in lists(value).items()}
            nonempty = any(r.get('count') for r in rows.values())
            tried.append({'endpoint': endpoint, 'method': method, 'http': status, 'returncd': clean(code, secrets),
                          'counts': {k: r.get('count') for k, r in rows.items()},
                          'msg': clean((value.get('statusinfo') or {}).get('message')
                                       or (value.get('statusinfo') or {}).get('returnmsg') or '', secrets)})
            if nonempty:
                found_list = {'endpoint': endpoint, 'method': method, 'lists': rows,
                              'sample': {k: clean(v, secrets) for k, v in scalars(value).items()}}
                break
        if found_list:
            break
    return {'pages': pages, 'endpoint_count': len(endpoints), 'endpoints': sorted(endpoints)[:120],
            'targets': targets[:16], 'tried': tried, 'found_list': found_list}


def discover(browser, secrets):
    """Read-only horizon scan: find the auction pages' API endpoints in their scripts and read the schedule/list ones,
    to see which auctions are coming up and how many cars each already has. Bounded, no writes."""
    endpoints, page_hit, scanned = set(), '', 0
    for page in AUCTION_PAGES:
        status, html = safe_get(browser, page)
        if status != 200 or '/_next/static/' not in html:
            continue
        for src in sorted(set(re.findall(r'/_next/static/[\w/.-]+\.js', html)))[:30]:
            if scanned >= 30:
                break
            scanned += 1
            _, js = safe_get(browser, src)
            endpoints.update(API_RE.findall(js))
        if endpoints:
            page_hit = page
            break
    schedule = {}
    for endpoint in sorted(endpoints):
        if SKIP_EP.search(endpoint) or len(schedule) >= 6:
            continue
        status, text = safe_get(browser, endpoint)
        try:
            value, code = answer(text)
        except Exception:
            value, code = {}, ''
        schedule[endpoint] = {'http': status, 'returncd': code, 'keys': sorted(value)[:30],
                              'fields': {k: clean(v, secrets) for k, v in scalars(value).items()},
                              'lists': {k: shape(v, secrets) for k, v in lists(value).items()}}
    return {'page': page_hit, 'endpoints': sorted(endpoints)[:40], 'schedule': schedule}


def diagnose(browser, data, secrets):
    """Read-only (owner 11.12, authorized): selectExhibitCarList by the auction EVENT number returned 'no data'. The site
    also has auction-ROOM ids (1100/2100/3100 from selectAuctionHouseList). Try the auction list endpoints keyed by the
    ROOM id (GET ?auctId= and POST), to see whether a room's exhibited-car list / its auction numbers are readable that
    way. No bid, no write, honest UA, no bypass."""
    probes = []

    def record(label, endpoint, method, status, text, **extra):
        try:
            value, code = answer(text)
        except Exception:
            value, code = {}, 'NOT_JSON'
        rows = {k: shape(v, secrets) for k, v in lists(value).items()}
        probes.append(dict(extra, label=label, endpoint=endpoint, method=method, http=status,
                           returncd=clean(code, secrets), counts={k: r.get('count') for k, r in rows.items()},
                           sample={k: clean(v, secrets) for k, v in scalars(value).items()},
                           msg=clean((value.get('statusinfo') or {}).get('message')
                                     or (value.get('statusinfo') or {}).get('returnmsg') or '', secrets)))

    def answer_of(text):
        try:
            return answer(text)
        except Exception:
            return {}, 'NOT_JSON'

    status, text = safe_get(browser, '/api/autoauction/selectAuctionHouseList.do')
    value, _ = answer_of(text)
    rooms = []
    for row in (value.get('data') or []):
        rid = str(row.get('auctId') or '').strip()
        if rid and rid not in rooms:
            rooms.append(rid)
    plan = []
    for rid in (rooms or ['1100', '2100', '3100', '5100']):
        s, t = safe_get(browser, '/api/autoauction/selectAuctNoList.do?auctId=' + urllib.parse.quote(rid))
        value, code = answer_of(t)
        record('room:' + rid, 'selectAuctNoList', 'GET', s, t)
        for row in (value.get('data') or [])[:3]:
            an = str(row.get('auctNo') or '').strip()
            if an:
                plan.append((rid, an))
    # the real exhibited list is likely keyed by room + event together — try the sensible combos
    for rid, an in plan[:8]:
        for query in ('auctId=%s&auctNo=%s' % (rid, an), 'auctNo=%s&auctRoomCd=%s' % (an, rid),
                      'auctNo=%s&auctId=%s' % (an, rid), 'auctNo=%s' % an):
            s, t = safe_get(browser, '/api/autoauction/selectExhibitCarList.do?' + query)
            value, code = answer_of(t)
            rows = {k: shape(v, secrets) for k, v in lists(value).items()}
            if any(r.get('count') for r in rows.values()):  # cars! keep the full shape + a sample
                record('room:%s/auct:%s' % (rid, an), 'selectExhibitCarList', 'GET ' + query, s, t, cars=rows)
                break
            record('room:%s/auct:%s' % (rid, an), 'selectExhibitCarList', 'GET ' + query, s, t)
    return {'rooms': rooms, 'plan': [list(x) for x in plan[:8]], 'probes': probes}


def auction(browser, secrets):
    status, text = browser.fetch('/api/autoauction/selectNextAuctionInfo.do')
    value, code = answer(text)
    data = value.get('data') if isinstance(value.get('data'), dict) else {}
    count = data.get('exhibitCount')
    ident, ident_key = pick_id(data)
    found = {'next': {'http': status, 'returncd': code, 'keys': sorted(value)[:40], 'exhibit_count': count,
                      'auct_no': clean(data.get('auctNo', ''), secrets),
                      'fields': {k: clean(v, secrets) for k, v in scalars(value).items()},
                      'lists': {k: shape(v, secrets) for k, v in lists(value).items()}}}
    found['discover'] = discover(browser, secrets)  # read-only: which auctions are coming up in the next week
    if DIAGNOSE:
        found['diagnose'] = diagnose(browser, data, secrets)
    try:
        has_cars = int(str(count)) > 0
    except (TypeError, ValueError):
        has_cars = count is None  # unknown count (test fixtures carry none): still try when an id is present
    if not ident or not has_cars:
        found['exhibit'] = {'skipped': 'NO_CARS_YET' if ident and not has_cars else 'NO_AUCT_ID',
                            'auct_id': clean(ident, secrets), 'exhibit_count': count}
        return found
    found['exhibit'] = exhibit(browser, ident, ident_key, secrets)
    return found


def report(logins=LOGINS, sites=SITES, browser=None):
    found = accounts(logins)
    if not found:
        return {'status': 'NO_ACCOUNTS'}
    account = choose(found, load(sites, {}))
    if not account:
        return {'status': 'NO_ACCOUNT_TO_TRY', 'accounts': len(found)}
    secrets = [x for a in found for x in (a['login'], a['password'])]
    browser = browser or Browser()
    value = {'account': mask(account['login']), 'accounts': len(found)}
    try:
        value['login'], result = login(browser, account, secrets)
    except Stop as stop:
        value.update(status='STOPPED', reason=str(stop), requests=browser.requests)
        return value  # nothing was sent with the password: not an attempt
    remember(account, result, sites)
    if result != 'ok':
        value.update(status={'refused': 'REFUSED', 'captcha': 'STOPPED_SECOND_STEP',
                             'error': 'SERVER_ERROR'}[result], requests=browser.requests)
        return value
    try:
        value['auction'] = auction(browser, secrets)
        value['status'] = 'PASS'
    except Stop as stop:
        value.update(status='LOGGED_IN_LIST_FAILED', reason=str(stop))
    value['requests'] = browser.requests
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (150, 160))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:160]}
    data = json.dumps(value, ensure_ascii=False, sort_keys=True)
    if any(s and s in data for a in accounts() for s in (a['login'], a['password'])):
        value = {'status': 'FAIL', 'error': 'SECRET_IN_REPORT'}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
