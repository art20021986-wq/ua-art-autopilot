"""Локальный показ страниц кабинета логистики на тестовых данных (для проверки и снимков; на сайт не ставится).

python3 demo.py PORT FOLDER — база и файлы во FOLDER; вход: cookie who=c1 (клиент) или who=m1 (менеджер).
"""
import sys
import types
from pathlib import Path
from wsgiref.simple_server import make_server, WSGIRequestHandler

sys.path.insert(0, str(Path(__file__).parent))
import ua_logistics as store  # noqa: E402

USERS = {'c1': {'phone': '380671234055', 'name': 'Иван', 'surname': 'Петренко'},
         'c2': {'phone': '380501112233', 'name': 'Андрей', 'surname': 'Мельник'},
         'm1': {'phone': '380636067740', 'name': 'Владелец', 'surname': '', 'role': 'manager'}}
JPG = (Path(__file__).parent / 'fixtures' / 'demo.jpg')


def who(environ):
    for part in environ.get('HTTP_COOKIE', '').split(';'):
        key, _, value = part.strip().partition('=')
        if key == 'who':
            return USERS.get(value)
    return None


def seed(folder):
    import ua_logistics_web as web
    store.DB = folder / 'demo.db'
    web.MEDIA = folder / 'media'
    web.MEDIA.mkdir(parents=True, exist_ok=True)
    web._bot = lambda *a, **k: True
    if store.DB.exists():
        return
    photo = JPG.read_bytes() if JPG.exists() else b'\xff\xd8\xff\xe0' + b'0' * 100
    (web.MEDIA / 'p.jpg').write_bytes(photo)
    (web.MEDIA / 'v.mp4').write_bytes(b'\x00\x00\x00\x18ftypmp42' + b'0' * 100)
    c1, c2, m = USERS['c1']['phone'], USERS['c2']['phone'], USERS['m1']['phone']

    def media(stage, order=None, container=None, labels=('спереди', 'сзади', 'салон')):
        for label in labels:
            store.add_media(stage, 'photo', label, 'p.jpg', 10, 'image/jpeg', m, order_id=order, container_id=container)
        store.add_media(stage, 'video', 'видео', 'v.mp4', 10, 'video/mp4', m, order_id=order, container_id=container)

    cars = [('Toyota Camry 2021', c1, 'kyiv', 'Поти'), ('Honda Accord 2020', c1, 'odesa', 'Рустави'),
            ('Mazda CX-5 2020', c2, 'odesa', 'Батуми'), ('Kia Sportage 2021', c2, 'kyiv', 'Поти')]
    NAMES = {c1: 'Иван Петренко', c2: 'Андрей Мельник'}
    ids = []
    for n, (car, phone, dest, origin) in enumerate(cars):
        ids.append(store.create_order(phone, NAMES[phone], {'car': car, 'vin': 'JTDBR32E%09d' % (n + 1), 'origin': origin,
                                                   'dest': dest}, phone))
    store.confirm_payment(ids[0], 'half', m)
    store.confirm_payment(ids[2], 'full', m)
    store.confirm_payment(ids[3], 'half', m)
    store.confirm_payment(ids[1], 'full', m)
    for oid in (ids[0], ids[2], ids[3]):
        media(1, order=oid)
        store.accept_car(oid, m)
    cid = store.form_container([ids[0], ids[2], ids[3]], m)
    store.attach_gps(cid, '357 210 058')
    media(2, container=cid, labels=('погрузка', 'контейнер'))
    store.stage_done(cid, 2, m)
    store.stage_done(cid, 3, 'gps', via='gps')
    media(4, container=cid, labels=('паром', 'паром', 'паром'))
    store.stage_done(cid, 4, 'gps', via='gps')
    for oid, kind, args in ((ids[0], 'paid', {'route': 'UA-0001', 'car': 'Toyota Camry 2021'}),
                            (ids[0], 'accepted', {'route': 'UA-0001', 'car': 'Toyota Camry 2021'}),
                            (ids[1], 'paid', {'route': 'UA-0004', 'car': 'Honda Accord 2020'}),
                            (ids[0], 'stage', {'route': 'UA-0001', 'car': 'Toyota Camry 2021', 'stage': 4, 'via': 'gps'})):
        store.notify(c1, oid, kind, args)


def app(folder):
    import ua_logistics_web as web
    site = types.ModuleType('ua_auction_web')
    site._key = lambda path=None: b'k'
    site.current_client = lambda environ, key: who(environ)
    site.real_user = lambda environ, key: who(environ)
    sys.modules['ua_auction_web'] = site
    alerts = types.ModuleType('ua_lot_alerts')
    alerts.contact_of = lambda phone: None
    sys.modules['ua_lot_alerts'] = alerts
    seed(folder)
    pages = Path(__file__).parent

    def static(environ, start_response):
        name = environ.get('PATH_INFO', '').rsplit('/', 1)[-1]
        path = pages / name
        if name.endswith('.html') and path.exists():
            body = path.read_bytes()
            start_response('200 OK', [('Content-Type', 'text/html; charset=utf-8')])
            return [body]
        start_response('404 Not Found', [('Content-Type', 'text/plain')])
        return [b'']
    return web.LogisticsApp(static)


if __name__ == '__main__':
    port, folder = int(sys.argv[1]), Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    import ua_logistics_web
    ua_logistics_web.ORIGIN = 'http://127.0.0.1:%d' % port
    WSGIRequestHandler.log_message = lambda *a: None
    make_server('127.0.0.1', port, app(folder)).serve_forever()
