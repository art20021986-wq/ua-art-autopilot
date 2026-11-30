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
  .hb-how{border-color:#4fd1c5}.hb-how .hb-n{background:#4fd1c5;color:#06201d}
  .ua-how{margin:0 12px!important;padding:16px 12px!important;border:1px solid rgba(79,209,197,.6)!important;border-radius:22px!important;background:linear-gradient(160deg,#08282a,#0f1828 60%)!important}
  .ua-how>.section-kicker,.ua-how>h2{display:none!important}
  .ua-how .ua-cc{display:none!important}
  .mk-flags{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:0 0 12px}
  .mk-flags a{display:flex;flex-direction:column;align-items:center;gap:4px;padding:8px 2px;border-radius:12px;border:1px solid rgba(79,209,197,.4);color:#e9eef6;font:600 13px/1.1 system-ui;text-decoration:none;background:#0f1b2d}
  .mk-flags a.on{border-color:#4fd1c5;background:#103c3a;box-shadow:0 0 0 1px #4fd1c5 inset}
  .mk-flags img{width:36px;height:24px;border-radius:3px;object-fit:cover}
  .mk-terms{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:0 0 14px}
  .mk-terms div{padding:10px;border-radius:12px;background:#13233a;border:1px solid rgba(255,255,255,.08)}
  .mk-terms small{display:block;color:#9fb0c4;font:600 12px/1.2 system-ui}
  .mk-terms b{display:block;margin-top:4px;color:#fff;font:800 17px/1.2 system-ui}
  .mk-terms b.y{color:#3ddc84}
  .mk-terms em{display:block;margin-top:4px;color:#ffd200;font:600 12px/1.3 system-ui;font-style:normal}
 `});
 await p.evaluate(()=>{const f=document.querySelector('#kredyt-lizynh');const d=document.createElement('div');d.className='hb-head hb-fin';
  d.innerHTML='<span class="hb-n">4</span><h2>Кредит і лізинг</h2><p>Купуйте авто в кредит або лізинг — на авто в дорозі та під замовлення.</p>';f.parentNode.insertBefore(d,f);
  const how=document.querySelector('.ua-how');const h=document.createElement('div');h.className='hb-head hb-how';
  h.innerHTML='<span class="hb-n">5</span><h2>5 кроків до вашого авто</h2><p>Оберіть країну — умови, ціна послуги та кроки саме для неї.</p>';how.parentNode.insertBefore(h,how);
  const names=[['korea','Корея'],['japan','Японія'],['usa','Америка'],['europe','Європа'],['china','Китай'],['canada','Канада'],['uae','ОАЕ'],['georgia','Грузія']];
  const fl=document.createElement('div');fl.className='mk-flags';fl.innerHTML=names.map((n,i)=>'<a class="'+(i==1?'on':'')+'"><img src="/video/order/flags/'+n[0]+'.svg" alt="">'+n[1]+'</a>').join('');
  const t=document.createElement('div');t.className='mk-terms';
  t.innerHTML='<div><small>📄 Договір</small><b class="y">Так</b></div><div><small>💼 Послуга супроводу</small><b>1 000 $</b><em>авто до 15 000 $; дорожче — +100 $ за кожні наступні 10 000 $</em></div><div><small>💳 Передоплата</small><b>1 000 $</b></div><div><small>⏱ Термін доставки</small><b>≈ 6 міс.</b><em>купівля → відправка 1 міс., пором 2 міс., Грузія 1 міс., до України 3 тиж.</em></div>';
  const cc=how.querySelector('.ua-cc');cc.after(fl);fl.after(t);
  document.querySelectorAll('body *').forEach(e=>{if(getComputedStyle(e).position==='fixed')e.style.setProperty('display','none','important')});});
 await p.waitForTimeout(800);
 const r=await p.evaluate(()=>{const a=document.querySelector('#kredyt-lizynh').getBoundingClientRect(),z=document.querySelector('.ua-how .ua-kr-step:nth-of-type(2)')||document.querySelector('.ua-how ol');const zz=z.getBoundingClientRect();return {y:a.bottom+scrollY,h:Math.min(zz.bottom-a.bottom, 1500)}});
 await p.screenshot({path:S+'howjp-'+dev+'.png',fullPage:true,clip:{x:0,y:r.y,width:p.viewportSize().width,height:r.h+20}});
 await b.close();})();
