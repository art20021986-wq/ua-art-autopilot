"""«Мій кабінет»: «Ваш майбутній автомобіль» и «как видит клиент» для управляющих (CABINET-MIRROR-001, владелец 29.11,
макеты 55-CABINET-MIRROR-PHONE/PC.png, «да» e36fc43f). Используется только при сборке пакета.

Клиент: над «Мої авто» — карточка будущего авто (фото, модель, лот, цена під ключ за договором) и «Шлях вашого авто»:
до купівлі (договір → ставка → викуп) и після купівлі с датами от даты купівлі (порт Кореї ≈7 днів, пором ≈60, Грузія →
Київ, розмитнення, сертифікація ≈15, видача) — сроки с korea.html.
Управляющий (владелец, Олег — ответ /api/auction/alerts с «admin»): по центру ТОТ ЖЕ блок страницы клиента (#cab-in,
тот же скрипт отрисовки — не копия и не окно в окне) в золотой рамке «Як бачить клієнт», с данными выбранного клиента;
вокруг — панель управляющего: выбор клиента, «🔎 Автопошук» (раздел менеджера), «✏ Авто клієнта» (заполнить будущее
авто). Телефон — одна колонка, панель сверху; компьютер (≥1100 px) — меню слева, клиент по центру, правка справа.
Блоки (владелец 29.11: «сразу блоками… под каждого клиента… что ему можно, что нельзя»): 1 «Мої дані» (всегда),
2 «🔎 Автопошук авто» (владелец: «самый важный блок» — запросы клиента и подобранные ему авто), 3 «Ваш майбутній
автомобіль», 4 «Шлях вашого авто», 5 «Мої авто», 6 «Мої ставки»; управляющий видит в рамке подписи «Блок N · …» и
включает/выключает блоки 2–6 каждому клиенту («🧩 Блоки клієнта»); клиент подписей не видит.
Правки страницы: две вставки в скрипт кабинета клиента (событие с данными и показ чужих данных), место под карточку,
свой стиль и скрипт (ua-cab-mirror-v1); каждое место — ровно один раз.
"""
import json

HEAD_END, BODY_END = '</head>', '</body>'
CARS_H2 = '<h2>🚗 <span data-uk="Мої авто" data-ru="Мои авто" data-ka="ჩემი ავტომობილები">Мої авто</span></h2>'
RENDER_END = 'fill("cab-cars",data.cars,car);fill("cab-bids",data.bids,bid);}'
LOAD = 'function load(){fetch("/api/auction/my"'
FUTURE = '<div id="cab-search"></div><div id="cab-future"></div>'
# [uk, ru, ka]
TEXT = {
    'future': ['🚗 Ваш майбутній автомобіль', '🚗 Ваш будущий автомобиль', '🚗 თქვენი მომავალი ავტომობილი'],
    'price': ['Ціна під ключ (за договором)', 'Цена под ключ (по договору)', 'ფასი გასაღებით (ხელშეკრულებით)'],
    'km': ['км', 'км', 'კმ'], 'lot': ['лот', 'лот', 'ლოტი'],
    'path': ['Шлях вашого авто', 'Путь вашего авто', 'თქვენი ავტომობილის გზა'],
    'before': ['До купівлі', 'До покупки', 'შეძენამდე'],
    'after': ['Після купівлі — від дати купівлі', 'После покупки — от даты покупки', 'შეძენის შემდეგ — შეძენის თარიღიდან'],
    's1': ['Договір і передоплата', 'Договор и предоплата', 'ხელშეკრულება და წინასწარი გადახდა'],
    's1n': ['передоплата від 1 000 $ · супровід 600 $', 'предоплата от 1 000 $ · сопровождение 600 $',
            'წინასწარი გადახდა 1 000 $-დან · თანხლება 600 $'],
    's2': ['Ставка на аукціоні', 'Ставка на аукционе', 'ფსონი აუქციონზე'],
    's2n': ['торги пн–пт · результат — тут', 'торги пн–пт · результат — здесь', 'ვაჭრობა ორშ–პარ · შედეგი — აქ'],
    's3': ['Викуп авто', 'Выкуп авто', 'ავტომობილის გამოსყიდვა'],
    's3n': ['від 3 до 10 днів', 'от 3 до 10 дней', '3-დან 10 დღემდე'],
    's4': ['Порт Кореї, документи', 'Порт Кореи, документы', 'კორეის პორტი, დოკუმენტები'],
    's4n': ['≈ 7 днів', '≈ 7 дней', '≈ 7 დღე'],
    's5': ['Пором Корея → Грузія', 'Паром Корея → Грузия', 'ბორანი კორეა → საქართველო'],
    's5n': ['≈ 60 днів · маршрут онлайн', '≈ 60 дней · маршрут онлайн', '≈ 60 დღე · მარშრუტი ონლაინ'],
    's6': ['Грузія → Київ, розмитнення, сертифікація', 'Грузия → Киев, растаможка, сертификация',
           'საქართველო → კიევი, განბაჟება, სერტიფიკაცია'],
    's6n': ['≈ 15 днів', '≈ 15 дней', '≈ 15 დღე'],
    's7': ['Видача в Києві', 'Выдача в Киеве', 'გადაცემა კიევში'],
    's7n': ['з супроводом менеджера', 'с сопровождением менеджера', 'მენეჯერის თანხლებით'],
    'today': ['сьогодні', 'сегодня', 'დღეს'],
    'boss': ['UA ART · Управляющий', 'UA ART · Управляющий', 'UA ART · მმართველი'],
    'frame': ['Як бачить клієнт', 'Как видит клиент', 'როგორ ხედავს კლიენტი'],
    'pick': ['Клієнт: оберіть…', 'Клиент: выберите…', 'კლიენტი: აირჩიეთ…'],
    'work': ['🔎 Автопошук', '🔎 Автопоиск', '🔎 ავტოძიება'],
    'edit': ['✏ Авто клієнта', '✏ Авто клиента', '✏ კლიენტის ავტო'],
    'hint': ['Оберіть клієнта — тут буде його кабінет, як бачить він.',
             'Выберите клиента — здесь будет его кабинет, как видит он.', 'აირჩიეთ კლიენტი.'],
    'f_search_limit': ['Скільки пошуків авто можна (1–10)', 'Сколько поисков авто можно (1–10)', 'ძიებების რაოდენობა (1–10)'],
    'of': ['з', 'из', '/'], 'searches': ['пошуків', 'поисков', 'ძიება'],
    'f_title': ['Модель', 'Модель', 'მოდელი'], 'f_year': ['Рік', 'Год', 'წელი'], 'f_km': ['Пробіг, км', 'Пробег, км', 'გარბენი'],
    'f_fuel': ['Паливо', 'Топливо', 'საწვავი'], 'f_auction': ['Аукціон', 'Аукцион', 'აუქციონი'], 'f_lot': ['Лот', 'Лот', 'ლოტი'],
    'f_photo': ['Фото (посилання https://…)', 'Фото (ссылка https://…)', 'ფოტო (https://…)'],
    'f_price_usd': ['Ціна під ключ, $', 'Цена под ключ, $', 'ფასი, $'],
    'f_contract_date': ['Дата договору', 'Дата договора', 'ხელშეკრულების თარიღი'],
    'f_purchase_date': ['Дата купівлі', 'Дата покупки', 'შეძენის თარიღი'],
    'save': ['💾 Зберегти', '💾 Сохранить', '💾 შენახვა'], 'saved': ['✅ Збережено', '✅ Сохранено', '✅ შენახულია'],
    'error': ['Не вдалося. Перевірте поля.', 'Не удалось. Проверьте поля.', 'ვერ მოხერხდა.'],
    # the named blocks (owner 29.11: «сразу блоками… блок названия… под каждого клиента… что ему можно, что нельзя»)
    'block': ['Блок', 'Блок', 'ბლოკი'], 'blocks': ['🧩 Блоки клієнта', '🧩 Блоки клиента', '🧩 კლიენტის ბლოკები'],
    'blocks_note': ['Галочка — клієнт бачить блок.', 'Галочка — клиент видит блок.', 'მონიშნული — კლიენტი ხედავს.'],
    'b_me': ['Мої дані', 'Мои данные', 'ჩემი მონაცემები'], 'b_search': ['Автопошук авто', 'Автопоиск авто', 'ავტო ძიება'],
    'search': ['🔎 Автопошук авто', '🔎 Автопоиск авто', '🔎 ავტოს ძიება'],
    'requests': ['Ваші запити на пошук', 'Ваши запросы на поиск', 'თქვენი მოთხოვნები'],
    'found': ['Підібрані для вас авто', 'Подобранные для вас авто', 'თქვენთვის შერჩეული'],
    'sent_n': ['надіслано', 'отправлено', 'გაგზავნილია'], 'start': ['старт', 'старт', 'საწყისი'],
    'more': ['Детальніше', 'Подробнее', 'დაწვრილებით'],
    'no_search': ['Запитів на пошук поки немає — менеджер додасть їх за вашими побажаннями.',
                  'Запросов на поиск пока нет — менеджер добавит их по вашим пожеланиям.', 'მოთხოვნები ჯერ არ არის.'], 'b_future': ['Ваш майбутній автомобіль', 'Ваш будущий автомобиль',
    'თქვენი მომავალი ავტომობილი'], 'b_path': ['Шлях вашого авто', 'Путь вашего авто', 'თქვენი ავტომობილის გზა'],
    'b_cars': ['Мої авто', 'Мои авто', 'ჩემი ავტომობილები'], 'b_bids': ['Мої ставки', 'Мои ставки', 'ჩემი ფსონები'],
    'always': ['завжди', 'всегда', 'ყოველთვის'],
}
BLOCKS = ('me', 'search', 'future', 'path', 'cars', 'bids')  # «me» is always shown (the client's «Вийти» is there)
# step key, days after the previous point (before the purchase: from the contract; after: from the purchase)
STEPS = (('s1', 0), ('s2', 0), ('s3', 10), ('s4', 7), ('s5', 60), ('s6', 15), ('s7', 1))
FIELDS = ('search_limit', 'title', 'year', 'km', 'fuel', 'auction', 'lot', 'photo', 'price_usd', 'contract_date',
          'purchase_date')

STYLE = ('<style id="ua-cab-mirror-v1">'
         '#cab-future:empty,#cab-search:empty{display:none}.cs-box{background:#0B1524;border:1px solid #2a3b55;border-radius:18px;'
         'padding:14px;margin-bottom:16px}.cs-req{padding:8px 0;border-bottom:1px solid #2a3b55}.cs-req small{display:block;'
         'opacity:.7}.cs-h{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:#f2c867;margin:12px 0 8px}'
         '.cs-lots{display:grid;grid-template-columns:1fr 1fr;gap:10px}.cs-lot{background:#0f1c30;border:1px solid #2a3b55;'
         'border-radius:14px;overflow:hidden;color:#fff;text-decoration:none;display:block}.cs-lot i{display:block;height:96px;'
         'background:#1c2f4a center/cover no-repeat}.cs-lot div{padding:8px;font-size:13px}.cs-lot b{display:block;font-size:13.5px}'
         '.cs-lot em{font-style:normal;color:#f2c867;font-weight:700}@media(min-width:700px){.cs-lots{grid-template-columns:repeat(3,1fr)}}'
         '.cf-car{background:linear-gradient(135deg,#0B1524,#14233a);border:1px solid #2a3b55;'
         'border-radius:18px;overflow:hidden;margin-bottom:14px}.cf-ph{height:180px;background:linear-gradient(160deg,#1c2f4a,'
         '#0f1a2b) center/cover no-repeat;display:flex;align-items:center;justify-content:center;font-size:56px}'
         '.cf-in{padding:12px 14px}.cf-in b{font-size:19px}.cf-chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}'
         '.cf-chips span{background:#0f1c30;border:1px solid #2a3b55;border-radius:99px;padding:3px 10px;font-size:12.5px}'
         '.cf-price{display:flex;justify-content:space-between;gap:10px;margin-top:10px;font-size:13.5px}.cf-price b{color:#f2c867;'
         'font-size:16px;white-space:nowrap}.cf-tl{background:#0B1524;border:1px solid #2a3b55;border-radius:18px;padding:14px;'
         'margin-bottom:16px}.cf-tl h3{margin:0 0 10px;font-size:16px}.cf-sep{font-size:12px;letter-spacing:.14em;'
         'text-transform:uppercase;color:#f2c867;margin:4px 0 10px}.cf-st{position:relative;padding:0 0 14px 30px}'
         '.cf-st:before{content:"";position:absolute;left:9px;top:20px;bottom:0;width:2px;background:#2a3b55}'
         '.cf-st:last-child:before{display:none}.cf-dot{position:absolute;left:0;top:2px;width:20px;height:20px;'
         'border-radius:50%;border:2px solid #2a3b55;background:#0B1524;display:flex;align-items:center;justify-content:center;'
         'font-size:11px}.cf-done .cf-dot{background:#f2b544;border-color:#f2b544;color:#0B1524;font-weight:800}'
         '.cf-now .cf-dot{border-color:#f2b544;box-shadow:0 0 0 4px rgba(242,181,68,.18)}.cf-st b{display:block}'
         '.cf-st small{opacity:.7;display:block}.cf-d{color:#f2c867;font-size:13px;font-weight:700}'
         '.mm-badge{display:none}.mm-frame .mm-badge{display:inline-block;margin:6px 0 4px;padding:2px 9px;border-radius:99px;'
         'border:1px solid #c9a24a;color:#f2c867;font-size:11.5px;font-weight:800;letter-spacing:.06em}'
         '.mm-blocks{border:1px solid #2a3b55;border-radius:12px;padding:8px 10px;margin:0}.mm-blocks legend{color:#f2c867;'
         'font-weight:800;padding:0 4px}.mm-edit .mm-blocks label{display:flex;gap:8px;align-items:center;font-size:14px;'
         'padding:3px 0}.mm-edit .mm-blocks input{width:18px;height:18px;padding:0;accent-color:#f2b544;flex:none}'
         # the managing user: the client's own block in a gold frame, the panels around it
         '.mm-bar{background:#0B1524;border:1px solid #c9a24a;border-radius:16px;padding:10px 12px;display:flex;gap:8px;'
         'align-items:center;flex-wrap:wrap;margin-bottom:14px}.mm-brand{font-weight:800;letter-spacing:.06em;color:#f2c867;'
         'margin-right:auto}.mm-bar select,.mm-bar button{background:#14233a;border:1px solid #2a3b55;color:#fff;border-radius:10px;'
         'padding:8px 10px;font:inherit;font-size:13.5px;max-width:100%}.mm-bar button.on{background:#f2b544;color:#0B1524;'
         'border:0;font-weight:800}.mm-frame{border:2px solid #f2b544;border-radius:22px;padding:22px 14px 14px;position:relative;'
         'box-shadow:0 0 0 4px rgba(242,181,68,.12),0 18px 40px rgba(0,0,0,.45);margin:8px 0 16px}.mm-frame:before{'
         'content:attr(data-label);position:absolute;top:-11px;left:18px;background:#070d18;color:#f2c867;font-size:11.5px;'
         'font-weight:800;letter-spacing:.14em;text-transform:uppercase;padding:0 8px}.mm-frame #cab-out,.mm-frame #mr{'
         'display:none!important}.mm-hint{opacity:.75;margin:8px 0 16px}.mm-edit{background:#0B1524;border:1px solid #2a3b55;'
         'border-radius:16px;padding:12px;display:grid;gap:8px;margin-bottom:16px}.mm-edit label{display:grid;gap:4px;'
         'font-size:13px}.mm-edit input{padding:9px 10px;border-radius:10px;border:1px solid #2a3b55;background:#13233a;'
         'color:#fff;font:inherit;min-width:0}.mm-edit button{justify-self:start;padding:10px 16px;border-radius:10px;border:0;'
         'background:#f2b544;color:#0B1524;font-weight:800;cursor:pointer}.mm-st{font-size:13px;min-height:1em;margin:0}'
         '[hidden]{display:none!important}'
         '@media(min-width:1100px){main.cab.mm-on{max-width:1400px;display:grid;grid-template-columns:260px minmax(0,1fr) 320px;'
         'gap:0 22px;align-items:start}main.cab.mm-on>*{grid-column:2}main.cab.mm-on>.mm-bar{grid-column:1;grid-row:1/span 9;'
         'flex-direction:column;align-items:stretch;position:sticky;top:12px}main.cab.mm-on>.mm-edit{grid-column:3;'
         'grid-row:1/span 9;position:sticky;top:12px}.mm-brand{margin:0 0 6px}}'
         '</style>')

SCRIPT = (
    '<script id="ua-cab-mirror-v1-js">(function(){"use strict";var T=' + json.dumps(TEXT, ensure_ascii=False)
    + ',STEPS=' + json.dumps(STEPS) + ',FIELDS=' + json.dumps(FIELDS) + ',BLOCKS=' + json.dumps(BLOCKS)
    + ',clients=[],current="";'
    'function $(i){return document.getElementById(i);}'
    'function L(){var l=document.documentElement.lang||"uk";return l==="ru"?1:l==="ka"?2:0;}'
    'function t(k){return T[k][L()];}'
    'function el(tag,cls,text,kids){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;'
    '(kids||[]).forEach(function(k){if(k)e.appendChild(k);});return e;}'
    'function n(x){return Number(x||0).toLocaleString("uk-UA");}'
    'function day(d){return d?("0"+d.getDate()).slice(-2)+"."+("0"+(d.getMonth()+1)).slice(-2):"";}'
    'function parse(s){if(!s)return null;var p=s.split("-");return new Date(+p[0],+p[1]-1,+p[2]);}'
    'function plus(d,k){var x=new Date(d.getTime());x.setDate(x.getDate()+k);return x;}'
    # the steps: dates from the contract before the purchase, from the purchase after it
    'function steps(f){var c=parse(f.contract_date),p=parse(f.purchase_date),now=new Date(),out=[],at=null;'
    'now.setHours(0,0,0,0);STEPS.forEach(function(s,i){var date=null,done=false;'
    'if(i===0){date=c;done=!!c;}else if(i===1){done=!!p;date=p||(c?now:null);}'
    'else if(i===2){date=p||(c?plus(c,s[1]):null);done=!!p;}'
    'else if(p){at=plus(at||p,s[1]);date=at;done=now>=at;}out.push({key:s[0],date:date,done:done,approx:!p&&i>1||(!!p&&i>2)});});'
    'var first=out.findIndex(function(x){return!x.done;});if(first>=0)out[first].now=true;return out;}'
    'function step(x,i){var d=x.date?(x.now&&!x.done&&x.key==="s2"?t("today"):(x.approx?"≈ ":"")+day(x.date)):"";'
    'return el("div","cf-st"+(x.done?" cf-done":x.now?" cf-now":""),null,[el("span","cf-dot",x.done?"✓":String(i+1)),'
    'el("b",null,t(x.key)),el("small",null,t(x.key+"n")),d?el("span","cf-d",d):null]);}'
    'function future(f){var box=$("cab-future");if(!box)return;box.textContent="";if(!f)return;'
    'var ph=el("div","cf-ph",f.photo?null:"🚘");if(f.photo)ph.style.backgroundImage="url(\\""+encodeURI(f.photo)+"\\")";'
    'var chips=[f.auction?"🇰🇷 "+f.auction:"",f.km?n(f.km)+" "+t("km"):"",f.fuel||"",f.lot?t("lot")+" "+f.lot:""]'
    '.filter(Boolean).map(function(x){return el("span",null,x);});'
    'box.appendChild(el("h2","cf-h",t("future")));'
    'box.appendChild(el("div","cf-car",null,[ph,el("div","cf-in",null,[el("b",null,(f.title||"")+(f.year?" · "+f.year:"")),'
    'chips.length?el("div","cf-chips",null,chips):null,f.price_usd?el("div","cf-price",null,[el("span",null,t("price")),'
    'el("b",null,n(f.price_usd)+" $")]):null])]));var list=steps(f),tl=el("div","cf-tl",null,[el("h3",null,t("path")),'
    'el("div","cf-sep",t("before"))]);list.forEach(function(x,i){if(i===3)tl.appendChild(el("div","cf-sep",t("after")));'
    'tl.appendChild(step(x,i));});box.appendChild(tl);}'
    'function parts(k){var q=function(s){return document.querySelector(s);},prev=function(e){return e&&e.previousElementSibling;};'
    'if(k==="me")return[q("#cab-in .cab-me")];if(k==="search")return[q("#cab-search .cs-title"),q("#cab-search .cs-box")];if(k==="future")return[q("#cab-future .cf-h"),q("#cab-future .cf-car")];'
    'if(k==="path")return[q("#cab-future .cf-tl")];if(k==="cars")return[prev($("cab-cars")),$("cab-cars")];'
    'return[prev($("cab-bids")),$("cab-bids")];}'
    'function blocks(d){var hidden=(d&&d.future&&d.future.hidden)||[];document.querySelectorAll("#cab-in .mm-badge")'
    '.forEach(function(b){b.remove();});BLOCKS.forEach(function(k,i){var els=parts(k).filter(Boolean),off=hidden.indexOf(k)>=0;'
    'els.forEach(function(e){e.hidden=off;});if(mode&&!off&&els.length)els[0].parentNode.insertBefore(el("span","mm-badge",'
    't("block")+" "+(i+1)+" · "+t("b_"+k)),els[0]);});}'
    'function search(s){var box=$("cab-search");if(!box)return;box.textContent="";var lang=L()===1?"ru":"uk";'
    'box.appendChild(el("h2","cs-title",t("search")));var card=el("div","cs-box");box.appendChild(card);'
    'if(!s){card.appendChild(el("p",null,t("no_search")));return;}card.appendChild(el("div","cs-h",t("requests")+" · "+t("searches")+": "+s.requests.length+" "+t("of")+" "+s.limit));'
    's.requests.forEach(function(r){card.appendChild(el("div","cs-req",r[lang],[el("small",null,r["where_"+lang]+" · "'
    '+t("sent_n")+" "+r.sent)]));});if(!s.lots.length)return;card.appendChild(el("div","cs-h",t("found")));'
    'var grid=el("div","cs-lots");s.lots.forEach(function(x){var a=el("a","cs-lot");a.href=x.url;var i=el("i");'
    'if(x.photo)i.style.backgroundImage="url(\\""+encodeURI(x.photo)+"\\")";a.appendChild(i);a.appendChild(el("div",null,null,'
    '[el("b",null,x.title+(x.year?" · "+x.year:"")),el("span",null,(x.mileage_km?n(x.mileage_km)+" "+t("km"):"")),'
    'x.start_usd?el("div",null,null,[el("em",null,t("start")+" "+n(x.start_usd)+" $")]):null]));grid.appendChild(a);});'
    'card.appendChild(grid);}'
    'var last=null,mode=false;document.addEventListener("ua-cab-data",function(e){last=e.detail;search(e.detail&&e.detail.search);future(e.detail&&e.detail.future);blocks(e.detail);'
    'if(mode&&!current)$("cab-in").hidden=true;if(current)fillEdit(e.detail&&e.detail.future||{});});'
    # the managing user
    'function post(a,b){return fetch("/api/auction/alerts/"+a,{method:"POST",credentials:"same-origin",'
    'headers:{"Content-Type":"application/json"},body:JSON.stringify(b)}).then(function(r){return r.json().then('
    'function(d){if(!r.ok)throw d;return d;});});}'
    'function fillEdit(f){FIELDS.forEach(function(k){var i=$("mm-"+k);if(i)i.value=f[k]==null?"":f[k];});'
    'BLOCKS.slice(1).forEach(function(k){var c=$("mm-b-"+k);if(c)c.checked=(f.hidden||[]).indexOf(k)<0;});}'
    'function show(phone){current=phone;var cab=$("cab-in");$("mm-hint").hidden=!!phone;cab.hidden=!phone;'
    '$("mm-edit").hidden=!phone||!$("mm-edit-b").classList.contains("on");if(!phone)return;'
    'post("mirror",{phone:phone}).then(function(d){if(window.uaCabShow)window.uaCabShow(d);}).catch(function(){});}'
    'function save(e){e.preventDefault();var f={hidden:BLOCKS.slice(1).filter(function(k){return!$("mm-b-"+k).checked;})};'
    'FIELDS.forEach(function(k){f[k]=$("mm-"+k).value;});$("mm-st").textContent="…";'
    'post("future",{phone:current,future:f}).then(function(d){$("mm-st").textContent=t("saved");if(window.uaCabShow)'
    'window.uaCabShow(d);}).catch(function(){$("mm-st").textContent=t("error");});}'
    'function boss(admin){var main=document.querySelector("main.cab"),cab=$("cab-in"),mr=$("mr");if(!main||!cab)return;'
    'clients=admin.clients||[];mode=true;main.classList.add("mm-on");cab.classList.add("mm-frame");cab.setAttribute("data-label",t("frame"));'
    'var sel=el("select");sel.id="mm-client";sel.appendChild(el("option",null,t("pick")));sel.firstChild.value="";'
    'clients.forEach(function(c){var o=el("option",null,(c.blocked?"⛔ ":"")+c.name+" · "+c.phone);o.value=c.phone;'
    'sel.appendChild(o);});var work=el("button",null,t("work")),edit=el("button",null,t("edit"));work.type=edit.type="button";'
    'edit.id="mm-edit-b";var bar=el("div","mm-bar",null,[el("span","mm-brand",t("boss")),sel,work,edit]);'
    'main.insertBefore(bar,main.firstChild.nextSibling);'
    'var form=el("form","mm-edit");form.id="mm-edit";form.hidden=true;FIELDS.forEach(function(k){var i=el("input");i.id="mm-"+k;'
    'i.type=/date/.test(k)?"date":/year|km|price|limit/.test(k)?"number":k==="photo"?"url":"text";if(k==="search_limit"){i.min=1;i.max=10;}'
    'form.appendChild(el("label",null,t("f_"+k),[i]));});var fs=el("fieldset","mm-blocks",null,[el("legend",null,t("blocks"))]);'
    'BLOCKS.forEach(function(k,i){var c=el("input");c.type="checkbox";c.id="mm-b-"+k;c.checked=true;if(!i)c.disabled=true;'
    'fs.appendChild(el("label",null,null,[c,el("span",null,t("block")+" "+(i+1)+" · "+t("b_"+k)+(i?"":" ("+t("always")+")"))]));});'
    'fs.appendChild(el("small",null,t("blocks_note")));form.insertBefore(fs,form.firstChild);var b=el("button",null,t("save"));b.type="submit";form.appendChild(b);'
    'form.appendChild(el("p","mm-st"));form.lastChild.id="mm-st";form.addEventListener("submit",save);'
    'main.insertBefore(form,bar.nextSibling);var hint=el("p","mm-hint",t("hint"));hint.id="mm-hint";'
    'main.insertBefore(hint,cab);if(mr){main.insertBefore(mr,cab.nextSibling);}'
    'work.classList.add("on");work.addEventListener("click",function(){var on=!work.classList.contains("on");'
    'work.classList.toggle("on",on);if(mr)mr.style.display=on?"":"none";});'
    'edit.addEventListener("click",function(){var on=!edit.classList.contains("on");edit.classList.toggle("on",on);'
    'form.hidden=!on||!current;});sel.addEventListener("change",function(){show(sel.value);});show("");}'
    'function init(){fetch("/api/auction/alerts",{credentials:"same-origin",cache:"no-store"}).then(function(r){'
    'return r.ok?r.json():null;}).then(function(d){if(d&&d.admin)boss(d.admin);}).catch(function(){});'
    'if(window.MutationObserver)new MutationObserver(function(){if(last){search(last.search);future(last.future);blocks(last);}})'
    '.observe(document.documentElement,{attributes:true,attributeFilter:["lang"]});}'
    'if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();'
    '})();</script>')


def _once(page, mark, code):
    if page.count(mark) != 1:
        raise ValueError(code)


def apply(page):
    """«Мій кабінет» with the future car for the client and the mirror for the managing user."""
    for mark, code in ((CARS_H2, 'CARS'), (RENDER_END, 'RENDER'), (LOAD, 'LOAD'), (HEAD_END, 'HEAD'),
                       (BODY_END, 'BODY')):
        _once(page, mark, 'MIRROR_PAGE_UNEXPECTED:' + code)
    if 'ua-cab-mirror-v' in page or 'uaCabShow' in page:
        raise ValueError('MIRROR_ALREADY')
    page = page.replace(CARS_H2, FUTURE + CARS_H2)
    page = page.replace(RENDER_END, RENDER_END[:-1] + 'document.dispatchEvent(new CustomEvent("ua-cab-data",{detail:data}));}')
    page = page.replace(LOAD, 'window.uaCabShow=function(d){data=d;render();};' + LOAD)
    return page.replace(HEAD_END, STYLE + HEAD_END).replace(BODY_END, SCRIPT + BODY_END)
