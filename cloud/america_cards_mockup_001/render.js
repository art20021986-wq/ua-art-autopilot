const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ args:['--no-sandbox'] });
  const pg = await b.newPage({ viewport:{width:470,height:900}, deviceScaleFactor:2 });
  for (const [f,out] of [['mockup_v1.html','kartinka-1.png'],['mockup_v2.html','kartinka-2.png']]){
    await pg.goto('file://'+process.cwd()+'/'+f,{waitUntil:'networkidle'});
    await pg.waitForTimeout(300);
    await pg.screenshot({path:out,fullPage:true});
    console.log(out,'done');
  }
  await b.close();
})();
