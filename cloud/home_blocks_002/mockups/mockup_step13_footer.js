const {chromium, devices}=require('playwright');const S=__dirname+'/';
const dev=process.argv[2]||'phone';const mock=process.argv[3]!=='now';
(async()=>{const b=await chromium.launch();
 const ctx=await b.newContext(dev==='phone'?{...devices['iPhone 13'],deviceScaleFactor:2}:{viewport:{width:1280,height:900}});const p=await ctx.newPage();
 await p.goto('https://www.uaart.com.ua/video/index.html',{waitUntil:'load',timeout:90000});await p.waitForTimeout(3000);
 if(mock) await p.addStyleTag({content:`
  .site-footer{display:flex!important;flex-direction:column!important;align-items:center!important;gap:14px!important;margin:72px 12px 24px!important;padding:24px 16px!important;border:1px solid rgba(232,200,125,.55)!important;border-radius:22px!important;background:linear-gradient(160deg,#1f1706,#0b1524 60%)!important;text-align:center!important}
  .site-footer .signature{order:-2;display:flex;flex-direction:column;align-items:center;gap:8px;font-size:0!important;color:#fff}
  .site-footer .signature::before{content:"BA";display:flex;align-items:center;justify-content:center;width:64px;height:64px;border-radius:50%;border:2px solid #e8c87d;color:#e8c87d;font:800 24px/1 system-ui;letter-spacing:.04em}
  .site-footer .signature::after{content:"Created by Artem Borovinsky";font:700 18px/1.2 system-ui;color:#fff}
  .site-footer .ua-social{order:-1;display:grid!important;grid-template-columns:1fr 1fr;gap:10px;width:100%}
  .site-footer .ua-social a{display:flex!important;align-items:center;justify-content:center;gap:8px;width:auto!important;height:auto!important;padding:12px!important;border-radius:14px!important;background:#13233a!important;border:1px solid rgba(255,255,255,.12)!important;color:#fff!important;text-decoration:none;font:700 15px/1 system-ui}
  .site-footer .ua-social a::after{content:attr(title)}
  .site-footer .ua-social svg{width:22px!important;height:22px!important}
  .site-footer .footer-meta{display:flex;flex-direction:column;gap:4px;color:#9fb0c4;font-size:13px}
  @media(min-width:900px){.site-footer{margin:110px 40px 30px!important}.site-footer .ua-social{grid-template-columns:repeat(4,1fr);max-width:720px}}
 `});
 await p.evaluate(()=>document.querySelectorAll('img').forEach(i=>i.loading='eager'));await p.evaluate(()=>document.querySelector('.site-footer').scrollIntoView());await p.waitForTimeout(2000);
 await p.evaluate(()=>document.querySelectorAll('body *').forEach(e=>{if(getComputedStyle(e).position==='fixed')e.style.setProperty('display','none','important')}));
 const r=await p.evaluate(()=>{const z=document.querySelector('.site-footer').getBoundingClientRect();return {y:z.top+scrollY-40,h:z.height+80}});
 await p.screenshot({path:S+'foot-'+dev+(mock?'':'-now')+'.png',fullPage:true,clip:{x:0,y:r.y,width:p.viewportSize().width,height:r.h}});
 await b.close();})();
