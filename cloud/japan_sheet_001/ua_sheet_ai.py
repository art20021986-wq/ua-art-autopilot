"""Japanese auction sheet + car photos -> card fields (JAPAN-SHEET-001, owner 2026-11-29: «возьми с этой фотографии
абсолютно всю информацию… обрати внимание на VIN-код… цвет автомобиля, который на фотографии, тоже внеси»).

One job: one request to Claude (Anthropic Messages API, the answer bound to a JSON schema by output_config.format) with
every photo the owner sent, and a check of the answer. The model finds which photo is the auction sheet, reads all of
it (Japanese or a translated page), translates the words the way the site writes them, reads the colour of the car
from the car photos, and measures the brand strip at the bottom of each car photo (for ua_car_photo). Nothing is
guessed: an empty string or 0 means «not on the sheet». Standard library only (urllib); the key is only on the server
(/home/Carix/anthropic_api.txt, mode 600, sent by the owner to the CRM bot — ua_ai_key) and is never logged.
"""
import base64
import json
from pathlib import Path
import re
import urllib.error
import urllib.request

KEY = Path('/home/Carix/anthropic_api.txt')
URL = 'https://api.anthropic.com/v1/messages'
VERSION = '2026-10-21'
MODEL = 'claude-opus-5-5'
MAX_PHOTOS = 20
PHOTO_TYPES = ('image/jpeg', 'image/png', 'image/webp')
FUELS = ('бензин', 'дизель', 'гибрид', 'электро', 'газ')
GEARBOXES = ('автомат', 'механика', 'вариатор', 'робот')
DRIVES = ('полный', 'передний', 'задний')
CHASSIS = re.compile(r'[A-Z0-9]{2,8}-[0-9]{3,8}')  # Japanese chassis number: model code - serial (NE12-212514)
VIN = re.compile(r'[A-HJ-NPR-Z0-9]{17}')
TEXT = ('brand', 'model', 'model_code', 'chassis_no', 'vin', 'grade', 'body', 'color', 'color_photo', 'score',
        'lot_ref', 'auction', 'size_cm', 'volume_m3', 'notes')
NUMBERS = {'year': (1950, 2100), 'month': (1, 12), 'mileage_km': (1, 2000000), 'engine_cc': (50, 10000),
           'doors': (1, 7), 'seats': (1, 60)}
SYSTEM = (
    'Ты помощник автосалона UA ART (продажа авто из Японии и Кореи в Украине). Тебе прислали фото: среди них лист '
    'японского аукциона (оригинал на японском или страница сайта экспортёра с переводом) и фото самой машины. '
    'Найди лист (sheet_index — номер фото с 0; -1, если листа нет) и перенеси с него ВСЁ, что там написано. '
    'Ничего не придумывай: чего нет на листе — пустая строка или 0. '
    'brand и model — латиницей, как пишут в Европе (НИССАН ПРИМЕЧАНИЕ / ノート = Nissan Note). '
    'model_code — код модели (NE12). chassis_no — японский номер кузова «код-номер» (NE12-212514), как на листе. '
    'vin — только настоящий 17-значный VIN, если он есть; иначе пусто. '
    'fuel, gearbox, drive — только словами из списков схемы. year и month — год и месяц выпуска/регистрации. '
    'grade — комплектация (грейд), только если она написана на листе. body — тип кузова по-русски (хэтчбек, седан…). '
    'color — цвет с листа по-русски; color_photo — цвет машины по фото по-русски (пусто, если фото машины нет). '
    'score — оценка аукциона как на листе (4, 4.5, R…). lot_ref — номер лота или номер ссылки (R00572488). '
    'auction — название аукциона или сайта, если видно. size_cm — размеры «длина*ширина*высота» как на листе. '
    'volume_m3 — объём для перевозки (М3), как на листе. notes — всё остальное, что написано на листе (отметки '
    'инспектора, опции, повреждения), по-русски, коротко, через «; ». '
    'bottom_strip — для КАЖДОГО фото по порядку: доля высоты (0…0.3) полосы с логотипом или надписью продавца внизу '
    'фото, которую надо отрезать; 0, если такой полосы нет; для листа аукциона — 0.')
SCHEMA = {
    'type': 'object', 'additionalProperties': False,
    'required': ['sheet_index', 'year', 'month', 'mileage_km', 'engine_cc', 'doors', 'seats', 'fuel', 'gearbox',
                 'drive', 'bottom_strip'] + list(TEXT),
    'properties': dict(
        {key: {'type': 'string'} for key in TEXT},
        sheet_index={'type': 'integer'}, year={'type': 'integer'}, month={'type': 'integer'},
        mileage_km={'type': 'integer'}, engine_cc={'type': 'integer'}, doors={'type': 'integer'},
        seats={'type': 'integer'}, fuel={'type': 'string', 'enum': [''] + list(FUELS)},
        gearbox={'type': 'string', 'enum': [''] + list(GEARBOXES)},
        drive={'type': 'string', 'enum': [''] + list(DRIVES)},
        bottom_strip={'type': 'array', 'items': {'type': 'number'}})}


class SheetError(ValueError):
    """Codes: no_key, no_photos, failed, refused."""


def available():
    return KEY.is_file()


def _key():
    try:
        return KEY.read_text(encoding='utf-8').strip()
    except OSError:
        raise SheetError('no_key')


def request(photos):
    """Messages API body (without the key). photos: [(media_type, bytes)], in the order the owner sent them."""
    content = []
    for number, (kind, data) in enumerate(photos):
        content.append({'type': 'text', 'text': 'Фото %d' % number})
        content.append({'type': 'image', 'source': {'type': 'base64', 'media_type': kind,
                                                    'data': base64.b64encode(data).decode('ascii')}})
    content.append({'type': 'text', 'text': 'Заполни поля по листу аукциона и фото машины.'})
    return {'model': MODEL, 'max_tokens': 8000,
            'output_config': {'effort': 'medium', 'format': {'type': 'json_schema', 'schema': SCHEMA}},
            'system': SYSTEM, 'messages': [{'role': 'user', 'content': content}]}


def _text(value, limit=600):
    return ' '.join(str(value or '').split())[:limit]


def clean(answer, count):
    """The model's answer -> checked fields: words from the lists, numbers in range, chassis/VIN by their format."""
    value = {key: _text(answer.get(key)) for key in TEXT}
    for key, (low, high) in NUMBERS.items():
        number = answer.get(key)
        value[key] = number if isinstance(number, int) and not isinstance(number, bool) and low <= number <= high else 0
    for key, words in (('fuel', FUELS), ('gearbox', GEARBOXES), ('drive', DRIVES)):
        value[key] = answer.get(key) if answer.get(key) in words else ''
    chassis = value['chassis_no'].upper().replace(' ', '')
    value['chassis_no'] = chassis if CHASSIS.fullmatch(chassis) else ''
    vin = value['vin'].upper().replace(' ', '')
    value['vin'] = vin if VIN.fullmatch(vin) else ''
    index = answer.get('sheet_index')
    value['sheet_index'] = index if isinstance(index, int) and 0 <= index < count else -1
    strips = answer.get('bottom_strip') if isinstance(answer.get('bottom_strip'), list) else []
    value['bottom_strip'] = [min(max(float(s), 0.0), 0.3) if isinstance(s, (int, float)) else 0.0
                             for s in strips[:count]] + [0.0] * max(0, count - len(strips))
    if value['sheet_index'] >= 0:
        value['bottom_strip'][value['sheet_index']] = 0.0
    return value


def _call(body, timeout=120):
    http = urllib.request.Request(URL, data=json.dumps(body).encode('utf-8'), method='POST', headers={
        'content-type': 'application/json', 'x-api-key': _key(), 'anthropic-version': VERSION})
    try:
        with urllib.request.urlopen(http, timeout=timeout) as response:
            return json.loads(response.read())
    except (urllib.error.URLError, TimeoutError, ValueError):
        raise SheetError('failed')


def read(photos, call=None):
    """[(media_type, bytes)] -> checked fields (see clean). Raises SheetError."""
    photos = [(kind, data) for kind, data in photos if kind in PHOTO_TYPES and data][:MAX_PHOTOS]
    if not photos:
        raise SheetError('no_photos')
    if call is None and not available():
        raise SheetError('no_key')
    reply = (call or _call)(request(photos))
    if reply.get('stop_reason') == 'refusal':
        raise SheetError('refused')
    if reply.get('stop_reason') != 'end_turn':
        raise SheetError('failed')
    raw = next((block.get('text') for block in reply.get('content', []) if block.get('type') == 'text'), '')
    try:
        answer = json.loads(raw)
    except ValueError:
        raise SheetError('failed')
    if not isinstance(answer, dict):
        raise SheetError('failed')
    return clean(answer, len(photos))
