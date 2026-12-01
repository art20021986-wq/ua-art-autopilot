"""«🔎 Автопошук авто» — клиент сам задаёт поиск (CLIENT-SEARCH-001, владелец 01.12, макет 91 «да»; палитра 61).
Используется только при сборке страницы.

Слой ua-cab-search-v1 поверх блока клиента (ua-cab-mirror-v4 рисует #cab-search: «Ваші запити · N з M» и запросы):
у каждого запроса «✕ Видалити»; пока поисков меньше разрешённого — форма как у управляющих: страны сверху, оценка по
выбранным странам (картинка 78, те же отметки GRADES), марка, модель, роки, пробіг до, ціна до, паливо, колір (палитра
61), строка «Шукаємо: …» и «🔎 Шукати». Запрос — POST /api/auction/alerts/my_add (alerts/my_delete), ответ — кабинет
клиента (window.uaCabShow). Приветствие и авто (или «Очікуйте…») приходят в его Telegram-группу. Только этот слой;
остальная страница не меняется; каждое место — ровно один раз.
"""
import json

import cabinet_manager
import palette

HEAD_END, BODY_END = '</head>', '</body>'
# [uk, ru, ka]
TEXT = {
    'new': ['➕ Новий пошук', '➕ Новый поиск', '➕ ახალი ძიება'],
    'countries': ['Країни', 'Страны', 'ქვეყნები'], 'all_c': ['🌍 Усі', '🌍 Все', '🌍 ყველა'],
    'korea': ['🇰🇷 Корея', '🇰🇷 Корея', '🇰🇷 კორეა'], 'japan': ['🇯🇵 Японія', '🇯🇵 Япония', '🇯🇵 იაპონია'],
    'usa': ['🇺🇸 Америка', '🇺🇸 Америка', '🇺🇸 ამერიკა'],
    'grade': ['Оцінка стану', 'Оценка состояния', 'მდგომარეობა'],
    'first': ['1-ша літера · аварії', '1-я буква · аварии', '1-ლი ასო · ავარიები'],
    'second': ['2-га літера · кузов зараз', '2-я буква · кузов сейчас', '2-ე ასო · ძარა'],
    'runs': ['🚗 тільки на ходу (Run & Drive)', '🚗 только на ходу (Run & Drive)', '🚗 მხოლოდ სვლაზე'],
    'damage': ['Основне пошкодження', 'Основное повреждение', 'ძირითადი დაზიანება'],
    'maker': ['Марка', 'Марка', 'მარკა'], 'title': ['Модель', 'Модель', 'მოდელი'], 'any': ['будь-яка', 'любая', 'ნებისმიერი'],
    'year_from': ['Рік від', 'Год от', 'წელი -დან'], 'year_to': ['Рік до', 'Год до', 'წელი -მდე'],
    'km': ['Пробіг до, км', 'Пробег до, км', 'გარბენი -მდე'], 'usd': ['Ціна до, $', 'Цена до, $', 'ფასი -მდე, $'],
    'fuel': ['Паливо', 'Топливо', 'საწვავი'], 'color': ['🎨 Колір', '🎨 Цвет', '🎨 ფერი'],
    'go': ['🔎 Шукати', '🔎 Искать', '🔎 ძიება'], 'del': ['✕ Видалити', '✕ Удалить', '✕ წაშლა'],
    'del_q': ['Видалити цей пошук?', 'Удалить этот поиск?', 'წავშალოთ?'],
    'seek': ['Шукаємо', 'Ищем', 'ვეძებთ'], 'wait': ['Зачекайте…', 'Подождите…', 'მოიცადეთ…'],
    'done': ['✅ Пошук створено — привітання і авто прийдуть у вашу Telegram-групу.',
             '✅ Поиск создан — приветствие и авто придут в вашу Telegram-группу.', '✅ ძიება შეიქმნა.'],
    'full': ['Створено всі дозволені пошуки. Щоб додати новий — видаліть один зі старих.',
             'Созданы все разрешённые поиски. Чтобы добавить новый — удалите один из старых.', 'ლიმიტი ამოიწურა.'],
    'e_maker': ['Оберіть марку або модель.', 'Выберите марку или модель.', 'აირჩიეთ მარკა.'],
    'e_auctions': ['Оберіть країну.', 'Выберите страну.', 'აირჩიეთ ქვეყანა.'],
    'e_limit': ['Більше пошуків не можна.', 'Больше поисков нельзя.', 'მეტი არ შეიძლება.'],
    'e_no_group': ['Пошук стане доступний, щойно менеджер підключить вашу групу.',
                   'Поиск станет доступен, как только менеджер подключит вашу группу.', 'ჯერ არ არის ჯგუფი.'],
    'error': ['Не вдалося. Спробуйте ще раз.', 'Не удалось. Попробуйте ещё раз.', 'ვერ მოხერხდა.'],
    'fuel_gasoline': ['бензин', 'бензин', 'ბენზინი'], 'fuel_diesel': ['дизель', 'дизель', 'დიზელი'],
    'fuel_hybrid': ['гібрид', 'гибрид', 'ჰიბრიდი'], 'fuel_electric': ['електро', 'электро', 'ელექტრო'],
    'fuel_lpg': ['газ (LPG)', 'газ (LPG)', 'გაზი (LPG)'], 'fuel_hydrogen': ['водень', 'водород', 'წყალბადი'],
}
STYLE = ('<style id="ua-cab-search-v1">' + palette.CSS
         + '.csx-del{float:right;margin-left:8px;padding:4px 9px;border-radius:9px;border:1px solid #2a3b55;background:transparent;'
         'color:#fca5a5;font:inherit;font-size:12.5px;cursor:pointer}.csx-form{margin-top:14px;border-top:1px solid #2a3b55;'
         'padding-top:12px}.csx-form h3{margin:0 0 8px;font-size:16px}.csx-l{display:block;font-size:12.5px;color:#9fb0c8;'
         'margin:8px 2px 4px}.csx-row{display:flex;flex-wrap:wrap;gap:6px}.csx-b{padding:7px 10px;border-radius:10px;'
         'border:1px solid #2a3b55;background:#13233a;color:#fff;font:inherit;cursor:pointer;min-width:44px}'
         '.csx-b small{display:block;font-size:11px;opacity:.75}.csx-b.on{border:2px solid #f2b544;background:#3a3016;'
         'color:#f2c867;font-weight:700}.csx-grid{display:grid;grid-template-columns:1fr 1fr;gap:6px}.csx-grid>*{min-width:0}'
         '.csx-form select,.csx-form input{width:100%;box-sizing:border-box;padding:9px 10px;border-radius:10px;'
         'border:1px solid #2a3b55;background:#101c2e;color:#fff;font:inherit}.csx-sum{background:#11261c;border:1px solid #2c5a3e;'
         'color:#bff0cf;border-radius:10px;padding:8px 10px;margin-top:10px;font-size:13px}.csx-go{display:block;width:100%;'
         'margin-top:10px;padding:12px;border:0;border-radius:12px;background:#f2b544;color:#0B1524;font:inherit;font-weight:800;'
         'font-size:16px;cursor:pointer}.csx-msg{min-height:1em;margin:8px 2px 0;font-size:13.5px;color:#fcd34d}'
         '.csx-note{margin-top:12px;font-size:13.5px;opacity:.85}</style>')
SCRIPT = (
    '<script id="ua-cab-search-v1-js">(function(){"use strict";' + palette.JS + 'var T='
    + json.dumps(TEXT, ensure_ascii=False) + ',GR=' + json.dumps(cabinet_manager.GRADES, ensure_ascii=False)
    + ',KMS=' + json.dumps(cabinet_manager.KM_STEPS) + ',AUCS=["korea","japan","usa"],last=null,cs=["korea"],'
    'gs={korea:{first:[],second:[]},japan:[],usa:{runs:false,damage:[]}},pal=null,keep={};'
    'function L(){var l=document.documentElement.lang||"uk";return l==="ru"?1:l==="ka"?2:0;}'
    'function t(k){return T[k][L()];}function $(id){return document.getElementById(id);}'
    'function el(tag,cls,text,kids){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;'
    '(kids||[]).forEach(function(k){if(k)e.appendChild(k);});return e;}'
    'function n(x){return Number(x||0).toLocaleString("uk-UA");}'
    'function post(a,b){return fetch("/api/auction/"+a,{method:"POST",credentials:"same-origin",'
    'headers:{"Content-Type":"application/json"},body:JSON.stringify(b||{})}).then(function(r){return r.json().then('
    'function(d){if(!r.ok)throw d;return d;});});}'
    'function btn(cls,text,on,click,small){var b=el("button","csx-b"+(on?" on":"")+(cls?" "+cls:""),null,[el("span",null,text),'
    'small?el("small",null,small):null]);b.type="button";b.addEventListener("click",click);return b;}'
    'function sel(id,items,first){var s=el("select");s.id=id;[["",first]].concat(items).forEach(function(x){var o=el("option",null,x[1]);'
    'o.value=x[0];s.appendChild(o);});if(keep[id]!=null)s.value=keep[id];s.addEventListener("change",function(){keep[id]=s.value;'
    'if(id==="csx-maker"){keep["csx-title"]="";draw();}else sum();});return s;}'
    'function field(label,ctl){return el("label",null,null,[el("span","csx-l",label),ctl]);}'
    'function toggle(list,x){var i=list.indexOf(x);if(i<0)list.push(x);else list.splice(i,1);draw();}'
    'function grades(box){if(cs.indexOf("korea")>=0){box.appendChild(el("span","csx-l","🇰🇷 "+t("grade")));'
    '["first","second"].forEach(function(k){box.appendChild(el("span","csx-l",t(k)));var r=el("div","csx-row");'
    'GR.korea[k].forEach(function(x){r.appendChild(btn("",x[0],gs.korea[k].indexOf(x[0])>=0,function(){toggle(gs.korea[k],x[0]);},'
    'x[1][L()]));});box.appendChild(r);});}'
    'if(cs.indexOf("japan")>=0){box.appendChild(el("span","csx-l","🇯🇵 "+t("grade")));var j=el("div","csx-row");'
    'GR.japan.forEach(function(x){j.appendChild(btn("",x[0],gs.japan.indexOf(x[0])>=0,function(){toggle(gs.japan,x[0]);},'
    'x[1][L()]));});box.appendChild(j);}'
    'if(cs.indexOf("usa")>=0){box.appendChild(el("span","csx-l","🇺🇸 "+t("grade")));var u=el("div","csx-row");'
    'u.appendChild(btn("",t("runs"),gs.usa.runs,function(){gs.usa.runs=!gs.usa.runs;draw();}));box.appendChild(u);'
    'box.appendChild(el("span","csx-l",t("damage")));var d=el("div","csx-row");GR.usa.forEach(function(x){'
    'd.appendChild(btn("",x[1][L()],gs.usa.damage.indexOf(x[0])>=0,function(){toggle(gs.usa.damage,x[0]);}));});box.appendChild(d);}}'
    'function chosen(){var g={};if(cs.indexOf("korea")>=0&&(gs.korea.first.length||gs.korea.second.length))'
    'g.korea={first:gs.korea.first.slice(),second:gs.korea.second.slice()};if(cs.indexOf("japan")>=0&&gs.japan.length)'
    'g.japan=gs.japan.slice();if(cs.indexOf("usa")>=0&&(gs.usa.runs||gs.usa.damage.length))'
    'g.usa={runs:gs.usa.runs,damage:gs.usa.damage.slice()};return g;}'
    'function val(id){var e=$(id);return e?e.value:"";}'
    'function data(){var c=pal?pal.get():{color_mode:"all",colors:[]};return{maker:val("csx-maker"),title:val("csx-title"),'
    'year_from:val("csx-yf"),year_to:val("csx-yt"),km_max:val("csx-km"),usd_max:val("csx-usd"),fuel:val("csx-fuel"),color:"",'
    'color_mode:c.color_mode,colors:c.colors,auctions:AUCS.filter(function(a){return cs.indexOf(a)>=0;}),grades:chosen(),wish:""};}'
    'function sum(){var s=$("csx-sum");if(!s)return;var d=data(),p=[];if(d.auctions.length)p.push(d.auctions.map(function(a){'
    'return t(a).replace(/^\\S+ /,"");}).join(", "));p.push([d.maker,d.title].filter(Boolean).join(" ")||"—");'
    'if(d.year_from||d.year_to)p.push((d.year_from||"…")+"–"+(d.year_to||"…"));if(d.km_max)p.push("≤ "+n(d.km_max)+" км");'
    'if(d.usd_max)p.push("≤ "+n(d.usd_max)+" $");if(d.fuel)p.push(t("fuel_"+d.fuel));if(pal)p.push(pal.text());'
    's.textContent=t("seek")+": "+p.join(" · ")+".";}'
    'function draw(){var f=$("csx-form");if(!f||!last)return;var o=last.options||{makers:{},years:[],fuels:[]};f.textContent="";'
    'f.appendChild(el("h3",null,t("new")));f.appendChild(el("span","csx-l",t("countries")));var c=el("div","csx-row");'
    'c.appendChild(btn("",t("all_c"),cs.length===3,function(){cs=cs.length===3?[]:AUCS.slice();draw();}));'
    'AUCS.forEach(function(a){c.appendChild(btn("",t(a),cs.indexOf(a)>=0,function(){toggle(cs,a);}));});f.appendChild(c);'
    'var g=el("div");grades(g);f.appendChild(g);var m=keep["csx-maker"]||"",ys=o.years.slice().reverse().map(function(y){return[String(y),String(y)];});'
    'f.appendChild(el("div","csx-grid",null,[field(t("maker"),sel("csx-maker",Object.keys(o.makers).map(function(k){return[k,k];}),t("any"))),'
    'field(t("title"),sel("csx-title",(o.makers[m]||[]).map(function(k){return[k,k];}),t("any"))),'
    'field(t("year_from"),sel("csx-yf",ys,t("any"))),field(t("year_to"),sel("csx-yt",ys,t("any"))),'
    'field(t("km"),sel("csx-km",KMS.map(function(k){return[String(k),n(k)];}),t("any"))),'
    'field(t("usd"),(function(){var i=el("input");i.id="csx-usd";i.type="number";i.min=1;i.inputMode="numeric";'
    'if(keep["csx-usd"])i.value=keep["csx-usd"];i.addEventListener("input",function(){keep["csx-usd"]=i.value;sum();});return i;})())]));'
    'f.appendChild(field(t("fuel"),sel("csx-fuel",o.fuels.map(function(x){return[x,t("fuel_"+x)];}),t("any"))));'
    'f.appendChild(el("span","csx-l",t("color")));var pb=el("div");f.appendChild(pb);var was=pal?pal.get():null;'
    'pal=uaPalette(pb,L);if(was)pal.set(was.color_mode,was.colors);pal.onchange=sum;'
    'var s=el("div","csx-sum");s.id="csx-sum";f.appendChild(s);var go=el("button","csx-go",t("go"));go.type="button";'
    'go.addEventListener("click",submit);f.appendChild(go);var msg=el("p","csx-msg");msg.id="csx-msg";f.appendChild(msg);sum();}'
    'function say(k){var m=$("csx-msg");if(m)m.textContent=t(k);}'
    'function submit(){say("wait");post("alerts/my_add",data()).then(function(d){keep={};pal=null;'
    'gs={korea:{first:[],second:[]},japan:[],usa:{runs:false,damage:[]}};if(window.uaCabShow)window.uaCabShow(d);say("done");})'
    '.catch(function(e){var k="e_"+((e&&e.error)||"");say(T[k]?k:"error");});}'
    'function remove(id){if(!window.confirm(t("del_q")))return;post("alerts/my_delete",{id:id}).then(function(d){'
    'if(window.uaCabShow)window.uaCabShow(d);}).catch(function(){window.alert(t("error"));});}'
    'function render(s){var card=document.querySelector("#cab-search .cs-box");if(!card||!s)return;'
    'var rows=card.querySelectorAll(".cs-req");s.requests.forEach(function(r,i){var row=rows[i];if(!row)return;'
    'var b=el("button","csx-del",t("del"));b.type="button";b.addEventListener("click",function(){remove(r.id);});'
    'row.insertBefore(b,row.firstChild);});var box=el("div","csx-form");box.id="csx-form";'
    'if(s.requests.length>=s.limit){card.appendChild(el("p","csx-note",t("full")));var mm=el("p","csx-msg");mm.id="csx-msg";'
    'card.appendChild(mm);return;}card.appendChild(box);draw();}'
    'document.addEventListener("ua-cab-data",function(e){last=e.detail&&e.detail.search;var msg=$("csx-msg"),'
    'said=msg?msg.textContent:"";render(last);if(said&&$("csx-msg"))$("csx-msg").textContent=said;});'
    'if(window.MutationObserver)new MutationObserver(function(){if(last)setTimeout(function(){render(last);},0);})'
    '.observe(document.documentElement,{attributes:true,attributeFilter:["lang"]});'
    '})();</script>')


def _once(page, mark, code):
    if page.count(mark) != 1:
        raise ValueError(code)


def apply(page):
    """«Мій кабінет» with the client's own search form (the mirror layer must already be there)."""
    for mark in (HEAD_END, BODY_END, 'id="ua-cab-mirror-v4-js"', '<div id="cab-search"></div>'):
        _once(page, mark, 'SEARCH_PAGE_UNEXPECTED')
    if 'ua-cab-search-v' in page:
        raise ValueError('SEARCH_ALREADY')
    return page.replace(HEAD_END, STYLE + HEAD_END).replace(BODY_END, SCRIPT + BODY_END)
