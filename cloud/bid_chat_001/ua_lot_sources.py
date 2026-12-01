"""Лоты аукционов Кореи, Японии и США в одном виде (AUTOSEARCH-004, владелец 29.11: «определённые аукционы»).

Одна ответственность — прочитать опубликованные списки video/<страна>/lots.json и привести лот к общему виду для
подбора и сообщения: страна, ключ лота «страна:id», марка, модель, год, пробег, топливо и цвет (слова фильтров
korea.html), цена $, день торгов, первое фото и ссылка на карточку на сайте (страница страны + #lot-ID — так же
открывает «Поделиться»). Корея и Япония уже пишут те же слова; у США топливо — текст IAAI, цвета нет.
CABINET-FIX-001 (владелец 30.11): у лота ещё оценка состояния (score: Корея — две буквы или буква+цифра, Япония —
6…R) и лоты Lotte (video/lotte/lots.json) — тоже Корея, страница korea.html.
BID-CHAT-001 (владелец 01.12, макеты 87/88): у лота ещё номер лота на аукционе (lot_no) и объём двигателя (engine_cc)
— для карточки чата ставок.
Только стандартная библиотека; файл перечитывается только когда он изменился.
"""
import json
import os
from pathlib import Path
import threading
import urllib.parse

SITE = 'https://www.uaart.com.ua'
VIDEO = Path('/home/Carix/video')
COUNTRIES = ('korea', 'japan', 'usa')
PAGES = {'korea': '/video/korea.html', 'japan': '/video/japan.html', 'usa': '/video/usa.html'}
FILES = {'korea': ('korea', 'lotte'), 'japan': ('japan',), 'usa': ('usa',)}  # папки video/<папка>/lots.json страны
FUELS = ('gasoline', 'diesel', 'hybrid', 'lpg', 'electric', 'hydrogen')
# топливо США (IAAI «Fuel Type») -> слово фильтра; первое совпадение по части слова
USA_FUEL = (('hybrid', 'hybrid'), ('electric', 'electric'), ('diesel', 'diesel'), ('hydrogen', 'hydrogen'),
            ('fuel cell', 'hydrogen'), ('propane', 'lpg'), ('cng', 'lpg'), ('lpg', 'lpg'), ('flex', 'gasoline'),
            ('gas', 'gasoline'))
_cache, _lock = {}, threading.Lock()


def fuel(country, value):
    value = str(value or '').strip().lower()
    if country != 'usa':
        return value if value in FUELS else ''
    return next((word for part, word in USA_FUEL if part in value), '')


def day(start):
    """«2026/11/18 12:00» или «2026-12-02T15:30Z» -> «2026-11-18»; '' если даты нет."""
    start = str(start or '')
    return start[:10].replace('/', '-') if len(start) >= 10 and start[4] in '/-' and start[7] in '/-' else ''


def lot(country, item):
    """Один лот в общем виде."""
    photos = item.get('photos') or []
    photo = str(photos[0]) if photos else ''
    return {'country': country, 'key': '%s:%s' % (country, item['id']), 'id': str(item['id']),
            'maker': item.get('maker') or '', 'title': item.get('title') or '', 'year': item.get('year') or 0,
            'mileage_km': item.get('mileage_km') or 0, 'fuel': fuel(country, item.get('fuel')),
            'color': item.get('color') or '', 'transmission': item.get('transmission') or '',
            'house': item.get('house') or item.get('auction') or '', 'start_usd': item.get('start_usd') or 0,
            'lot_no': str(item.get('lot_no') or ''), 'engine_cc': item.get('engine_cc') or 0,
            'score': str(item.get('score') or ''), 'damage': str(item.get('damage') or ''), 'runs': item.get('runs'),
            'day': day(item.get('auction_start')), 'auction_start': str(item.get('auction_start') or ''),
            'photo': SITE + photo if photo.startswith('/') else photo,
            'url': '%s%s#lot-%s' % (SITE, PAGES[country], urllib.parse.quote(str(item['id']), safe=''))}


def _read(country, root, folder=None):
    path = Path(root) / (folder or country) / 'lots.json'
    try:
        stamp = os.stat(path).st_mtime_ns
    except OSError:
        return []
    with _lock:
        cached = _cache.get(str(path))
        if cached and cached[0] == stamp:
            return cached[1]
    try:
        items = json.loads(path.read_bytes())['lots']
        lots = [lot(country, item) for item in items if item.get('id') is not None]
        for item in lots if folder == 'lotte' else ():
            item['house'] = item['house'] or 'Lotte Auto Auction'
    except (OSError, ValueError, KeyError, TypeError):
        return []
    with _lock:
        _cache[str(path)] = (stamp, lots)
    return lots


def lots(countries=COUNTRIES, root=None):
    """Лоты выбранных стран, ближайшие торги первыми; страна без файла — пустая."""
    found = [item for country in countries if country in COUNTRIES for folder in FILES[country]
             for item in _read(country, root or VIDEO, folder)]
    return sorted(found, key=lambda item: (item['day'] or '9', item['auction_start'], item['key']))
