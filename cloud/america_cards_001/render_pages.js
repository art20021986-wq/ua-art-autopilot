const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const b = await chromium.launch({ args:['--no-sandbox'] });
  const jobs = [
    ['https://www.uaart.com.ua/video/usa.html','out_usa.html','real_usa.png'],
    ['https://www.uaart.com.ua/video/canada.html','out_canada.html','real_canada.png'],
  ];
  for (const [url,file,out] of jobs){
    const pg = await b.newPage({ viewport:{width:390,height:900}, deviceScaleFactor:2 });
    const body = fs.readFileSync(file,'utf8');
    await pg.route('**/*', route => {
      const u = route.request().url();
      if (u === url || u === url+'#lots') return route.fulfill({status:200, contentType:'text/html; charset=utf-8', body});
      return route.continue();
    });
    try{
      await pg.goto(url,{waitUntil:'domcontentloaded',timeout:40000});
      await pg.waitForTimeout(3500);
      await pg.screenshot({path:out,fullPage:true});
      console.log(out, 'OK', await pg.evaluate(()=>document.body.scrollHeight));
    }catch(e){ console.log(out,'ERR',e.message); }
    await pg.close();
  }
  await b.close();
})();
