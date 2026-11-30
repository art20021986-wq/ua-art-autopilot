const {chromium, devices}=require('playwright');const fs=require('fs');const S=__dirname+'/';
(async()=>{const b=await chromium.launch();
for (const key of ['japan','usa']){
 const p=await (await b.newContext({...devices['iPhone 13'],deviceScaleFactor:2})).newPage();
 await p.route('**/video/index.html*',r=>r.fulfill({body:fs.readFileSync(S+'index_new.html'),contentType:'text/html; charset=utf-8'}));
 await p.goto('https://www.uaart.com.ua/video/index.html',{waitUntil:'load',timeout:90000});await p.waitForTimeout(4000);
 await p.click('#kt-tab-'+key);await p.waitForTimeout(800);
 const st=await p.evaluate(k=>({pressed:document.querySelector('.ua-cc [aria-pressed=true]').getAttribute('data-ua-country'),terms:[...document.querySelectorAll('[data-hb-terms]')].filter(n=>!n.hidden).map(n=>n.getAttribute('data-hb-terms'))}),key);
 console.log(key,JSON.stringify(st));
 await p.evaluate(()=>{for(let i=1;i<99999;i++)clearInterval(i);document.querySelectorAll('body *').forEach(e=>{if(getComputedStyle(e).position==='fixed')e.style.setProperty('display','none','important')});});
 const a=await p.evaluate(()=>{const z=document.querySelector('#ua-korea-ticker .kt-week').getBoundingClientRect();return {y:z.top+scrollY-10,h:z.height+20}});
 await p.screenshot({path:S+'sync-'+key+'-a.png',fullPage:true,clip:{x:0,y:a.y,width:390,height:a.h}});
 const c=await p.evaluate(()=>{const s=document.querySelector('#razdil-how').getBoundingClientRect();const e=document.querySelector('.ua-how .ua-cc-other:not([hidden]), .ua-how ol');const z=(e||document.querySelector('.ua-how')).getBoundingClientRect();return {y:s.top+scrollY-10,h:Math.min(z.bottom-s.top+20,900)}});
 await p.screenshot({path:S+'sync-'+key+'-b.png',fullPage:true,clip:{x:0,y:c.y,width:390,height:c.h}});}
await b.close();})();
