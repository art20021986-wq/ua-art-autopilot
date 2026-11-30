"""«💵 Цены услуг» (SERVICE-PRICES-001, owner 2026-11-30, mockup 69 «да»): what each step of a car order costs, per
country, top to bottom. First «Покупка авто» — the service (600 $, coordinator.md «Факты»), +100 $ for every full
10 000 $ of the car price above 15 000 $; the wholesale client pays 20 % less for this service only (owner 30.11).
Korea's logistics steps are the numbers the home page already shows (ua_kr_prices_store, the current month); a change
here writes the current month there, so the site and the CRM stay one source. Japan has the same steps; its prices
are empty («уточнить») until the owner sets them. «Что входит» — the owner's own text per step.
The rest lives in /home/Carix/auction_clients/service_prices.json (600, not public). No Telegram here.
"""
import json
import os
from pathlib import Path
import tempfile

import ua_kr_prices_store as korea

PATH = Path('/home/Carix/auction_clients/service_prices.json')
COUNTRIES = (('kr', '🇰🇷 Корея'), ('jp', '🇯🇵 Япония'))
STEPS = (('purchase', 'Покупка авто'), ('fob', 'FOB — до порта'), ('container', 'Контейнер'), ('port', 'Порт Грузии'),
         ('truck', 'Автовоз Грузия — Киев'), ('broker', 'Брокер'), ('cert', 'Сертификация'))
PURCHASE = 600  # the service, approved 12–13.11
FROM, STEP, PLUS = 15000, 10000, 100  # owner 30.11: above 15 000 $, every 10 000 $ — +100 $
WHOLESALE = 20  # % off the purchase service for a wholesale client (owner 30.11)
LIMIT = 100000
NOTE = 500


class PriceError(ValueError):
    pass


def purchase_price(base, car_usd=0):
    """The purchase service for a car of `car_usd`: base + 100 $ for every full 10 000 $ above 15 000 $."""
    return base + max(0, (int(car_usd) - FROM) // STEP) * PLUS


def wholesale(price):
    return price * (100 - WHOLESALE) // 100


def _load(path=None):
    try:
        data = json.loads(Path(path or PATH).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {'prices': {}, 'notes': {}}
    if not isinstance(data, dict):
        raise PriceError('file')
    return {'prices': dict(data.get('prices') or {}), 'notes': dict(data.get('notes') or {})}


def _save(data, path=None):
    path = Path(path or PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix='.service-prices-')
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
            json.dump(data, handle, ensure_ascii=False, sort_keys=True, indent=1)
        os.chmod(name, 0o600)
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def _korea_now(today):
    months = korea.load(korea.PATH)
    live = korea.live_month(months, today)
    return dict(months[live]) if live else dict(korea.DEFAULTS)


def prices(country, today, path=None):
    """{step: whole dollars or None («уточнить»)} in STEPS order."""
    own = _load(path)['prices']
    value = {key: own.get('%s:%s' % (country, key)) for key, _ in STEPS}
    if country == 'kr':
        value.update(_korea_now(today))
        value['purchase'] = own.get('kr:purchase', PURCHASE)
    return value


def notes(country, path=None):
    own = _load(path)['notes']
    return {key: own.get('%s:%s' % (country, key), '') for key, _ in STEPS}


def set_price(country, key, text, today, path=None):
    """The owner's number for one step -> the saved number. Korea's logistics go to the home page file (this month)."""
    if country not in dict(COUNTRIES) or key not in dict(STEPS):
        raise PriceError('step')
    raw = ''.join(str(text).split()).replace('$', '')
    if not raw.isdigit() or len(raw) > 6:
        raise PriceError('format')
    number = int(raw)
    if number > LIMIT:
        raise PriceError('limit')
    if country == 'kr' and key in korea.KEYS:
        current = _korea_now(today)
        current[key] = number
        korea.save_month('%04d-%02d' % (today.year, today.month), current, korea.PATH)
        return number
    data = _load(path)
    data['prices']['%s:%s' % (country, key)] = number
    _save(data, path)
    return number


def set_note(country, key, text, path=None):
    if country not in dict(COUNTRIES) or key not in dict(STEPS):
        raise PriceError('step')
    value = ' '.join(str(text).split())[:NOTE]
    data = _load(path)
    if value:
        data['notes']['%s:%s' % (country, key)] = value
    else:
        data['notes'].pop('%s:%s' % (country, key), None)
    _save(data, path)
    return value
