"""«Мій кабінет»: вход клиента через Google по приглашению и повторный вход (CABINET-FIX-001 этап 3, картинка 3, шаги 2–3).

Ссылка kabinet.html?i=<код>: «Вітаємо, <ім'я>! Увійдіть, щоб отримати свою групу автопідбору UA ART.» и кнопка Google
(Google Identity Services, accounts.google.com/gsi/client — официальная кнопка) -> POST /api/auction/google {credential,
code} -> «✅ Ви підтверджені» и группа. Без кода, пока клиент не вошёл, — под окном входа кнопка Google для тех, кто
входил через Google раньше. Пока Client ID не задан (GET /api/auction/google -> ''), кнопки нет. Свой стиль и скрипт
(ua-cab-join-v1); место — ровно один раз перед окном входа. Используется только при сборке пакета.
"""
import json

LOGIN = '<div id="cab-login" '
HEAD_END, BODY_END = '</head>', '</body>'
SLOT = '<div id="cab-join" hidden></div>'
TEXT = {
    'hello': ['Вітаємо, {n}!', 'Здравствуйте, {n}!', 'გამარჯობა, {n}!'],
    'why': ['Увійдіть, щоб отримати свою групу автопідбору UA ART.', 'Войдите, чтобы получить свою группу автоподбора UA ART.',
            'შედით, რომ მიიღოთ UA ART-ის ჯგუფი.'],
    'or': ['Входили через Google раніше? Увійдіть так само:', 'Входили через Google раньше? Войдите так же:',
           'Google-ით შედიოდით? შედით ასევე:'],
    'ok': ['✅ Ви підтверджені', '✅ Вы подтверждены', '✅ დადასტურებულია'],
    'group': ['Ваша група «{n} · Автоподбор UA ART» готова.', 'Ваша группа «{n} · Автоподбор UA ART» готова.',
              'თქვენი ჯგუფი მზადაა.'],
    'soon': ['Вашу групу в Telegram підключить менеджер — посилання прийде вам.',
             'Вашу группу в Telegram подключит менеджер — ссылка придёт вам.', 'ჯგუფს მენეჯერი დააკავშირებს.'],
    'open': ['Відкрити групу в Telegram', 'Открыть группу в Telegram', 'ჯგუფის გახსნა Telegram-ში'],
    'cabinet': ['Перейти до кабінету', 'Перейти в кабинет', 'კაბინეტში გადასვლა'],
    'bad': ['Посилання недійсне або вже використане. Попросіть менеджера нове.',
            'Ссылка недействительна или уже использована. Попросите у менеджера новую.', 'ბმული არასწორია.'],
    'fail': ['Не вдалося увійти. Спробуйте ще раз.', 'Не удалось войти. Попробуйте ещё раз.', 'ვერ შეხვედით.'],
    'unknown': ['Цей акаунт Google ще не підключений. Увійдіть за посиланням від менеджера.',
                'Этот аккаунт Google ещё не подключён. Войдите по ссылке от менеджера.', 'ანგარიში არ არის დაკავშირებული.'],
}
STYLE = ('<style id="ua-cab-join-v1">#cab-join{background:#0B1524;border:1px solid #2a3b55;border-radius:18px;padding:16px;'
         'margin-bottom:16px}#cab-join h2{margin:0 0 6px;font-size:21px}#cab-join p{margin:0 0 12px;opacity:.85}'
         '#cab-join .cj-ok{color:#86efac;font-weight:800;font-size:18px;opacity:1}#cab-join .cj-btn{display:block;'
         'text-align:center;padding:13px;border-radius:12px;background:#2aa3e0;color:#fff;font-weight:800;text-decoration:none;'
         'margin-top:8px}#cab-join .cj-cab{background:#f2b544;color:#0B1524}.cj-g{display:flex;justify-content:center;'
         'min-height:44px}.cj-or{font-size:13.5px;opacity:.8;margin:12px 0 8px}[hidden]{display:none!important}</style>')
SCRIPT = (
    '<script id="ua-cab-join-v1-js">(function(){"use strict";var T=' + json.dumps(TEXT, ensure_ascii=False) + ','
    'API="/api/auction/",code=(new URLSearchParams(location.search)).get("i")||"";'
    'function $(i){return document.getElementById(i);}'
    'function L(){var l=document.documentElement.lang||"uk";return l==="ru"?1:l==="ka"?2:0;}'
    'function t(k,v){var s=T[k][L()];for(var x in v||{})s=s.replace("{"+x+"}",v[x]);return s;}'
    'function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;'
    'return e;}'
    'function gsi(ready){if(window.google&&google.accounts){ready();return;}var s=document.createElement("script");'
    's.src="https://accounts.google.com/gsi/client";s.async=true;s.onload=ready;document.head.appendChild(s);}'
    'function button(box,id){gsi(function(){google.accounts.id.initialize({client_id:id,callback:signed,'
    'ux_mode:"popup"});google.accounts.id.renderButton(box,{theme:"filled_blue",size:"large",text:"signin_with",'
    'shape:"pill",locale:["uk","ru","ka"][L()]});});}'
    'function post(b){return fetch(API+"google",{method:"POST",credentials:"same-origin",headers:{"Content-Type":'
    '"application/json"},body:JSON.stringify(b)}).then(function(r){return r.json().then(function(d){if(!r.ok)throw d;'
    'return d;});});}'
    'function signed(answer){var box=$("cab-join"),st=$("cj-st");if(st)st.textContent="…";'
    'post({credential:answer.credential,code:code}).then(function(d){if(!code){location.reload();return;}'
    'box.textContent="";box.hidden=false;var name=d.client.name+" "+d.client.surname;'
    'box.appendChild(el("p","cj-ok",t("ok")));box.appendChild(el("p",null,d.invite?t("group",{n:name}):t("soon")));'
    'if(d.invite){var a=el("a","cj-btn",t("open"));a.href=d.invite;a.target="_blank";a.rel="noopener";box.appendChild(a);}'
    'var c=el("a","cj-btn cj-cab",t("cabinet"));c.href="/video/kabinet.html";box.appendChild(c);})'
    '.catch(function(e){if(st)st.textContent=t(e&&e.error==="google_unknown"?"unknown":e&&e.error==="invite"?"bad":"fail");});}'
    'function invite(){var box=$("cab-join");fetch(API+"invite/"+encodeURIComponent(code),{cache:"no-store"})'
    '.then(function(r){return r.json().then(function(d){return r.ok?d:null;});}).then(function(d){box.hidden=false;'
    'box.textContent="";if(!d||!d.google){box.appendChild(el("p",null,t("bad")));return;}var login=$("cab-login");'
    'if(login)login.style.display="none";box.appendChild(el("h2",null,t("hello",{n:d.name})));'
    'box.appendChild(el("p",null,t("why")));var g=el("div","cj-g");box.appendChild(g);var st=el("p");st.id="cj-st";'
    'box.appendChild(st);button(g,d.google);}).catch(function(){box.hidden=false;box.appendChild(el("p",null,t("fail")));});}'
    'function again(){var login=$("cab-login");if(!login)return;fetch(API+"google",{cache:"no-store"}).then(function(r){'
    'return r.ok?r.json():null;}).then(function(d){if(!d||!d.google)return;var g=el("div","cj-g"),st=el("p");st.id="cj-st";'
    'login.appendChild(el("p","cj-or",t("or")));login.appendChild(g);login.appendChild(st);button(g,d.google);})'
    '.catch(function(){});}'
    'function init(){if(code)invite();else again();}'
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
