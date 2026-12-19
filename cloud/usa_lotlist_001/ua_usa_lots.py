"""USA lot list on video/usa.html — the same standard card as Korea/Japan (kl-* cards + one lot card with the photo
gallery «просмотры», specs and the manager-contact lead), fed by /video/usa/lots.json (IAAI, written by the server job).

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


# Plain-language meaning of the REAL auction condition codes → [uk, ru]. Explains actual IAAI fields; nothing invented.
EX = {
    'damage': {
        'Normal Wear & Tear': ['Звичайний знос — суттєвих пошкоджень немає, стан відповідає віку.',
                               'Обычный износ — существенных повреждений нет, состояние по возрасту.'],
        'Front End': ['Передній удар — пошкоджена передня частина (капот, бампер, можливо радіатор/рама). Потрібен огляд.',
                      'Передний удар — повреждена передняя часть (капот, бампер, возможно радиатор/рама). Нужен осмотр.'],
        'Rear End': ['Задній удар — пошкоджена задня частина (бампер, кришка багажника, ліхтарі).',
                     'Задний удар — повреждена задняя часть (бампер, крышка багажника, фонари).'],
        'Side': ['Бічний удар — пошкоджено бік кузова або двері.', 'Боковой удар — повреждён бок кузова или двери.'],
        'All Over': ['Пошкодження по всьому кузову — множинні удари.', 'Повреждения по всему кузову — множественные удары.'],
        'Hail': ['Град — вм’ятини від граду на кузові; механіка зазвичай ціла.',
                 'Град — вмятины от града на кузове; механика обычно цела.'],
        'Vandalism': ['Вандалізм — навмисні пошкодження кузова чи салону.', 'Вандализм — умышленные повреждения кузова или салона.'],
        'Undercarriage': ['Днище — пошкоджена нижня частина (підвіска, елементи рами знизу).',
                          'Днище — повреждена нижняя часть (подвеска, элементы рамы снизу).'],
        'Mechanical': ['Механічні — проблема з двигуном або КПП.', 'Механические — проблема с двигателем или КПП.'],
        'Rollover': ['Перекид — авто переверталося; можливі пошкодження даху та стійок.',
                     'Опрокидывание — авто переворачивалось; возможны повреждения крыши и стоек.'],
        'Minor Dent/Scratches': ['Дрібні вм’ятини та подряпини — косметика.', 'Мелкие вмятины и царапины — косметика.'],
        'Water/Flood': ['Вода/потоп — авто було у воді; є ризик для електрики.', 'Вода/потоп — авто было в воде; риск для электрики.'],
        'Burn': ['Пожежа — сліди вогню.', 'Пожар — следы огня.'],
    },
    'run': [['Не заводиться або статичний лот — стан двигуна невідомий.', 'Не заводится или статичный лот — состояние двигателя неизвестно.'],
            ['Заводиться і їде на момент огляду аукціону.', 'Заводится и едет на момент осмотра аукциона.']],
    'airbags': {'Intact': ['Подушки безпеки цілі — не спрацьовували.', 'Подушки безопасности целы — не срабатывали.'],
                'Deployed': ['Подушки спрацювали — авто було в ДТП, потрібна заміна.', 'Подушки сработали — авто было в ДТП, нужна замена.']},
    'title': {'SALVAGE': ['Салвідж — відновний документ (після страхового випадку).', 'Салвидж — восстановительный документ (после страхового случая).'],
              'CLEAR': ['Чистий документ — без відмітки про тотал.', 'Чистый документ — без отметки о тотале.']},
}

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
    'keys': {'Present': ['Є', 'Есть'], 'Yes': ['Є', 'Есть'], 'Absent': ['Нема', 'Нет'], 'No': ['Нема', 'Нет']},
    'damage': {'Normal Wear & Tear': ['Звичайний знос', 'Обычный износ'], 'Front End': ['Перед', 'Перёд'],
               'Rear End': ['Зад', 'Зад'], 'Side': ['Бік', 'Бок'], 'All Over': ['Весь кузов', 'Весь кузов'],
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
    'f_damage': ['Пошкодження', 'Повреждение', 'დაზიანება'], 'f_runs': ['Заводиться', 'Заводится', 'ეშვება'],
    'runs_only': ['Тільки що заводяться', 'Только заводятся', 'მხოლოდ ეშვება'],
    'sort_cond': ['Спочатку цілісніші', 'Сначала целее', 'ჯერ უკეთესი'],
    'ab': ['Подушки', 'Подушки', 'ბალიშები'], 'keys': ['Ключі', 'Ключи', 'გასაღები'],
    'secondary': ['Додаткове пошкодження', 'Доп. повреждение', 'დამატებითი დაზიანება'],
    'loss': ['Тип втрати', 'Тип убытка', 'დანაკარგის ტიპი'], 'title': ['Документ', 'Документ', 'დოკუმენტი'],
    'odo': ['Одометр', 'Одометр', 'ოდომეტრი'],
}

# Primary-damage severity for the «condition» sort (lower = closer to intact); unknown damage sits in the middle.
DAMAGE_RANK = {'Normal Wear & Tear': 0, 'Minor Dent/Scratches': 1, 'Hail': 2, 'Vandalism': 2, 'Side': 3,
               'Front End': 4, 'Rear End': 4, 'Mechanical': 5, 'Undercarriage': 6, 'All Over': 7, 'Rollover': 8}

STYLE = (
    '<style id="ua-usa-lots-v1">'
    '.kl-filters{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:12px}'
    '.kl-filters label{display:grid;gap:4px;font-size:13px;opacity:.9}'
    '.kl-filters select,.kl-filters input{width:100%;min-width:0;box-sizing:border-box;padding:10px;border-radius:10px;'
    'border:1px solid #2a3b55;background:#0B1524;color:#fff;font-size:15px}'
    '.kl-count{margin:6px 0 14px;opacity:.9}.kl-count b{color:#f2b544}'
    '.kl-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px}'
    '@media(max-width:600px){.kl-filters{grid-template-columns:1fr 1fr}.kl-grid{grid-template-columns:1fr 1fr;gap:10px}'
    '.kl-item b{font-size:15px}}'
    '.kl-item{display:grid;gap:6px;text-align:left;padding:0 0 12px;border-radius:14px;overflow:hidden;cursor:pointer;'
    'background:#13233a;border:1px solid #23344f;color:#fff;font:inherit}'
    '.kl-item img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block;background:#0B1524}'
    '.kl-item>b,.kl-item>span{padding:0 12px}.kl-item>b{font-size:17px}.kl-item>span{opacity:.85;font-size:14px}'
    '.kl-when{color:#f2b544;font-size:13px!important;opacity:1!important;padding:0 12px}'
    '.kl-tags{display:flex;flex-wrap:wrap;gap:6px;padding:4px 12px 0}'
    '.kl-tag{font-size:12px;font-weight:600;padding:3px 8px;border-radius:8px;white-space:nowrap}'
    '.kl-tag.dmg{background:#3a2a13;color:#f2b544}.kl-tag.run{background:#13321f;color:#6ee7a0}'
    '.kl-tag.norun{background:#3a1515;color:#f08a8a}'
    '.kl-tag.ab-ok{background:#13321f;color:#6ee7a0}.kl-tag.ab-no{background:#3a1515;color:#f08a8a}'
    '.kl-ex{display:inline-flex;align-items:center;gap:5px;margin:8px 12px 0;padding:7px 12px;border-radius:10px;'
    'border:1px solid #2f6df0;background:#13294d;color:#9cc0ff;font:inherit;font-size:13px;font-weight:700;cursor:pointer}'
    '.kl-ex:hover{background:#17336a}.kl-ex b{font-size:15px}'
    '.kl-exbox{margin:8px 12px 0;padding:11px 13px;border-radius:12px;background:#0e1b2e;border:1px solid #23344f;'
    'color:#d7e0ec;font-size:13px;line-height:1.5}'
    '.kl-expl{margin:8px 12px 0;padding:10px 12px;border-radius:12px;background:#0e1b2e;border:1px solid #23344f;'
    'color:#c9d3e0;font-size:13px;line-height:1.5}'
    '.kl-usd{color:#4ade80;font-weight:800;font-size:18px}.kl-tbd{color:#f2b544;font-weight:700}'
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
    + _t('Усі', 'Все', 'ყველა', 'option', '')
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
    '<dialog class="kl-dialog" id="kl-card"><button class="kl-close" type="button" data-kl-close aria-label="×">×</button>'
    '<div id="kl-card-body"></div></dialog>'
    '</section>')

SCRIPT = (
    '<script>(function(){"use strict";'
    'var L=' + json.dumps(LABELS, ensure_ascii=False) + ',TR=' + json.dumps(TR, ensure_ascii=False)
    + ',RANK=' + json.dumps(DAMAGE_RANK, ensure_ascii=False) + ',EX=' + json.dumps(EX, ensure_ascii=False)
    + ',PAGE=24,lots=[],shown=0,list=[];'
    'var MODE=(window.UA_USL_EXPLAIN==="text")?"text":"click";'
    'function $(i){return document.getElementById(i);}'
    'function lx(){var l=document.documentElement.lang;return l==="ru"?1:0;}'
    'function trv(f,v){if(!v)return v;var d=TR[f]&&TR[f][v];return d?(document.documentElement.lang==="ru"?d[1]:d[0]):v;}'
    'function rank(l){var r=RANK[l.damage];return r==null?5:r;}'
    'function expl(l){var p=[];if(l.damage&&EX.damage[l.damage])p.push(EX.damage[l.damage][lx()]);'
    'p.push(EX.run[l.runs?1:0][lx()]);if(l.airbags&&EX.airbags[l.airbags])p.push(EX.airbags[l.airbags][lx()]);'
    'if(l.title_type){var tt=/salvage/i.test(l.title_type)?"SALVAGE":/clear/i.test(l.title_type)?"CLEAR":0;'
    'if(tt&&EX.title[tt])p.push(EX.title[tt][lx()]);}return p.join(" · ");}'
    'function esc(s){return String(s==null?"":s).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'
    '"\\"":"&quot;"}[c];});}'
    'function t(k){var v=L[k];return \'<span data-uk="\'+esc(v[0])+\'" data-ru="\'+esc(v[1])+\'" data-ka="\'+esc(v[2])'
    '+\'">\'+esc(v[0])+"</span>";}'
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
    'function card(l){return \'<div class="kl-cell"><button class="kl-item" type="button" data-kl-lot="\'+esc(l.id)+\'">\''
    '+(l.photos&&l.photos[0]?\'<img loading="lazy" decoding="async" alt="" src="\'+esc(l.photos[0])+\'">\':"")'
    '+(l.auction_start?\'<span class="kl-when">\'+when(l.auction_start)+"</span>":"")'
    '+"<b>"+esc(l.title)+" "+(l.year||"")+"</b><span>"+n(l.mileage_km)+" "+t("km")+"</span>"+price(l)+tags(l)+"</button>"+explc(l)+"</div>";}'
    'function explc(l){var e=esc(expl(l));return MODE==="text"?\'<div class="kl-expl">\'+e+"</div>":'
    '\'<button class="kl-ex" type="button" data-kl-ex><b data-uk="Оцінка" data-ru="Оценка" data-ka="\\u10e8\\u10d4\\u10e4\\u10d0\\u10e1\\u10d4\\u10d1\\u10d0">Оцінка</b> \\u24d8</button>\'+\'<div class="kl-exbox" hidden>\'+e+"</div>";}'
    'function tags(l){return \'<div class="kl-tags">\''
    '+(l.damage?\'<span class="kl-tag dmg">\'+esc(trv("damage",l.damage))+"</span>":"")'
    '+(l.runs?\'<span class="kl-tag run">\'+t("runs_yes")+"</span>":\'<span class="kl-tag norun">\'+t("runs_no")+"</span>")'
    '+(l.airbags?\'<span class="kl-tag \'+(l.airbags==="Intact"?"ab-ok":"ab-no")+\'">\'+t("ab")+": "+esc(trv("airbags",l.airbags))+"</span>":"")'
    '+"</div>";}'
    'function price(l){var p=pval(l);return p?\'<span class="kl-usd">$\'+n(p)+"</span>":\'<span class="kl-tbd">\'+t("tbd")+"</span>";}'
    'function filter(){var m=$("kl-maker").value,md=$("kl-model").value,y=+$("kl-year").value||0,'
    'km=+$("kl-km").value||0,usd=+$("kl-usd").value||0,s=$("kl-sort").value,dm=$("kl-dmg").value,rn=$("kl-run").value,'
    'ab=$("kl-ab").value,ky=$("kl-key").value;'
    'list=lots.filter(function(l){var p=pval(l);return (!m||l.maker===m)&&(!md||l.model===md)&&(l.year||0)>=y'
    '&&(!km||l.mileage_km<=km)&&(!usd||!p||p<=usd)&&(!dm||l.damage===dm)&&(!rn||l.runs)'
    '&&(!ab||l.airbags===ab)&&(!ky||l.keys===ky);});'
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
    '+row("ab",trv("airbags",l.airbags))+row("keys",trv("keys",l.keys))'
    '+row("loss",l.loss_type)+row("title",l.title_type)+row("odo",l.odometer_status)'
    '+row("house",l.auction)+row("start",when(l.auction_start))+"</dl>"'
    '+\'<a class="kr-btn" href="#lots" data-quick-lead-auction="usa" data-quick-lead-lot="\'+esc(l.id)'
    '+\'" data-quick-lead-lot-title="\'+esc(l.title+" "+(l.year||""))+\'" data-quick-lead-title="— \'+esc(l.title+" "+(l.year||""))'
    '+\'">\'+t("contact")+"</a></div>";$("kl-card").showModal();gallery(l);}'
    'document.addEventListener("click",function(e){'
    'var x=e.target.closest&&e.target.closest("[data-kl-ex]");'
    'if(x){var b=x.nextElementSibling;if(b&&b.className.indexOf("kl-exbox")>-1){b.hidden=!b.hidden;}e.stopPropagation();e.preventDefault();return;}'
    'var c=e.target.closest&&e.target.closest("[data-kl-lot]");'
    'if(c){open(c.getAttribute("data-kl-lot"));return;}'
    'if(e.target.closest&&(e.target.closest("[data-kl-close]")||e.target.closest("[data-quick-lead-lot]")))'
    '$("kl-card").close();});'
    '["kl-year","kl-km","kl-usd","kl-sort","kl-model","kl-dmg","kl-run","kl-ab","kl-key"].forEach(function(i){$(i).addEventListener("change",filter);});'
    '$("kl-maker").addEventListener("change",function(){models();filter();});'
    '$("kl-more").addEventListener("click",more);'
    'fetch("' + DATA + '",{cache:"no-cache"}).then(function(r){return r.ok?r.json():{lots:[]};})'
    '.then(function(d){lots=(d&&d.lots)||[];opt($("kl-maker"),uniq(lots.map(function(l){return l.maker;})));'
    'opt2($("kl-dmg"),uniq(lots.map(function(l){return l.damage;})),function(v){return trv("damage",v);});'
    'opt2($("kl-ab"),uniq(lots.map(function(l){return l.airbags;})),function(v){return trv("airbags",v);});'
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
