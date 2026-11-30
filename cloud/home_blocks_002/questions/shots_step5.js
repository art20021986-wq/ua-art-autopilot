const {chromium, devices}=require('playwright');const fs=require('fs');const S=__dirname+'/';
const OUT='/home/user/ua-art-autopilot/cloud/home_blocks_002/questions/';fs.mkdirSync(OUT,{recursive:true});
async function page(b,opts,idx){const ctx=await b.newContext(opts);const p=await ctx.newPage();
 if(idx){await p.route('**/video/index.html',r=>r.fulfill({body:fs.readFileSync(S+idx),contentType:'text/html; charset=utf-8'}));
 await p.route('**/video/home/own.html',r=>r.fulfill({body:fs.readFileSync(S+'root/video/home/own.html'),contentType:'text/html; charset=utf-8'}));}
 await p.goto('https://www.uaart.com.ua/video/index.html',{waitUntil:'networkidle',timeout:90000});
 for(let y=0;y<5000;y+=300){await p.evaluate(y=>scrollTo(0,y),y);await p.waitForTimeout(120);}
 await p.evaluate(()=>{document.querySelectorAll('img').forEach(i=>i.loading='eager');document.querySelectorAll('.kt-track').forEach(t=>t.scrollTo({left:0}))});
 await p.addStyleTag({content:'*{scroll-behavior:auto!important}'});
 await p.evaluate(()=>{for(let i=1;i<99999;i++)clearInterval(i);document.querySelectorAll('body *').forEach(e=>{if(getComputedStyle(e).position==='fixed')e.style.setProperty('display','none','important')});document.querySelectorAll('.kt-track').forEach(t=>t.scrollLeft=0)});
 await p.waitForTimeout(2500);return [ctx,p];}
async function shot(p,from,to,file,pad=10){const r=await p.evaluate(([a,b])=>{const A=document.querySelector(a).getBoundingClientRect(),B=document.querySelector(b).getBoundingClientRect();return {y:A.top+scrollY,h:B.bottom-A.top}},[from,to]);
 await p.screenshot({path:OUT+file,fullPage:true,clip:{x:0,y:Math.max(0,r.y-pad),width:p.viewportSize().width,height:r.h+2*pad}});}
(async()=>{const b=await chromium.launch();
 let [c,p]=await page(b,{viewport:{width:1280,height:900}},'index_new.html');
 await p.evaluate(()=>document.querySelector('#ua-own-strip').scrollIntoView());
 await p.waitForFunction(()=>{const i=document.querySelector('#ua-own-strip img');return i&&i.complete&&i.naturalWidth>0},null,{timeout:30000});
 await p.waitForTimeout(1500);
 await shot(p,'.hb-head.hb-ord','#ua-own-strip','q5-pc-sections.png');await c.close();
 await b.close();})();
