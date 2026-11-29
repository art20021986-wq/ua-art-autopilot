const { chromium, devices } = require('playwright'); const fs = require('fs'); const path = require('path');
// The script text lives in ../ua_login_js.py (JS = r'''…''').
const LOGIN_PY = require('fs').readFileSync(require('path').join(__dirname, '..', 'site_menu_001', 'ua_login_js.py'), 'utf8');
const LOGIN_JS = LOGIN_PY.slice(LOGIN_PY.indexOf("JS = r'''") + 9, LOGIN_PY.lastIndexOf("'''"));
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ ...devices['iPhone 13'], deviceScaleFactor: 2 });
  const p = await ctx.newPage(); const errors = []; p.on('pageerror', e => errors.push(String(e)));
  const url = 'https://www.uaart.com.ua/video/korea.html'; let logged = false;
  await p.route(url, r => r.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: fs.readFileSync('out/korea.html') }));
  await p.route('**/video/order/ua-login.js*', r => r.fulfill({ status: 200, contentType: 'application/javascript', body: LOGIN_JS }));
  await p.route('**/api/auction/me', r => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ client: logged ? { name: 'Тест', limit_usd: 5000 } : null }) }));
  await p.route('**/api/auction/login', r => { const d = JSON.parse(r.request().postData()); logged = d.password === 'good';
    r.fulfill({ status: logged ? 200 : 401, contentType: 'application/json', body: JSON.stringify(logged ? { client: { name: 'Тест', limit_usd: 5000 } } : { error: 'login' }) }); });
  await p.goto(url, { waitUntil: 'domcontentloaded' }); await p.waitForTimeout(3500);
  console.log('old bar', await p.$('#kc-bar') !== null, 'client', await p.evaluate(() => window.uaAuctionClient));
  await p.click('.ua-sm-btn'); await p.waitForTimeout(400);
  await p.click('#ua-sm-drawer .ua-sm-login'); await p.waitForTimeout(500);
  console.log('drawer open', await p.evaluate(() => document.getElementById('ua-sm-drawer').open), 'login open', await p.evaluate(() => !!document.querySelector('dialog.ual[open]')));
  await p.fill('dialog.ual input[name=phone]', '+380 99 123 45 67'); await p.fill('dialog.ual input[name=password]', 'Ccx9ExampLe1');
  await p.screenshot({ path: 'shots/login_1.png' });
  await p.click('.ual-eye'); await p.waitForTimeout(200); await p.screenshot({ path: 'shots/login_2.png' });
  await p.click('.ual-go'); await p.waitForTimeout(700); await p.screenshot({ path: 'shots/login_3.png' });
  console.log('error text', await p.textContent('.ual-error'), 'type', await p.getAttribute('dialog.ual input[name=password]', 'type'));
  await p.fill('dialog.ual input[name=password]', 'good'); await p.click('.ual-go'); await p.waitForTimeout(800);
  console.log('after login: dialog open', await p.evaluate(() => !!document.querySelector('dialog.ual[open]')), 'client', JSON.stringify(await p.evaluate(() => window.uaAuctionClient)), 'url', p.url());
  console.log('errors', errors.join(' | ').slice(0, 400));
  await b.close();
})();
