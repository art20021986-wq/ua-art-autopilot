const {chromium, devices}=require('playwright');const fs=require('fs');const S=__dirname+'/';
(async()=>{const b=await chromium.launch();
 const ctx=await b.newContext({viewport:{width:1280,height:900}});const p=await ctx.newPage();
 await p.route('**/video/index.html',r=>r.fulfill({body:fs.readFileSync(S+'index_new.html'),contentType:'text/html; charset=utf-8'}));
 await p.route('**/video/home/own.html',r=>r.fulfill({body:fs.readFileSync(S+'root/video/home/own.html'),contentType:'text/html; charset=utf-8'}));
 await p.goto('https://www.uaart.com.ua/video/index.html',{waitUntil:'networkidle',timeout:90000});await p.waitForTimeout(1500);
 const today=await p.evaluate(()=>document.querySelector('.sh-today').innerText);console.log(today);
 await p.addStyleTag({content:`
  .ua-kr-auc .sh-today,.ua-kr-auc .sh-form{display:none!important}
  .ua-kr-auc{padding-bottom:6px!important}.ua-kr-auc .sh-sub{margin-bottom:0!important}#ua-korea-ticker .korea-ticker{padding-top:6px!important}
  .mk-now{display:block;flex:0 0 auto;margin:0;color:#3ddc84;font-weight:800;font-size:14px;line-height:1.2}
  #ua-korea-ticker .kt-week{flex-wrap:wrap!important;row-gap:8px!important}
  #ua-korea-ticker .kt-week>[role=tabpanel]:not([hidden]){flex:1 0 100%!important;border-top:1px solid rgba(255,255,255,.1);padding-top:6px}
  #ua-korea-ticker .kt-week .kt-cty{display:grid!important;grid-template-columns:repeat(4,110px);gap:6px}
  #ua-korea-ticker .kt-week .kt-cty button{display:flex;flex-direction:column;align-items:center;gap:2px;padding:6px 2px!important;line-height:1.15}
  #ua-korea-ticker .kt-week .kt-cty button b{font-size:15px;color:#ffd200}
  #ua-korea-ticker .kt-week .kt-cty button[aria-selected=true] b{color:#0B1524}
  .mk-find{display:block;margin:0 56px 14px;padding:14px;border-radius:14px;text-align:center;font-weight:800;font-size:18px;color:#1a1000;text-decoration:none;background:linear-gradient(90deg,#ffc83d,#ff9f1a)}
 `});
 await p.evaluate(t=>{
  const num=(re)=>{const m=t.match(re);return m?m[1].trim():'—'};
  const total=num(/торгах:\s*([\d\s ]+)/), kr=num(/Корея\s*—\s*([\d\s ]+)/), jp=num(/Японія\s*—\s*([\d\s ]+)/), us=num(/Америка\s*—\s*([\d\s ]+)/);
  const w=document.querySelector('#ua-korea-ticker .kt-week');
  const now=document.createElement('span');now.className='mk-now';now.textContent='● Зараз на торгах: '+total+' авто';w.prepend(now);
  const cty=w.querySelector('.kt-cty');const counts={'Корея':kr,'Америка':us,'Японія':jp};
  cty.querySelectorAll('button').forEach(bt=>{const name=bt.textContent.trim();const key=Object.keys(counts).find(k=>name.includes(k));bt.insertAdjacentHTML('afterbegin','<b>'+(counts[key]||'')+'</b>');});
  const all=document.createElement('button');all.type='button';all.innerHTML='<b>'+total+'</b><span>🌍 Усі країни</span>';cty.prepend(all);
  const a=document.createElement('a');a.className='mk-find';a.textContent='🔍 Знайти авто';a.href='#';w.after(a);
  for(let i=1;i<99999;i++)clearInterval(i);
  document.querySelectorAll('body *').forEach(e=>{if(getComputedStyle(e).position==='fixed')e.style.setProperty('display','none','important')});
  const t2=document.querySelector('#ua-korea-ticker .kt-track');t2.style.scrollBehavior='auto';t2.scrollLeft=0;
 },today);
 await p.waitForTimeout(2500);
 const r=await p.evaluate(()=>{const a=document.querySelector('.hb-head.hb-auc').getBoundingClientRect(),z=document.querySelector('#ua-korea-ticker').getBoundingClientRect();return {y:a.top+scrollY,h:z.bottom-a.top}});
 await p.screenshot({path:S+'m4-pc.png',fullPage:true,clip:{x:0,y:r.y-10,width:1280,height:r.h+20}});
 await b.close();})();
