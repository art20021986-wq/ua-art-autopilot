"""«🤖 ИИ-пошук» (AUTOSEARCH-004, владелец 29.11: «Графа называется ИИ пошук… по фотографии, по описанию… чтобы работало
сразу»): пожелание клиента (текст и/или фото) -> параметры запроса (марка, модель, годы, пробег, цена, топливо, цвет).

Одна ответственность — один запрос к Claude (Anthropic Messages API, модель claude-opus-5-5, ответ строго по JSON-схеме
— output_config.format) и проверка ответа: марка и модель — только из списков опубликованных лотов, остальное — из слов
фильтров. Менеджер видит предложенные параметры в форме и сохраняет сам. Стандартная библиотека (urllib), без SDK
(правило проекта: без сторонних библиотек, если можно). Ключ — только на сервере, /home/Carix/anthropic_api.txt (600),
его присылает владелец CRM-боту (ua_ai_key). Не больше DAILY запросов в сутки на менеджера (расход под контролем).
"""
import base64
import datetime
import json
from pathlib import Path
import threading
import urllib.error
import urllib.request

import ua_lot_alerts as alerts

KEY = Path('/home/Carix/anthropic_api.txt')
URL = 'https://api.anthropic.com/v1/messages'
VERSION = '2026-10-21'
MODEL = 'claude-opus-5-5'
DAILY = 100
PHOTO_LIMIT = 450 * 1024  # байт после уменьшения в браузере
PHOTO_TYPES = ('image/jpeg', 'image/png', 'image/webp')
SYSTEM = ('Ты помощник автосалона UA ART: подбираешь машины с аукционов Кореи, Японии и США. По пожеланию клиента '
          '(текст и/или фото машины) заполни параметры поиска. Марку и модель бери только из списка ниже, точно как '
          'написано; если подходящей нет — пустая строка. Если на фото машина — определи марку и модель по фото. '
          'Число 0 и пустая строка значат «любой». Цена — в долларах США. В note — одно короткое предложение по-русски: '
          'что ищет клиент.')
SCHEMA = {'type': 'object', 'additionalProperties': False,
          'required': ['maker', 'title', 'year_from', 'year_to', 'km_max', 'usd_max', 'fuel', 'color', 'note'],
          'properties': {'maker': {'type': 'string'}, 'title': {'type': 'string'},
                         'year_from': {'type': 'integer'}, 'year_to': {'type': 'integer'},
                         'km_max': {'type': 'integer'}, 'usd_max': {'type': 'integer'},
                         'fuel': {'type': 'string', 'enum': [''] + list(alerts.FUELS)},
                         'color': {'type': 'string', 'enum': [''] + list(alerts.COLORS)},
                         'note': {'type': 'string'}}}
_used, _lock = {}, threading.Lock()


class AIError(ValueError):
    pass


def available():
    return KEY.is_file()


def _key():
    try:
        return KEY.read_text(encoding='utf-8').strip()
    except OSError:
        raise AIError('ai_key')


def _count(manager_phone, today=None):
    today = today or datetime.date.today().isoformat()
    with _lock:
        day, used = _used.get(manager_phone, (today, 0))
        used = used if day == today else 0
        if used >= DAILY:
            raise AIError('ai_limit')
        _used[manager_phone] = (today, used + 1)


def photo(data_url):
    """«data:image/jpeg;base64,…» -> (тип, base64) или None; лишнее — ошибка."""
    if not data_url:
        return None
    head, _, body = str(data_url).partition(',')
    kind = head[5:].split(';')[0] if head.startswith('data:') else ''
    if kind not in PHOTO_TYPES or ';base64' not in head:
        raise AIError('ai_photo')
    try:
        size = len(base64.b64decode(body, validate=True))
    except ValueError:
        raise AIError('ai_photo')
    if not 0 < size <= PHOTO_LIMIT:
        raise AIError('ai_photo')
    return kind, body


def request(text, picture, makers):
    """Тело запроса к Messages API (без ключа)."""
    catalogue = '\n'.join('%s: %s' % (maker, ', '.join(titles)) for maker, titles in sorted(makers.items()))
    content = []
    if picture:
        content.append({'type': 'image', 'source': {'type': 'base64', 'media_type': picture[0], 'data': picture[1]}})
    content.append({'type': 'text', 'text': 'Пожелание клиента: %s' % (text or '(только фото)')})
    return {'model': MODEL, 'max_tokens': 4000, 'output_config': {'effort': 'low',
                                                                  'format': {'type': 'json_schema', 'schema': SCHEMA}},
            'system': SYSTEM + '\n\nМарки и модели на аукционах сейчас:\n' + catalogue,
            'messages': [{'role': 'user', 'content': content}]}


def clean(answer, makers):
    """Ответ модели -> параметры формы: марка/модель только из списков, числа в пределах, слова фильтров."""
    maker = answer.get('maker') if answer.get('maker') in makers else ''
    titles = makers.get(maker) or [t for ts in makers.values() for t in ts]
    title = answer.get('title') if answer.get('title') in titles else ''
    if title and not maker:
        maker = next(m for m, ts in makers.items() if title in ts)
    value = {'maker': maker, 'title': title, 'note': ' '.join(str(answer.get('note') or '').split())[:300]}
    for key in alerts.NUMBERS:
        number = answer.get(key)
        value[key] = number if isinstance(number, int) and 0 < number <= 10**7 else 0
    value['fuel'] = answer.get('fuel') if answer.get('fuel') in alerts.FUELS else ''
    value['color'] = answer.get('color') if answer.get('color') in alerts.COLORS else ''
    return value


def _call(body, timeout=90):
    http = urllib.request.Request(URL, data=json.dumps(body).encode('utf-8'), method='POST', headers={
        'content-type': 'application/json', 'x-api-key': _key(), 'anthropic-version': VERSION})
    try:
        with urllib.request.urlopen(http, timeout=timeout) as response:
            return json.loads(response.read())
    except (urllib.error.URLError, TimeoutError, ValueError):
        raise AIError('ai_failed')


def suggest(manager_phone, text, data_url, makers, call=None):
    """Пожелание -> параметры формы. Ошибки: ai_key, ai_limit, ai_photo, ai_empty, ai_failed."""
    text = ' '.join(str(text or '').split())[:1000]
    picture = photo(data_url)
    if not (text or picture):
        raise AIError('ai_empty')
    if not available():
        raise AIError('ai_key')
    _count(manager_phone)
    reply = (call or _call)(request(text, picture, makers))
    if reply.get('stop_reason') != 'end_turn':
        raise AIError('ai_failed')
    raw = next((block.get('text') for block in reply.get('content', []) if block.get('type') == 'text'), '')
    try:
        return clean(json.loads(raw), makers)
    except (ValueError, TypeError, AttributeError):
        raise AIError('ai_failed')
