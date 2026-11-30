const {chromium, devices}=require('playwright');const fs=require('fs');const S=__dirname+'/';
const dev=process.argv[2]||'phone';
(async()=>{const b=await chromium.launch();
 const ctx=await b.newContext(dev==='phone'?{...devices['iPhone 13'],deviceScaleFactor:2}:{viewport:{width:1280,height:900}});const p=await ctx.newPage();
 await p.route('**/video/index.html',r=>r.fulfill({body:fs.readFileSync(S+'index_new.html'),contentType:'text/html; charset=utf-8'}));
 await p.route('**/video/korea/ticker.html',r=>r.fulfill({body:fs.readFileSync(S+'ticker_new.html'),contentType:'text/html; charset=utf-8'}));
 await p.route('**/video/home/own.html',r=>r.fulfill({body:fs.readFileSync(S+'root/video/home/own.html'),contentType:'text/html; charset=utf-8'}));
 await p.goto('https://www.uaart.com.ua/video/index.html',{waitUntil:'networkidle',timeout:90000});await p.waitForTimeout(1200);
 await p.addStyleTag({content:`
  .hb-fin{border-color:#b18cff}.hb-fin .hb-n{background:#b18cff;color:#1d0b3a}
  #kredyt-lizynh{margin:0 12px!important;padding:16px 12px!important;border:1px solid rgba(177,140,255,.6)!important;border-radius:22px!important;background:linear-gradient(160deg,#1d1238,#0f1828 60%)!important;box-shadow:0 18px 44px rgba(0,0,0,.34)}
  #kredyt-lizynh .section-kicker,#kredyt-lizynh #ua-fin-h{display:none!important}
  #kredyt-lizynh .ua-fin-grid{margin-top:0!important}
  @media(min-width:900px){#kredyt-lizynh{margin:0 40px!important;padding:24px 34px!important}}
  .hb-rev{border-color:#ffb020}.hb-rev .hb-n{background:#ffb020;color:#2a1a00}
  #vidguky{margin:0 12px!important;padding:16px 12px!important;border:1px solid rgba(255,176,32,.6)!important;border-radius:22px!important;background:linear-gradient(160deg,#2a1d05,#0f1828 60%)!important;box-shadow:0 18px 44px rgba(0,0,0,.34)}
  #vidguky>.section-kicker,#vidguky>h2{display:none!important}
  #vidguky .ua-reviews-lead{margin-top:0!important}
 `});
 await p.evaluate(()=>{const f=document.querySelector('#kredyt-lizynh');const d=document.createElement('div');d.className='hb-head hb-fin';
  d.innerHTML='<span class="hb-n">4</span><h2>Кредит і лізинг</h2><p>Купуйте авто в кредит або лізинг — на авто в дорозі та під замовлення.</p>';f.parentNode.insertBefore(d,f);
  const v=document.querySelector('#vidguky');const h=document.createElement('div');h.className='hb-head hb-rev';
  h.innerHTML='<span class="hb-n">6</span><h2>Відгуки та історія продажів</h2><p>Перевірте нас на AUTO.RIA — відгуки покупців і всі продані авто.</p>';v.parentNode.insertBefore(h,v);
  document.querySelectorAll('body *').forEach(e=>{if(getComputedStyle(e).position==='fixed')e.style.setProperty('display','none','important')});});
 await p.waitForTimeout(800);
 const r=await p.evaluate(()=>{const a=document.querySelector('.hb-head.hb-rev').getBoundingClientRect(),z=document.querySelector('#vidguky').getBoundingClientRect();return {y:a.top+scrollY-20,h:z.bottom-a.top+20}});
 await p.screenshot({path:S+'rev-'+dev+'.png',fullPage:true,clip:{x:0,y:r.y,width:p.viewportSize().width,height:r.h+20}});
 await b.close();})();
