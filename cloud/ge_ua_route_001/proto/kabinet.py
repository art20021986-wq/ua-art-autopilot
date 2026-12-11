# Кликабельный макет кабинета владельца (владелец 11.12, замечания 1–7). Одна страница, без сайта и CRM.
# Сборка: python3 kabinet.py → kabinet_vladelca.html
import re, html as H
D = '..'
st = re.search(r'<style>(.*?)</style>', open(f'{D}/step49.html').read(), re.S).group(1)
st += re.search(r'(\.kv\{.*?\.nx\{[^}]*\})', open(f'{D}/step42.html').read(), re.S).group(1)
st += re.search(r'(\.zc\{.*?\.zc \.b\{[^}]*\})', open(f'{D}/step42.html').read(), re.S).group(1)
st += '''
body{margin:0!important;padding:0!important;width:auto!important;background:#f5f0ea}
.bar{position:sticky;top:0;z-index:5;display:flex;gap:8px;align-items:center;padding:10px 12px;background:#5e1230;color:#fff}
.bar b{flex:1;font-size:15px}.bar button{font:inherit;font-weight:800;font-size:13px;border:0;border-radius:10px;padding:7px 11px;background:#f4b740;color:#1f0610}
.note{font-size:12px;text-align:center;color:#4a2a34;padding:6px}
.scr{display:none;max-width:520px;margin:0 auto;padding:10px}.scr.on{display:block}
.ph{width:auto!important}[data-go],[data-t]{cursor:pointer}
.toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);max-width:90%;background:#14532d;color:#fff;font-weight:700;font-size:14px;border-radius:14px;padding:12px 16px;display:none;z-index:9;text-align:center}
.th b{width:58px}.th b.e{background:#fff;border:2px dashed #c9b3ba;color:#8a6f78}
.mand{display:inline-block;font-size:10.5px;font-weight:800;color:#b91c1c;border:1px solid #b91c1c;border-radius:8px;padding:1px 6px;margin-left:4px}
.via{font-size:10.5px;color:#1e3a8a;font-weight:700}
.inp2{margin-top:5px;background:#fff;border:2px solid #5e1230;border-radius:10px;padding:10px;font-size:14px;font-weight:800;color:#1f0610}
.tbl{width:100%;border-collapse:collapse;margin-top:8px;font-size:12px;background:#fff;border-radius:12px;overflow:hidden}
.tbl td,.tbl th{padding:7px 8px;border-bottom:1px solid #eadde1;text-align:left}.tbl th{background:#f4ecee;font-size:11px}
.chips{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}.chips span{border:1px solid #c9b3ba;border-radius:14px;padding:5px 10px;font-size:12px;font-weight:700;color:#5e1230;background:#fff}.chips span.on{background:#5e1230;color:#fff;border-color:#5e1230}
.big{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:10px}.big div{background:#fff;border:1px solid #d9c3ca;border-radius:14px;padding:10px;text-align:center;font-size:11.5px;color:#4a2a34}.big div b{display:block;font-size:24px;color:#1f0610}
.red{box-shadow:0 0 0 3px #b91c1c}
'''
HD = '<div class="cxt"><div class="wm">КАБИНЕТ ВЛАДЕЛЬЦА<small>ГРУЗИЯ → УКРАИНА</small></div><div class="lang cxl"><b>RU</b> · UA · GE</div></div>'
def g(t): return f' data-go="{t}"'
def tt(t): return f' data-t="{H.escape(t)}"'
def th(items): return '<div class="th">' + ''.join(f'<b class="{c}"><em>{i}</em>{l}</b>' for i, l, c in items) + '</div>'
P6 = [('🚗', 'спереди', ''), ('🚗', 'сзади', ''), ('🚗', 'слева', ''), ('🚗', 'справа', ''), ('💺', 'салон', ''), ('▶', 'видео', 'v')]
E6 = [('＋', l, 'e') for _, l, _ in P6]
def title(n, t, sub=''): 
    num = f'<span class="num" style="display:inline-flex;width:32px;height:32px;font-size:17px;vertical-align:middle;margin-right:6px">{n}</span>' if n else ''
    return f'<div class="tl3">{num}{t}</div>' + (f'<div class="sub2">{sub}</div>' if sub else '')
def chip(n, t): return f'<div class="stp"><b>{n}</b>ШАГ {n} · {t}</div>'
TD = lambda t: f'<div class="todo">{t}</div>'
I = lambda t: f'<div class="inf">{t}</div>'
def row(n, ic, t, sm, badge, go, red=False):
    nb = f'<div class="nn2">{n}</div>' if n else ''
    return f'<div class="it2{" red" if red else ""}"{g(go)}><div class="ic2">{nb}{ic}</div><div class="tx2"><b>{t}</b><small>{sm}</small></div>{badge}<div class="ar2">›</div></div>'
def item(n, t, sm, b, go):
    cls = 'inf' if b == 'заявка' else 'todo'
    return (f'<div class="vc"{g(go)} style="display:flex;align-items:center;gap:9px"><div class="num" style="flex:none">{n}</div>'
            f'<div style="flex:1"><div class="a"><span>{t}</span></div><div class="b">{sm}</div></div><span class="{cls}">{b}</span><span class="ar2">›</span></div>')
S = {}
# ── главная
S['home'] = ('Главная', '''<div class="tb"><div><div class="hi" style="margin:0">Мой кабинет</div><div class="dt">Четверг, 17 декабря</div></div><div class="bell"''' + g('bell') + '''>🔔<i>6</i></div></div>
 <div class="sum"><div class="r"''' + g('todo') + '''><b>7</b>дел на сегодня</div><div''' + g('zo') + '''><b>5</b>заявки и оплаты</div><div''' + g('s5') + '''><b>3</b>маршрута в пути</div><div''' + g('s6') + '''><b>1</b>к раскрытию</div></div>
 <div class="sec2"><div class="sh2">Грузия · до отправки <span>шаги 1–4</span></div>''' +
 row(1, '📝', 'Заявки', '2 новые · ждут оплаты', I('2'), 's1') + row(2, '💳', 'Оплаты', '1-я и 2-я половина · подтвердить', TD('подтвердить · 3'), 's2') +
 row(3, '🚗', 'Оформление авто', 'фото, видео, документы → «Авто принято»', TD('принять · 1'), 's3') + row(4, '📦', 'Формирование контейнера', 'очередь · места 1–5 · «Сформировать»', TD('сформировать · 1'), 's4') + '''</div>
 <div class="sec2"><div class="sh2 b">В пути <span>GPS · шаг 5</span></div>''' +
 row('', '📡', 'GPS', 'маршрут № 006 — нужен номер GPS', TD('ввести номер · 1'), 'gps', True) + row(5, '🗺', 'Контейнеры в пути', '3 маршрута · этапы, фото и видео', TD('фото и видео · 1'), 's5') + '''</div>
 <div class="sec2"><div class="sh2 g">Украина · раскрытие контейнера <span>шаг 6</span></div>''' +
 row(6, '📭', 'Раскрытие контейнера', 'фото по каждой машине → к выдаче / в Киев', TD('раскрыть · 1'), 's6') + '''</div>
 <div class="sec2"><div class="sh2 m">Архив и статистика <span>смотреть</span></div>''' +
 row('', '📚', 'Мультимодальные маршруты', 'все маршруты · машины · история · сроки', '', 'arch') + row('', '📊', 'Статистика', 'за период: закрытые, в пути, всего', '', 'stat') + '''</div>
 <div class="nb">Красная метка — что сделать и сколько раз. Колокольчик — только для информации.</div>''')
S['bell'] = ('Уведомления', title('', '🔔 Уведомления · 6', 'Только для информации — ничего нажимать не нужно') + ''.join(
    f'<div class="vc"{g(go)}><div class="a"><span>{t}</span></div><div class="b">{s}</div></div>' for t, s, go in [
    ('📡 № 005 — этап 4 отмечен по GPS', 'сегодня 14:00 · паром вышел из Батуми · клиентам ушло автоматически', 's5'),
    ('📷 № 004 — 3 фото с парома', 'сегодня 11:30', 's5'),
    ('📝 Новая заявка — Subaru Outback', 'сегодня 10:15 · Андрей Мельник', 's1'),
    ('✅ № 006 — сформирован', 'вчера 18:30', 'gps'),
    ('🔒 UA-0032 — номер маршрута присвоен', 'вчера 10:05', 's3'),
    ('🚚 UA-0011 — готово к отправке в Киев', 'вчера 09:40', 's6')]))
S['todo'] = ('Дела на сегодня', title('', '⚡ Дела на сегодня · 7', 'По порядку шагов · нажмите — откроется нужный экран') +
    '<div class="gl2">2 · Оплаты</div>' + item(2, 'Иван Петренко · 850 $', 'Nissan Rogue · 1-я половина · 50 %', 'подтвердить', 's2') + item(2, 'Андрей Мельник · 1&nbsp;700&nbsp;$', 'Subaru Outback · 100 % · Одесса', 'подтвердить', 's2') + item(2, 'Иван Петренко · 850 $', 'Toyota UA-0010 · 2-я половина', 'подтвердить', 's2') +
    '<div class="gl2">3 · Оформление авто</div>' + item(3, 'Hyundai Tucson · UA-0032', 'ждёт приёма', 'принять', 's3b') +
    '<div class="gl2">4 · Формирование контейнера</div>' + item(4, 'Контейнер · 5 из 5', 'прислан на формирование', 'сформировать', 's4') +
    '<div class="gl2">📡 GPS</div>' + item('📡', 'Маршрут № 006', 'нужен номер GPS', 'ввести номер', 'gpsb') +
    '<div class="gl2">5 · В пути</div>' + item(5, 'Маршрут № 004 · Варна', 'погрузка на контейнеровоз', 'фото и видео', 's5b') +
    '<div class="nb">Раскрытие № 003 — в шаге 6 (к раскрытию: 1).</div>')
S['zo'] = ('Заявки и оплаты', title('', '📝💳 Заявки и оплаты · 5') + '<div class="gl2">1 · Заявки · ждут оплаты</div>' +
    item(1, 'Nissan Rogue 2020', 'Иван Петренко · Поти → Киев', 'заявка', 's1b') + item(1, 'Subaru Outback 2021', 'Андрей Мельник · Рустави → Одесса', 'заявка', 's1') +
    '<div class="gl2">2 · Оплаты · подтвердить</div>' + item(2, 'Иван Петренко · 850 $', 'Nissan · 1-я половина', 'подтвердить', 's2') + item(2, 'Андрей Мельник · 1&nbsp;700&nbsp;$', 'Subaru · 100 %', 'подтвердить', 's2') + item(2, 'Иван Петренко · 850 $', 'Toyota UA-0010 · 2-я половина', 'подтвердить', 's2'))
# ── 1 заявки
S['s1'] = ('1 · Заявки', title(1, '📝 Заявки · 2', 'Заявка — ещё не заказ: номер маршрута — после оплаты') +
    f'<div class="zc"{g("s1b")}><div class="a"><span>Nissan Rogue 2020</span><i>ждёт оплаты</i></div><div class="b">Иван Петренко · Поти → Киев<br>VIN 5N1AT2MV0LC712345 · 📎 1 документ · 17 дек, 09:15</div></div>'
    f'<div class="zc"{tt("Открывается так же, как Nissan")}><div class="a"><span>Subaru Outback 2021</span><i>ждёт оплаты</i></div><div class="b">Андрей Мельник · Рустави → Одесса<br>VIN 4S4BTANC5M3123456 · 📎 2 документа · 17 дек, 10:15</div></div>')
S['s1b'] = ('1 · Заявка', chip(1, 'ЗАЯВКИ') + '<div class="tl3">Nissan Rogue 2020</div><div class="sub2">Заявка · 17 дек, 09:15 · номер маршрута — после оплаты</div>' + ''.join(
    f'<div class="kv"><span>{a}</span><b>{b}</b></div>' for a, b in [('Клиент', 'Иван Петренко · +380…055'), ('VIN', '5N1AT2MV0LC712345'), ('Где машина', 'Поти, площадка'), ('Куда', 'Киев · оплата 50 / 50'), ('Документы', '📎 техпаспорт.pdf'), ('Telegram-группа', '✓ создана')]) +
    f'<div class="nx"{g("s2")}>➡ Оплата уже прислана менеджером — в шаге <b>2 · «💳 Оплаты»</b>. Нажмите.</div>')
# ── 2 оплаты
def pay(n, a, t, d, tag, extra=''):
    return (f'<div class="pc"><div class="a"><span>{n} · {a}</span><span class="tag">{tag}</span></div><div class="b">{t}<br>{d}</div>{extra}'
            f'<div class="th"><b><em>🧾</em>фото оплаты</b></div><div class="gb"{g("s2b") if "Nissan" in t else tt("✅ Подтверждено · дата и время записаны")}>✅ Подтвердить</div></div>')
S['s2'] = ('2 · Оплаты', title(2, '💳 Оплаты · 3', 'Подтвердите — дальше всё идёт само') +
    pay('Иван Петренко', '850 $', 'Nissan Rogue 2020 · Поти → Киев', 'Наличные · Рустави · внесено 17 дек, 11:40', '1-я половина · 50 %') +
    pay('Андрей Мельник', '1 700 $', 'Subaru Outback 2021 · Рустави → Одесса', 'Перевод на карту · внесено 17 дек, 12:05', '100 %') +
    pay('Иван Петренко', '850 $', 'Toyota Camry · UA-0010 · маршрут № 003 · Киев', 'Остаток · внесено 17 дек, 12:30 · было 850 из 1 700 $', '2-я половина'))
S['s2b'] = ('2 · Оплата подтверждена', chip(2, 'ОПЛАТЫ') + '<div class="tl3">Nissan Rogue 2020</div><div class="sub2">Иван Петренко · Поти → Киев</div>'
    '<div class="okb">✅ <b>Оплата подтверждена</b><br>💳 Оплачено: <b>850 $ из 1 700 $ · 50 %</b> · внесено 17 дек, 11:40<br>✅ Подтверждено владельцем: <b>17 дек 2026, 15:32</b><br>'
    '🔒 Номер маршрута: <b>UA-0033</b> — сам, по порядку оплаты<br>🔔 Клиенту — в кабинет и Telegram</div>'
    f'<div class="nx"{g("s3")}>➡ Следующий шаг — <b>3 · «🚗 Оформление авто»</b>.</div><div class="nb">Дата и время подтверждения ставятся сами и видны всегда.</div>')
# ── 3 оформление
S['s3'] = ('3 · Оформление авто', title(3, '🚗 Оформление авто', 'Этап 1 · после оплаты, по очереди оплаты') +
    f'<div class="vc"{g("s3b")}><div class="a"><span>Hyundai Tucson · UA-0032</span><i style="background:#f4b740;color:#1f0610">ждёт приёма</i></div><div class="b">Поти · площадка · оплачено 50 %</div><div class="c">○ фото · ○ видео · ○ документы</div></div>'
    '<div class="gl2">Принято сегодня</div><div class="vc dim"><div class="a"><span>Mazda CX-5 · UA-0031</span><i>✓ принято</i></div><div class="b">→ ушла в шаг 4</div></div>')
def car3(photos, ok):
    return (chip(3, 'ОФОРМЛЕНИЕ АВТО') + '<div class="tl3">Hyundai Tucson 2020</div><div class="sub2">🔒 UA-0032 · Поти → Киев · оплачено 50 %</div>'
            '<div class="fl">Фото со всех сторон и видео <span class="mand">обязательно</span></div>' + th(photos) +
            f'<div class="ad"{g("s3c")}>➕ Добавить фото / видео</div><div class="fl">Документы</div><div class="dc">📎 техпаспорт · 📎 договор · ➕</div>' +
            (f'<div class="gb"{tt("✅ Авто принято — клиенту фото, машина ушла в шаг 4")}>✅ Авто принято</div>' if ok else '<div class="gb off">✅ Авто принято · сначала фото и видео</div>'))
S['s3b'] = ('3 · Оформление машины', car3(E6, False))
def upload(back, stage):
    return (f'<div class="tl3">➕ Добавить фото / видео</div><div class="fl">Этап</div><div class="sel2"><span>{stage}</span><span>▾</span></div>'
            '<div class="fl">Фото и видео</div><div class="two"><div>📷 Снять сейчас</div><div>🖼 Из галереи</div></div>' + th([(i, l, c + ' x') for i, l, c in P6]) +
            f'<div class="ad"{g(back)}>📤 Загрузить · 5 фото, 1 видео</div>')
S['s3c'] = ('3 · Добавить фото', upload('s3d', '1. Приняли авто'))
S['s3d'] = ('3 · Фото загружены', car3(P6, True))
# ── 4 формирование
S['s4'] = ('4 · Формирование контейнера', title(4, '📦 Формирование контейнера', 'Очередь по оплате · места 1–5') +
    '<div class="pc"><div class="a"><span>Контейнер · 5 из 5</span><span class="tag">ждёт</span></div>' + ''.join(
    f'<div class="b">{k}. {c}</div>' for k, c in enumerate(['Honda CR-V · UA-0026', 'VW Tiguan · UA-0027', 'Kia Sorento · UA-0028', 'BMW X3 · UA-0029', 'Audi Q5 · UA-0030'], 1)) +
    f'<div class="cls"{g("s4b")}>🔓 Сформировать</div></div><div class="nb">Состав прислан из рабочего кабинета в Грузии. Можно и собрать здесь: ✕ убрать, ➕ добавить по очереди.</div>')
S['s4b'] = ('4 · Сформирован', chip(4, 'ФОРМИРОВАНИЕ') + '<div class="okb">🔒 <b>Мультимодальный маршрут № 007 сформирован</b><br>Состав принят · изменить нельзя<br>Расформировать — только здесь, у владельца</div>' +
    f'<div class="nx red"{g("gps")}>📡 Нужен номер GPS для маршрута № 007 — нажмите.</div>')
# ── GPS
S['gps'] = ('GPS', title('', '📡 GPS', 'Сформированные маршруты · номер GPS → «Прикрепить». Проверка — раз в час.') +
    f'<div class="pc red"{g("gpsb")}><div class="a"><span>Маршрут № 006</span><span class="todo">нужен номер</span></div><div class="b">4 авто · Поти · загрузка</div></div>'
    '<div class="pc"><div class="a"><span>Маршрут № 005</span><span class="okk">✓ GPS</span></div><div class="b">GPS 357 210 044 · последняя точка 14:00 · паром, Чёрное море</div></div>'
    '<div class="pc"><div class="a"><span>Маршрут № 004</span><span class="okk">✓ GPS</span></div><div class="b">GPS 357 210 031 · 14:00 · Варна, порт</div></div>')
S['gpsb'] = ('GPS · маршрут № 006', '<div class="tl3">📡 Маршрут № 006</div><div class="sub2">4 авто: UA-0022 … UA-0025 · Поти</div>'
    '<div class="fl">Номер GPS в системе слежения</div><div class="inp2">357 210 058</div>'
    f'<div class="gb"{g("gpsc")}>📎 Прикрепить</div><div class="nb">Платформу GPS и доступ даст владелец.</div>')
S['gpsc'] = ('GPS прикреплён', '<div class="tl3">📡 Маршрут № 006</div><div class="okb">✓ <b>GPS 357 210 058 прикреплён</b><br>✓ Проверка геолокации — раз в час<br>'
    '✓ Прошёл точку этапа (порт, паром, Варна…) — этап отмечается сам<br>✓ Клиентам — уведомление в кабинет и Telegram автоматически<br>✓ Фото не пришло, а точка пройдена — этап всё равно отмечается</div>')
# ── 5 в пути
STG = ['1. Приняли авто', '2. Загрузка в контейнер, Поти', '3. Поти → Батуми', '4. Паром Батуми → Варна', '5. Варна: выгрузка, погрузка на контейнеровоз',
       '6. Варна → Одесса', '7. Таможня, Одесса', '8. Выгрузка на спецплощадке', '9. Раскрытие контейнера']
MAND = {2: 'фото + видео', 4: 'фото', 5: 'фото + видео', 7: 'фото + видео', 8: 'фото + видео'}
S['s5'] = ('5 · Контейнеры в пути', title(5, '🗺 Контейнеры в пути · 3', 'Нажмите маршрут — этапы, фото и видео') + ''.join(
    f'<div class="pc"{g(go)}><div class="a"><span>Маршрут № {n} · {k} авто</span>{b}</div><div class="b">Этап {s} · {t}<br>{gps}</div></div>' for n, k, s, t, gps, b, go in [
    ('004', 5, '5 из 9', 'Варна: погрузка на контейнеровоз', '📡 GPS ✓ · Варна, порт', '<span class="todo">фото и видео</span>', 's5b'),
    ('005', 3, '4 из 9', 'паром Батуми → Варна', '📡 GPS ✓ · этап 4 отмечен по GPS 14:00', '<span class="okk">идёт</span>', 's5b'),
    ('006', 4, '2 из 9', 'загрузка в контейнер, Поти', '📡 нужен номер GPS', '<span class="inf">GPS</span>', 'gps')]))
def route(stage_cur, cur_photos, done_btn):
    o = chip(5, 'В ПУТИ') + '<div class="tl3">Маршрут № 004</div><div class="sub2">5 авто: UA-0014 … UA-0018 · GPS ✓</div><div class="sth">'
    for k, n in enumerate(STG, 1):
        m = f'<span class="mand">{MAND[k]}</span>' if k in MAND else ''
        if k < stage_cur:
            ph = th([('📷', 'фото', ''), ('📷', 'фото', ''), ('▶', 'видео', 'v')]) if k in MAND else ''
            via = '<span class="via">📡 по GPS</span>' if k in (3, 4) else '✋ вручную'
            o += f'<div class="st done"><div class="sn">{n}</div><div class="sd">{10 + k} дек · {via}</div>{ph}</div>'
        elif k == stage_cur:
            o += (f'<div class="st cur"><div class="sn">{n} · сейчас {m}</div>{th(cur_photos)}<div class="ad"{g("s5c")}>➕ Добавить фото / видео</div>' + done_btn + '</div>')
        else:
            o += f'<div class="st fut"><div class="sn">{n} {m}</div></div>'
    return o + '</div>'
E3 = [('＋', 'контейнер', 'e'), ('＋', 'погрузка', 'e'), ('＋', 'видео', 'e')]
F3 = [('📦', 'контейнер', ''), ('🚛', 'погрузка', ''), ('▶', 'видео', 'v')]
S['s5b'] = ('5 · Маршрут № 004', route(5, E3, '<div class="gb off">✅ Этап 5 выполнен · сначала фото и видео</div>'))
S['s5c'] = ('5 · Добавить фото', upload('s5d', '5. Варна: погрузка на контейнеровоз'))
S['s5d'] = ('5 · Фото загружены', route(5, F3, f'<div class="gb"{tt("✅ Этап 5 выполнен — всем 5 клиентам ушли фото и уведомление")}>✅ Этап 5 выполнен</div>'))
# ── 6 раскрытие
S['s6'] = ('6 · Раскрытие контейнера', title(6, '📭 Раскрытие контейнера', 'Контейнеров может быть несколько') +
    f'<div class="pc"{g("s6b")}><div class="a"><span>Маршрут № 003 · 4 авто</span><span class="todo">раскрыть</span></div><div class="b">Одесса, спецплощадка · прибыл 17 дек</div></div>'
    '<div class="pc dim"><div class="a"><span>Маршрут № 004 · 5 авто</span><span class="inf">в пути</span></div><div class="b">ожидается ≈ 24 дек</div></div>')
def car6(name, num, city, photos, state):
    btn = ''
    if state == 'empty': btn = f'<div class="ad"{g("s6c")}>➕ Добавить фото / видео</div><div class="gb off">{"✅ Готово к выдаче" if city == "Одесса" else "🚚 Готово к отправке в Киев"} · сначала фото</div>'
    elif state == 'ready': btn = (f'<div class="gb"{tt("✅ Готово к выдаче — клиенту фото и уведомление")}>✅ Готово к выдаче</div>' if city == 'Одесса'
                                  else f'<div class="gb"{tt("🚚 Готово к отправке в Киев — клиенту фото и уведомление")}>🚚 Готово к отправке в Киев</div>')
    else: btn = f'<div class="okl">✓ {state}</div>'
    return f'<div class="pc"><div class="a"><span>{name} · {num}</span><span class="inf">{city}</span></div>{th(photos)}{btn}</div>'
S['s6b'] = ('6 · Маршрут № 003', chip(6, 'РАСКРЫТИЕ КОНТЕЙНЕРА') + '<div class="tl3">Маршрут № 003</div><div class="sub2">Раскрыли · по каждой машине фото и видео → клиенту</div>' +
    car6('Toyota Camry', 'UA-0010', 'Киев', P6, 'ready') + car6('Hyundai Sonata', 'UA-0011', 'Одесса', P6, 'готово к выдаче · 17 дек, 11:20 · клиенту ушло') +
    car6('Kia Sportage', 'UA-0012', 'Одесса', E6, 'empty') + car6('Ford Focus', 'UA-0013', 'Киев', E6, 'empty') +
    f'<div class="gb off">🔒 Закрыть маршрут № 003 · когда все 4 готовы</div>')
S['s6c'] = ('6 · Добавить фото', upload('s6b', '9. Раскрытие контейнера · Kia Sportage'))
# ── архив: маршруты
R = [('001', 'закрыт', '13.11 → 28.11', '15 дн.', 4, 'UA-0001 … UA-0004'), ('002', 'закрыт', '20.11 → 06.12', '16 дн.', 5, 'UA-0005 … UA-0009'),
     ('003', 'раскрытие', '02.12 → 17.12', '15 дн.', 4, 'UA-0010 … UA-0013'), ('004', 'в пути', 'с 09.12', '8 дн.', 5, 'UA-0014 … UA-0018'),
     ('005', 'в пути', 'с 12.12', '5 дн.', 3, 'UA-0019 … UA-0021'), ('006', 'в пути', 'с 16.12', '1 дн.', 4, 'UA-0022 … UA-0025'), ('007', 'сформирован', '17.12', '—', 5, 'UA-0026 … UA-0030')]
S['arch'] = ('Мультимодальные маршруты', title('', '📚 Мультимодальные маршруты', 'Все маршруты с № 001 · история и сроки') +
    '<div class="chips"><span class="on">Все · 7</span><span>Закрытые · 2</span><span>В пути · 3</span></div>' + ''.join(
    f'<div class="pc"{g("archb") if n == "001" else tt("Открывается так же, как № 001")}><div class="a"><span>Маршрут № {n} · {k} авто</span><span class="{"okk" if s == "закрыт" else "inf"}">{s}</span></div><div class="b">{d} · ⏱ {t}<br>{c}</div></div>' for n, s, d, t, k, c in R))
S['archb'] = ('Маршрут № 001', '<div class="tl3">📚 Маршрут № 001</div><div class="sub2">Закрыт · 13.11 → 28.11 · ⏱ 15 дней (план 13–19)</div><div class="gl2">Машины</div>' + ''.join(
    f'<div class="vc"{g("archc") if u == "UA-0001" else tt("Открывается так же, как UA-0001")}><div class="a"><span>{c} · {u}</span><i>✓ выдано</i></div><div class="b">{cl} · {d}</div></div>' for c, u, cl, d in [
    ('Toyota RAV4', 'UA-0001', 'Сергей Сидоренко', 'Киев'), ('Honda Accord', 'UA-0002', 'Олена Коваль', 'Одесса'), ('Kia K5', 'UA-0003', 'Иван Петренко', 'Одесса'), ('Mazda 3', 'UA-0004', 'Андрей Мельник', 'Киев')]) +
    '<div class="gl2">Сроки по этапам</div><table class="tbl"><tr><th>Этап</th><th>дата</th><th>дней</th></tr>' + ''.join(
    f'<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>' for a, b, c in [('1–2 Приём, загрузка', '13–14.11', '2'), ('3–4 Батуми, паром', '15–18.11', '4'), ('5–6 Варна → Одесса', '19–22.11', '4'),
    ('7–8 Таможня, выгрузка', '23–25.11', '3'), ('9 Раскрытие, выдача', '26–28.11', '2')]) + '</table>')
S['archc'] = ('UA-0001 · история', '<div class="tl3">Toyota RAV4 · UA-0001</div><div class="sub2">Маршрут № 001 · Сергей Сидоренко · Поти → Киев</div>' +
    '<div class="okb">✓ Оплачено 850 $ — подтверждено 10.11, 14:05<br>✓ 2-я половина 850 $ — подтверждено 27.11, 10:20</div><div class="sth">' + ''.join(
    f'<div class="st done"><div class="sn">{n}</div><div class="sd">{12 + k}.11</div>{th([("📷", "фото", ""), ("▶", "видео", "v")]) if k in MAND or k in (1, 9) else ""}</div>' for k, n in enumerate(STG, 1)) + '</div>')
# ── статистика
S['stat'] = ('Статистика', title('', '📊 Статистика', 'Мультимодальные маршруты за период') +
    '<div class="chips"><span>Месяц</span><span class="on">с 01.11 по 17.12</span><span>Свой период</span></div>'
    '<div class="big"><div><b>7</b>мультимодальных маршрутов всего</div><div><b>2</b>маршрута закрыто</div><div><b>4</b>маршрута не закрыто: 3 в пути, 1 на раскрытии</div><div><b>1</b>маршрут формируется (ещё не отправлен)</div>'
    '<div><b>30</b>машин во всех маршрутах</div><div><b>15,5</b>дней в среднем от приёма авто до раскрытия контейнера</div></div>' + f'<div class="ad"{g("statb")}>📄 Отчёт за период</div>')
S['statb'] = ('Отчёт за период', '<div class="tl3">📄 Отчёт · 01.11 – 17.12</div><table class="tbl"><tr><th>Маршрут</th><th>машин</th><th>статус</th><th>дней в пути</th></tr>' + ''.join(
    f'<tr><td>№ {n}</td><td>{k}</td><td>{s}</td><td>{t}</td></tr>' for n, s, d, t, k, c in R) + '<tr><th>Итого 7 маршрутов</th><th>30 машин</th><th>2 закрыто</th><th>15,5 в среднем</th></tr></table>'
    '<div class="nb">Минимальный отчёт. Что добавить — скажете.</div>')
# ── сборка
screens = ''.join(f'<section class="scr" id="{k}" data-title="{H.escape(t)}"><div class="ph cxp">{HD}{b}</div></section>' for k, (t, b) in S.items())
page = f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Кабинет владельца · кликабельный макет</title><style>{st}</style></head><body>
<div class="bar"><button onclick="back()">‹ Назад</button><b id="where">Главная</b><button onclick="show('home',1)">🏠</button></div>
<div class="note">Макет: нажимайте на разделы, цифры и кнопки. На сайт и в CRM ничего не пишется.</div>
{screens}<div class="toast" id="toast"></div>
<script>
var cur='home',hist=[];
function show(k,reset,np){{if(reset)hist=[];else if(!np&&cur!==k)hist.push(cur);document.querySelectorAll('.scr').forEach(function(s){{s.classList.remove('on')}});
var s=document.getElementById(k);s.classList.add('on');cur=k;document.getElementById('where').textContent=s.dataset.title;window.scrollTo(0,0)}}
function back(){{if(hist.length)show(hist.pop(),0,1)}}
function toast(t){{var e=document.getElementById('toast');e.textContent=t;e.style.display='block';clearTimeout(window._t);window._t=setTimeout(function(){{e.style.display='none'}},2800)}}
document.addEventListener('click',function(e){{var a=e.target.closest('[data-go]');if(a){{show(a.dataset.go);return}}var t=e.target.closest('[data-t]');if(t){{toast(t.dataset.t);return}}
if(e.target.closest('.bk'))back()}});
show('home',1);
</script></body></html>'''
open('kabinet_vladelca.html', 'w').write(page)
gos = set(re.findall(r'data-go="([^"]+)"', page)); missing = gos - set(S)
print(len(S), 'screens; missing targets:', missing or 'none')
