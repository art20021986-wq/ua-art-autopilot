// Renders stepN.html -> stepN.png with «Картинка N» at the top and bottom (owner 07.12).
const {chromium}=require('playwright');
(async()=>{
 const n=process.argv[2];const b=await chromium.launch();
 const p=await b.newPage({viewport:{width:600,height:900},deviceScaleFactor:2});
 await p.goto('file://'+__dirname+'/step'+n+'.html');
 await p.evaluate(n=>{
  const m=document.querySelector('meta[name=caption]');const t=m?m.content:'';
  const mk=(top)=>{const d=document.createElement('div');d.textContent='Картинка '+n;
   d.style.cssText='font:800 22px -apple-system,Segoe UI,Roboto,Arial,sans-serif;color:#0B1524;background:#f2b544;border-radius:12px;padding:8px 18px;display:inline-block;margin:6px 0 16px;letter-spacing:.04em;white-space:nowrap;flex:none';if(top&&t){const w=document.createElement('div');w.style.cssText='display:flex;align-items:center;gap:16px;margin:6px 0 16px';d.style.margin='0';const c=document.createElement('div');c.textContent=t;const lt=(getComputedStyle(document.body).backgroundColor.match(/\d+/g)||[0]).slice(0,3).reduce((x,y)=>x+ +y,0)>600;c.style.cssText='font:700 19px -apple-system,Segoe UI,Roboto,Arial,sans-serif;color:'+(lt?'#5e1230':'#f2c867');w.append(d,c);return w}return d};
  const w=document.createElement('div');while(document.body.firstChild)w.appendChild(document.body.firstChild);
  document.body.append(mk(true),w);const f=mk(false);f.style.margin='16px 0 6px';document.body.append(f);
 },n);
 const w=await p.evaluate(()=>document.body.scrollWidth);
 await p.setViewportSize({width:w,height:900});
 await p.screenshot({path:__dirname+'/step'+n+'.png',fullPage:true});await b.close();
})();
