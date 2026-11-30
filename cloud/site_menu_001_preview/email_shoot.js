const { chromium, devices } = require('playwright'); const fs = require('fs');
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ ...devices['iPhone 13'], deviceScaleFactor: 2 });
  for (const [file, page, open] of [['before_katalog', 'katalog', 1], ['after_katalog', 'katalog', 1], ['before_info', 'info', 0], ['after_info', 'info', 0]]) {
    const p = await ctx.newPage(); const url = 'https://www.uaart.com.ua/video/' + page + '.html';
    await p.route(url, r => r.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: fs.readFileSync('email/out/' + file + '.html') }));
    await p.goto(url, { waitUntil: 'domcontentloaded' }); await p.waitForTimeout(3000);
    if (open) { await p.click('.ua-sm-btn'); await p.waitForTimeout(400); }
    await p.screenshot({ path: 'email/' + file + '.png' }); await p.close();
  }
  await b.close();
})();
