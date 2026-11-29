// Макеты меню: рисуются поверх живой страницы только в своём браузере, на сайт ничего не пишется.
const { chromium, devices } = require('playwright');
const OUT = process.argv[2];
const URL = 'https://www.uaart.com.ua/video/katalog.html';

const CSS = `
.mk-dim{position:fixed;inset:0;background:rgba(3,8,15,.72);z-index:9998}
.mk-panel{position:fixed;top:0;right:0;bottom:0;width:86%;max-width:360px;background:#0a1728;border-left:1px solid #263d59;
 z-index:9999;display:flex;flex-direction:column;font-family:inherit;color:#f5f7fb;box-shadow:-20px 0 60px rgba(0,0,0,.45)}
.mk-head{display:flex;align-items:center;justify-content:space-between;padding:10px 16px;border-bottom:1px solid #263d59}
.mk-head b{font-size:13px;letter-spacing:.12em;color:#a8b5c8}
.mk-x{width:44px;height:44px;border:1px solid #efa938;border-radius:12px;color:#efa938;display:grid;place-items:center;font-size:20px}
.mk-list{list-style:none;margin:0;padding:6px 0;flex:1;overflow:auto}
.mk-list li>a,.mk-list li>span{display:flex;align-items:center;justify-content:space-between;min-height:44px;padding:0 18px;
 font-size:17px;font-weight:600;color:#f5f7fb;text-decoration:none;border-bottom:1px solid rgba(38,61,89,.6)}
.mk-list .on{color:#efa938}
.mk-list .on .mk-t::before{content:'';display:inline-block;width:7px;height:7px;border-radius:50%;background:#efa938;margin:0 10px 2px 0}
.mk-list .open{background:#12243a;color:#f5f7fb}
.mk-sub{background:#0e1d31}
.mk-sub a{min-height:38px!important;padding-left:34px!important;font-size:16px!important;font-weight:500!important;color:#a8b5c8!important}
.mk-arrow{color:#efa938;font-size:15px}
.mk-foot{padding:10px 16px 12px;border-top:1px solid #263d59;display:grid;grid-template-columns:1fr 1fr;gap:6px}
.mk-foot a{display:flex;align-items:center;justify-content:center;min-height:40px;border:1px solid #263d59;border-radius:12px;
 color:#f5f7fb;text-decoration:none;font-size:14px;font-weight:600}
.mk-foot a.call{grid-column:1/-1;border-color:#efa938;color:#efa938}
.mk-lang{grid-column:1/-1;display:flex;justify-content:center;gap:18px;color:#a8b5c8;font-size:14px;padding-top:4px}
.mk-lang b{color:#efa938}
.mk-tabbar{position:fixed;left:0;right:0;bottom:0;height:64px;background:#0a1728;border-top:1px solid #263d59;z-index:9997;
 display:grid;grid-template-columns:repeat(4,1fr)}
.mk-tabbar a{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;color:#a8b5c8;text-decoration:none;font-size:11.5px;font-weight:600}
.mk-tabbar a svg{width:24px;height:24px}
.mk-tabbar a.on{color:#efa938}
.mk-strip{position:relative;z-index:50;display:flex;gap:8px;overflow:hidden;padding:10px 16px;background:#07111e;border-bottom:1px solid #263d59;white-space:nowrap}
.mk-strip a{flex:none;display:flex;align-items:center;min-height:38px;padding:0 14px;border:1px solid #263d59;border-radius:999px;
 color:#f5f7fb;text-decoration:none;font-size:14px;font-weight:600}
.mk-strip a.on{border-color:#efa938;color:#07111e;background:#efa938}
.mk-dnav{display:flex;align-items:center;gap:22px;font-size:15px;font-weight:600;white-space:nowrap}
.mk-dd{position:relative}
.mk-login{display:flex;align-items:center;justify-content:center;gap:8px;margin:10px 16px 4px;min-height:44px;border:1px solid #efa938;border-radius:12px;color:#efa938;font-size:16px;font-weight:700;text-decoration:none}
.mk-login svg,.mk-dlogin svg{width:20px;height:20px}
.mk-dlogin{display:flex;align-items:center;gap:7px;margin-left:0;padding:0 14px;min-height:40px;border:1px solid #efa938;border-radius:12px;color:#efa938;font-size:14px;font-weight:700;white-space:nowrap;text-decoration:none}
.mk-dnav a{color:#f5f7fb;text-decoration:none;position:relative;padding:10px 0}
.mk-dnav a.cur{color:#efa938;box-shadow:inset 0 -2px 0 #efa938}
.mk-drop{position:absolute;top:50px;left:-14px;width:240px;background:#0a1728;border:1px solid #263d59;border-radius:14px;padding:8px;
 box-shadow:0 24px 70px rgba(0,0,0,.45);z-index:9999}
.mk-drop a{display:block;padding:12px 14px;border-radius:10px;font-weight:500;color:#f5f7fb}
.mk-drop::before{content:'';position:absolute;top:-8px;left:34px;width:14px;height:14px;background:#0a1728;border-left:1px solid #263d59;border-top:1px solid #263d59;transform:rotate(45deg)}
.mk-drop a.cur{color:#efa938;box-shadow:none}
.mk-drop a.cur::before{content:'';display:inline-block;width:7px;height:7px;border-radius:50%;background:#efa938;margin:0 10px 2px 0}
.mk-crumbs{font-size:13px;color:#a8b5c8;padding:10px 0 0}
.mk-crumbs a{color:#a8b5c8}
.mk-label{position:fixed;left:8px;top:8px;z-index:10001;background:#efa938;color:#07111e;font:800 13px/1 system-ui;padding:6px 9px;border-radius:8px}
`;

const ICON = {
  gavel: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="m14 4 6 6M11 7l6 6M12.5 5.5l-6 6 3 3 6-6M8 13l-5 5 2 2 5-5M13 20h8"/></svg>',
  car: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 16h14v-4l-2-5H7l-2 5zM5 16v2M19 16v2"/><circle cx="8" cy="13.5" r="1"/><circle cx="16" cy="13.5" r="1"/></svg>',
  doc: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M7 3h7l4 4v14H7zM10 12h5M10 16h5"/></svg>',
  user: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/></svg>',
  menu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>',
};

// Пункты — только существующие страницы и их нынешние названия на сайте.
const LIST = (open) => `
<ul class="mk-list">
 <li><a>Головна <span class="mk-arrow">›</span></a></li>
 <li><span class="${open ? 'open' : ''}">Аукціони онлайн <span class="mk-arrow">${open ? '⌃' : '⌄'}</span></span></li>
 ${open ? '<li class="mk-sub"><a>Корея</a><a>Японія</a><a>Америка</a></li>' : ''}
 <li><a class="on"><span class="mk-t">Автомобілі в наявності</span> <span class="mk-arrow">›</span></a></li>
 <li><a>Замовити авто <span class="mk-arrow">›</span></a></li>
 <li><a>Умови купівлі та доставки <span class="mk-arrow">›</span></a></li>
</ul>`;
const PANEL = `<div class="mk-dim"></div><nav class="mk-panel"><div class="mk-head"><b>МЕНЮ</b><span class="mk-x">✕</span></div><a class="mk-login">${ICON.user}Особистий кабінет</a>${LIST(true)}
<div class="mk-foot"><a class="call">Зателефонувати +380 99 222 20 02</a><a>WhatsApp</a><a>Telegram</a><a>Viber</a><a>Офіс на мапі</a>
<div class="mk-lang"><span>RU</span><b>UA</b><span>GE</span></div></div></nav>`;
const TABBAR = (on) => `<nav class="mk-tabbar">
 <a class="${on === 'a' ? 'on' : ''}">${ICON.gavel}Аукціони</a>
 <a class="${on === 'k' ? 'on' : ''}">${ICON.car}В наявності</a>
 <a class="${on === 'z' ? 'on' : ''}">${ICON.doc}Замовити</a>
 <a class="${on === 'm' ? 'on' : ''}">${ICON.menu}Меню</a></nav>`;
const STRIP = `<nav class="mk-strip"><a>Аукціони онлайн</a><a class="on">В наявності</a><a>Замовити авто</a><a>Умови</a></nav>`;

async function shot(page, file) { await page.screenshot({ path: `${OUT}/${file}` }); }

(async () => {
  const b = await chromium.launch();
  const mob = await b.newContext({ ...devices['iPhone 13'] });
  const p = await mob.newPage();
  await p.goto(URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await p.waitForTimeout(4000);
  await p.addStyleTag({ content: CSS });
  const add = (html, where) => p.evaluate(([h, w]) => {
    document.querySelectorAll('.mk-temp').forEach(e => e.remove());
    const d = document.createElement('div'); d.className = 'mk-temp'; d.innerHTML = h;
    if (w === 'afterheader') { const hd = document.querySelector('header'); hd.after(d); } else document.body.append(d);
  }, [html, where]);
  const label = (t) => `<div class="mk-label">${t}</div>`;

  // A: шторка справа (как сейчас «☰», но полная и на всех страницах)
  await add(label('A'), 'body'); await shot(p, 'variant_A_closed.png');
  await add(PANEL + label('A'), 'body'); await shot(p, 'variant_A_menu_open.png');
  // B: нижняя панель + «Меню»
  await add(TABBAR('k') + label('B'), 'body');
  await p.evaluate(() => { const f = document.querySelector('.floating-chat,.mcf-chat'); if (f) f.style.bottom = '78px'; });
  await shot(p, 'variant_B_tabbar.png');
  await add(TABBAR('m') + PANEL + label('B'), 'body'); await shot(p, 'variant_B_menu_open.png');
  await p.evaluate(() => { const f = document.querySelector('.floating-chat,.mcf-chat'); if (f) f.style.bottom = ''; });
  // C: строка разделов под шапкой
  await add(STRIP + label('C'), 'afterheader'); await shot(p, 'variant_C_strip.png');
  await add(STRIP + PANEL + label('C'), 'afterheader'); await shot(p, 'variant_C_menu_open.png');
  await mob.close();

  // Компьютер 1280: видимое меню в шапке + выпадающий список «Аукціони»
  const dk = await b.newContext({ viewport: { width: 1280, height: 800 } });
  const d = await dk.newPage();
  d.on('console', m => { if (m.text().startsWith('FIT')) console.log(m.text()); });
  await d.goto('https://www.uaart.com.ua/video/korea.html', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await d.waitForTimeout(4000);
  await d.addStyleTag({ content: CSS });
  await d.evaluate(() => {
    const nav = document.querySelector('.desktop-nav');
    nav.className = 'mk-dnav';
    nav.innerHTML = `<span class="mk-dd"><a class="cur">Аукціони онлайн ⌃</a><div class="mk-drop"><a class="cur">Корея</a><a>Японія</a><a>Америка</a></div></span>
      <a>В наявності</a><a>Замовити авто</a><a>Умови</a>`;
    const lt=document.querySelector('.lang-toggle'); const lg=document.createElement('a'); lg.className='mk-dlogin';
    lg.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/></svg>Особистий кабінет'; lt.after(lg);
    const hm=document.querySelector('.header-main'); hm.style.cssText='display:flex;align-items:center;gap:8px'; nav.style.marginLeft='auto'; nav.style.gap='13px'; nav.style.fontSize='14px'; lt.style.padding='0 6px';
    const hc2=document.querySelector('.header-contacts').getBoundingClientRect(); console.log('FIT', Math.round(lg.getBoundingClientRect().right), Math.round(hc2.right));
    const hn=document.querySelector('.ua-hnav'); const hc=document.querySelector('.header-contacts');
    if(hn&&hc){ hn.style.cssText='display:flex;gap:8px;margin:0 0 10px 35px'; hc.before(hn); }
    const l = document.createElement('div'); l.className = 'mk-label'; l.textContent = 'Компʼютер'; document.body.append(l);
  });
  await shot(d, 'desktop_menu.png');
  await b.close();
})();
