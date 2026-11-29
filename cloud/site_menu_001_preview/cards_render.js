// Собирает 3 карточки-картинки (A, B, C) и общий PDF для отправки в WhatsApp.
const { chromium } = require('playwright');
const path = require('path');
const D = path.resolve(process.argv[2]);
const fs = require('fs');
const img = (f) => 'data:image/png;base64,' + fs.readFileSync(path.join(D, f)).toString('base64');

const V = [
  { k: 'A', t: 'Меню-шторка ☰', l: ['variant_A_closed.png', 'variant_A_menu_open.png'],
    cap: ['Страница как обычно', 'Нажали ☰ справа вверху'],
    plus: 'Просто и привычно (так у IAAI, SBT Japan). Ничего не закрывает экран.',
    minus: 'Разделы видно только после нажатия на ☰.' },
  { k: 'B', t: 'Шторка ☰ + панель внизу', l: ['variant_B_tabbar.png', 'variant_B_menu_open.png'],
    cap: ['Панель всегда внизу экрана', 'Нажали «Меню» или ☰'],
    plus: 'Главные разделы всегда под пальцем (так у AUTO.RIA).',
    minus: 'Панель занимает низ экрана; кнопку «Зв’язатися з менеджером» поднимаем выше.' },
  { k: 'C', t: 'Шторка ☰ + строка разделов', l: ['variant_C_strip.png', 'variant_C_menu_open.png'],
    cap: ['Разделы строкой под шапкой', 'Нажали ☰'],
    plus: 'Разделы видны сразу, листаются пальцем вбок (так у Encar).',
    minus: 'Шапка выше; часть пунктов уходит за край экрана.' },
];

const CSS = `
*{box-sizing:border-box}body{margin:0;background:#07111e;color:#f5f7fb;font-family:"Segoe UI",Roboto,Arial,sans-serif}
.card{width:1080px;padding:44px 48px 40px;page-break-after:always}
.top{display:flex;justify-content:space-between;align-items:baseline;border-bottom:1px solid #263d59;padding-bottom:18px}
.top b{font-size:22px;letter-spacing:.14em;color:#a8b5c8}.top span{font-size:20px;color:#a8b5c8}
h1{margin:26px 0 6px;font-size:52px;line-height:1.1}h1 i{font-style:normal;color:#07111e;background:#efa938;border-radius:14px;padding:0 18px;margin-right:16px}
.phones{display:flex;gap:40px;justify-content:center;margin:30px 0 18px}
.ph{width:440px;text-align:center}.ph img{width:440px;border-radius:34px;border:6px solid #263d59;display:block}
.ph p{margin:14px 0 0;font-size:24px;color:#a8b5c8}
.pm{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin:16px 0}
.pm div{border:1px solid #263d59;border-radius:18px;padding:18px 22px;font-size:24px;line-height:1.35;background:#0e1d31}
.pm b{display:block;font-size:20px;letter-spacing:.1em;margin-bottom:6px}.ok b{color:#5fd289}.no b{color:#efa938}
.items{border:1px solid #263d59;border-radius:18px;padding:18px 22px;font-size:23px;line-height:1.4;color:#a8b5c8;margin:16px 0}
.items b{color:#f5f7fb}
.desk p{font-size:22px;color:#a8b5c8;margin:22px 0 10px}.desk img{width:100%;border-radius:16px;border:1px solid #263d59;display:block}
.foot{margin-top:18px;font-size:20px;color:#6e7f98;text-align:center}
`;

const card = (v) => `<section class="card">
 <div class="top"><b>UA ART COMPANY · МЕНЮ САЙТА</b><span>вариант ${v.k} из 3</span></div>
 <h1><i>${v.k}</i>${v.t}</h1>
 <div class="phones">${v.l.map((f, i) => `<div class="ph"><img src="${img(f)}"><p>${v.cap[i]}</p></div>`).join('')}</div>
 <div class="pm"><div class="ok"><b>ПЛЮС</b>${v.plus}</div><div class="no"><b>МИНУС</b>${v.minus}</div></div>
 <div class="items">Пункты меню (одинаково на всех страницах): <b>Головна · Аукціони онлайн (Корея, Японія, Америка) ·
 Автомобілі в наявності · Замовити авто · Умови купівлі та доставки</b>; первой кнопкой вверху меню — <b>«Особистий кабінет»</b>; внизу — телефон, WhatsApp, Telegram, Viber, мапа, язык.</div>
 <div class="desk"><p>На компьютере (во всех вариантах одинаково) — разделы строкой вверху. Пример: открыта страница «Корея», раскрыт список «Аукціони онлайн»:</p><img src="${img('desktop_crop.png')}"></div>
 <div class="foot">Макет на настоящем сайте uaart.com.ua. Сайт пока не изменён.</div>
</section>`;

(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1080, height: 1000 }, deviceScaleFactor: 1.5 });
  const p = await ctx.newPage();
  // полоса шапки компьютера
  await p.setContent(`<body style="margin:0"><div style="width:1280px;height:250px;overflow:hidden"><img src="${img('desktop_menu.png')}"></div></body>`);
  await p.setViewportSize({ width: 1280, height: 250 });
  await p.waitForLoadState('load');
  await p.screenshot({ path: path.join(D, 'desktop_crop.png') });
  await p.setViewportSize({ width: 1080, height: 1000 });
  for (const v of V) {
    await p.setContent(`<style>${CSS}</style>${card(v)}`);
    await p.waitForLoadState('load');
    await p.locator('.card').screenshot({ path: path.join(D, `whatsapp_${v.k}.jpg`), type: 'jpeg', quality: 85 });
  }
  await p.setContent(`<style>${CSS}@page{size:1080px 1720px;margin:0}</style>${V.map(card).join('')}`);
  await p.waitForLoadState('load');
  await p.pdf({ path: path.join(D, 'menu_variants_ABC.pdf'), width: '1080px', height: '1720px', printBackground: true });
  await b.close();
})();
