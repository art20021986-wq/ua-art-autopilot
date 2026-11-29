// Opens the live address but serves our out/<page>.html as the document; everything else loads from the live site.
const { chromium, devices } = require('playwright');
const fs = require('fs');
const path = require('path');
const HERE = __dirname;
const pages = (process.argv[2] || 'katalog').split(',');
const mode = process.argv[3] || 'm';           // m = phone, d = computer
const action = process.argv[4] || 'none';      // none | open | dd
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext(mode === 'm' ? { ...devices['iPhone 13'], deviceScaleFactor: 1 }
                                             : { viewport: { width: +(process.env.W || 1280), height: 800 } });
  for (const name of pages) {
    const file = path.join(HERE, 'out', name.replace(/\//g, '_') + '.html');
    const url = 'https://www.uaart.com.ua/video/' + name + '.html';
    const p = await ctx.newPage();
    const errors = [];
    p.on('pageerror', e => errors.push(String(e)));
    await p.route(url, r => r.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: fs.readFileSync(file) }));
    await p.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await p.waitForTimeout(3500);
    if (action === 'open') { await p.click('.ua-sm-btn'); await p.waitForTimeout(500); }
    if (action === 'dd') { await p.click('.ua-sm-row summary'); await p.waitForTimeout(400); }
    const info = await p.evaluate(() => ({
      oldToggle: !!document.querySelector('.nav-toggle'),
      btn: (() => { const e = document.querySelector('.ua-sm-btn'); if (!e) return null; const r = e.getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), Math.round(r.width)]; })(),
      overflow: document.documentElement.scrollWidth > innerWidth,
    }));
    console.log(name, mode, action, JSON.stringify(info), errors.length ? 'ERR ' + errors.join(' | ').slice(0, 300) : '');
    await p.screenshot({ path: path.join(HERE, 'shots', `${mode}_${action}_${name.replace(/\//g, '_')}.png`) });
    await p.close();
  }
  await b.close();
})();
