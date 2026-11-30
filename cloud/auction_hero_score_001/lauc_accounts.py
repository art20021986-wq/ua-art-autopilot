"""The auction accounts the owner gave «🔑 Доступ к аукционам» and what each login did (AUCTION-AUTO-001).

LOGINS (written by the CRM form ua_auction_login, mode 600): {"accounts": [{"login", "password"}]}.
SITES (mode 600): {sha(login): {"lotte": "ok" | "refused" | "captcha" | "error", "pw": sha(password)[:16], "at": …}}.
Rule (coordinator 29.11): one attempt per login, password and site; never again after a refusal with the same password
(a new password is a new attempt); a login that works is used only there. Shared by the bot check and the collector;
the probe of 29.11 wrote the same file ({"lotte": "ok"} without "pw" — kept as it is).
"""
import hashlib
import json
import os
from pathlib import Path
import time

LOGINS = Path('/home/Carix/auction_logins.json')
SITES = Path('/home/Carix/auction_login_sites.json')
DONE = ('ok', 'refused', 'captcha')  # an attempt that counts; 'error' (the site failed) may be tried again


def digest(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()[:16]


def mask(login):
    return login[:2] + '***' if len(login) > 2 else '***'


def logins(path=None):
    try:
        value = json.loads(Path(path or LOGINS).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    found = value.get('accounts') if isinstance(value, dict) else None
    return [a for a in (found or []) if isinstance(a, dict) and a.get('login') and a.get('password')]


def sites(path=None):
    try:
        value = json.loads(Path(path or SITES).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def save(value, path=None):
    path = Path(path or SITES)
    temporary = path.with_name('.' + path.name + '.tmp')
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
        json.dump(value, handle, sort_keys=True)
    os.replace(temporary, path)


def entry(memory, account):
    return memory.get(digest(account['login'])) or {}


def tried(memory, account, site='lotte'):
    """True when this login with this password already had its attempt on the site."""
    item = entry(memory, account)
    if item.get(site) not in DONE:
        return False
    if item.get('pw') is None:  # the 29.11 probe kept no password mark: its «ok» stands, anything else gets one try
        return item.get(site) == 'ok'
    return item['pw'] == digest(account['password'])


def record(account, result, site='lotte', path=None, clock=time.time):
    memory = sites(path)
    memory[digest(account['login'])] = {site: result, 'pw': digest(account['password']), 'at': int(clock())}
    save(memory, path)


def working(path_logins=None, path_sites=None, site='lotte'):
    """The accounts whose login works on the site, with this password."""
    memory = sites(path_sites or SITES)
    return [a for a in logins(path_logins or LOGINS) if entry(memory, a).get(site) == 'ok' and tried(memory, a, site)]
