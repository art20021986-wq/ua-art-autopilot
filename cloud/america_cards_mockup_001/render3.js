const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ args:['--no-sandbox'] });
  const pg = await b.newPage({ viewport:{width:470,height:900}, deviceScaleFactor:2 });
  await pg.goto('file://'+process.cwd()+'/mockup_v3.html',{waitUntil:'networkidle'});
  await pg.waitForTimeout(300);
  await pg.screenshot({path:'kartinka-3.png',fullPage:true});
  await b.close(); console.log('done');
})();
