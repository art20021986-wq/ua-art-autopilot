# Экраны для видео «Сделка Сани» (владелец 11.12): условный клиент Саня, 4 машины, весь путь от оплаты до выдачи.
# Собирает step90.html (только для видео, не картинка на утверждение) из стиля утверждённых экранов кабинета.
import re
D = __file__.rsplit('/video/', 1)[0]
style = re.search(r'<style>(.*?)</style>', open(D + '/step49.html').read(), re.S).group(1)
style += re.search(r'(\.zc\{.*?\.zc \.b\{[^}]*\})', open(D + '/step42.html').read(), re.S).group(1) + '.ph.kw{width:420px}.th b{width:62px}.clx{background:#fff;border:1px solid #d9c3ca;border-radius:14px;padding:9px 11px;margin-top:7px;font-size:12.5px;line-height:1.45}.clx b{font-weight:850}.clx small{display:block;color:#4a2a34;font-size:11px}.tgm{background:#e7f3fd;border:1px solid #9cc7ee;border-radius:14px;padding:9px 11px;margin-top:7px;font-size:12.5px;line-height:1.45;color:#0f2a44}'
H = '<div class="cxt"><div class="wm">КАБИНЕТ ВЛАДЕЛЬЦА<small>ГРУЗИЯ → УКРАИНА</small></div><div class="lang cxl"><b>RU</b> · UA · GE</div></div>'
HC = '<div class="cxt"><div class="wm">КАБИНЕТ ЛОГИСТИКИ<small>КЛИЕНТ · САНЯ</small></div><div class="lang cxl"><b>RU</b> · UA · GE</div></div>'
CARS = [('Toyota RAV4 2020', 'UA-0021', 'Киев', '50 %'), ('Honda CR-V 2021', 'UA-0022', 'Киев', '50 %'),
        ('Mazda 6 2019', 'UA-0023', 'Киев', '50 %'), ('Hyundai Tucson 2021', 'UA-0024', 'Одесса', '100 %')]
def th(items): return '<div class="th">' + ''.join(f'<b class="{c}"><em>{i}</em>{l}</b>' for i, l, c in items) + '</div>'
P5 = [('🚗', 'спереди', ''), ('🚗', 'сзади', ''), ('🚗', 'слева', ''), ('🚗', 'справа', ''), ('💺', 'салон', ''), ('▶', 'видео', 'v')]
def step(n, t): return f'<div class="tl3"><span class="num" style="display:inline-flex;width:32px;height:32px;font-size:17px;vertical-align:middle;margin-right:6px">{n}</span>{t}</div>'
def chip(n, t): return f'<div class="stp"><b>{n}</b>ШАГ {n} · {t}</div>'
def ph(body, h=H): return f'<div><div class="cap">-</div><div class="ph cxp kw">{h}{body}</div></div>'
def row(n, ic, t, sm, badge):
    nb = f'<div class="nn2">{n}</div>' if n else ''
    return f'<div class="it2"><div class="ic2">{nb}{ic}</div><div class="tx2"><b>{t}</b><small>{sm}</small></div>{badge}<div class="ar2">›</div></div>'
TD = lambda n: f'<div class="todo">сделать {n}</div>'
I = lambda t: f'<div class="inf">{t}</div>'
S = []
# 0 заявки
S.append(ph('<div class="bk">‹ Мой кабинет</div>' + step(1, '📝 Заявки · 4') + '<div class="sub2">Саня подал 4 заявки · машины в Грузии</div>' + ''.join(
    f'<div class="zc"><div class="a"><span>{c}</span><i>ждёт оплаты</i></div><div class="b">Саня Бондаренко · Поти → {d} · оплата {p}</div></div>' for c, _, d, p in CARS)))
# 1 оплата
S.append(ph('<div class="bk">‹ Мой кабинет</div>' + step(2, '💳 Оплаты') +
    '<div class="pc"><div class="a"><span>Саня Бондаренко · 4 250 $</span><span class="tag">4 машины</span></div>'
    '<div class="b">3 × 850 $ — Киев, 1-я половина (50 %)<br>1 × 1 700 $ — Одесса, 100 %</div>'
    '<div class="th"><b><em>🧾</em>фото оплаты</b></div><div class="gb">✅ Подтвердить</div></div>'))
# 2 номера маршрута
S.append(ph('<div class="bk">‹ Оплаты</div>' + chip(2, 'ОПЛАТЫ') + '<div class="okb">✅ <b>Оплата подтверждена · 4 250 $</b><br>Подтверждено владельцем: <b>21 дек 2026, 11:05</b><br>Номера маршрута — сами, по порядку оплаты:</div>' + ''.join(
    f'<div class="clx">🔒 <b>{r}</b> · {c}<small>Поти → {d} · оплачено {p} · 21 дек, 11:05</small></div>' for c, r, d, p in CARS) +
    '<div class="nb">Сане — уведомление в кабинет и в Telegram-группу.</div>'))
# 3 главная
S.append(ph('<div class="tb"><div><div class="hi" style="margin:0">Мой кабинет</div><div class="dt">Понедельник, 21 декабря</div></div><div class="bell">🔔<i>4</i></div></div>'
    '<div class="sec2"><div class="sh2">Грузия · до отправки <span>шаги 1–4</span></div>' + row(1, '📝', 'Заявки', 'новых нет', '<div class="okk">✓ всё</div>') +
    row(2, '💳', 'Оплаты', 'Саня · подтверждено', '<div class="okk">✓ всё</div>') + row(3, '🚗', 'Оформление авто', '4 машины Сани ждут приёма', TD(4)) +
    row(4, '📦', 'Формирование контейнера', 'очередь · места 1–5', I('0')) + '</div>'
    '<div class="sec2"><div class="sh2 b">В пути <span>шаг 5</span></div>' + row(5, '🗺', 'Контейнеры в пути', 'карта · этапы 2–9', I('0')) + '</div>'
    '<div class="sec2"><div class="sh2 g">Украина · выдача <span>шаг 6</span></div>' + row(6, '🔑', 'Выдача авто', '2-я оплата · выдача · закрытие', I('0')) + '</div>'))
# 4 оформление список
S.append(ph('<div class="bk">‹ Мой кабинет</div>' + step(3, '🚗 Оформление авто') + '<div class="sub2">Поти · площадка · по очереди оплаты</div>' + ''.join(
    f'<div class="vc"><div class="a"><span>{c} · {r}</span><i style="background:#f4b740;color:#1f0610">ждёт приёма</i></div><div class="c">○ фото · ○ видео · ○ документы</div></div>' for c, r, _, _ in CARS)))
# 5 оформление машины
S.append(ph('<div class="bk">‹ 3 · Оформление авто</div>' + chip(3, 'ОФОРМЛЕНИЕ АВТО') + '<div class="tl3">Toyota RAV4 2020</div><div class="sub2">🔒 UA-0021 · Саня · Поти → Киев</div>'
    '<div class="fl">5 фото и видео</div>' + th(P5) + '<div class="fl">Документы</div><div class="dc">📎 техпаспорт · 📎 договор</div>'
    '<div class="rq"><b style="color:#14532d">✓</b> фото · <b style="color:#14532d">✓</b> видео · <b style="color:#14532d">✓</b> документы</div><div class="gb">✅ Авто принято</div>'))
# 6 все приняты
S.append(ph('<div class="bk">‹ Мой кабинет</div>' + step(3, '🚗 Оформление авто') + '<div class="sub2">Все 4 машины Сани приняты</div>' + ''.join(
    f'<div class="vc"><div class="a"><span>{c} · {r}</span><i>✓ принято</i></div><div class="b">5 фото · 1 видео · документы → шаг 4</div></div>' for c, r, _, _ in CARS) +
    '<div class="nb">Сане — «Этап 1 · авто принято» с фото, по каждой машине.</div>'))
# 7 формирование
S.append(ph('<div class="bk">‹ Мой кабинет</div>' + step(4, '📦 Формирование') + '<div class="sub2">Контейнер № 006 · Поти · места 1–5</div>'
    '<div class="pc"><div class="a"><span>Контейнер № 006 · 4 из 5</span><span class="tag">ждёт</span></div>' + ''.join(
    f'<div class="b">{k + 1}. {c} · {r}</div>' for k, (c, r, _, _) in enumerate(CARS)) +
    '<div class="b" style="color:#8a6f78">5. свободно</div><div class="cls">🔓 Сформировать</div></div><div class="nb">Состав прислан из рабочего кабинета в Грузии.</div>'))
# 8 сформирован
S.append(ph('<div class="bk">‹ Мой кабинет</div>' + step(4, '📦 Формирование') +
    '<div class="okb">🔒 <b>Контейнер № 006 · сформирован</b><br>Состав принят · изменить нельзя<br>Расформировать — только в кабинете владельца</div>' + ''.join(
    f'<div class="clx">🔒 {c} · {r}</div>' for c, r, _, _ in CARS) + '<div class="nb">Сане — уведомление: контейнер сформирован.</div>'))
def stages(cur, btn):
    N = ['1. Приняли авто', '2. Формирование и загрузка в Поти', '3. Поти → Батуми', '4. Паром Батуми → Варна', '5. Варна: выгрузка',
         '6. Варна → Одесса', '7. Таможня, Одесса', '8. Выгрузка на спецплощадке', '9. Одесса → Киев / выдача']
    o = '<div class="sth">'
    for k, n in enumerate(N, 1):
        cls = 'done' if k < cur else ('cur' if k == cur else 'fut')
        o += f'<div class="st {cls}"><div class="sn">{n}{" · сейчас" if k == cur else ""}</div>' + (f'<div class="gb">{btn}</div>' if k == cur else '') + '</div>'
    return o + '</div>'
# 9-11 в пути
S.append(ph('<div class="bk">‹ Контейнеры в пути</div>' + chip(5, 'В ПУТИ') + '<div class="tl3">Контейнер № 006</div><div class="sub2">4 машины Сани · Поти → Одесса</div>' + stages(2, '✅ Этап 2 выполнен · загружен')))
S.append(ph('<div class="bk">‹ Контейнеры в пути</div>' + chip(5, 'В ПУТИ') + '<div class="tl3">Контейнер № 006</div><div class="sub2">📷 фото с парома · GPS онлайн</div>' + stages(4, '✅ Этап 4 выполнен · в Варне')))
S.append(ph('<div class="bk">‹ Контейнеры в пути</div>' + chip(5, 'В ПУТИ') + '<div class="tl3">Контейнер № 006</div><div class="sub2">Одесса · таможня пройдена</div>' + stages(8, '✅ Этап 8 выполнен · на площадке')))
# 12 клиент видит
S.append(ph('<div class="tl3" style="margin-top:10px">🔔 Уведомления</div>'
    '<div class="clx">✅ <b>Этап 8 · ваши 4 авто на спецплощадке, Одесса</b><small>📷 фото · 28 дек, 14:10</small></div>'
    '<div class="clx">🛃 <b>Этап 7 · таможня пройдена</b><small>27 дек, 17:30</small></div>'
    '<div class="clx">⛴ <b>Этап 4 · контейнер в Варне</b><small>📷 фото с парома · 24 дек</small></div>'
    '<div class="tgm">✈️ <b>Telegram · группа Сани</b><br>То же самое — параллельно, автоматически.</div>'
    '<div class="clx">💳 <b>Остаток к выдаче: 3 × 850 $ = 2 550 $</b><small>Киев · до выдачи</small></div>', HC))
# 13 выдача: 2-я оплата
S.append(ph('<div class="bk">‹ Мой кабинет</div>' + step(6, '🔑 Выдача авто') + '<div class="grp">📦 Контейнер № 006 · Одесса</div>'
    '<div class="pc"><div class="a"><span>Саня · 2-я половина · 2 550 $</span><span class="todo">сделать</span></div><div class="b">RAV4, CR-V, Mazda 6 · Киев</div>'
    '<div class="th"><b><em>🧾</em>фото оплаты</b></div><div class="gb">✅ Подтвердить оплату</div></div>'
    '<div class="pc"><div class="a"><span>Hyundai Tucson · UA-0024</span><span class="okk">к выдаче</span></div><div class="okl">✓ Одесса · оплачено полностью</div></div>'))
# 14 выдано
S.append(ph('<div class="bk">‹ Мой кабинет</div>' + step(6, '🔑 Выдача авто') + '<div class="okb">✓ <b>Саня · оплачено полностью · 6 800 $</b><br>✓ 2-я половина подтверждена: <b>29 дек 2026, 10:20</b><br>✓ Разрешено к выдаче</div>' + ''.join(
    f'<div class="pc"><div class="a"><span>{c} · {r}</span><span class="okk">✓ выдано</span></div><div class="okl">{d} · 🚗 Авто выдано</div></div>' for c, r, d, _ in CARS)))
# 15 закрыть
S.append(ph('<div class="bk">‹ Мой кабинет</div>' + step(6, '🔑 Выдача авто') + '<div class="grp">Все 4 машины выданы · оплачено полностью</div>'
    '<div class="cls">🔒 Закрыть контейнер № 006</div><div class="okb" style="margin-top:12px">✓ Контейнер № 006 закрыт<br>✓ Ушёл в архив «База контейнеров»<br>✓ Сане — «Маршрут завершён»</div>'))
html = f'<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="caption" content="Только для видео: сделка Сани"><style>{style}</style></head><body><div class="wrap">{"".join(S)}</div></body></html>'
open(D + '/step90.html', 'w').write(html)
print(len(S), 'screens')
