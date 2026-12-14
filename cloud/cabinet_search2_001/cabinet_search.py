"""«🔎 Автопошук авто» — клиент сам задаёт поиск (CLIENT-SEARCH-001; CABINET-SEARCH-V2, владелец 11.12).
Используется только при сборке страницы.

Слой ua-cab-search-v2 поверх блока клиента (ua-cab-mirror-v4 рисует #cab-search: «Ваші запити · N з M» и запросы):
- «➕ Новий пошук» — сворачиваемый: шапка-кнопка сверху, снизу форма в отдельной рамке (країни, оцінка, марка,
  модель, роки, пробіг, ціна, паливо, колір, «Шукаємо: …», «🔎 Шукати»).
- Кожен збережений запит — сворачиваемый: шапка (опис) розкриває рядок «де шукаємо · надіслано N» і кнопки
  «✏ Редагувати» / «✕ Видалити».
- Пробіг: поле з підказками (datalist) — можна обрати крок або вписати точне число.
- «✏ Редагувати»: та сама форма, заповнена параметрами запиту; збереження — POST /api/auction/alerts/my_edit
  (id і лічильник «надіслано» зберігаються). Новий пошук — my_add, видалення — my_delete.
Остальная страница не меняется; каждое место — ровно один раз.
"""
import json

import cabinet_manager
import palette

HEAD_END, BODY_END = '</head>', '</body>'
# [uk, ru, ka]
TEXT = {
    'new': ['➕ Новий пошук', '➕ Новый поиск', '➕ ახალი ძიება'],
    'edit_h': ['✏ Редагувати пошук', '✏ Редактировать поиск', '✏ ძიების რედაქტირება'],
    'edit': ['✏ Редагувати', '✏ Редактировать', '✏ რედაქტირება'],
    'cancel': ['↩ Скасувати', '↩ Отменить', '↩ გაუქმება'],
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
    'km': ['Пробіг до, км', 'Пробег до, км', 'გარბენი -მდე'], 'km_u': ['км', 'км', 'კმ'],
    'km_hint': ['крок або точне число', 'шаг или точное число', 'ნაბიჯი ან ზუსტი რიცხვი'],
    'usd': ['Ціна до, $', 'Цена до, $', 'ფასი -მდე, $'],
    'fuel': ['Паливо', 'Топливо', 'საწვავი'], 'color': ['🎨 Колір', '🎨 Цвет', '🎨 ფერი'],
    'go': ['🔎 Шукати', '🔎 Искать', '🔎 ძიება'], 'save': ['💾 Зберегти зміни', '💾 Сохранить изменения', '💾 ცვლილების შენახვა'],
    'del': ['✕ Видалити', '✕ Удалить', '✕ წაშლა'],
    'del_q': ['Видалити цей пошук?', 'Удалить этот поиск?', 'წავშალოთ?'],
    'seek': ['Шукаємо', 'Ищем', 'ვეძებთ'], 'wait': ['Зачекайте…', 'Подождите…', 'მოიცადეთ…'],
    'sent': ['надіслано', 'отправлено', 'გაგზავნილია'],
    'done': ['✅ Пошук створено — привітання і авто прийдуть у вашу Telegram-групу.',
             '✅ Поиск создан — приветствие и авто придут в вашу Telegram-группу.', '✅ ძიება შეიქმნა.'],
    'done_e': ['✅ Пошук змінено — нові авто прийдуть у вашу Telegram-групу.',
               '✅ Поиск изменён — новые авто придут в вашу Telegram-группу.', '✅ ძიება შეიცვალა.'],
    'full': ['Створено всі дозволені пошуки. Щоб додати новий — видаліть один зі старих.',
             'Созданы все разрешённые поиски. Чтобы добавить новый — удалите один из старых.', 'ლიმიტი ამოიწურა.'],
    'e_maker': ['Оберіть марку або модель.', 'Выберите марку или модель.', 'აირჩიეთ მარკა.'],
    'e_auctions': ['Оберіть країну.', 'Выберите страну.', 'აირჩიეთ ქვეყანა.'],
    'e_limit': ['Більше пошуків не можна.', 'Больше поисков нельзя.', 'მეტი არ შეიძლება.'],
    'e_request': ['Пошук не знайдено.', 'Поиск не найден.', 'ძიება ვერ მოიძებნა.'],
    'e_no_group': ['Пошук стане доступний, щойно менеджер підключить вашу групу.',
                   'Поиск станет доступен, как только менеджер подключит вашу группу.', 'ჯერ არ არის ჯგუფი.'],
    'error': ['Не вдалося. Спробуйте ще раз.', 'Не удалось. Попробуйте ещё раз.', 'ვერ მოხერხდა.'],
    'fuel_gasoline': ['бензин', 'бензин', 'ბენზინი'], 'fuel_diesel': ['дизель', 'дизель', 'დიზელი'],
    'fuel_hybrid': ['гібрид', 'гибрид', 'ჰიბრიდი'], 'fuel_electric': ['електро', 'электро', 'ელექტრო'],
    'fuel_lpg': ['газ (LPG)', 'газ (LPG)', 'გაზი (LPG)'], 'fuel_hydrogen': ['водень', 'водород', 'წყალბადი'],
}
STYLE = ('<style id="ua-cab-search-v2">' + palette.CSS
         + '.csx-new{margin-top:14px;border:1px solid #2a3b55;border-radius:16px;overflow:hidden;background:#0f1c30}'
         '.csx-cap{display:flex;align-items:center;justify-content:space-between;gap:10px;width:100%;box-sizing:border-box;'
         'padding:13px 15px;border:0;background:#13233a;color:#fff;font:inherit;font-weight:800;font-size:16px;cursor:pointer}'
         '.csx-cap-i{transition:transform .2s;opacity:.8;font-size:14px}.csx-new.open .csx-cap-i{transform:rotate(180deg)}'
         '.csx-body{display:none;padding:14px 15px 16px}.csx-new.open .csx-body{display:block}'
         '.csx-l{display:block;font-size:12.5px;color:#9fb0c8;margin:8px 2px 4px}.csx-row{display:flex;flex-wrap:wrap;gap:6px}'
         '.csx-b{padding:7px 10px;border-radius:10px;border:1px solid #2a3b55;background:#13233a;color:#fff;font:inherit;'
         'cursor:pointer;min-width:44px}.csx-b small{display:block;font-size:11px;opacity:.75}.csx-b.on{border:2px solid #f2b544;'
         'background:#3a3016;color:#f2c867;font-weight:700}.csx-grid{display:grid;grid-template-columns:1fr 1fr;gap:6px}'
         '.csx-grid>*{min-width:0}.csx-body select,.csx-body input{width:100%;box-sizing:border-box;padding:9px 10px;'
         'border-radius:10px;border:1px solid #2a3b55;background:#101c2e;color:#fff;font:inherit}'
         '.csx-khint{display:block;font-size:11px;color:#9fb0c8;opacity:.8;margin:3px 2px 0}'
         '.csx-sum{background:#11261c;border:1px solid #2c5a3e;color:#bff0cf;border-radius:10px;padding:8px 10px;margin-top:10px;'
         'font-size:13px}.csx-go{display:block;width:100%;margin-top:10px;padding:12px;border:0;border-radius:12px;'
         'background:#f2b544;color:#0B1524;font:inherit;font-weight:800;font-size:16px;cursor:pointer}'
         '.csx-cancel{display:block;width:100%;margin-top:8px;padding:10px;border:1px solid #2a3b55;border-radius:12px;'
         'background:transparent;color:#9fb0c8;font:inherit;font-size:14px;cursor:pointer}'
         '.csx-msg{min-height:1em;margin:8px 2px 0;font-size:13.5px;color:#fcd34d}'
         # збережені запити — сворачиваемые
         '.cs-req.csx-has{padding:0;border-bottom:1px solid #2a3b55}.csx-rh{display:flex;align-items:center;'
         'justify-content:space-between;gap:10px;width:100%;box-sizing:border-box;padding:12px 2px;border:0;background:none;'
         'color:#fff;font:inherit;text-align:left;cursor:pointer}.csx-rh-t{font-size:14.5px}.csx-rh-i{opacity:.7;font-size:13px;'
         'transition:transform .2s;flex:none}.cs-req.open .csx-rh-i{transform:rotate(180deg)}'
         '.csx-rb{display:none;padding:0 2px 12px}.cs-req.open .csx-rb{display:block}'
         '.csx-rb-w{font-size:12.5px;opacity:.75;margin-bottom:8px}.csx-acts{display:flex;flex-wrap:wrap;gap:8px}'
         '.csx-edit{padding:7px 12px;border-radius:10px;border:1px solid #2a3b55;background:#13233a;color:#fff;font:inherit;'
         'font-size:13px;cursor:pointer}.csx-del{padding:7px 12px;border-radius:10px;border:1px solid #2a3b55;'
         'background:transparent;color:#fca5a5;font:inherit;font-size:13px;cursor:pointer}'
         '.csx-note{margin-top:12px;font-size:13.5px;opacity:.85}</style>')
SCRIPT = (
    '<script id="ua-cab-search-v2-js">(function(){"use strict";' + palette.JS + 'var T='
    + json.dumps(TEXT, ensure_ascii=False) + ',GR=' + json.dumps(cabinet_manager.GRADES, ensure_ascii=False)
    + ',KMS=' + json.dumps(cabinet_manager.KM_STEPS) + ',AUCS=["korea","japan","usa"],last=null,cs=["korea"],'
    'gs={korea:{first:[],second:[]},japan:[],usa:{runs:false,damage:[]}},pal=null,palWant=null,keep={},'
    'editing=null,formOpen=null,expanded={};'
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
    'function sel(id,items,first){var s=el("select");s.id=id;var opts=[["",first]].concat(items),cur=keep[id]!=null?keep[id]:"";'
    'if(cur!==""&&!opts.some(function(x){return x[0]===cur;}))opts.push([cur,cur]);'
    'opts.forEach(function(x){var o=el("option",null,x[1]);o.value=x[0];s.appendChild(o);});'
    'if(keep[id]!=null)s.value=keep[id];s.addEventListener("change",function(){keep[id]=s.value;'
    'if(id==="csx-maker"){keep["csx-title"]="";draw();}else sum();});return s;}'
    'function kmField(){var i=el("input");i.id="csx-km";i.type="text";i.inputMode="numeric";i.autocomplete="off";'
    'i.setAttribute("list","csx-km-list");i.placeholder=t("any");if(keep["csx-km"])i.value=keep["csx-km"];'
    'i.addEventListener("input",function(){var v=i.value.replace(/[^0-9]/g,"");if(v!==i.value)i.value=v;keep["csx-km"]=v;sum();});'
    'var dl=el("datalist");dl.id="csx-km-list";KMS.forEach(function(k){var o=el("option");o.value=String(k);'
    'o.label=n(k)+" "+t("km_u");dl.appendChild(o);});var wrap=el("div",null,null,[i,dl,el("span","csx-khint",t("km_hint"))]);'
    'return el("label",null,null,[el("span","csx-l",t("km")),wrap]);}'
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
    'return t(a).replace(/^\\S+ /,"");}).join(", "));'
    'var nm=d.title?((d.maker&&d.title.indexOf(d.maker)!==0?d.maker+" ":"")+d.title):d.maker;p.push(nm||"—");'
    'if(d.year_from||d.year_to)p.push((d.year_from||"…")+"–"+(d.year_to||"…"));if(d.km_max)p.push("≤ "+n(d.km_max)+" "+t("km_u"));'
    'if(d.usd_max)p.push("≤ "+n(d.usd_max)+" $");if(d.fuel)p.push(t("fuel_"+d.fuel));if(pal)p.push(pal.text());'
    's.textContent=t("seek")+": "+p.join(" · ")+".";}'
    'function draw(){var f=$("csx-form");if(!f||!last)return;var o=last.options||{makers:{},years:[],fuels:[]};f.textContent="";'
    'f.appendChild(el("span","csx-l",t("countries")));var c=el("div","csx-row");'
    'c.appendChild(btn("",t("all_c"),cs.length===3,function(){cs=cs.length===3?[]:AUCS.slice();draw();}));'
    'AUCS.forEach(function(a){c.appendChild(btn("",t(a),cs.indexOf(a)>=0,function(){toggle(cs,a);}));});f.appendChild(c);'
    'var g=el("div");grades(g);f.appendChild(g);var m=keep["csx-maker"]||"",ys=o.years.slice().reverse().map(function(y){return[String(y),String(y)];});'
    'f.appendChild(el("div","csx-grid",null,[field(t("maker"),sel("csx-maker",Object.keys(o.makers).map(function(k){return[k,k];}),t("any"))),'
    'field(t("title"),sel("csx-title",(o.makers[m]||[]).map(function(k){return[k,k];}),t("any"))),'
    'field(t("year_from"),sel("csx-yf",ys,t("any"))),field(t("year_to"),sel("csx-yt",ys,t("any"))),'
    'kmField(),'
    'field(t("usd"),(function(){var i=el("input");i.id="csx-usd";i.type="number";i.min=1;i.inputMode="numeric";'
    'if(keep["csx-usd"])i.value=keep["csx-usd"];i.addEventListener("input",function(){keep["csx-usd"]=i.value;sum();});return i;})())]));'
    'f.appendChild(field(t("fuel"),sel("csx-fuel",o.fuels.map(function(x){return[x,t("fuel_"+x)];}),t("any"))));'
    'f.appendChild(el("span","csx-l",t("color")));var pb=el("div");f.appendChild(pb);var want=palWant||(pal?pal.get():null);'
    'pal=uaPalette(pb,L);if(want)pal.set(want.color_mode,want.colors);palWant=null;pal.onchange=sum;'
    'var s=el("div","csx-sum");s.id="csx-sum";f.appendChild(s);var go=el("button","csx-go",editing?t("save"):t("go"));go.type="button";'
    'go.addEventListener("click",submit);f.appendChild(go);'
    'if(editing){var cn=el("button","csx-cancel",t("cancel"));cn.type="button";cn.addEventListener("click",cancel);f.appendChild(cn);}'
    'var msg=el("p","csx-msg");msg.id="csx-msg";f.appendChild(msg);sum();}'
    'function say(k){var m=$("csx-msg");if(m)m.textContent=t(k);}'
    'function resetState(){editing=null;keep={};cs=["korea"];gs={korea:{first:[],second:[]},japan:[],usa:{runs:false,damage:[]}};'
    'pal=null;palWant={color_mode:"all",colors:[]};}'
    'function submit(){say("wait");var d=data(),edited=editing;var call=edited?post("alerts/my_edit",'
    'Object.assign({id:edited},d)):post("alerts/my_add",d);call.then(function(r){resetState();'
    'if(window.uaCabShow)window.uaCabShow(r);say(edited?"done_e":"done");})'
    '.catch(function(e){var k="e_"+((e&&e.error)||"");say(T[k]?k:"error");});}'
    'function cancel(){resetState();render(last);}'
    'function openEdit(r){editing=r.id;formOpen=true;var c=r.criteria||{};'
    'keep={"csx-maker":c.maker||"","csx-title":c.title||"","csx-yf":c.year_from?String(c.year_from):"",'
    '"csx-yt":c.year_to?String(c.year_to):"","csx-km":c.km_max?String(c.km_max):"","csx-usd":c.usd_max?String(c.usd_max):"",'
    '"csx-fuel":c.fuel||""};cs=(c.auctions&&c.auctions.length?c.auctions:["korea"]).slice();'
    'gs={korea:{first:[],second:[]},japan:[],usa:{runs:false,damage:[]}};var g=c.grades||{};'
    'if(g.korea){gs.korea.first=(g.korea.first||[]).slice();gs.korea.second=(g.korea.second||[]).slice();}'
    'if(g.japan)gs.japan=g.japan.slice();if(g.usa){gs.usa.runs=!!g.usa.runs;gs.usa.damage=(g.usa.damage||[]).slice();}'
    'pal=null;palWant={color_mode:c.color_mode||"all",colors:(c.colors||[]).slice()};render(last);'
    'var nw=document.querySelector(".csx-new");if(nw)nw.scrollIntoView({behavior:"smooth",block:"nearest"});}'
    'function remove(id){if(!window.confirm(t("del_q")))return;post("alerts/my_delete",{id:id}).then(function(d){'
    'if(window.uaCabShow)window.uaCabShow(d);}).catch(function(){window.alert(t("error"));});}'
    'function reqRow(row,r,lang){row.textContent="";row.classList.add("csx-has");if(expanded[r.id])row.classList.add("open");'
    'var head=el("button","csx-rh",null,[el("span","csx-rh-t",r[lang]),el("span","csx-rh-i","▾")]);head.type="button";'
    'head.addEventListener("click",function(){expanded[r.id]=!expanded[r.id];row.classList.toggle("open",!!expanded[r.id]);});'
    'var body=el("div","csx-rb");body.appendChild(el("div","csx-rb-w",r["where_"+lang]+" · "+t("sent")+" "+r.sent));'
    'var eb=el("button","csx-edit",t("edit"));eb.type="button";eb.addEventListener("click",function(){openEdit(r);});'
    'var db=el("button","csx-del",t("del"));db.type="button";db.addEventListener("click",function(){remove(r.id);});'
    'body.appendChild(el("div","csx-acts",null,[eb,db]));row.appendChild(head);row.appendChild(body);}'
    'function render(s){var card=document.querySelector("#cab-search .cs-box");if(!card||!s)return;var lang=L()===1?"ru":"uk";'
    'var rows=card.querySelectorAll(".cs-req");s.requests.forEach(function(r,i){var row=rows[i];if(row)reqRow(row,r,lang);});'
    'var gone=card.querySelectorAll(".csx-new,.csx-note");for(var gi=0;gi<gone.length;gi++)gone[gi].parentNode.removeChild(gone[gi]);'
    'if(formOpen===null)formOpen=(s.requests.length===0);'
    'if(s.requests.length>=s.limit&&!editing){card.appendChild(el("p","csx-note",t("full")));return;}'
    'var wrap=el("div","csx-new"+(formOpen?" open":""));var cap=el("button","csx-cap",null,[el("span",null,editing?t("edit_h"):t("new")),'
    'el("span","csx-cap-i","▾")]);cap.type="button";cap.addEventListener("click",function(){formOpen=!formOpen;'
    'wrap.classList.toggle("open",formOpen);});var fb=el("div","csx-body");fb.id="csx-form";wrap.appendChild(cap);'
    'wrap.appendChild(fb);card.appendChild(wrap);draw();}'
    'document.addEventListener("ua-cab-data",function(e){last=e.detail&&e.detail.search;render(last);});'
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
