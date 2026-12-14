"""«🔔 Сповіщення» в кабинете клиента (CABINET-NOTIFICATIONS-001, часть B; владелец одобрил макет 14.12 «Да, пусть будет»;
Картинки cloud/photos/cabinet-notifications-1.png/-2.png). Используется только при сборке страницы.

Слой ua-cab-notify-v1 поверх клиентского блока: сворачиваемая секция «🔔 Сповіщення» со счётчиком «N нові» НАД
«Ваші запити на пошук» (#cab-search). Внутри — карточки авто (те же, что бот шлёт в Telegram-группу), в стиле .cs-lot:
фото/модель·рік, «країна · аукціон · торги день», пробіг/паливо/коробка, старт $ і кнопка «🔎 Детальніше».
Данные — два клиентских эндпоинта части A (POST /api/auction/alerts/my_notifications, /my_seen). Новый дизайн не
придумывается — токены 1:1 кабинета. Остальная страница не меняется; каждое место — ровно один раз.
"""
import json

HEAD_END, BODY_END = '</head>', '</body>'
SEARCH_ANCHOR = '<div id="cab-search"></div>'
# [uk, ru, ka]
TEXT = {
    'title': ['🔔 Сповіщення', '🔔 Уведомления', '🔔 შეტყობინებები'],
    'note': ['Авто, які ми підібрали за вашим запитом. Такі самі повідомлення надходять і у ваш Telegram.',
             'Авто, которые мы подобрали по вашему запросу. Такие же сообщения приходят и в ваш Telegram.',
             'ავტომობილები, რომლებიც თქვენი მოთხოვნით შევარჩიეთ. იგივე შეტყობინებები მოდის თქვენს Telegram-შიც.'],
    'empty': ['Тут з’являтимуться підібрані авто за вашим запитом.',
              'Здесь будут появляться подобранные авто по вашему запросу.',
              'აქ გამოჩნდება თქვენი მოთხოვნით შერჩეული ავტომობილები.'],
    'korea': ['Корея', 'Корея', 'კორეა'], 'japan': ['Японія', 'Япония', 'იაპონია'], 'usa': ['США', 'США', 'აშშ'],
    'bid': ['торги', 'торги', 'ვაჭრობა'], 'km': ['км', 'км', 'კმ'],
    'at': ['АКПП', 'АКПП', 'ავტომატიკა'], 'mt': ['МКПП', 'МКПП', 'მექანიკა'],
    'price_unknown': ['💵 ціна уточнюється', '💵 цена уточняется', '💵 ფასი დასაზუსტებელია'],
    'price_start': ['💵 старт ≈ %s $', '💵 старт ≈ %s $', '💵 სტარტი ≈ %s $'],
    'link': ['🔎 Детальніше', '🔎 Подробнее', '🔎 დეტალურად'],
    'ph': ['фото авто', 'фото авто', 'ფოტო'],
    'today': ['сьогодні', 'сегодня', 'დღეს'], 'yesterday': ['вчора', 'вчера', 'გუშინ'],
    'fuel_gasoline': ['бензин', 'бензин', 'ბენზინი'], 'fuel_diesel': ['дизель', 'дизель', 'დიზელი'],
    'fuel_hybrid': ['гібрид', 'гибрид', 'ჰიბრიდი'], 'fuel_electric': ['електро', 'электро', 'ელექტრო'],
    'fuel_lpg': ['газ (LPG)', 'газ (LPG)', 'გაზი (LPG)'], 'fuel_hydrogen': ['водень', 'водород', 'წყალბადი'],
}
# по странам — флаг; дни недели (JS getDay: 0=нд … 6=сб); множественное «нові»
FLAGS = {'korea': '🇰🇷', 'japan': '🇯🇵', 'usa': '🇺🇸'}
DOW = [['нд', 'пн', 'вт', 'ср', 'чт', 'пт', 'сб'], ['вс', 'пн', 'вт', 'ср', 'чт', 'пт', 'сб'],
       ['კვ', 'ორ', 'სა', 'ოთ', 'ხუ', 'პა', 'შა']]
NEW = [['нове', 'нові', 'нових'], ['новое', 'новых', 'новых'], ['ახალი', 'ახალი', 'ახალი']]

STYLE = ('<style id="ua-cab-notify-v1">'
         '#cab-notify:empty{display:none}'
         '.cnf{border:1px solid #2a3b55;border-radius:16px;overflow:hidden;background:#0f1c30;margin-bottom:16px}'
         '.cnf-cap{display:flex;align-items:center;justify-content:space-between;gap:10px;width:100%;box-sizing:border-box;'
         'padding:13px 15px;border:0;background:#13233a;color:#fff;font:inherit;font-weight:800;font-size:16px;cursor:pointer}'
         '.cnf-cap .cnf-l{display:flex;align-items:center;gap:9px}'
         '.cnf-badge{font-size:12.5px;font-weight:800;color:#0B1524;background:#f2b544;border-radius:999px;padding:2px 9px}'
         '.cnf-chev{opacity:.7;font-size:13px;transition:transform .2s}.cnf.open .cnf-chev{transform:rotate(180deg)}'
         '.cnf-body{display:none;padding:13px 13px 15px}.cnf.open .cnf-body{display:block}'
         '.cnf-note{font-size:12.5px;color:#9fb0c8;margin:0 2px 12px;line-height:1.4}'
         '.cnf-card{position:relative;background:#0f1c30;border:1px solid #2a3b55;border-radius:15px;overflow:hidden;'
         'margin-bottom:12px}.cnf-card:last-child{margin-bottom:0}.cnf-card.unread{border-color:#f2b544}'
         '.cnf-dot{position:absolute;top:10px;right:10px;width:10px;height:10px;border-radius:50%;background:#f2b544;'
         'box-shadow:0 0 0 4px rgba(242,181,68,.18)}'
         '.cnf-photo{height:168px;background:linear-gradient(135deg,#14233a,#0B1524) center/cover no-repeat;display:flex;'
         'align-items:center;justify-content:center;position:relative;border-bottom:1px solid #2a3b55}'
         '.cnf-cam{font-size:34px;opacity:.5}.cnf-ph{position:absolute;bottom:8px;left:10px;font-size:11px;color:#9fb0c8;'
         'opacity:.85;background:rgba(11,21,36,.6);padding:2px 7px;border-radius:7px}'
         '.cnf-in{padding:12px 13px 13px}.cnf-title{font-size:17px;font-weight:800;line-height:1.25}'
         '.cnf-place{font-size:13px;color:#9fb0c8;margin-top:5px}.cnf-place b{color:#cdd9ea}'
         '.cnf-tags{display:flex;flex-wrap:wrap;gap:6px;margin:9px 0 2px}'
         '.cnf-tag{font-size:12.5px;padding:3px 9px;border-radius:999px;background:#0B1524;border:1px solid #2a3b55;color:#dfe7f2}'
         '.cnf-price{color:#4ade80;font-weight:800;font-size:16px;margin-top:10px}'
         '.cnf-foot{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-top:12px}'
         '.cnf-time{font-size:12px;color:#9fb0c8}'
         '.cnf-link{display:inline-block;text-decoration:none;padding:9px 14px;border-radius:11px;background:#f2b544;'
         'color:#0B1524!important;font:inherit;font-weight:800;font-size:13.5px;white-space:nowrap}'
         '</style>')
SCRIPT = (
    '<script id="ua-cab-notify-v1-js">(function(){"use strict";var T=' + json.dumps(TEXT, ensure_ascii=False)
    + ',FLAGS=' + json.dumps(FLAGS, ensure_ascii=False) + ',DOW=' + json.dumps(DOW, ensure_ascii=False)
    + ',NEW=' + json.dumps(NEW, ensure_ascii=False) + ',data=null,open_=true,seenCalled=false;'
    'function L(){var l=document.documentElement.lang||"uk";return l==="ru"?1:l==="ka"?2:0;}'
    'function t(k){return T[k][L()];}function $(id){return document.getElementById(id);}'
    'function el(tag,cls,text,kids){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;'
    '(kids||[]).forEach(function(k){if(k)e.appendChild(k);});return e;}'
    'function n(x){return Number(x||0).toLocaleString("uk-UA");}'
    'function post(a,b){return fetch("/api/auction/"+a,{method:"POST",credentials:"same-origin",'
    'headers:{"Content-Type":"application/json"},body:JSON.stringify(b||{})}).then(function(r){return r.json().then('
    'function(d){if(!r.ok)throw d;return d;});});}'
    'function pl(n){var f=n%10,h=n%100;return(f===1&&h!==11)?0:(f>=2&&f<=4&&(h<12||h>14))?1:2;}'
    'function newText(n){return n+" "+NEW[L()][pl(n)];}'
    # дата торгов: «чт 18.12» из "YYYY-MM-DD"
    'function bidDay(s){if(!s)return"";var p=s.split("-");if(p.length!==3)return"";var d=new Date(+p[0],+p[1]-1,+p[2]);'
    'if(isNaN(d))return"";return DOW[L()][d.getDay()]+" "+("0"+d.getDate()).slice(-2)+"."+("0"+(d.getMonth()+1)).slice(-2);}'
    # время карточки: «сьогодні, 14:20» / «вчора, 09:05» / «18.12, 14:20»
    'function when(iso){var d=new Date(iso);if(isNaN(d))return"";var now=new Date(),hm=("0"+d.getHours()).slice(-2)+":"+'
    '("0"+d.getMinutes()).slice(-2),a=new Date(d.getFullYear(),d.getMonth(),d.getDate()),'
    'b=new Date(now.getFullYear(),now.getMonth(),now.getDate()),diff=Math.round((b-a)/864e5);'
    'if(diff===0)return t("today")+", "+hm;if(diff===1)return t("yesterday")+", "+hm;'
    'return("0"+d.getDate()).slice(-2)+"."+("0"+(d.getMonth()+1)).slice(-2)+", "+hm;}'
    'function tags(c){var out=[];if(c.mileage_km)out.push("🛣 "+n(c.mileage_km)+" "+t("km"));'
    'if(c.fuel&&T["fuel_"+c.fuel])out.push("⛽ "+cap(t("fuel_"+c.fuel)));'
    'if(c.transmission==="AT"||c.transmission==="CVT")out.push(t("at"));else if(c.transmission==="MT")out.push(t("mt"));'
    'return out.map(function(x){return el("span","cnf-tag",x);});}'
    'function cap(w){return w?w.charAt(0).toUpperCase()+w.slice(1):w;}'
    'function place(c){var kids=[document.createTextNode((FLAGS[c.country]||"")+" "+(t(c.country)||""))];'
    'if(c.house){kids.push(document.createTextNode(" · "));kids.push(el("b",null,c.house));}'
    'var bd=bidDay(c.day);if(bd){kids.push(document.createTextNode(" · "+t("bid")+" "));kids.push(el("b",null,bd));}'
    'return el("div","cnf-place",null,kids);}'
    'function price(c){var v=c.start_usd;return el("div","cnf-price",(!v)?t("price_unknown"):t("price_start").replace("%s",n(v)));}'
    'function card(c,unread){var photo=el("div","cnf-photo");if(c.photo)photo.style.backgroundImage="url(\\""+encodeURI(c.photo)+"\\")";'
    'else{photo.appendChild(el("span","cnf-cam","🚗"));}photo.appendChild(el("span","cnf-ph",t("ph")));'
    'var link=el("a","cnf-link",t("link"));link.href=c.url||"#";link.target="_blank";link.rel="noopener";'
    'var inb=el("div","cnf-in",null,[el("div","cnf-title",(c.title||"")+(c.year?" · "+c.year:"")),place(c),'
    'el("div","cnf-tags",null,tags(c)),price(c),el("div","cnf-foot",null,[el("span","cnf-time",when(c.created_at)),link])]);'
    'var box=el("div","cnf-card"+(unread?" unread":""),null,[unread?el("span","cnf-dot"):null,photo,inb]);return box;}'
    'function seen(s){return(s&&s.seen_at)||"";}'
    # data===null → ещё не загрузилось или ошибка (менеджер 403 / без группы 400) → секция спрятана (#cab-notify:empty);
    # data с пустым списком → клиент есть, авто ещё не присылали → секция с пустым состоянием (контракт части A, п.5).
    'function render(){var box=$("cab-notify");if(!box)return;box.textContent="";if(!data)return;'
    'var list=data.notifications||[],sa=seen(data),unread=list.filter(function(c){return(c.created_at||"")>sa;}).length;'
    'var wrap=el("div","cnf"+(open_?" open":""));var left=el("span","cnf-l",t("title"));'
    'if(unread>0)left.appendChild(el("span","cnf-badge",newText(unread)));'
    'var capb=el("button","cnf-cap",null,[left,el("span","cnf-chev","▾")]);capb.type="button";'
    'capb.addEventListener("click",function(){open_=!open_;wrap.classList.toggle("open",open_);maybeSeen(unread);});'
    'var body=el("div","cnf-body");'
    'if(!list.length){body.appendChild(el("p","cnf-note",t("empty")));}'
    'else{body.appendChild(el("div","cnf-note",t("note")));'
    'list.forEach(function(c){body.appendChild(card(c,(c.created_at||"")>sa));});}'
    'wrap.appendChild(capb);wrap.appendChild(body);box.appendChild(wrap);if(list.length)maybeSeen(unread);}'
    'function maybeSeen(unread){if(open_&&unread>0&&!seenCalled){seenCalled=true;post("alerts/my_seen",{}).catch(function(){});}}'
    'function load(){post("alerts/my_notifications",{}).then(function(d){data=d;render();}).catch(function(){});}'
    'function init(){load();if(window.MutationObserver)new MutationObserver(function(){render();})'
    '.observe(document.documentElement,{attributes:true,attributeFilter:["lang"]});}'
    'if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();'
    '})();</script>')


def _once(page, mark, code):
    if page.count(mark) != 1:
        raise ValueError(code)


def apply(page):
    """«Мій кабінет»: секция «Сповіщення» над «Ваші запити на пошук» (клиентский блок/#cab-search должен уже быть)."""
    for mark in (HEAD_END, BODY_END, 'id="ua-cab-mirror-v4-js"', SEARCH_ANCHOR):
        _once(page, mark, 'NOTIFY_PAGE_UNEXPECTED')
    if 'ua-cab-notify-v' in page:
        raise ValueError('NOTIFY_ALREADY')
    page = page.replace(SEARCH_ANCHOR, '<div id="cab-notify"></div>' + SEARCH_ANCHOR)
    return page.replace(HEAD_END, STYLE + HEAD_END).replace(BODY_END, SCRIPT + BODY_END)
