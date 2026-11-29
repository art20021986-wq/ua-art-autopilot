const {chromium, devices} = require('playwright');
const fs=require('fs');
const OWN=fs.existsSync(__dirname+'/own_strip.html')?fs.readFileSync(__dirname+'/own_strip.html','utf8'):'';
const OUT='/home/user/ua-art-autopilot/cloud/home_blocks_002/mockups/';
const HEADS = {
 auc:{n:'1', t:'Онлайн-аукціони', s:'Лоти Кореї, Японії та США на торгах щодня — обираєте авто, ми купуємо його для вас.'},
 ord:{n:'2', t:'', s:'Підберемо та привеземо авто з 8 країн під ключ.'},
 stk:{n:'3', t:'Наші авто в наявності та в дорозі', s:'Вже куплені нами — можна оглянути в Києві або забронювати в дорозі.'},
};
// common: section heads inserted before panels
const BASE = `
.hb-head{margin:72px 12px 14px;padding:0 4px}
.hb-head .n{display:inline-flex;width:30px;height:30px;border-radius:50%;align-items:center;justify-content:center;font:700 15px/1 system-ui;margin-right:10px;vertical-align:middle}
.hb-head h2,.hb-head h1.hb-h1{display:inline;letter-spacing:0;text-transform:none;font:800 25px/1.2 system-ui;color:#fff;vertical-align:middle;margin:0}
.hb-head p{margin:8px 0 0;font:15px/1.45 system-ui;color:#b9c6d8}
.hb-auc .n{background:#3ddc84;color:#06210f}.hb-ord .n{background:#e8c87d;color:#2a1a00}.hb-stk .n{background:#8fb3ff;color:#0a1a3a}
.hb-head.hb-auc{margin-top:22px}
.hero.ua-order-first::before,#stages::before,.hero.ua-order-first::after,#stages::after{display:none!important}
.ua-kr-auc,.hero.ua-order-first,#stages{margin-top:0!important}
@media(min-width:900px){.hb-head h1.hb-h1{font-size:34px}.hb-head{margin:110px 40px 18px}.hb-head.hb-auc{margin-top:30px}.hb-head h2{font-size:34px}.hb-head p{font-size:17px}}
`;
const VAR = {
 A: BASE+`
/* A: свой цвет у каждого раздела */
.ua-kr-auc{border-color:rgba(61,220,132,.55)!important;background:linear-gradient(160deg,#06281a,#081a24 55%)!important}
#ua-korea-ticker{border-color:rgba(61,220,132,.55)!important}
.hero.ua-order-first{border-color:rgba(232,200,125,.7)!important;background:linear-gradient(160deg,#2a1c05,#0f1828 60%)!important}
.ua-home-photo{border-color:rgba(232,200,125,.7)!important}
#stages{border-color:rgba(143,179,255,.55)!important;background:linear-gradient(160deg,#0e1f45,#0a1626 60%)!important}
.hb-head{border-left:4px solid;padding-left:14px}
.hb-auc{border-color:#3ddc84}.hb-ord{border-color:#e8c87d}.hb-stk{border-color:#8fb3ff}
`,
 A2: BASE+`
.ua-kr-auc{border-color:rgba(61,220,132,.55)!important;background:linear-gradient(160deg,#06281a,#081a24 55%)!important}
#ua-korea-ticker{border-color:rgba(61,220,132,.55)!important}
.hero.ua-order-first{border-color:rgba(232,200,125,.7)!important;border-bottom:1px solid rgba(232,200,125,.7)!important;border-radius:22px!important;box-shadow:0 18px 44px rgba(0,0,0,.34)!important;background:linear-gradient(160deg,#2a1c05,#0f1828 60%)!important}
.ua-home-photo{border:1px solid rgba(143,179,255,.55)!important;border-bottom:0!important;border-radius:22px 22px 0 0!important}
#stages{border-color:rgba(143,179,255,.55)!important;border-top:0!important;border-radius:0 0 22px 22px!important;background:linear-gradient(180deg,#0e1f45,#0a1626 60%)!important}
.hb-head{border-left:4px solid;padding-left:14px}
.hb-auc{border-color:#3ddc84}.hb-ord{border-color:#e8c87d}.hb-stk{border-color:#8fb3ff}
`,
 A3: BASE+`
.ua-own-strip{margin:0 12px;padding:14px 0 16px!important;border:1px solid rgba(143,179,255,.55);border-bottom:0;border-radius:22px 22px 0 0;background:#0e1f45!important;overflow:hidden}
.ua-own-strip .kt-own{background:#13233a}
@media(min-width:900px){.hero.ua-order-first{display:block!important}.hero.ua-order-first .ua-order-copy{max-width:none!important;width:auto!important}}
@media(min-width:900px){.ua-own-strip{margin:0 40px}}
.ua-kr-auc{border-color:rgba(61,220,132,.55)!important;background:linear-gradient(160deg,#06281a,#081a24 55%)!important}
#ua-korea-ticker{border-color:rgba(61,220,132,.55)!important}
.hero.ua-order-first{border-color:rgba(232,200,125,.7)!important;border-bottom:1px solid rgba(232,200,125,.7)!important;border-radius:22px!important;box-shadow:0 18px 44px rgba(0,0,0,.34)!important;background:linear-gradient(160deg,#2a1c05,#0f1828 60%)!important}
.ua-home-photo{border:1px solid rgba(143,179,255,.55)!important;border-bottom:0!important;border-radius:22px 22px 0 0!important}
#stages{border-color:rgba(143,179,255,.55)!important;border-top:0!important;border-radius:0 0 22px 22px!important;background:linear-gradient(180deg,#0e1f45,#0a1626 60%)!important}
.hb-head{border-left:4px solid;padding-left:14px}
.hb-auc{border-color:#3ddc84}.hb-ord{border-color:#e8c87d}.hb-stk{border-color:#8fb3ff}
`,
 P3: BASE+`
@media(min-width:900px){#ua-korea-ticker,#ua-korea-ticker *{min-height:0!important}#main-content #ua-korea-ticker:not(:empty){min-height:0!important}#ua-korea-ticker .kt-week{max-width:none!important;margin:0 56px 16px!important;padding:8px 14px!important;background:rgba(255,210,0,.06)!important;border:1px solid rgba(255,210,0,.35);color:#e9eef6!important;border-radius:12px;display:flex!important;flex-direction:row!important;align-items:center;gap:14px}#ua-korea-ticker .kt-week .kt-cty-h{display:none}#ua-korea-ticker .kt-week .kt-cty{flex:0 0 auto;gap:4px;margin:0}#ua-korea-ticker .kt-week .kt-cty button{padding:4px 10px;font-size:12px;min-height:0;background:transparent;color:#e9eef6;border:1px solid rgba(255,210,0,.35)}#ua-korea-ticker .kt-week .kt-cty button[aria-selected=true]{background:#ffd200;color:#0B1524}#ua-korea-ticker .kt-week>[role=tabpanel]:not([hidden]){flex:1;display:flex;align-items:center;gap:0;min-width:0}#ua-korea-ticker .kt-week .kt-time,#ua-korea-ticker .kt-week .kt-houses,#ua-korea-ticker .kt-week .kt-jp-only{display:none!important}#ua-korea-ticker .kt-week .kt-wd{display:flex;flex-direction:column;align-items:center;flex:1;border:0;border-left:1px solid rgba(255,255,255,.12);padding:0 6px;font-size:12px;font-weight:600;line-height:1.2;color:#c9d3e0}#ua-korea-ticker .kt-week .kt-wd .kt-num{text-align:center;font-size:11px}#ua-korea-ticker .kt-week .kt-wd .kt-num b{font-size:15px;color:#ffd200}#ua-korea-ticker .korea-ticker .kt-item img{width:380px!important;height:285px!important}#ua-korea-ticker .kt-body strong{font-size:20px}}

.ua-own-strip{margin:0 12px;padding:14px 0 16px!important;border:1px solid rgba(143,179,255,.55);border-bottom:0;border-radius:22px 22px 0 0;background:#0e1f45!important;overflow:hidden}
.ua-own-strip .kt-own{background:#13233a}
@media(min-width:900px){.hero.ua-order-first{display:block!important}.hero.ua-order-first .ua-order-copy{max-width:none!important;width:auto!important}}
@media(min-width:900px){.ua-own-strip{margin:0 40px}}
.ua-kr-auc{border-color:rgba(61,220,132,.55)!important;background:linear-gradient(160deg,#06281a,#081a24 55%)!important}
#ua-korea-ticker{border-color:rgba(61,220,132,.55)!important}
.hero.ua-order-first{border-color:rgba(232,200,125,.7)!important;border-bottom:1px solid rgba(232,200,125,.7)!important;border-radius:22px!important;box-shadow:0 18px 44px rgba(0,0,0,.34)!important;background:linear-gradient(160deg,#2a1c05,#0f1828 60%)!important}
.ua-home-photo{border:1px solid rgba(143,179,255,.55)!important;border-bottom:0!important;border-radius:22px 22px 0 0!important}
#stages{border-color:rgba(143,179,255,.55)!important;border-top:0!important;border-radius:0 0 22px 22px!important;background:linear-gradient(180deg,#0e1f45,#0a1626 60%)!important}
.hb-head{border-left:4px solid;padding-left:14px}
.hb-auc{border-color:#3ddc84}.hb-ord{border-color:#e8c87d}.hb-stk{border-color:#8fb3ff}
`,
 P1: BASE+`
@media(min-width:900px){#ua-korea-ticker .korea-ticker{display:grid;grid-template-columns:400px minmax(0,1fr);align-items:center;column-gap:8px;padding:18px 0 18px 24px}#ua-korea-ticker .korea-ticker>style{display:none}#ua-korea-ticker .kt-week{margin:0!important;width:auto;max-width:none;padding:12px 16px}#ua-korea-ticker .kt-week .kt-wd{padding:3px 0;font-size:14px}#ua-korea-ticker .kt-slide{min-width:0}}

.ua-own-strip{margin:0 12px;padding:14px 0 16px!important;border:1px solid rgba(143,179,255,.55);border-bottom:0;border-radius:22px 22px 0 0;background:#0e1f45!important;overflow:hidden}
.ua-own-strip .kt-own{background:#13233a}
@media(min-width:900px){.hero.ua-order-first{display:block!important}.hero.ua-order-first .ua-order-copy{max-width:none!important;width:auto!important}}
@media(min-width:900px){.ua-own-strip{margin:0 40px}}
.ua-kr-auc{border-color:rgba(61,220,132,.55)!important;background:linear-gradient(160deg,#06281a,#081a24 55%)!important}
#ua-korea-ticker{border-color:rgba(61,220,132,.55)!important}
.hero.ua-order-first{border-color:rgba(232,200,125,.7)!important;border-bottom:1px solid rgba(232,200,125,.7)!important;border-radius:22px!important;box-shadow:0 18px 44px rgba(0,0,0,.34)!important;background:linear-gradient(160deg,#2a1c05,#0f1828 60%)!important}
.ua-home-photo{border:1px solid rgba(143,179,255,.55)!important;border-bottom:0!important;border-radius:22px 22px 0 0!important}
#stages{border-color:rgba(143,179,255,.55)!important;border-top:0!important;border-radius:0 0 22px 22px!important;background:linear-gradient(180deg,#0e1f45,#0a1626 60%)!important}
.hb-head{border-left:4px solid;padding-left:14px}
.hb-auc{border-color:#3ddc84}.hb-ord{border-color:#e8c87d}.hb-stk{border-color:#8fb3ff}
`,
 P2: BASE+`
@media(min-width:900px){#ua-korea-ticker .kt-week{max-width:none!important;margin:0 56px 14px!important;padding:12px 16px}#ua-korea-ticker .kt-week>[role=tabpanel]:not([hidden]){display:grid;grid-template-columns:repeat(7,minmax(0,1fr));column-gap:10px}#ua-korea-ticker .kt-week .kt-time,#ua-korea-ticker .kt-week .kt-jp-only{grid-column:1/-1}#ua-korea-ticker .kt-week .kt-wd{display:flex;flex-direction:column;align-items:flex-start;gap:2px;border-top:0;border-left:1px solid rgba(11,21,36,.18);padding:2px 0 2px 10px}#ua-korea-ticker .kt-week .kt-wd .kt-num{justify-self:auto;text-align:left}#ua-korea-ticker .kt-week .kt-houses{flex-direction:column;align-items:flex-start;gap:3px;margin-top:4px}#ua-korea-ticker .kt-week .kt-houses>span{font-size:10.5px;padding:1px 6px;white-space:normal}#ua-korea-ticker .kt-cty{max-width:600px}}

.ua-own-strip{margin:0 12px;padding:14px 0 16px!important;border:1px solid rgba(143,179,255,.55);border-bottom:0;border-radius:22px 22px 0 0;background:#0e1f45!important;overflow:hidden}
.ua-own-strip .kt-own{background:#13233a}
@media(min-width:900px){.hero.ua-order-first{display:block!important}.hero.ua-order-first .ua-order-copy{max-width:none!important;width:auto!important}}
@media(min-width:900px){.ua-own-strip{margin:0 40px}}
.ua-kr-auc{border-color:rgba(61,220,132,.55)!important;background:linear-gradient(160deg,#06281a,#081a24 55%)!important}
#ua-korea-ticker{border-color:rgba(61,220,132,.55)!important}
.hero.ua-order-first{border-color:rgba(232,200,125,.7)!important;border-bottom:1px solid rgba(232,200,125,.7)!important;border-radius:22px!important;box-shadow:0 18px 44px rgba(0,0,0,.34)!important;background:linear-gradient(160deg,#2a1c05,#0f1828 60%)!important}
.ua-home-photo{border:1px solid rgba(143,179,255,.55)!important;border-bottom:0!important;border-radius:22px 22px 0 0!important}
#stages{border-color:rgba(143,179,255,.55)!important;border-top:0!important;border-radius:0 0 22px 22px!important;background:linear-gradient(180deg,#0e1f45,#0a1626 60%)!important}
.hb-head{border-left:4px solid;padding-left:14px}
.hb-auc{border-color:#3ddc84}.hb-ord{border-color:#e8c87d}.hb-stk{border-color:#8fb3ff}
`,
 B: BASE+`
/* B: переключатель вверху + заголовки */
.hb-tabs{position:sticky;top:0;z-index:50;display:flex;gap:6px;margin:12px 12px 0;padding:6px;border-radius:16px;background:rgba(6,15,27,.92);border:1px solid rgba(232,200,125,.35);backdrop-filter:blur(6px)}
.hb-tabs a{flex:1;text-align:center;padding:11px 4px;border-radius:11px;font:700 14px/1.15 system-ui;color:#d7e0ec;text-decoration:none}
.hb-tabs a.on{background:linear-gradient(90deg,#ffc83d,#ff9f1a);color:#1a1000}
.hb-head.hb-auc{margin-top:18px}
@media(min-width:900px){.hb-tabs{margin:16px 40px 0;max-width:640px}}
`,
 C: BASE+`
/* C: минимум — тот же вид, крупные заголовки и много воздуха */
.hb-head .n{display:none}
.hb-head{text-align:center;margin-top:84px}
.hb-head h2,.hb-head h1.hb-h1{display:block;font-size:26px}
.hb-head::before{content:"";display:block;width:64px;height:3px;margin:0 auto 18px;border-radius:2px;background:#e8c87d}
.hb-head.hb-auc::before{display:none}
`};
async function render(p, v){
  await p.addStyleTag({content:VAR[v]});
  await p.evaluate(([H,v,OWN])=>{
    const mk=(k,el)=>{const d=document.createElement('div');d.className='hb-head hb-'+k;d.innerHTML=`<span class="n">${H[k].n}</span><h2>${H[k].t}</h2><p>${H[k].s}</p>`;el.parentNode.insertBefore(d,el);return d;};
    const a=mk('auc',document.querySelector('.ua-kr-auc'));
    mk('ord',document.querySelector('.hero.ua-order-first'));
    mk('stk',document.querySelector('#stages'));
    // duplicates: auction kicker hidden, stages kicker hidden, order H1 moved into its head (text unchanged)
    document.querySelector('.ua-kr-auc .ey').style.display='none';
    document.querySelector('#stages .section-kicker').style.display='none';
    const h1=document.querySelector('.hero.ua-order-first h1'); const oh=document.querySelector('.hb-ord h2'); h1.className='hb-h1'; h1.textContent='Авто під замовлення'; h1.dataset.uk='Авто під замовлення'; h1.dataset.ru='Авто под заказ'; h1.dataset.ka='ავტომობილი შეკვეთით'; oh.replaceWith(h1);
    document.querySelectorAll('body *').forEach(e=>{if(getComputedStyle(e).position==='fixed'&&/менеджер/i.test(e.innerText||''))e.style.display='none'});
    if(v==='A3'||v==='P1'||v==='P2'||v==='P3'){const ph=document.querySelector('.ua-home-photo');const st=document.querySelector('#stages');const d=document.createElement('div');d.innerHTML=OWN;st.parentNode.insertBefore(d.firstChild,st);ph.remove();}
    if(v==='A2'){const ph=document.querySelector('.ua-home-photo');const st=document.querySelector('#stages');st.parentNode.insertBefore(ph,st);}
    if(v==='B'){const t=document.createElement('nav');t.className='hb-tabs';t.innerHTML='<a class="on">Аукціони</a><a>Під замовлення</a><a>В наявності</a>';a.parentNode.insertBefore(t,a);}
    document.querySelectorAll('.floating-chat,.mcf-chat').forEach(e=>e.style.display='none');
  },[HEADS,v,OWN]);
}
(async()=>{
 const b=await chromium.launch();
 const jobs=(process.argv[2]?JSON.parse(process.argv[2]):[['A','phone'],['B','phone'],['C','phone'],['A','pc']]);
 for(const [v,dev] of jobs){
  const ctx=await b.newContext(dev==='phone'?{...devices['iPhone 13'],deviceScaleFactor:2}:{viewport:{width:1280,height:900}});
  const p=await ctx.newPage();
  await p.goto('https://uaart.com.ua/',{waitUntil:'networkidle',timeout:90000});
  for(let y=0;y<4500;y+=400){await p.evaluate(y=>scrollTo(0,y),y);await p.waitForTimeout(120);}
  await p.evaluate(()=>scrollTo(0,0));
  await render(p,v); await p.waitForTimeout(1500); await p.evaluate(()=>{const s=document.querySelector('.ua-own-strip');if(s)s.scrollIntoView();document.querySelectorAll('body *').forEach(e=>{if(getComputedStyle(e).position==='fixed'&&/менеджер/i.test(e.innerText||''))e.style.display='none'});}); await p.waitForTimeout(2500); await p.evaluate(()=>scrollTo(0,0)); await p.evaluate(()=>document.querySelectorAll('body *').forEach(e=>{if(getComputedStyle(e).position==='fixed'&&/менеджер/i.test(e.innerText||''))e.style.display='none'}));
  const end=await p.evaluate(v=>{const s=document.querySelector(v[0]==='P'?'.hb-ord':'#stages');const r=s.getBoundingClientRect();return Math.round(r.top+scrollY+(v[0]==='P'?0:(innerWidth<900?700:620)));},v);
  await p.addStyleTag({content:'.mcf-chat,.floating-chat,[class*=mcf]{display:none!important}'});await p.evaluate(()=>document.querySelectorAll('body *').forEach(e=>{if(getComputedStyle(e).position==='fixed'&&/менеджер/i.test(e.innerText||''))e.style.setProperty('display','none','important')}));
  await p.screenshot({path:`${OUT}${v}-${dev}.png`,clip:{x:0,y:0,width:dev==='phone'?390:1280,height:end},fullPage:true});
  await ctx.close();
 }
 await b.close();
})();
