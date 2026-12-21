"""USA lot list on video/usa.html — the standard Korea/Japan-style cards (kl-* grid + one lot dialog with the photo
gallery, specs and the manager-contact lead), fed by /video/usa/lots.json (IAAI, written by the server job).

Each card also shows a FREE condition read built only from the auction's own fields: a top-view body diagram whose zone
is highlighted from the primary/secondary damage (front/rear/side…), a severity verdict, and chips for airbags, keys,
run&drive, title and odometer. Nothing is invented — per-panel detail is not in the free feed, so the card stays at
zone level and the note points the buyer to the manager for a closer look.

apply(html): insert the lot list after the AMC auction-source cards inside the #lots section; re-apply replaces an
older version in place. remove(html) takes it back. Prices: start_usd, else value_usd; 0 → «Ціна — на торгах» (never $0).
Texts carry data-uk/ru/ka (ua-site-languages.js translates them, also the ones the script adds)."""
import json

MARK = '<!--UA-USA-LOTS-V1-->'
END = '<!--/UA-USA-LOTS-V1-->'
# Insert right after the AMC "sources" section (Copart США / Manheim), inside <section class="ua-us" id="lots">.
AFTER = ('<span data-uk="Огляд ринку США · оптовий аукціон" data-ru="Обзор рынка США · оптовый аукцион" '
         'data-ka="აშშ-ის ბაზრის მიმოხილვა · საბითუმო აუქციონი">Огляд ринку США · оптовий аукціон</span></div></div></section>')
DATA = '/video/usa/lots.json'
GALLERY = '/video/usa/gallery/'


def _t(uk, ru, ka, tag='span', attrs=''):
    return '<%s%s data-uk="%s" data-ru="%s" data-ka="%s">%s</%s>' % (tag, attrs, uk, ru, ka, uk, tag)


# IAAI values → [uk, ru]; a value not here is shown as it comes (never hidden).
TR = {
    'gear': {'Automatic Transmission': ['Автоматична', 'Автоматическая'], 'Automatic': ['Автоматична', 'Автоматическая'],
             'Manual Transmission': ['Механічна', 'Механическая'], 'Manual': ['Механічна', 'Механическая']},
    'fuel': {'Gasoline': ['Бензин', 'Бензин'], 'Diesel': ['Дизель', 'Дизель'], 'Hybrid': ['Гібрид', 'Гибрид'],
             'Electric': ['Електро', 'Электро'], 'Flexible Fuel': ['Флекс-паливо', 'Флекс-топливо'],
             'Compressed Natural Gas': ['Газ', 'Газ']},
    'drive': {'All Wheel Drive': ['Повний привід', 'Полный привод'], 'Front Wheel Drive': ['Передній привід', 'Передний привод'],
              'Rear Wheel Drive': ['Задній привід', 'Задний привод'], 'Four Wheel Drive': ['Повний привід (4WD)', 'Полный привод (4WD)']},
    'airbags': {'Intact': ['Цілі', 'Целые'], 'Deployed': ['Спрацювали', 'Сработали'], 'Missing': ['Відсутні', 'Отсутствуют']},
    'keys': {'Present': ['Є', 'Есть'], 'Yes': ['Є', 'Есть'], 'Absent': ['Нема', 'Нет'], 'No': ['Нема', 'Нет'],
             'Missing': ['Нема', 'Нет']},
    'damage': {'Normal Wear & Tear': ['Звичайний знос', 'Обычный износ'], 'Front End': ['Перед', 'Перёд'],
               'Rear End': ['Зад', 'Зад'], 'Rear': ['Зад', 'Зад'], 'Side': ['Бік', 'Бок'],
               'Left Side': ['Лівий бік', 'Левый бок'], 'Right Side': ['Правий бік', 'Правый бок'],
               'Left & Right Side': ['Обидва боки', 'Оба бока'], 'Left Front': ['Перед зліва', 'Перёд слева'],
               'Right Front': ['Перед справа', 'Перёд справа'], 'Left Rear': ['Зад зліва', 'Зад слева'],
               'Right Rear': ['Зад справа', 'Зад справа'], 'Front & Rear': ['Перед і зад', 'Перёд и зад'],
               'All Over': ['Весь кузов', 'Весь кузов'], 'Theft': ['Викрадення', 'Угон'],
               'Suspension': ['Підвіска', 'Подвеска'], 'Engine Damage': ['Двигун', 'Двигатель'],
               'Minor Dent/Scratches': ["Дрібні вм'ятини/подряпини", 'Мелкие вмятины/царапины'],
               'Water/Flood': ['Вода', 'Вода'], 'Undercarriage': ['Днище', 'Днище'], 'Mechanical': ['Механічні', 'Механические'],
               'Rollover': ['Перекид', 'Опрокидывание'], 'Hail': ['Град', 'Град'], 'Burn': ['Пожежа', 'Пожар'],
               'Vandalism': ['Вандалізм', 'Вандализм'], 'Stripped': ['Розукомплектований', 'Разукомплектован']},
}

LABELS = {
    'km': ['км', 'км', 'კმ'], 'mileage': ['Пробіг', 'Пробег', 'გარბენი'],
    'engine': ['Двигун', 'Двигатель', 'ძრავი'], 'gear': ['КПП', 'КПП', 'გადაცემათა კოლოფი'],
    'fuel': ['Пальне', 'Топливо', 'საწვავი'], 'drive': ['Привід', 'Привод', 'წამყვანი'],
    'damage': ['Стан', 'Состояние', 'მდგომარეობა'], 'house': ['Аукціон', 'Аукцион', 'აუქციონი'],
    'start': ['Початок торгів', 'Начало торгов', 'ვაჭრობის დაწყება'],
    'contact': ['Зв\'язатися з менеджером', 'Связаться с менеджером', 'მენეჯერთან დაკავშირება'],
    'all': ['Усі', 'Все', 'ყველა'],
    'tbd': ['Ціна — на торгах', 'Цена — на торгах', 'ფასი — ვაჭრობაზე'],
    'runs_yes': ['Заводиться', 'Заводится', 'ეშვება'], 'runs_no': ['Не заводиться', 'Не заводится', 'არ ეშვება'],
    'sort_cond': ['Спочатку цілісніші', 'Сначала целее', 'ჯერ უკეთესი'],
    'ab': ['Подушки', 'Подушки', 'ბალიშები'], 'keys': ['Ключі', 'Ключи', 'გასაღები'],
    'secondary': ['Додаткове пошкодження', 'Доп. повреждение', 'დამატებითი დაზიანება'],
    'loss': ['Тип втрати', 'Тип убытка', 'დანაკარგის ტიპი'], 'title': ['Документ', 'Документ', 'დოკუმენტი'],
    'odo': ['Одометр', 'Одометр', 'ოდომეტრი'], 'odo_c': ['Пробіг', 'Пробег', 'გარბენი'],
    'hit': ['Удар', 'Удар', 'დარტყმა'],
    'v_light': ['Ціле авто', 'Целое авто', 'მთლიანი ავტომობილი'],
    'v_medium': ['Є пошкодження', 'Есть повреждения', 'დაზიანებულია'],
    'v_heavy': ['Значні пошкодження', 'Значительные повреждения', 'დიდი დაზიანება'],
    't_salvage': ['Салвідж', 'Салвидж', 'სალვიჯი'], 't_clear': ['Чистий', 'Чистый', 'სუფთა'],
    't_rebuild': ['Відновлюваний', 'Восстановительный', 'აღსადგენი'], 't_original': ['Оригінал', 'Оригинал', 'ორიგინალი'],
    'od_ok': ['Реальний', 'Реальный', 'რეალური'], 'od_no': ['Невідомий', 'Неизвестный', 'უცნობი'],
}

# Primary-damage severity for the «condition» sort (lower = closer to intact); unknown damage sits in the middle.
DAMAGE_RANK = {'Normal Wear & Tear': 0, 'Minor Dent/Scratches': 1, 'Hail': 2, 'Vandalism': 2, 'Theft': 2,
               'Side': 3, 'Left Side': 3, 'Right Side': 3, 'Left & Right Side': 4,
               'Front End': 4, 'Rear End': 4, 'Rear': 4, 'Left Front': 4, 'Right Front': 4,
               'Left Rear': 4, 'Right Rear': 4, 'Suspension': 5, 'Engine Damage': 5, 'Mechanical': 5,
               'Front & Rear': 6, 'Undercarriage': 6, 'All Over': 7, 'Rollover': 8}

# Top-view body panels [x,y,w,h,rx] in a 160×290 viewBox, grouped into zones; damage maps to zones (never per panel).
RECT = {'front_bumper': [30, 12, 100, 16, 8], 'fender_fl': [16, 32, 42, 46, 10], 'hood': [62, 32, 36, 46, 8],
        'fender_fr': [102, 32, 42, 46, 10], 'door_fl': [16, 86, 40, 50, 8], 'roof': [60, 84, 40, 72, 12],
        'door_fr': [104, 86, 40, 50, 8], 'door_rl': [16, 140, 40, 50, 8], 'door_rr': [104, 140, 40, 50, 8],
        'fender_rl': [16, 194, 42, 46, 10], 'trunk': [62, 198, 36, 42, 8], 'fender_rr': [102, 194, 42, 46, 10],
        'rear_bumper': [30, 244, 100, 16, 8]}
ZONE = {'front': ['front_bumper', 'hood', 'fender_fl', 'fender_fr'],
        'rear': ['rear_bumper', 'trunk', 'fender_rl', 'fender_rr'],
        'left': ['door_fl', 'door_rl'], 'right': ['door_fr', 'door_rr'], 'roof': ['roof']}
DMGZONE = {'Front End': ['front'], 'Rear End': ['rear'], 'Side': ['left', 'right'],
           'All Over': ['front', 'rear', 'left', 'right', 'roof'], 'Rollover': ['roof', 'left', 'right'],
           'Undercarriage': []}

STYLE = (
    '<style id="ua-usa-lots-v1">'
    '.kl-filters{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:12px}'
    '.kl-filters label{display:grid;gap:4px;font-size:13px;opacity:.9}'
    '.kl-filters select,.kl-filters input{width:100%;min-width:0;box-sizing:border-box;padding:10px;border-radius:10px;'
    'border:1px solid #2a3b55;background:#0B1524;color:#fff;font-size:15px}'
    '.kl-count{margin:6px 0 14px;opacity:.9}.kl-count b{color:#f2b544}'
    '.kl-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px;align-items:stretch}'
    '@media(max-width:600px){.kl-filters{grid-template-columns:1fr 1fr}.kl-grid{grid-template-columns:1fr 1fr;gap:10px}'
    '.kl-item b{font-size:15px}}'
    '.kl-cell{display:flex;flex-direction:column;text-align:left;border-radius:14px;overflow:hidden;cursor:pointer;'
    'background:#13233a;border:1px solid #23344f;color:#fff;font:inherit}'
    '.kl-cell:focus-visible{outline:2px solid #2f6df0;outline-offset:2px}'
    '.kl-item{display:flex;flex-direction:column;gap:6px;padding-bottom:4px}'
    '.kl-item img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block;background:#0B1524}'
    '.kl-item>b,.kl-item>span{padding:0 12px}.kl-item>b{font-size:17px}.kl-item>span{opacity:.85;font-size:14px}'
    '.kl-when{color:#f2b544;font-size:13px!important;opacity:1!important}'
    '.kl-usd{color:#4ade80;font-weight:800;font-size:18px}.kl-tbd{color:#f2b544;font-weight:700}'
    '.kl-assess{display:flex;flex-direction:column;gap:8px;padding:6px 12px 12px;margin-top:auto}'
    '.kl-verdict{font-weight:800;font-size:13px;text-align:center;padding:7px;border-radius:9px}'
    '.kl-verdict.light{background:#13321f;color:#6ee7a0}.kl-verdict.medium{background:#3a2f12;color:#f2c15c}'
    '.kl-verdict.heavy{background:#3a1515;color:#f08a8a}'
    '.kl-diagram{display:flex;justify-content:center}.kl-car{width:118px;height:auto;display:block}'
    '.kl-dmgline{font-size:13px;text-align:center;color:#c4d0e0}.kl-dmgline b{color:#fff}'
    '.kl-chips{display:flex;flex-wrap:wrap;gap:6px;justify-content:center}'
    '.kl-chip{font-size:11.5px;font-weight:600;padding:4px 9px;border-radius:999px;white-space:nowrap}'
    '.kl-chip.ok{background:#13321f;color:#6ee7a0}.kl-chip.warn{background:#3a2f12;color:#f2c15c}'
    '.kl-chip.na{background:#1c2636;color:#8aa0bd}.kl-chip.dmg{background:#3a1515;color:#f08a8a}'
    '.kl-note{margin:14px 0 0;opacity:.7;font-size:13px;text-align:center;line-height:1.5}'
    '.kl-more{margin:16px auto 0;display:block;border:0;cursor:pointer}'
    '.kl-dialog{position:relative;width:min(760px,96vw);max-height:92vh;padding:0;border:0;border-radius:18px;'
    'background:#0B1524;color:#fff}.kl-dialog::backdrop{background:rgba(0,0,0,.7)}'
    '.kl-photos{display:flex;gap:6px;overflow-x:auto;scroll-snap-type:x mandatory}'
    '.kl-photos img{flex:0 0 100%;width:100%;aspect-ratio:4/3;object-fit:cover;scroll-snap-align:start}'
    '.kl-body{padding:16px 18px 20px;display:grid;gap:10px}.kl-body h3{margin:0;font-size:22px}'
    '.kl-specs{display:grid;grid-template-columns:auto 1fr;gap:6px 14px;margin:0}.kl-specs dt{opacity:.75}'
    '.kl-specs dd{margin:0;font-weight:600}'
    '.kl-close{position:absolute;z-index:1;top:8px;right:8px;border:0;border-radius:50%;width:38px;height:38px;'
    'font-size:22px;cursor:pointer;background:rgba(11,21,36,.85);color:#fff}'
    '</style>')

SECTION = (
    '<section class="kr-sec" id="usa-lots">'
    + _t('Лоти найближчих торгів', 'Лоты ближайших торгов', 'უახლოესი ვაჭრობის ლოტები', 'h2')
    + _t('Ціни — стартові в США. Ваша ціна під ключ — у менеджера.',
         'Цены — стартовые в США. Ваша цена под ключ — у менеджера.',
         'ფასები — საწყისი აშშ-ში. თქვენი ფასი გასაღებით — მენეჯერთან.', 'p')
    + '<div class="kl-filters">'
    '<label>' + _t('Марка', 'Марка', 'მარკა') + '<select id="kl-maker"></select></label>'
    '<label>' + _t('Модель', 'Модель', 'მოდელი') + '<select id="kl-model"></select></label>'
    '<label>' + _t('Рік від', 'Год от', 'წელი დან') + '<input id="kl-year" type="number" inputmode="numeric"></label>'
    '<label>' + _t('Пробіг до, км', 'Пробег до, км', 'გარბენი მდე, კმ')
    + '<input id="kl-km" type="number" inputmode="numeric"></label>'
    '<label>' + _t('Ціна до, $', 'Цена до, $', 'ფასი მდე, $') + '<input id="kl-usd" type="number" inputmode="numeric">'
    '</label>'
    '<label>' + _t('Пошкодження', 'Повреждение', 'დაზიანება') + '<select id="kl-dmg"></select></label>'
    '<label>' + _t('Заводиться', 'Заводится', 'ეშვება') + '<select id="kl-run">'
    + _t('Усі', 'Все', 'ყველა', 'option', ' value=""')
    + _t('Тільки що заводяться', 'Только заводятся', 'მხოლოდ ეშვება', 'option', ' value="1"')
    + '</select></label>'
    '<label id="kl-ab-l" hidden>' + _t('Подушки', 'Подушки', 'ბალიშები') + '<select id="kl-ab"></select></label>'
    '<label id="kl-key-l" hidden>' + _t('Ключі', 'Ключи', 'გასაღები') + '<select id="kl-key"></select></label>'
    '<label>' + _t('Сортування', 'Сортировка', 'დალაგება') + '<select id="kl-sort">'
    + _t('Спочатку цілісніші', 'Сначала целее', 'ჯერ უკეთესი', 'option', ' value="cond"')
    + _t('Спочатку дешевші', 'Сначала дешевле', 'ჯერ იაფი', 'option', ' value="usd"')
    + _t('Спочатку новіші', 'Сначала новее', 'ჯერ ახალი', 'option', ' value="year"')
    + _t('Менший пробіг', 'Меньший пробег', 'ნაკლები გარბენი', 'option', ' value="km"')
    + '</select></label></div>'
    '<p class="kl-count">' + _t('Знайдено авто:', 'Найдено авто:', 'ნაპოვნია ავტომობილი:') + ' <b id="kl-n">0</b></p>'
    '<div class="kl-grid" id="kl-grid"></div>'
    '<button class="kr-btn kl-more" id="kl-more" type="button" hidden>'
    + _t('Показати ще', 'Показать ещё', 'მეტის ჩვენება') + '</button>'
    + _t('Пошкодження — за класифікацією аукціону IAAI (страхова), не огляд: може відрізнятися від фото. '
         'Орієнтуйтеся на фото; детальну оцінку дасть менеджер.',
         'Повреждение — по классификации аукциона IAAI (страховая), не осмотр: может отличаться от фото. '
         'Ориентируйтесь на фото; детальную оценку даст менеджер.',
         'დაზიანება — IAAI-ის კლასიფიკაციით, არა დათვალიერება: შეიძლება განსხვავდებოდეს ფოტოსგან.',
         'p', ' class="kl-note"')
    + '<dialog class="kl-dialog" id="kl-card"><button class="kl-close" type="button" data-kl-close aria-label="×">×</button>'
    '<div id="kl-card-body"></div></dialog>'
    '</section>')

SCRIPT = (
    '<script>(function(){"use strict";'
    'var L=' + json.dumps(LABELS, ensure_ascii=False) + ',TR=' + json.dumps(TR, ensure_ascii=False)
    + ',RANK=' + json.dumps(DAMAGE_RANK, ensure_ascii=False) + ',RECT=' + json.dumps(RECT, ensure_ascii=False)
    + ',ZONE=' + json.dumps(ZONE, ensure_ascii=False) + ',DZ=' + json.dumps(DMGZONE, ensure_ascii=False)
    + ',PAGE=24,lots=[],shown=0,list=[];'
    'function $(i){return document.getElementById(i);}'
    'function esc(s){return String(s==null?"":s).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'
    '"\\"":"&quot;"}[c];});}'
    'function span(uk,ru,ka){return \'<span data-uk="\'+esc(uk)+\'" data-ru="\'+esc(ru)+\'" data-ka="\'+esc(ka)+\'">\'+esc(uk)+"</span>";}'
    'function lab(a){return span(a[0],a[1],a[2]);}'
    'function t(k){return lab(L[k]);}'
    'function tv(f,v){var d=TR[f]&&TR[f][v];return d?span(d[0],d[1],d[0]):esc(v);}'
    'function trv(f,v){if(!v)return v;var d=TR[f]&&TR[f][v];return d?(document.documentElement.lang==="ru"?d[1]:d[0]):v;}'
    'function rank(l){var r=RANK[l.damage];return r==null?5:r;}'
    # Map an IAAI damage label to body zones by keyword (handles «Left Side», «Left Front», «Front & Rear»…).
    'function zones(d){if(!d)return [];var s=String(d).toLowerCase();'
    'if(/all over/.test(s))return ["front","rear","left","right","roof"];'
    'if(/rollover/.test(s))return ["roof","left","right"];var z=[];'
    'if(/front/.test(s))z.push("front");if(/rear/.test(s))z.push("rear");'
    'if(/side/.test(s)){if(/left/.test(s)&&/right/.test(s)){z.push("left","right");}'
    'else if(/left/.test(s)){z.push("left");}else if(/right/.test(s)){z.push("right");}else{z.push("left","right");}}return z;}'
    # Normalize IAAI values that arrive with a scraped tail: airbags «Intact Vehicle Description…» → «Intact»; start «Run & Drive: …» → «Run & Drive».
    'function abv(v){return v?String(v).split(" ")[0]:"";}'
    'function scv(v){return v?String(v).split(":")[0].trim():"";}'
    'function ttl(v){if(!v)return v;var ru=document.documentElement.lang==="ru";'
    'if(/salvage/i.test(v))return ru?"Салвидж":"Салвідж";if(/rebuild/i.test(v))return ru?"Восстановительный":"Відновлюваний";'
    'if(/clear|clean/i.test(v))return ru?"Чистый":"Чистий";if(/original/i.test(v))return ru?"Оригинал":"Оригінал";return v;}'
    'function odos(v){if(!v)return v;var ru=document.documentElement.lang==="ru";'
    'return /^actual/i.test(v)?(ru?"Реальный":"Реальний"):(ru?"Неизвестный":"Невідомий");}'
    'function sev(l){if(!l.damage)return "";var r=RANK[l.damage];if(r==null)return "medium";return r<=2?"light":r<=4?"medium":"heavy";}'
    'function n(x){return Number(x||0).toLocaleString("uk-UA");}'
    'function pval(l){return l.start_usd||l.value_usd||0;}'
    'function when(s){try{return new Date(s).toLocaleString(document.documentElement.lang||"uk",'
    '{day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit"});}catch(e){return "";}}'
    'function opt(sel,values){var keep=sel.value;sel.innerHTML="<option value=\\"\\">"+L.all[0]+"</option>"'
    '+values.map(function(v){return "<option>"+esc(v)+"</option>";}).join("");sel.value=values.indexOf(keep)<0?"":keep;'
    'sel.options[0].setAttribute("data-uk",L.all[0]);sel.options[0].setAttribute("data-ru",L.all[1]);'
    'sel.options[0].setAttribute("data-ka",L.all[2]);}'
    'function opt2(sel,values,label){sel.innerHTML=\'<option value="">\'+L.all[0]+"</option>"'
    '+values.map(function(v){return \'<option value="\'+esc(v)+\'">\'+esc(label(v))+"</option>";}).join("");}'
    'function uniq(a){return a.filter(function(v,i){return v&&a.indexOf(v)===i;}).sort();}'
    'function models(){var m=$("kl-maker").value;opt($("kl-model"),uniq(lots.filter(function(l){'
    'return !m||l.maker===m;}).map(function(l){return l.model;})));}'
    'function diagram(l){var hot={};[l.damage,l.secondary_damage].forEach(function(d){zones(d).forEach(function(z){hot[z]=1;});});'
    'var col={};Object.keys(ZONE).forEach(function(z){ZONE[z].forEach(function(p){col[p]=hot[z]?"#c23b3b":"#1f8f46";});});'
    'var s=\'<svg viewBox="0 0 160 290" class="kl-car" xmlns="http://www.w3.org/2000/svg">\''
    '+\'<rect x="8" y="6" width="144" height="272" rx="30" fill="#0b1626" stroke="#35507f" stroke-width="2"/>\';'
    'Object.keys(RECT).forEach(function(k){var r=RECT[k];s+=\'<rect x="\'+r[0]+\'" y="\'+r[1]+\'" width="\'+r[2]+\'" height="\'+r[3]'
    '+\'" rx="\'+r[4]+\'" fill="\'+col[k]+\'" stroke="#0b1626" stroke-width="2"/>\';});'
    'return s+\'<rect x="58" y="80" width="44" height="2" fill="#0b1626"/><rect x="58" y="158" width="44" height="2" fill="#0b1626"/></svg>\';}'
    'function chips(l){var c="";'
    'var ab=abv(l.airbags);'
    'if(ab)c+=\'<span class="kl-chip \'+(/intact/i.test(ab)?"ok":"dmg")+\'">\'+t("ab")+": "+tv("airbags",ab)+"</span>";'
    'if(l.keys&&!/n\\/?a/i.test(l.keys))c+=\'<span class="kl-chip \'+(/present|yes/i.test(l.keys)?"ok":"dmg")+\'">\'+t("keys")+": "+tv("keys",l.keys)+"</span>";'
    'var sc=scv(l.start_code);'
    'if(sc)c+=\'<span class="kl-chip \'+(/run|start/i.test(sc)?"ok":"warn")+\'">\'+(/run|start/i.test(sc)?t("runs_yes"):t("runs_no"))+"</span>";'
    'if(l.title_type){var tt=l.title_type,bad=/salvage|rebuild/i.test(tt),good=/clear|clean|original/i.test(tt);'
    'var tval=/salvage/i.test(tt)?lab(L.t_salvage):/rebuild/i.test(tt)?lab(L.t_rebuild):/clear|clean/i.test(tt)?lab(L.t_clear):/original/i.test(tt)?lab(L.t_original):esc(tt);'
    'c+=\'<span class="kl-chip \'+(bad?"warn":good?"ok":"na")+\'">\'+t("title")+": "+tval+"</span>";}'
    'if(l.odometer_status){var oa=/^actual/i.test(l.odometer_status);'
    'c+=\'<span class="kl-chip \'+(oa?"ok":"warn")+\'">\'+t("odo_c")+": "+lab(oa?L.od_ok:L.od_no)+"</span>";}'
    'return c;}'
    # Show the condition read only when the feed carries REAL condition data: any R2 field, or a located
    # collision damage (primary/secondary). A bare placeholder damage (e.g. uniform «Normal Wear») with no R2
    # is NOT trusted — the block stays hidden so the card never claims «ціле/green» for a car we cannot assess.
    # IAAI "Primary Damage" is an insurer label, not an inspection, and can disagree with the photos, so a
    # verdict/green body is shown ONLY when the label names a zone (Front/Rear/Side/All Over/Rollover). Any other
    # damage (Normal Wear, Hail, Mechanical…) is shown as a neutral IAAI-text chip — never «ціле/green».
    'function assess(l){'
    'var r2=l.airbags||l.keys||l.title_type||l.secondary_damage||l.odometer_status||scv(l.start_code);'
    'var loc=zones(l.damage).length||zones(l.secondary_damage).length;'
    'if(!r2&&!loc)return "";var h=\'<div class="kl-assess">\';'
    # A located collision is never «ціле/green»: severity is at least medium, from the worst of primary/secondary rank.
    'if(loc){var rr=Math.max(rank(l),RANK[l.secondary_damage]==null?0:RANK[l.secondary_damage]);'
    'var sv=rr>=5?"heavy":"medium",vt=sv==="heavy"?L.v_heavy:L.v_medium;'
    'h+=\'<div class="kl-verdict \'+sv+\'">\'+lab(vt)+"</div>";'
    'h+=\'<div class="kl-diagram">\'+diagram(l)+"</div>";'
    'h+=\'<div class="kl-dmgline">\'+t("hit")+": <b>"+tv("damage",l.damage)'
    '+(l.secondary_damage?" + "+tv("damage",l.secondary_damage):"")+"</b></div>";}'
    'var dc=(!loc&&l.damage)?\'<span class="kl-chip na">\'+t("damage")+": "+tv("damage",l.damage)+"</span>":"";'
    'var ch=dc+chips(l);if(ch)h+=\'<div class="kl-chips">\'+ch+"</div>";return h+"</div>";}'
    'function price(l){var p=pval(l);return p?\'<span class="kl-usd">$\'+n(p)+"</span>":\'<span class="kl-tbd">\'+t("tbd")+"</span>";}'
    'function card(l){return \'<div class="kl-cell" role="button" tabindex="0" data-kl-lot="\'+esc(l.id)+\'">\''
    '+\'<div class="kl-item">\''
    '+(l.photos&&l.photos[0]?\'<img loading="lazy" decoding="async" alt="" src="\'+esc(l.photos[0])+\'">\':"")'
    '+(l.auction_start?\'<span class="kl-when">\'+when(l.auction_start)+"</span>":"")'
    '+"<b>"+esc(l.title)+" "+(l.year||"")+"</b><span>"+n(l.mileage_km)+" "+t("km")+"</span>"+price(l)'
    '+"</div>"+assess(l)+"</div>";}'
    'function filter(){var m=$("kl-maker").value,md=$("kl-model").value,y=+$("kl-year").value||0,'
    'km=+$("kl-km").value||0,usd=+$("kl-usd").value||0,s=$("kl-sort").value,dm=$("kl-dmg").value,rn=$("kl-run").value,'
    'ab=$("kl-ab").value,ky=$("kl-key").value;'
    'list=lots.filter(function(l){var p=pval(l);return (!m||l.maker===m)&&(!md||l.model===md)&&(l.year||0)>=y'
    '&&(!km||l.mileage_km<=km)&&(!usd||!p||p<=usd)&&(!dm||l.damage===dm)&&(!rn||/run|start/i.test(scv(l.start_code)))'
    '&&(!ab||abv(l.airbags)===ab)&&(!ky||l.keys===ky);});'
    'list.sort(function(a,b){return s==="year"?(b.year||0)-(a.year||0):s==="km"?(a.mileage_km||0)-(b.mileage_km||0):'
    's==="usd"?(pval(a)||1e12)-(pval(b)||1e12):rank(a)-rank(b);});'
    '$("kl-n").textContent=n(list.length);$("kl-grid").innerHTML="";shown=0;more();}'
    'function more(){$("kl-grid").insertAdjacentHTML("beforeend",list.slice(shown,shown+PAGE).map(card).join(""));'
    'shown+=PAGE;$("kl-more").hidden=shown>=list.length;}'
    'function row(k,v){return v?"<dt>"+t(k)+"</dt><dd>"+esc(v)+"</dd>":"";}'
    'function gallery(l){fetch("' + GALLERY + '"+encodeURIComponent(l.id)+".json").then(function(r){'
    'return r.ok?r.json():null;}).then(function(g){var box=document.querySelector("#kl-card-body .kl-photos");'
    'if(!g||!g.photos||!box||!$("kl-card").open)return;'
    'box.insertAdjacentHTML("beforeend",g.photos.slice(box.children.length).map(function(p){'
    'return \'<img alt="" src="\'+esc(p)+\'">\';}).join(""));}).catch(function(){});}'
    'function open(id){var l=lots.filter(function(x){return String(x.id)===String(id);})[0];if(!l)return;'
    '$("kl-card-body").innerHTML=\'<div class="kl-photos">\'+(l.photos||[]).map(function(p){return \'<img alt="" src="\''
    '+esc(p)+\'">\';}).join("")+\'</div><div class="kl-body"><h3>\'+esc(l.title)+" "+(l.year||"")+"</h3>"'
    '+price(l)'
    '+\'<dl class="kl-specs">\'+row("mileage",n(l.mileage_km)+" км")+row("engine",l.engine)'
    '+row("gear",trv("gear",l.transmission))+row("fuel",trv("fuel",l.fuel))+row("drive",trv("drive",l.drive))'
    '+row("damage",trv("damage",l.damage))+row("secondary",trv("damage",l.secondary_damage))'
    '+row("ab",trv("airbags",abv(l.airbags)))+row("keys",trv("keys",l.keys))+row("f_runs",scv(l.start_code))'
    '+row("loss",l.loss_type)+row("title",ttl(l.title_type))+row("odo",odos(l.odometer_status))'
    '+row("house",l.auction)+row("start",when(l.auction_start))+"</dl>"'
    '+\'<a class="kr-btn" href="#lots" data-quick-lead-auction="usa" data-quick-lead-lot="\'+esc(l.id)'
    '+\'" data-quick-lead-lot-title="\'+esc(l.title+" "+(l.year||""))+\'" data-quick-lead-title="— \'+esc(l.title+" "+(l.year||""))'
    '+\'">\'+t("contact")+"</a></div>";$("kl-card").showModal();gallery(l);}'
    'document.addEventListener("click",function(e){'
    'var c=e.target.closest&&e.target.closest("[data-kl-lot]");'
    'if(c){open(c.getAttribute("data-kl-lot"));return;}'
    'if(e.target.closest&&(e.target.closest("[data-kl-close]")||e.target.closest("[data-quick-lead-lot]")))'
    '$("kl-card").close();});'
    'document.addEventListener("keydown",function(e){if((e.key==="Enter"||e.key===" ")&&e.target.closest){'
    'var c=e.target.closest("[data-kl-lot]");if(c){e.preventDefault();open(c.getAttribute("data-kl-lot"));}}});'
    '["kl-year","kl-km","kl-usd","kl-sort","kl-model","kl-dmg","kl-run","kl-ab","kl-key"].forEach(function(i){$(i).addEventListener("change",filter);});'
    '$("kl-maker").addEventListener("change",function(){models();filter();});'
    '$("kl-more").addEventListener("click",more);'
    'fetch("' + DATA + '",{cache:"no-cache"}).then(function(r){return r.ok?r.json():{lots:[]};})'
    '.then(function(d){lots=(d&&d.lots)||[];opt($("kl-maker"),uniq(lots.map(function(l){return l.maker;})));'
    'opt2($("kl-dmg"),uniq(lots.map(function(l){return l.damage;})),function(v){return trv("damage",v);});'
    'opt2($("kl-ab"),uniq(lots.map(function(l){return abv(l.airbags);})),function(v){return trv("airbags",v);});'
    'opt2($("kl-key"),uniq(lots.map(function(l){return l.keys;})),function(v){return trv("keys",v);});'
    'if($("kl-ab").options.length>1)$("kl-ab-l").hidden=false;'
    'if($("kl-key").options.length>1)$("kl-key-l").hidden=false;models();'
    'filter();hash();}).catch(function(){});'
    'function hash(){var m=/^#lot-([\\w-]+)$/.exec(location.hash);if(m&&lots.length){'
    'var a=$("lots");if(a)a.scrollIntoView();open(m[1]);}}'
    'window.addEventListener("hashchange",hash);'
    '})();</script>')

BLOCK = MARK + STYLE + SECTION + SCRIPT + END


def apply(html):
    """usa.html with the standard lot list after the AMC auction-source cards; any other page unchanged."""
    if not isinstance(html, str):
        return html
    if MARK in html:
        start = html.index(MARK)
        end = html.index(END, start) + len(END)
        return html[:start] + BLOCK + html[end:]
    if html.count(AFTER) != 1:
        return html
    end = html.index(AFTER) + len(AFTER)
    return html[:end] + BLOCK + html[end:]


def remove(html):
    if MARK not in html:
        return html
    start = html.index(MARK)
    end = html.index(END, start) + len(END)
    return html[:start] + html[end:]
