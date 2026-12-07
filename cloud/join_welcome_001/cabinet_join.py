"""«Мій кабінет»: вход по приглашению — фирменная страница (INVITE-LANDING-001, владелец 01.12 через координатора, эталон
«ОСОБИСТЕ ЗАПРОШЕННЯ» «да») и повторный вход через Google. Используется только при сборке пакета.

Ссылка kabinet.html?i=<код> (друг ещё не вошёл): поверх страницы — одна карточка по эталону: тёмный обсидиан #0b0d12 и
золото (#c9a24b / #ecd79a / #9d7e38), Cormorant Garamond + Manrope; «ОСОБИСТЕ ЗАПРОШЕННЯ», монограмма «UA ART»,
«Автомобіль, гідний вас», подзаголовок, «Увійти через Apple» (Apple ещё не подключён — кнопка неактивна, «скоро»),
вход Google — официальная кнопка Google Identity Services (правила оформления Google: свою кнопку рисовать нельзя), под
кнопками «Швидкий вхід без паролів — у два дотики.», «Корея · Японія · США», живое число авто на аукционах
(/video/auctions/summary.json, total), футер. Вход: POST /api/auction/google {credential, code} -> «✅ Ви підтверджені»
и группа (как прежде). Неверный или просроченный код — та же карточка с «Запрошення недійсне або прострочене».
Без кода — как раньше: под окном входа кнопка Google для тех, кто входил через Google. Плавное появление карточки,
prefers-reduced-motion уважается. Свой стиль и скрипт (ua-cab-join-v4; JOIN-WELCOME-001, владелец 07.12: после входа клиент сразу в своём кабинете
(без экрана «Ви підтверджені» и лишних нажатий), сверху — мягкое приветствие «Ласкаво просимо…, група в Telegram
створена — туди надходитимуть автомобілі» (название группы — ссылка), и Telegram с группой открывается сам (tg://join); ранее v3: JOIN-TEXT-001, владелец 06.12 «Да»: после входа — «Ми створили для вас групу в
Telegram… Зайдіть у неї — уся подальша робота ведеться там»); место — ровно один раз перед окном входа.
"""
import json

LOGIN = '<div id="cab-login" '
HEAD_END, BODY_END = '</head>', '</body>'
SLOT = '<div id="cab-join" hidden></div>'
FONTS = ('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@600&family=Manrope:wght@400;600;700'
         '&display=swap')
TEXT = {
    'or': ['Входили через Google раніше? Увійдіть так само:', 'Входили через Google раньше? Войдите так же:',
           'Google-ით შედიოდით? შედით ასევე:'],
    'link': ['група в Telegram', 'группа в Telegram', 'група в Telegram'],
    'welcome': ['👋 Ласкаво просимо, {n}!', '👋 Добро пожаловать, {n}!', '👋 Ласкаво просимо, {n}!'],
    'group': ['Ваша {g} вже створена — туди надходитимуть автомобілі, що підходять під ваші '
              'критерії. Задайте автопідбір нижче, і перші авто прийдуть у групу.',
              'Ваша {g} уже создана — туда будут приходить автомобили, подходящие под ваши '
              'критерии. Задайте автоподбор ниже, и первые авто придут в группу.',
              'Ваша {g} вже створена — туди надходитимуть автомобілі, що підходять під ваші '
              'критерії. Задайте автопідбір нижче, і перші авто прийдуть у групу.'],
    'soon_group': ['Вашу групу в Telegram підключить менеджер — посилання прийде вам. Автопідбір можна задати вже зараз нижче.',
                   'Вашу группу в Telegram подключит менеджер — ссылка придёт вам. Автоподбор можно задать уже сейчас ниже.',
                   'ჯგუფს მენეჯერი დააკავშირებს.'],
    'fail': ['Не вдалося увійти. Спробуйте ще раз.', 'Не удалось войти. Попробуйте ещё раз.', 'ვერ შეხვედით.'],
    'unknown': ['Цей акаунт Google ще не підключений. Увійдіть за посиланням від менеджера.',
                'Этот аккаунт Google ещё не подключён. Войдите по ссылке от менеджера.', 'ანგარიში არ არის დაკავშირებული.'],
    # эталон INVITE-LANDING-001 (украинский — дословно; ru — перевод; ka — украинский, текста владелец не давал)
    'eyebrow': ['Особисте запрошення', 'Личное приглашение', 'Особисте запрошення'],
    'title': ['Автомобіль,<br>гідний вас', 'Автомобиль,<br>достойный вас', 'Автомобіль,<br>гідний вас'],
    'lead': ['Корея, Японія, США — ви обираєте авто на аукціоні, ми купуємо та доставляємо під ключ. Увійдіть, щоб відкрити '
             'особистий кабінет.',
             'Корея, Япония, США — вы выбираете авто на аукционе, мы покупаем и доставляем под ключ. Войдите, чтобы открыть '
             'личный кабинет.',
             'Корея, Японія, США — ви обираєте авто на аукціоні, ми купуємо та доставляємо під ключ. Увійдіть, щоб відкрити '
             'особистий кабінет.'],
    'apple': ['Увійти через Apple', 'Войти через Apple', 'Увійти через Apple'], 'soon': ['скоро', 'скоро', 'скоро'],
    'quick': ['Швидкий вхід без паролів — у два дотики.', 'Быстрый вход без паролей — в два касания.',
              'Швидкий вхід без паролів — у два дотики.'],
    'countries': ['Корея<i>·</i>Японія<i>·</i>США', 'Корея<i>·</i>Япония<i>·</i>США', 'Корея<i>·</i>Японія<i>·</i>США'],
    'count': ['<b>{n}</b> авто на аукціонах цього тижня', '<b>{n}</b> авто на аукционах этой недели',
              '<b>{n}</b> авто на аукціонах цього тижня'],
    'safe': ['Захищений вхід · Ваші дані конфіденційні', 'Защищённый вход · Ваши данные конфиденциальны',
             'Захищений вхід · Ваші дані конфіденційні'],
    'bad': ['Запрошення недійсне або прострочене', 'Приглашение недействительно или просрочено',
            'Запрошення недійсне або прострочене'],
    'bad_more': ['Попросіть того, хто вас запросив, надіслати нове посилання.',
                 'Попросите того, кто вас пригласил, прислать новую ссылку.',
                 'Попросіть того, хто вас запросив, надіслати нове посилання.'],
    'site': ['На сайт UA ART', 'На сайт UA ART', 'На сайт UA ART'],
}
APPLE = ('<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path fill="#0b0d12" d="M16.37 12.6c-.02-2.2 '
         '1.8-3.26 1.88-3.31-1.03-1.5-2.62-1.7-3.18-1.72-1.35-.14-2.64.8-3.33.8-.69 0-1.74-.78-2.87-.76-1.47.02-2.83.86-3.59 '
         '2.17-1.53 2.66-.39 6.6 1.1 8.76.73 1.06 1.6 2.25 2.73 2.2 1.1-.04 1.51-.7 2.84-.7 1.32 0 1.7.7 2.86.68 1.18-.02 '
         '1.93-1.07 2.65-2.14.84-1.23 1.18-2.42 1.2-2.48-.03-.01-2.3-.88-2.3-3.5zM14.2 6.13c.6-.73 1.01-1.75.9-2.76-.87.04-1.92.58-2.54 '
         '1.31-.56.64-1.05 1.68-.92 2.67.97.08 1.96-.49 2.56-1.22z"/></svg>')
STYLE = (
    '<style id="ua-cab-join-v4">#cab-join{background:#0B1524;border:1px solid #2a3b55;border-radius:18px;padding:16px;'
    'margin-bottom:16px}.cj-g{display:flex;justify-content:center;min-height:44px}.cj-or{font-size:13.5px;opacity:.8;'
    'margin:12px 0 8px}[hidden]{display:none!important}'
    '#cab-invite{position:fixed;inset:0;z-index:2147483000;overflow:auto;background:#0b0d12 radial-gradient(ellipse 80% 45% at '
    '50% 0,rgba(201,162,75,.16),transparent 70%);color:#f4efe4;font:400 15px/1.55 Manrope,system-ui,sans-serif;'
    'display:flex;padding:28px 16px;box-sizing:border-box}'
    '.ci-card{position:relative;margin:auto;width:100%;max-width:430px;background:#10131b;border:1px solid rgba(201,162,75,.26);'
    'border-radius:18px;padding:40px 26px 28px;text-align:center;box-sizing:border-box;animation:ciUp .7s ease both}'
    '.ci-card:before{content:"";position:absolute;inset:9px;border:1px solid rgba(201,162,75,.14);border-radius:12px;'
    'pointer-events:none}@keyframes ciUp{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}'
    '@media(prefers-reduced-motion:reduce){.ci-card{animation:none}}'
    '.ci-eye{font-size:11px;letter-spacing:.32em;text-transform:uppercase;color:#c9a24b;font-weight:600}'
    '.ci-mono{font:600 clamp(34px,10vw,46px)/1.1 "Cormorant Garamond",Georgia,serif;margin:14px 0 10px;'
    'background:linear-gradient(180deg,#ecd79a,#c9a24b 55%,#9d7e38);-webkit-background-clip:text;background-clip:text;'
    'color:transparent}.ci-line{width:46px;height:1px;background:#c9a24b;margin:0 auto 18px;opacity:.8}'
    '.ci-card h1{font:600 clamp(30px,8.5vw,40px)/1.12 "Cormorant Garamond",Georgia,serif;color:#f4efe4;margin:0 0 12px}'
    '.ci-lead{color:#9b958a;max-width:33ch;margin:0 auto 24px}.ci-btns{display:grid;gap:12px}'
    '.ci-apple{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;padding:13px 14px;border:0;'
    'border-radius:12px;background:#f4efe4;color:#0b0d12;font:700 15px Manrope,system-ui,sans-serif;opacity:.55;cursor:default}'
    '.ci-apple small{font-weight:600;font-size:11px;letter-spacing:.12em;text-transform:uppercase;border:1px solid #0b0d12;'
    'border-radius:99px;padding:1px 7px}.ci-google{border:1px solid #c9a24b;border-radius:12px;padding:6px;display:flex;'
    'justify-content:center;min-height:52px;box-sizing:border-box}.ci-quick{font-size:12.5px;color:#9b958a;margin:12px 0 0}'
    '.ci-st{min-height:1em;font-size:13.5px;color:#ecd79a;margin:8px 0 0}.ci-sep{height:1px;margin:24px 0 18px;'
    'background:linear-gradient(90deg,transparent,#c9a24b,transparent);opacity:.6}'
    '.ci-cty{font:600 22px "Cormorant Garamond",Georgia,serif;color:#f4efe4}.ci-cty i{font-style:normal;color:#c9a24b;'
    'margin:0 .45em}.ci-count{font-size:13px;color:#9b958a;margin-top:4px}.ci-count b{color:#c9a24b}'
    '.ci-foot{margin-top:22px;font-size:11px;letter-spacing:.22em;text-transform:uppercase;color:#9b958a}'
    '.ci-safe{font-size:11.5px;color:#9b958a;margin-top:4px;opacity:.8}.ci-ok{color:#ecd79a;font-weight:700;font-size:18px}'
    '.ci-a{display:block;margin-top:12px;padding:13px;border-radius:12px;text-decoration:none;font-weight:700}'
    '.ci-a.tg{background:#f4efe4;color:#0b0d12}.ci-a.cab{border:1px solid #c9a24b;color:#f4efe4}'
    '#cab-welcome{border:1px solid #c9a24b;border-radius:18px;padding:16px;margin:0 0 16px;'
    'background:linear-gradient(135deg,#0B1524,#14233a 60%,#1a2a44)}#cab-welcome h2{margin:0 0 8px;font-size:20px;color:#f2c867}'
    '#cab-welcome p{margin:0;line-height:1.5}#cab-welcome a{color:#f2c867;font-weight:700}</style>')
SCRIPT = (
    '<script id="ua-cab-join-v4-js">(function(){"use strict";var T=' + json.dumps(TEXT, ensure_ascii=False) + ','
    'API="/api/auction/",KEY="ua-cab-welcome",code=(new URLSearchParams(location.search)).get("i")||"",APPLE=' + json.dumps(APPLE) + ';'
    'function $(i){return document.getElementById(i);}'
    'function L(){var l=document.documentElement.lang||"uk";return l==="ru"?1:l==="ka"?2:0;}'
    'function t(k,v){var s=T[k][L()];for(var x in v||{})s=s.replace("{"+x+"}",v[x]);return s;}'
    'function el(tag,cls,text,html){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;'
    'if(html!=null)e.innerHTML=html;return e;}'
    'function n(x){return Number(x||0).toLocaleString("uk-UA");}'
    'function gsi(ready){if(window.google&&google.accounts){ready();return;}var s=document.createElement("script");'
    's.src="https://accounts.google.com/gsi/client";s.async=true;s.onload=ready;document.head.appendChild(s);}'
    'function button(box,id,opts){gsi(function(){google.accounts.id.initialize({client_id:id,callback:signed,'
    'ux_mode:"popup"});google.accounts.id.renderButton(box,Object.assign({theme:"filled_blue",size:"large",text:"signin_with",'
    'shape:"pill",locale:["uk","ru","ka"][L()]},opts||{}));});}'
    'function post(b){return fetch(API+"google",{method:"POST",credentials:"same-origin",headers:{"Content-Type":'
    '"application/json"},body:JSON.stringify(b)}).then(function(r){return r.json().then(function(d){if(!r.ok)throw d;'
    'return d;});});}'
    'function say(k){var st=$("ci-st")||$("cj-st");if(st)st.textContent=k?t(k):"";}'
    'function signed(answer){var st=$("ci-st")||$("cj-st");if(st)st.textContent="…";'
    'post({credential:answer.credential,code:code}).then(function(d){if(!code){location.reload();return;}'
    'try{sessionStorage.setItem(KEY,JSON.stringify({name:d.client.name,title:d.client.name+" "+d.client.surname+'
    '" · Автоподбор UA ART",invite:d.invite||""}));}catch(e){}location.replace("/video/kabinet.html");})'
    '.catch(function(e){say(e&&e.error==="google_unknown"?"unknown":e&&e.error==="invite"?"bad":"fail");});}'
    'function shell(){var f=el("link");f.rel="stylesheet";f.href=' + json.dumps(FONTS) + ';document.head.appendChild(f);'
    'var wrap=el("div");wrap.id="cab-invite";var card=el("div","ci-card");card.id="ci-card";wrap.appendChild(card);'
    'document.body.appendChild(wrap);document.documentElement.style.overflow="hidden";'
    'card.appendChild(el("div","ci-eye",t("eyebrow")));card.appendChild(el("div","ci-mono","UA ART"));'
    'card.appendChild(el("div","ci-line"));return card;}'
    'function foot(card){card.appendChild(el("div","ci-sep"));card.appendChild(el("div","ci-cty",null,t("countries")));'
    'var c=el("div","ci-count");card.appendChild(c);fetch("/video/auctions/summary.json",{cache:"no-store"}).then(function(r){'
    'return r.ok?r.json():null;}).then(function(s){if(s&&s.total)c.innerHTML=t("count",{n:n(s.total)});}).catch(function(){});'
    'card.appendChild(el("div","ci-foot","uaart.com.ua"));card.appendChild(el("div","ci-safe",t("safe")));}'
    'function bad(card){card.appendChild(el("h1",null,t("bad")));card.appendChild(el("p","ci-lead",t("bad_more")));'
    'var a=el("a","ci-a cab",t("site"));a.href="/";card.appendChild(a);foot(card);}'
    'function invite(){var card=shell();fetch(API+"invite/"+encodeURIComponent(code),{cache:"no-store"})'
    '.then(function(r){return r.json().then(function(d){return r.ok?d:null;},function(){return null;});}).then(function(d){'
    'if(!d||!d.google){bad(card);return;}card.appendChild(el("h1",null,null,t("title")));'
    'card.appendChild(el("p","ci-lead",t("lead")));var btns=el("div","ci-btns");card.appendChild(btns);'
    'var apple=el("button","ci-apple",null,APPLE+"<span></span><small></small>");apple.type="button";apple.disabled=true;'
    'apple.querySelector("span").textContent=t("apple");apple.querySelector("small").textContent=t("soon");'
    'btns.appendChild(apple);var g=el("div","ci-google");btns.appendChild(g);'
    'button(g,d.google,{theme:"filled_black",shape:"rectangular",width:Math.min(360,Math.max(220,g.clientWidth-14))});'
    'card.appendChild(el("p","ci-quick",t("quick")));var st=el("p","ci-st");st.id="ci-st";card.appendChild(st);foot(card);})'
    '.catch(function(){bad(card);});}'
    'function again(){var login=$("cab-login");if(!login)return;fetch(API+"google",{cache:"no-store"}).then(function(r){'
    'return r.ok?r.json():null;}).then(function(d){if(!d||!d.google)return;var g=el("div","cj-g"),st=el("p");st.id="cj-st";'
    'login.appendChild(el("p","cj-or",t("or")));login.appendChild(g);login.appendChild(st);button(g,d.google);})'
    '.catch(function(){});}'
    'function welcome(){var w;try{w=JSON.parse(sessionStorage.getItem(KEY)||"null");}catch(e){}if(!w)return;'
    'document.addEventListener("ua-cab-data",function(){var at=$("cab-search");if(!at||$("cab-welcome"))return;'
    'var box=el("div");box.id="cab-welcome";box.appendChild(el("h2",null,t("welcome",{n:w.name})));'
    'var p=el("p");box.appendChild(p);if(w.invite){var parts=t("group",{g:"\u0001"}).split("\u0001"),a=el("a",null,t("link"));'
    'a.href=w.invite;a.target="_blank";a.rel="noopener";p.appendChild(document.createTextNode(parts[0]));p.appendChild(a);'
    'p.appendChild(document.createTextNode(parts[1]||""));}else p.textContent=t("soon_group");at.parentNode.insertBefore(box,at);'
    'var m=/^https:\\/\\/t\\.me\\/\\+([A-Za-z0-9_-]+)$/.exec(w.invite||"");if(m)setTimeout(function(){location.href="tg://join?invite="+m[1];},800);'
    'try{sessionStorage.removeItem(KEY);}catch(e){}});}'
    'function init(){if(code)invite();else{welcome();again();}}'
    'if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();'
    '})();</script>')


def apply(page):
    """«Мій кабінет» с местом для входа по приглашению перед окном входа."""
    for mark in (LOGIN, HEAD_END, BODY_END):
        if page.count(mark) != 1:
            raise ValueError('JOIN_PAGE_UNEXPECTED')
    if 'ua-cab-join-v' in page:
        raise ValueError('JOIN_ALREADY')
    return (page.replace(LOGIN, SLOT + LOGIN).replace(HEAD_END, STYLE + HEAD_END).replace(BODY_END, SCRIPT + BODY_END))
