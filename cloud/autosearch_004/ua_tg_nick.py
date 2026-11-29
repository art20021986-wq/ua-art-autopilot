"""«🔎 Перевірити» @нік клиента (AUTOSEARCH-004, владелец 29.11: «перед созданием группы проверить… чтобы мы с воздухом
группу не создали»).

Одна ответственность — есть ли в Telegram аккаунт с этим ником: открытая страница https://t.me/<ник> показывает имя
(og:title и блок tgme_page_title), а для свободного ника — только «Telegram: Contact @ник». Проверено 29.11 на
t.me/BotFather (есть) и t.me/zzqx_no_such_user_8812 (нет). Номер телефона так не проверить — это сможет только рабочий
аккаунт Telegram (позже). Стандартная библиотека; один запрос, таймаут 10 с; ответ кэшируется на 10 минут.
"""
import html
import re
import threading
import time
import urllib.error
import urllib.request

import ua_lot_alerts as alerts

PAGE = 'https://t.me/%s'
AGENT = 'UAART-NickCheck/1'
TITLE = re.compile(r'<meta property="og:title" content="([^"]*)"')
FREE = 'Telegram: Contact @'
CACHE_SECONDS = 600
_cache, _lock = {}, threading.Lock()


class CheckError(ValueError):
    pass


def parse(page):
    """Страница t.me -> имя аккаунта или None (ника нет)."""
    found = TITLE.search(page)
    name = html.unescape(found.group(1)).strip() if found else ''
    if 'class="tgme_page_title"' not in page or not name or name.startswith(FREE):
        return None
    return name[:80]


def _fetch(nick):
    request = urllib.request.Request(PAGE % nick[1:], headers={'User-Agent': AGENT})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.read(256 * 1024).decode('utf-8', 'replace')
    except (urllib.error.URLError, TimeoutError):
        raise CheckError('check_failed')


def check(value, fetch=None, now=None):
    """@ник -> {'nick', 'exists', 'name'}; неверный ник — AlertError('nick'), сбой сети — CheckError."""
    nick = alerts.nick(value)
    if nick is None:
        raise alerts.AlertError('nick')
    now = time.monotonic() if now is None else now
    with _lock:
        cached = _cache.get(nick.lower())
        if cached and now - cached[0] < CACHE_SECONDS:
            return cached[1]
    name = parse((fetch or _fetch)(nick))
    result = {'nick': nick, 'exists': name is not None, 'name': name or ''}
    with _lock:
        _cache[nick.lower()] = (now, result)
    return result
