# Доп. экраны макета (владелец 11.12): клик по 4 цифрам дня на главной — «сделать сегодня», «заявки и оплаты».
import re
style = re.search(r'<style>(.*?)</style>', open('../step48.html').read(), re.S).group(1)
H = '<div class="cxt"><div class="wm">КАБИНЕТ ВЛАДЕЛЬЦА<small>ГРУЗИЯ → УКРАИНА</small></div><div class="lang cxl"><b>RU</b> · UA · GE</div></div>'
def item(n, t, sm, b='сделать'):
    return (f'<div class="vc" style="display:flex;align-items:center;gap:9px"><div class="num" style="flex:none">{n}</div>'
            f'<div style="flex:1"><div class="a"><span>{t}</span></div><div class="b">{sm}</div></div>'
            f'<span class="{"todo" if b == "сделать" else "inf"}">{b}</span><span class="ar2">›</span></div>')
todo = ('<div class="bk">‹ Мой кабинет</div><div class="tl3">⚡ Сделать сегодня · 6</div><div class="sub2">По шагам 2→6 · нажмите — откроется нужный экран</div>'
        '<div class="gl2">2 · Оплаты</div>' + item(2, 'Иван Петренко · 850 $', '1-я половина · Поти → Киев') + item(2, 'Олена Коваль · 1 700 $', '100 % · Поти → Одесса') +
        '<div class="gl2">3 · Оформление авто</div>' + item(3, 'Hyundai Tucson · UA-0018', 'ждёт приёма · фото, видео, документы') +
        '<div class="gl2">4 · Формирование контейнера</div>' + item(4, 'Контейнер № 003 · 5 из 5', 'прислан на формирование') +
        '<div class="gl2">5 · В пути</div>' + item(5, 'Контейнер № 001 · этап 4', 'паром прибыл в Варну') +
        '<div class="gl2">6 · Выдача</div>' + item(6, 'Toyota Camry · UA-0001', '2-я половина · подтвердить'))
zo = ('<div class="bk">‹ Мой кабинет</div><div class="tl3">📝💳 Заявки и оплаты · 4</div><div class="sub2">Шаги 1 и 2</div>'
      '<div class="gl2">1 · Заявки · ждут оплаты</div>' + item(1, 'Nissan Rogue 2020', 'Иван Петренко · Поти → Киев', 'заявка') + item(1, 'Subaru Outback 2021', 'Андрей Мельник · Рустави → Одесса', 'заявка') +
      '<div class="gl2">2 · Оплаты · подтвердить</div>' + item(2, 'Иван Петренко · 850 $', '1-я половина · Поти → Киев') + item(2, 'Олена Коваль · 1 700 $', '100 % · Поти → Одесса'))
ph = lambda b: f'<div><div class="cap">-</div><div class="ph cxp kw">{H}{b}</div></div>'
open('screens.html', 'w').write(f'<!doctype html><html lang="ru"><head><meta charset="utf-8"><style>{style}.ph.kw{{width:440px}}</style></head><body><div class="wrap">{ph(todo)}{ph(zo)}</div></body></html>')
