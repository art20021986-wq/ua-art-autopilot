const { chromium, devices } = require('playwright'); const fs = require('fs');
const PY = fs.readFileSync(require('path').join(__dirname, '..', 'site_menu_001', 'ua_login_js.py'), 'utf8');
const JS = PY.slice(PY.indexOf("JS = r'''") + 9, PY.lastIndexOf("'''"));
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ ...devices['iPhone 13'], deviceScaleFactor: 2 });
  const p = await ctx.newPage(); const errors = []; p.on('pageerror', e => errors.push(String(e)));
  const url = 'https://www.uaart.com.ua/video/kabinet.html';
  await p.route(url, r => r.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: fs.readFileSync('out/kabinet.html') }));
  await p.route('**/video/order/ua-login.js*', r => r.fulfill({ status: 200, contentType: 'application/javascript', body: JS }));
  await p.route('**/api/auction/**', r => r.fulfill({ status: 401, contentType: 'application/json', body: '{"error":"login"}' }));
  await p.goto(url, { waitUntil: 'domcontentloaded' }); await p.waitForTimeout(3000);
  await p.screenshot({ path: 'shots/cab_1.png' });
  await p.click('#cab-login .ua-sm-enter'); await p.waitForTimeout(500);
  console.log('login open', await p.evaluate(() => !!document.querySelector('dialog.ual[open]')), 'errors', errors.join('|').slice(0, 300));
  await p.screenshot({ path: 'shots/cab_2.png' });
  await b.close();
})();
