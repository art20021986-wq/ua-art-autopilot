"""Кабинет логистики на сайте: /api/logistics/* (GE-UA-CRM-001, владелец 14.12; картинки 29, 31, 32, 48, 49, 50).

WSGI-обёртка, как ua_auction_web: всё, что не /api/logistics/, идёт дальше на сайт без изменений.
Вход — тот же, что у «Мій кабінет» (cookie ua_auction, ua_auction_web.current_client / real_user).
Клиент (вошедший клиент или управляющий «от лица» клиента):
  GET  my                -> его машины, этапы, фото/видео, оплаты, уведомления
  POST seen              -> уведомления прочитаны
  POST order {car, vin, origin, dest, note} -> заявка на доставку
  GET  vin_decode?vin=   -> {brand, model, year} по VIN (vin_brand + NHTSA vPIC); не нашлось — поле пустое, клиент впишет сам
  GET  media/<id>        -> фото/видео своей машины или своего маршрута
Владелец и менеджеры сайта (role manager; видят одно и то же — владелец 12.11):
  GET  board             -> рабочий стол: шаги 1–6, GPS, маршруты, счётчики «что сделать»
  GET  stats?from=&to=   -> статистика за период
  POST pay {id, part}    -> «✅ Подтвердить» оплату (half/full/second) — дата и время ставятся сами; первая — номер UA-…
  POST accept {id}       -> этап 1 «Авто принято» (нужны фото и видео)
  POST form {ids}        -> «🔓 Сформировать» маршрут из первых по очереди машин
  POST gps {id, number}  -> «📎 Прикрепить» номер GPS
  POST stage {id, stage} -> «✅ Этап N выполнен» (2–8)
  POST ready {id}        -> этап 9 по машине: «Готово к выдаче» / «Готово к отправке в Киев»
  POST close {id}        -> «🔒 Закрыть маршрут»
  POST cancel {id}       -> убрать заявку без оплаты
  POST media_delete {id} -> ✕ убрать фото/видео
  POST upload?order=|container=&stage=&kind=&label= (тело — сам файл) -> фото/видео этапа
После каждого шага клиенту — уведомление в кабинет и в его Telegram-группу (бот @UA_artcompany_LLC_bot, украинский —
правило 24). Название торговой компании клиенту не показывается (владелец 14.12). Только стандартная библиотека.
"""
import json
import mimetypes
from pathlib import Path
import re
import secrets
import urllib.parse
import urllib.request

import ua_logistics as store

PREFIX = '/api/logistics/'
ORIGIN = 'https://www.uaart.com.ua'
MEDIA = Path('/home/Carix/logistics/media')
TOKEN = Path('/home/Carix/bot_token.txt')  # клиентский бот @UA_artcompany_LLC_bot
PAGE = 'https://www.uaart.com.ua/video/logistika.html'
MAX_JSON = 8192
LIMITS = {'photo': 15 * 1024 * 1024, 'video': 60 * 1024 * 1024}
TG_VIDEO = 20 * 1024 * 1024  # в Telegram — видео до 20 МБ (отправка идёт во время нажатия: на хостинге нет фоновых
# потоков в веб-приложении); любое видео — в кабинете
# допустимые файлы: начало файла -> (вид, расширение)
MAGIC = ((b'\xff\xd8\xff', 'photo', 'jpg'), (b'\x89PNG', 'photo', 'png'))
STAFF_POST = ('pay', 'accept', 'form', 'gps', 'stage', 'ready', 'close', 'cancel', 'media_delete')
DEST_UK = {'odesa': 'Одеса', 'kyiv': 'Київ'}
STAGES_UK = ('Прийняли авто', 'Завантаження в контейнер, Поті', 'Поті → Батумі', 'Пором Батумі → Варна',
             'Варна: вивантаження, завантаження на контейнеровоз', 'Варна → Одеса', 'Митниця, Одеса',
             'Вивантаження на спецмайданчику', 'Розкриття контейнера')
ICONS = {2: '📦', 3: '🚛', 4: '⛴', 5: '🏗', 6: '🚢', 7: '🛃', 8: '🅿', 9: '📭'}


def _sniff(head):
    for magic, kind, ext in MAGIC:
        if head.startswith(magic):
            return kind, ext
    if head[:4] == b'RIFF' and head[8:12] == b'WEBP':
        return 'photo', 'webp'
    if head[4:8] == b'ftyp':
        brand = head[8:12]
        if brand in (b'heic', b'heix', b'mif1', b'heim', b'heis'):
            return 'photo', 'heic'
        return 'video', 'mov' if brand == b'qt  ' else 'mp4'
    return None, None


# ── Telegram ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _chat(phone):
    try:
        import ua_lot_alerts as alerts
        contact = alerts.contact_of(phone)
    except Exception:
        return None
    return contact.get('chat_id') if contact else None


def _multipart(fields, files):
    boundary = secrets.token_hex(16)
    parts = []
    for name, value in fields.items():
        parts.append(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (boundary, name, value)).encode())
    for name, path in files.items():
        mime = mimetypes.guess_type(str(path))[0] or 'application/octet-stream'
        parts.append(('--%s\r\nContent-Disposition: form-data; name="%s"; filename="%s"\r\nContent-Type: %s\r\n\r\n'
                      % (boundary, name, Path(path).name, mime)).encode() + Path(path).read_bytes() + b'\r\n')
    parts.append(('--%s--\r\n' % boundary).encode())
    return b''.join(parts), 'multipart/form-data; boundary=' + boundary


def _bot(method, fields, files=None, token=None):
    token = token or TOKEN.read_text(encoding='utf-8').strip()
    url = 'https://api.telegram.org/bot%s/%s' % (urllib.parse.quote(token, safe=':'), method)
    if files:
        body, kind = _multipart(fields, files)
    else:
        body, kind = urllib.parse.urlencode(fields).encode(), 'application/x-www-form-urlencoded'
    request = urllib.request.Request(url, data=body, headers={'Content-Type': kind})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode('utf-8', errors='replace')).get('ok')


def telegram(phone, text, media_ids=(), send=None):
    """Текст и фото/видео этапа — в Telegram-группу клиента. Нет группы или ошибка — только в кабинете."""
    send = send or _bot
    chat = _chat(phone)
    if chat is None:
        return False
    try:
        send('sendMessage', {'chat_id': str(chat), 'text': text + '\n\n🔎 Кабінет логістики: ' + PAGE,
                             'disable_web_page_preview': 'true'})
        items = [store.media(i) for i in media_ids]
        photos = [m for m in items if m and m['kind'] == 'photo' and m['file'].endswith(('.jpg', '.png', '.webp'))][:10]
        if len(photos) == 1:
            send('sendPhoto', {'chat_id': str(chat)}, {'photo': MEDIA / photos[0]['file']})
        elif photos:
            files = {'p%d' % n: MEDIA / m['file'] for n, m in enumerate(photos)}
            group = [{'type': 'photo', 'media': 'attach://p%d' % n} for n in range(len(photos))]
            send('sendMediaGroup', {'chat_id': str(chat), 'media': json.dumps(group)}, files)
        for item in items:
            if item and item['kind'] == 'video' and item['size'] <= TG_VIDEO:
                send('sendVideo', {'chat_id': str(chat), 'supports_streaming': 'true'}, {'video': MEDIA / item['file']})
        return True
    except Exception:
        return False


def _car(order):
    return '%s · %s' % (order['car'], store.route_label(order['route_no'])) if order['route_no'] else order['car']


def text_uk(kind, args):
    """Тексты для Telegram-группы клиента (украинский, правило 24)."""
    if kind == 'created':
        return ('Вітаємо, %s! Вашу заявку на мультимодальну доставку авто з Грузії в Україну створено.\n🚗 %s · VIN …%s\n'
                '📍 %s → %s\nЩо далі: погодьте суму та спосіб оплати з менеджером.'
                % (args['name'], args['car'], args['vin'][-6:], args['origin_uk'], DEST_UK[args['dest']]))
    if kind == 'paid':
        return ('💳 Оплату отримано · ваш номер маршруту %s\n%s · VIN …%s\nОплачено %s $ з %s $.\n'
                'Номер присвоєно за порядком оплати — за ним ви відстежуєте авто від А до Я.\nНаступний крок: приймання авто.'
                % (args['route'], args['car'], args['vin'][-6:], args['paid'], args['price']))
    if kind == 'paid2':
        return '💳 Оплату отримано: друга половина %s $ · %s · %s.\nОплачено повністю.' % (args['amount'], args['car'], args['route'])
    if kind == 'accepted':
        return '✅ %s · %s — авто прийнято. Фото і відео — нижче та в кабінеті.' % (args['car'], args['route'])
    if kind == 'stage':
        gps = ' (за GPS)' if args.get('via') == 'gps' else ''
        return '%s %s · %s — етап %d «%s» пройдено%s.' % (ICONS.get(args['stage'], '✅'), args['car'], args['route'],
                                                          args['stage'], STAGES_UK[args['stage'] - 1], gps)
    if kind == 'ready':
        if args['dest'] == 'kyiv':
            return ('🚚 %s · %s — контейнер розкрито, авто готове до відправки в Київ.\n'
                    'Доставка в Київ — за погодженням адреси з вами.' % (args['car'], args['route']))
        return '✅ %s · %s — контейнер розкрито, авто готове до видачі.' % (args['car'], args['route'])
    return ''


ORIGIN_UK = {'Поти': 'Поті', 'Батуми': 'Батумі', 'Рустави': 'Руставі'}


def _event(order, kind, args, media_ids=(), send=None):
    """Уведомление клиенту: в кабинет и в его Telegram-группу (сразу, во время нажатия)."""
    args = dict(args, car=order['car'], route=store.route_label(order['route_no']), vin=order['vin'], dest=order['dest'],
                name=(order['name'] or '').split(' ')[0], origin_uk=ORIGIN_UK.get(order['origin'], order['origin']))
    store.notify(order['phone'], order['id'], kind, args)
    text = text_uk(kind, args)
    telegram(order['phone'], text, tuple(media_ids), send)


# ── действия ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _stage_media(order=None, container=None, stage=1):
    view = store.staff_view()
    if order is not None:
        found = next((o for o in view['orders'] if o['id'] == order), None)
        return [m['id'] for m in (found or {}).get('media', []) if m['stage'] == stage]
    found = next((c for c in view['containers'] if c['id'] == container), None)
    return [m['id'] for m in (found or {}).get('media', []) if m['stage'] == stage]


def staff_action(action, data, user, send=None):
    by = user['phone']
    if action == 'pay':
        before = store.order(data['id'])
        result = store.confirm_payment(data['id'], str(data.get('part')), by)
        after = store.order(data['id'])
        if before['route_no'] is None:
            _event(after, 'paid', {'paid': result['amount'], 'price': after['price'], 'at': result['at']},
                   send=send)
        else:
            _event(after, 'paid2', {'amount': result['amount'], 'at': result['at']}, send=send)
        return result
    if action == 'accept':
        store.accept_car(data['id'], by)
        order = store.order(data['id'])
        _event(order, 'accepted', {}, _stage_media(order=order['id'], stage=1), send=send)
        return {'ok': True}
    if action == 'form':
        ids = data.get('ids')
        if not isinstance(ids, list):
            raise store.Refused('seats')
        return {'container': store.form_container(ids, by)}
    if action == 'gps':
        store.attach_gps(data['id'], data.get('number'))
        return {'ok': True}
    if action == 'stage':
        stage = int(data['stage'])
        at = store.stage_done(data['id'], stage, by)
        media_ids = _stage_media(container=int(data['id']), stage=stage)
        for order in store.clients_of_container(data['id']):
            _event(order, 'stage', {'stage': stage, 'via': 'hand', 'at': at}, media_ids, send=send)
        return {'at': at}
    if action == 'ready':
        store.car_ready(data['id'], by)
        order = store.order(data['id'])
        _event(order, 'ready', {}, _stage_media(order=order['id'], stage=9), send=send)
        return {'ok': True}
    if action == 'close':
        store.close_route(data['id'], by)
        return {'ok': True}
    if action == 'cancel':
        store.cancel_order(data['id'])
        return {'ok': True}
    if action == 'media_delete':
        item = store.delete_media(data['id'])
        try:
            (MEDIA / item['file']).unlink()
        except OSError:
            pass
        return {'ok': True}
    raise store.Refused('not_found')


def save_upload(stream, length, query, user, folder=None):
    """Фото/видео этапа: тело — файл; вид определяется по началу файла, не по имени."""
    folder = Path(folder or MEDIA)
    stage = int(query.get('stage', ['0'])[0])
    order = query.get('order', [None])[0]
    container = query.get('container', [None])[0]
    label = query.get('label', [''])[0]
    head = stream.read(min(length, 16))
    kind, ext = _sniff(head)
    if kind is None or length > LIMITS[kind]:
        raise store.Refused('file')
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    name = '%s-%s.%s' % (store.now()[:10], secrets.token_hex(8), ext)
    target = folder / name
    left = length - len(head)
    with open(target, 'xb') as handle:
        handle.write(head)
        while left > 0:
            chunk = stream.read(min(left, 1 << 20))
            if not chunk:
                break
            handle.write(chunk)
            left -= len(chunk)
    if left:
        target.unlink()
        raise store.Refused('file')
    try:
        media_id = store.add_media(stage, kind, label, name, length, mimetypes.guess_type(name)[0] or '', user['phone'],
                                   order_id=int(order) if order else None,
                                   container_id=int(container) if container else None)
    except Exception:
        target.unlink()
        raise
    return {'id': media_id, 'kind': kind}


def decode_vin(vin, opener=urllib.request.urlopen):
    """VIN -> {brand, model, year} для формы заявки клиента.

    Переиспользует уже установленные модули: vin_brand (марка по WMI, офлайн, мгновенно) и ua_vin_decode
    (NHTSA vPIC — бесплатный официальный декодер Минтранса США, без ключа; берём только марку/модель/год, без
    обращения к базам лотов/МВС и ai-схемам). Поле, которое не удалось определить, остаётся пустым — клиент впишет
    его вручную. Неверный VIN отклоняется (Refused('vin')); остальные сбои глушатся, чтобы форма всегда работала.
    """
    vin = re.sub(r'\s', '', str(vin or '')).upper()
    if not re.fullmatch(r'[A-HJ-NPR-Z0-9]{17}', vin):
        raise store.Refused('vin')
    brand, model, year = '', '', None
    try:
        import vin_brand
        brand = vin_brand.brand(vin) or ''
    except Exception:
        pass
    try:
        import ua_vin_decode
        row = ua_vin_decode.fetch(vin, opener)
        clean = ua_vin_decode.raw_fields(row)
        model = clean.get('model') or ''
        year = clean.get('year')
        if not brand:
            make = str(row.get('Make') or '').strip()
            brand = make.title() if make else ''
    except Exception:
        pass
    return {'brand': brand, 'model': model, 'year': year}


class LogisticsApp:
    def __init__(self, application, key_path=None):
        self.application, self.key_path = application, key_path

    def __call__(self, environ, start_response):
        path = environ.get('PATH_INFO', '')
        if not path.startswith(PREFIX):
            return self.application(environ, start_response)
        action = path[len(PREFIX):]
        if action.startswith('media/') and environ.get('REQUEST_METHOD') == 'GET':
            return self.file(action[len('media/'):], environ, start_response)
        try:
            status, body = self.handle(action, environ)
        except store.Refused as refused:
            status, body = '409 Conflict', {'error': str(refused)}
        except (KeyError, ValueError, TypeError):
            status, body = '400 Bad Request', {'error': 'request'}
        data = json.dumps(body, ensure_ascii=False).encode('utf-8')
        start_response(status, [('Content-Type', 'application/json; charset=utf-8'), ('Cache-Control', 'no-store'),
                                ('Content-Length', str(len(data)))])
        return [data]

    def users(self, environ):
        import ua_auction_web as site
        key = site._key(self.key_path)
        return site.current_client(environ, key), site.real_user(environ, key)

    def handle(self, action, environ):
        method = environ.get('REQUEST_METHOD', 'GET')
        client, real = self.users(environ)
        if client is None:
            return '401 Unauthorized', {'error': 'login'}
        staff = real is not None and real.get('role') == 'manager'
        if method == 'GET':
            if action == 'my':
                return '200 OK', dict(store.client_view(client['phone']), staff=staff, name=_full_name(client, True),
                                      phone=_masked(client['phone']))
            if action == 'board' and staff:
                return '200 OK', store.staff_view()
            if action == 'stats' and staff:
                query = urllib.parse.parse_qs(environ.get('QUERY_STRING', ''))
                return '200 OK', store.stats(query['from'][0][:10], query['to'][0][:10])
            if action == 'vin_decode':
                query = urllib.parse.parse_qs(environ.get('QUERY_STRING', ''))
                return '200 OK', decode_vin((query.get('vin') or [''])[0])
            return '404 Not Found', {'error': 'not_found'}
        if method != 'POST' or environ.get('HTTP_ORIGIN') != ORIGIN:
            return '403 Forbidden', {'error': 'origin'}
        if action == 'upload':
            if not staff:
                return '403 Forbidden', {'error': 'staff'}
            query = urllib.parse.parse_qs(environ.get('QUERY_STRING', ''))
            length = int(environ.get('CONTENT_LENGTH') or 0)
            return '200 OK', save_upload(environ['wsgi.input'], length, query, real)
        if not environ.get('CONTENT_TYPE', '').startswith('application/json'):
            return '403 Forbidden', {'error': 'origin'}
        length = int(environ.get('CONTENT_LENGTH') or 0)
        if not 0 < length <= MAX_JSON:
            raise ValueError
        data = json.loads(environ['wsgi.input'].read(length))
        if not isinstance(data, dict):
            raise ValueError
        if action == 'seen':
            store.mark_seen(client['phone'])
            return '200 OK', {'ok': True}
        if action == 'order':
            if client.get('role') == 'manager':
                return '403 Forbidden', {'error': 'client'}
            order_id = store.create_order(client['phone'], _full_name(client), data, (real or client)['phone'])
            _event(store.order(order_id), 'created', {})
            return '200 OK', {'id': order_id}
        if action in STAFF_POST:
            if not staff:
                return '403 Forbidden', {'error': 'staff'}
            return '200 OK', staff_action(action, data, real)
        return '404 Not Found', {'error': 'not_found'}

    def file(self, media_id, environ, start_response):
        client, real = self.users(environ)
        item = store.media(media_id) if media_id.isdigit() else None
        staff = real is not None and real.get('role') == 'manager'
        if item is None or client is None or not (staff or store.may_see_media(client['phone'], item)):
            start_response('404 Not Found', [('Content-Type', 'text/plain'), ('Content-Length', '0')])
            return [b'']
        path = MEDIA / item['file']
        start_response('200 OK', [('Content-Type', item['mime'] or 'application/octet-stream'),
                                  ('Cache-Control', 'private, max-age=86400'), ('Content-Length', str(path.stat().st_size)),
                                  ('X-Content-Type-Options', 'nosniff')])
        return _chunks(path)


def _chunks(path):
    with open(path, 'rb') as handle:
        while True:
            chunk = handle.read(1 << 20)
            if not chunk:
                return
            yield chunk


def _full_name(client, surname_first=False):
    keys = ('surname', 'name') if surname_first else ('name', 'surname')
    return ' '.join(str(client.get(k) or '') for k in keys).strip()


def _masked(phone):
    """«+380…055», как на картинке 29; логин-имя без цифр — пусто."""
    digits = ''.join(ch for ch in str(phone) if ch.isdigit())
    return '+%s…%s' % (digits[:3], digits[-3:]) if len(digits) >= 9 else ''


def mount(application):
    """Сайт с кабинетом логистики впереди (подключается в ua_order/host.py изолированно)."""
    return LogisticsApp(application)
