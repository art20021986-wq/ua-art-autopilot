const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ args:['--no-sandbox'] });
  const pg = await b.newPage({ viewport:{width:470,height:900}, deviceScaleFactor:2 });
  for (const [f,out] of [['mockup_usa.html','kartinka-usa.png'],['mockup_canada.html','kartinka-canada.png']]){
    await pg.goto('file://'+process.cwd()+'/'+f,{waitUntil:'networkidle'});
    await pg.waitForTimeout(250);
    await pg.screenshot({path:out,fullPage:true});
    console.log(out,'done');
  }
  await b.close();
})();
