const {chromium, devices}=require('playwright');const fs=require('fs');const S=__dirname+'/';
const dev=process.argv[2]||'phone';
(async()=>{const b=await chromium.launch();
 const ctx=await b.newContext(dev==='phone'?{...devices['iPhone 13'],deviceScaleFactor:2}:{viewport:{width:1280,height:900}});const p=await ctx.newPage();
 await p.route('**/video/index.html',r=>r.fulfill({body:fs.readFileSync(S+'index_new.html'),contentType:'text/html; charset=utf-8'}));
 await p.route('**/video/home/own.html',r=>r.fulfill({body:fs.readFileSync(S+'root/video/home/own.html'),contentType:'text/html; charset=utf-8'}));
 await p.goto('https://www.uaart.com.ua/video/index.html',{waitUntil:'networkidle',timeout:90000});await p.waitForTimeout(1500);
 await p.addStyleTag({content:`
  #stages .section-heading{display:none!important}
  #stages .stage-list{display:flex!important;gap:10px;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none;padding:0 0 10px!important;grid-template-columns:none!important}
  #stages .stage-list::-webkit-scrollbar{display:none}
  #stages .stage-card{flex:0 0 88%!important;scroll-snap-align:start;margin:0!important;height:auto!important;min-height:150px!important}
  @media(min-width:900px){#stages .stage-card{flex:0 0 48%!important}}
  #stages{padding-top:14px!important;padding-bottom:14px!important;border-top:1px solid rgba(143,179,255,.55)!important;border-radius:22px!important}#ua-own-strip .korea-ticker{padding-bottom:8px!important}#ua-own-strip{min-height:0!important}#stages .outline-cta{margin-top:8px!important}
  .mk-chips{display:flex;gap:8px;overflow-x:auto;padding:12px 12px 4px;scrollbar-width:none}
  .mk-chips a{flex:0 0 auto;display:flex;align-items:center;gap:6px;padding:8px 12px;border-radius:999px;border:1px solid rgba(143,179,255,.45);background:#13233a;color:#e9eef6;text-decoration:none;font:700 14px/1.1 system-ui;white-space:nowrap}
  .mk-chips a b{color:#ffd200}
  #ua-own-strip .kt-flag{left:auto!important;right:14px!important;font-size:11px!important;padding:2px 8px 2px 6px!important}
  #ua-own-strip .kt-star{display:none!important}
  .mk-where{position:absolute;top:14px;left:14px;z-index:2;padding:6px 12px;border-radius:10px;font:800 15px/1.1 system-ui;color:#fff;box-shadow:0 2px 8px rgba(0,0,0,.4)}
  .mk-kiev{background:#1f9d55}.mk-georgia{background:#c0392b}.mk-sea{background:#1e6fd9}.mk-korea{background:#8e44ad}
 `});
 await p.evaluate(()=>{
  const st=[...document.querySelectorAll('#stages .stage-card')].map(a=>({href:a.getAttribute('href'),stage:a.dataset.stage,count:a.dataset.count}));
  const names={kiev:'📍 У Києві',georgia:'🇬🇪 У Грузії',sea:'⛴ На поромі',korea:'✅ Викуплені'};
  const chips=document.createElement('div');chips.className='mk-chips';
  chips.innerHTML=st.map(s=>`<a href="${s.href}">${names[s.stage]||s.stage} <b>${s.count}</b></a>`).join('');
  // our cars strip goes under the stage strip (inside the panel, before the button)
  const own=document.querySelector('#ua-own-strip');const list=document.querySelector('#stages .stage-list');list.after(own);own.style.margin='0 -12px';own.style.border='0';own.style.borderRadius='0';
  const where={'у Києві':['kiev','📍 У Києві'],'у Грузії':['georgia','🇬🇪 У Грузії'],'на поромі':['sea','⛴ На поромі'],'викуплено':['korea','✅ Викуплено']};
  document.querySelectorAll('#ua-own-strip .kt-own').forEach(c=>{const t=c.querySelector('.kt-star').textContent;const k=Object.keys(where).find(x=>t.includes(x));if(!k)return;
    const sp=document.createElement('span');sp.className='mk-where mk-'+where[k][0];sp.textContent=where[k][1];c.appendChild(sp);});
  for(let i=1;i<99999;i++)clearInterval(i);
  document.querySelectorAll('body *').forEach(e=>{if(getComputedStyle(e).position==='fixed')e.style.setProperty('display','none','important')});
 });
 await p.evaluate(()=>document.querySelector('#ua-own-strip').scrollIntoView());
 await p.waitForFunction(()=>{const i=document.querySelector('#ua-own-strip img');return i&&i.complete&&i.naturalWidth>0},null,{timeout:30000});
 await p.evaluate(()=>{const t=document.querySelector('#ua-own-strip .kt-track');t.style.scrollBehavior='auto';t.scrollLeft=0;});
 await p.waitForTimeout(2500);
 const r=await p.evaluate(()=>{const a=document.querySelector('.hb-head.hb-own').getBoundingClientRect(),z=document.querySelector('#stages').getBoundingClientRect();return {y:a.top+scrollY,h:z.bottom-a.top}});
 await p.screenshot({path:S+'m7-'+dev+'.png',fullPage:true,clip:{x:0,y:r.y-10,width:p.viewportSize().width,height:r.h+20}});
 await b.close();})();
