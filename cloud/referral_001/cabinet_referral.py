"""«🎁 Запросіть друга» в «Мій кабінет» каждого клиента (REFERRAL-001, владелец 01.12, макет 93 «да»). Только при сборке.

Слой ua-cab-ref-v1: после блока «🔎 Автопошук авто» — оффер владельца дословно, «Як це працює» (3 шага), «запросили /
зароблено» (только своё), форма друга (Прізвище, Ім'я, Телефон, Telegram @нік) и «📨 Надіслати запрошення»; после
отправки — ссылка для друга (7 днів) с «📋 Скопіювати» и «✈️ Надіслати в Telegram» (t.me/share — бот сам другу
написать не может); ниже «Ваші запрошення» со статусом. Данные — GET /api/auction/alerts/ref (только клиенту; у
менеджера 403 — блока нет), отправка — POST alerts/ref_invite. Остальная страница не меняется; каждое место — один раз.
Тексты — украинские (как сказал владелец); русские — перевод; грузинского текста владелец не давал — показываем
украинский.
"""
import json

HEAD_END, BODY_END = '</head>', '</body>'
OFFER = ('Коли друг, якого ви запросили, оформить своє перше авто — ви гарантовано отримуєте $100. Будь-яким зручним '
         'способом. Запрошуйте скільки завгодно друзів — винагорода за кожного.')
# [uk, ru]; ka = uk
TEXT = {
    'title': ['🎁 Запросіть друга — отримайте $100', '🎁 Пригласите друга — получите $100'],
    'offer': [OFFER, 'Когда друг, которого вы пригласили, оформит свой первый автомобиль — вы гарантированно получаете '
                     '$100. Любым удобным способом. Приглашайте сколько угодно друзей — вознаграждение за каждого.'],
    'how': ['Як це працює', 'Как это работает'],
    's1': ['Надсилаєте запрошення', 'Отправляете приглашение'],
    's2': ['Друг реєструється і замовляє перше авто (будь-яка країна)',
           'Друг регистрируется и заказывает первое авто (любая страна)'],
    's3': ['Ви отримуєте $100', 'Вы получаете $100'],
    'invited': ['запросили', 'пригласили'], 'earned': ['зароблено', 'заработано'],
    'form': ['Запросити друга', 'Пригласить друга'], 'surname': ['Прізвище', 'Фамилия'], 'name': ["Ім'я", 'Имя'],
    'phone': ['Телефон', 'Телефон'], 'nick': ['Telegram @нік', 'Telegram @ник'],
    'send': ['📨 Надіслати запрошення', '📨 Отправить приглашение'],
    'link': ['Посилання для друга (діє {d} днів):', 'Ссылка для друга (действует {d} дней):'],
    'copy': ['📋 Скопіювати', '📋 Скопировать'], 'copied': ['✅ Скопійовано', '✅ Скопировано'],
    'tg': ['✈️ Надіслати в Telegram', '✈️ Отправить в Telegram'],
    'list': ['Ваші запрошення', 'Ваши приглашения'],
    'st_invited': ['⏳ ще не зареєструвався', '⏳ ещё не зарегистрировался'],
    'st_joined': ['чекаємо перше авто', 'ждём первое авто'],
    'st_due': ['✅ $100 — до виплати', '✅ $100 — к выплате'], 'st_paid': ['✅ $100 — виплачено', '✅ $100 — выплачено'],
    'at': ['запрошено', 'приглашён'], 'wait': ['Зачекайте…', 'Подождите…'],
    'ref_self': ['Себе запросити не можна.', 'Себя пригласить нельзя.'],
    'ref_client_exists': ['Ця людина вже наш клієнт.', 'Этот человек уже наш клиент.'],
    'ref_referred': ['Цього друга вже запросили.', 'Этого друга уже пригласили.'],
    'ref_phone': ['Перевірте телефон. Приклад: +380991112233', 'Проверьте телефон. Пример: +380991112233'],
    'ref_nick': ['Перевірте @нік (5–32 знаки).', 'Проверьте @ник (5–32 знака).'],
    'ref_surname': ['Вкажіть прізвище.', 'Укажите фамилию.'], 'ref_name': ["Вкажіть ім'я.", 'Укажите имя.'],
    'error': ['Не вдалося. Спробуйте ще раз.', 'Не удалось. Попробуйте ещё раз.'],
}
STYLE = ('<style id="ua-cab-ref-v1">#cab-ref{margin:0 0 16px}.rf-box{border:1px solid #c9a24a;border-radius:18px;padding:16px;'
         'background:linear-gradient(135deg,#0B1524,#14233a 60%,#1a2a44)}.rf-box h2{margin:0 0 8px;font-size:20px}'
         '.rf-h{color:#f2c867;font-weight:800;margin:14px 0 6px}.rf-step{display:flex;gap:10px;align-items:flex-start;margin:7px 0}'
         '.rf-n{flex:0 0 26px;height:26px;border-radius:50%;background:#3a3016;border:1px solid #f2b544;color:#f2c867;font-weight:800;'
         'display:flex;align-items:center;justify-content:center}.rf-kpi{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:10px}'
         '.rf-k{background:#13233a;border:1px solid #2a3b55;border-radius:12px;padding:10px}.rf-k b{display:block;font-size:24px;color:#f2c867}'
         '.rf-k span,.rf-mut{color:#9fb0c8;font-size:12.5px}.rf-f label{display:block;margin-top:8px}.rf-f span{display:block;font-size:12.5px;'
         'color:#9fb0c8;margin:0 2px 3px}.rf-f input{width:100%;box-sizing:border-box;padding:10px;border-radius:10px;border:1px solid #2a3b55;'
         'background:#101c2e;color:#fff;font:inherit}.rf-go{display:block;width:100%;margin-top:12px;padding:12px;border:0;border-radius:12px;'
         'background:#f2b544;color:#0B1524;font:inherit;font-weight:800;font-size:16px;cursor:pointer}.rf-msg{min-height:1em;margin:8px 2px 0;'
         'color:#fcd34d}.rf-link{margin-top:10px;word-break:break-all;color:#9fd3ff;font-size:13px}.rf-share{display:grid;'
         'grid-template-columns:1fr 1fr;gap:6px;margin-top:8px}.rf-share a,.rf-share button{display:block;text-align:center;padding:9px;'
         'border-radius:10px;border:1px solid #2a3b55;background:#13233a;color:#fff;font:inherit;font-size:13.5px;text-decoration:none;'
         'cursor:pointer}.rf-row{display:flex;justify-content:space-between;gap:8px;padding:9px 0;border-bottom:1px solid #2a3b55}'
         '.rf-row:last-child{border-bottom:0}.rf-ok{color:#86efac;font-size:12.5px;text-align:right}</style>')
SCRIPT = (
    '<script id="ua-cab-ref-v1-js">(function(){"use strict";var T=' + json.dumps(TEXT, ensure_ascii=False)
    + ',FIELDS=["surname","name","phone","nick"],data=null,link=null;'
    'function L(){return document.documentElement.lang==="ru"?1:0;}'
    'function t(k,v){var s=T[k][L()];return v?s.replace(/\\{(\\w+)\\}/g,function(_,x){return v[x];}):s;}'
    'function el(tag,cls,text,kids){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;'
    '(kids||[]).forEach(function(k){if(k)e.appendChild(k);});return e;}'
    'function slot(){var s=document.getElementById("cab-ref");if(s)return s;var after=document.getElementById("cab-search");'
    'if(!after)return null;s=el("div");s.id="cab-ref";after.parentNode.insertBefore(s,after.nextSibling);return s;}'
    'function say(k){var m=document.getElementById("rf-msg");if(m)m.textContent=k?t(k):"";}'
    'function send(){var b={};FIELDS.forEach(function(k){b[k]=document.getElementById("rf-"+k).value.trim();});say("wait");'
    'fetch("/api/auction/alerts/ref_invite",{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json"},'
    'body:JSON.stringify(b)}).then(function(r){return r.json().then(function(d){if(!r.ok)throw d;return d;});})'
    '.then(function(d){link=d.invite;data=d;draw();say("");}).catch(function(e){var k=(e&&e.error)||"";say(T[k]?k:"error");});}'
    'function share(){var box=el("div");box.appendChild(el("div","rf-mut",t("link",{d:link.days})));'
    'box.appendChild(el("div","rf-link",link.url));var c=el("button",null,t("copy"));c.type="button";'
    'c.addEventListener("click",function(){var done=function(){c.textContent=t("copied");};if(navigator.clipboard)'
    'navigator.clipboard.writeText(link.url).then(done,done);else done();});var a=el("a",null,t("tg"));'
    'a.href="https://t.me/share/url?url="+encodeURIComponent(link.url);a.target="_blank";a.rel="noopener";'
    'box.appendChild(el("div","rf-share",null,[c,a]));return box;}'
    'function draw(){var s=slot();if(!s||!data)return;s.textContent="";var box=el("div","rf-box");s.appendChild(box);'
    'box.appendChild(el("h2",null,t("title")));box.appendChild(el("div",null,t("offer")));'
    'box.appendChild(el("div","rf-h",t("how")));["s1","s2","s3"].forEach(function(k,i){box.appendChild(el("div","rf-step",null,'
    '[el("div","rf-n",String(i+1)),el("div",null,t(k))]));});'
    'box.appendChild(el("div","rf-kpi",null,[el("div","rf-k",null,[el("b",null,String(data.invited)),el("span",null,t("invited"))]),'
    'el("div","rf-k",null,[el("b",null,"$"+data.earned_usd),el("span",null,t("earned"))])]));'
    'box.appendChild(el("div","rf-h",t("form")));var f=el("div","rf-f");FIELDS.forEach(function(k){var i=el("input");i.id="rf-"+k;'
    'i.autocomplete="off";if(k==="phone"){i.type="tel";i.placeholder="+380…";}if(k==="nick")i.placeholder="@nick";'
    'f.appendChild(el("label",null,null,[el("span",null,t(k)),i]));});box.appendChild(f);var go=el("button","rf-go",t("send"));'
    'go.type="button";go.addEventListener("click",send);box.appendChild(go);var m=el("p","rf-msg");m.id="rf-msg";box.appendChild(m);'
    'if(link)box.appendChild(share());if(data.friends.length){box.appendChild(el("div","rf-h",t("list")));'
    'data.friends.forEach(function(x){box.appendChild(el("div","rf-row",null,[el("div",null,x.name,[el("div","rf-mut",'
    't("at")+" "+x.at.split("-").reverse().join("."))]),el("div",x.status==="due"||x.status==="paid"?"rf-ok":"rf-mut",'
    't("st_"+x.status))]));});}}'
    'function load(){fetch("/api/auction/alerts/ref",{credentials:"same-origin",cache:"no-store"}).then(function(r){'
    'return r.ok?r.json():null;}).then(function(d){if(d){data=d;draw();}}).catch(function(){});}'
    'var asked=false;document.addEventListener("ua-cab-data",function(){if(!asked){asked=true;load();}else draw();});'
    'if(window.MutationObserver)new MutationObserver(function(){draw();})'
    '.observe(document.documentElement,{attributes:true,attributeFilter:["lang"]});'
    '})();</script>')


def _once(page, mark, code):
    if page.count(mark) != 1:
        raise ValueError(code)


def apply(page):
    """«Мій кабінет» with «🎁 Запросіть друга» after the client's search block."""
    for mark in (HEAD_END, BODY_END, 'id="ua-cab-search-v1-js"', '<div id="cab-search"></div>'):
        _once(page, mark, 'REF_PAGE_UNEXPECTED')
    if 'ua-cab-ref-v' in page:
        raise ValueError('REF_ALREADY')
    return page.replace(HEAD_END, STYLE + HEAD_END).replace(BODY_END, SCRIPT + BODY_END)
