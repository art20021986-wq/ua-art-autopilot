"""Проверка входа через Google: ID-токен (JWT, RS256) от кнопки Google Identity Services (CABINET-FIX-001 этап 3).

Как велит Google (developers.google.com/identity/gsi/web/guides/verify-google-id-token): подпись — открытыми ключами
Google (www.googleapis.com/oauth2/v3/certs, кэш по Cache-Control), «aud» — наш Client ID, «iss» — accounts.google.com,
срок «exp» не истёк, почта подтверждена. RSA-проверка PKCS#1 v1.5 с SHA-256 — стандартной библиотекой (pow), без
сторонних пакетов. Client ID — /home/Carix/auction_clients/google_client_id.txt (не секрет; нет файла — вход выключен).
"""
import base64
import hashlib
import json
from pathlib import Path
import re
import threading
import time
import urllib.request

CERTS = 'https://www.googleapis.com/oauth2/v3/certs'
CLIENT_FILE = Path('/home/Carix/auction_clients/google_client_id.txt')
ISSUERS = ('accounts.google.com', 'https://accounts.google.com')
# DigestInfo для SHA-256 (RFC 8017, 9.2): префикс перед хэшем в подписи PKCS#1 v1.5
SHA256_PREFIX = bytes.fromhex('3031300d060960864801650304020105000420')
SKEW = 60  # секунд допуска часов
_keys, _lock = {'until': 0, 'keys': {}}, threading.Lock()


class GoogleError(ValueError):
    pass


def client_id(path=None):
    """Client ID владельца или '' (вход через Google ещё не включён)."""
    try:
        value = Path(path or CLIENT_FILE).read_text(encoding='utf-8').strip()
    except OSError:
        return ''
    return value if re.fullmatch(r'[0-9]+-[0-9a-z]+\.apps\.googleusercontent\.com', value) else ''


def _b64(part):
    return base64.urlsafe_b64decode(part + '=' * (-len(part) % 4))


def _int(part):
    return int.from_bytes(_b64(part), 'big')


def keys(fetch=None, now=None):
    """{kid: (n, e)} открытых ключей Google; перечитываются, когда истёк срок кэша."""
    now = time.time() if now is None else now
    with _lock:
        if _keys['until'] > now and _keys['keys']:
            return _keys['keys']
    raw, max_age = (fetch or _fetch)()
    value = {k['kid']: (_int(k['n']), _int(k['e'])) for k in json.loads(raw)['keys'] if k.get('alg', 'RS256') == 'RS256'}
    with _lock:
        _keys.update(until=now + max(60, min(max_age, 86400)), keys=value)
    return value


def _fetch():
    with urllib.request.urlopen(urllib.request.Request(CERTS, headers={'User-Agent': 'UAART-site/1'}), timeout=15) as r:
        found = re.search(r'max-age=(\d+)', r.headers.get('Cache-Control', ''))
        return r.read(65536), int(found.group(1)) if found else 3600


def _rsa_ok(message, signature, n, e):
    size = (n.bit_length() + 7) // 8
    if len(signature) != size:
        return False
    block = pow(int.from_bytes(signature, 'big'), e, n).to_bytes(size, 'big')
    digest = SHA256_PREFIX + hashlib.sha256(message).digest()
    expected = b'\x00\x01' + b'\xff' * (size - len(digest) - 3) + b'\x00' + digest
    return block == expected


def verify(token, audience=None, fetch=None, now=None):
    """Проверенный токен -> {'subject', 'email', 'name'}; иначе GoogleError."""
    audience = audience or client_id()
    if not audience:
        raise GoogleError('google_off')
    try:
        head, body, signature = str(token).split('.')
        header, claims = json.loads(_b64(head)), json.loads(_b64(body))
        sig = _b64(signature)
    except (ValueError, TypeError):
        raise GoogleError('google_token') from None
    if header.get('alg') != 'RS256':
        raise GoogleError('google_token')
    key = keys(fetch, now).get(header.get('kid'))
    if key is None or not _rsa_ok((head + '.' + body).encode(), sig, *key):
        raise GoogleError('google_token')
    now = time.time() if now is None else now
    if (claims.get('aud') != audience or claims.get('iss') not in ISSUERS or not claims.get('sub')
            or float(claims.get('exp', 0)) + SKEW < now or float(claims.get('iat', now)) - SKEW > now):
        raise GoogleError('google_token')
    if claims.get('email_verified') not in (True, 'true') or not claims.get('email'):
        raise GoogleError('google_email')
    return {'subject': str(claims['sub']), 'email': str(claims['email'])[:120], 'name': str(claims.get('name') or '')[:80]}
