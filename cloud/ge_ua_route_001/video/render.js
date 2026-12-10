// Renders video slides (1920x1080 PNG) from slides.json and the approved stepN.html panels.
// Usage: node render.js <slides.json> <outdir>
const {chromium} = require('playwright');
const fs = require('fs'), path = require('path');
const [, , SJ, OUT] = process.argv;
const slides = JSON.parse(fs.readFileSync(SJ, 'utf8'));
const DIR = path.join(__dirname, '..');
// Optional brand theme (env THEME=carix, owner-approved picture 25): Saperavi wine + platinum, logo, panels recoloured.
const CARIX = process.env.THEME === 'carix';
// Pictures shown in their own colours (owner 10.12: UA ART screens stay UA ART; Carix cabinet already light).
const NATIVE = new Set((process.env.NATIVE || '').split(',').filter(Boolean).map(Number));
// Light high-contrast recolour (owner 08.12: white letters read badly): dark text on pearl/white, wine accents, all >= 7:1.
const RECOLOR = {'#0b1524': '#ffffff', '#060d18': '#f5f0ea', '#0e1621': '#ffffff', '#13233a': '#f4ecee', '#14233a': '#f4ecee',
  '#14263c': '#f4ecee', '#0f1d31': '#faf6f7', '#1c2f4a': '#eadde1', '#1c2a3e': '#eadde1', '#182533': '#f4ecee',
  '#1f2c3a': '#d9c3ca', '#22313f': '#d9c3ca', '#2a3b55': '#8a5a68', '#2b5278': '#eadde1', '#7f91ab': '#4a2a34',
  '#9fb0c8': '#4a2a34', '#8ea3b8': '#4a2a34', '#6c7883': '#5a3a44', '#5d6f88': '#5a3a44', '#c7d3e4': '#2a0d18',
  '#b9c5d4': '#2a0d18', '#e8edf5': '#1f0610', '#3a2b55': '#d9c3ca', '#2a1f3a': '#eadde1',
  '#f2c867': '#5e1230', '#f2b544': '#5e1230', '#c9a24a': '#8a5a68', '#fcd34d': '#5e1230', '#ffd18c': '#5e1230',
  '#ffc66b': '#5e1230', '#f2b45d': '#5e1230', '#86efac': '#14532d', '#4ade80': '#15803d', '#fca5a5': '#7f1d1d', '#f87171': '#b91c1c', '#6ab3f3': '#1e3a8a'};
const themed = (n) => {
  const src = path.join(DIR, `step${n}.html`);
  if (!CARIX || NATIVE.has(n)) return src;
  const html = fs.readFileSync(src, 'utf8').replace(/#[0-9a-fA-F]{6}\b/g, c => RECOLOR[c.toLowerCase()] || c)
    .replace(/rgba\(242,\s*181,\s*68,/g, 'rgba(94,18,48,').replace(/#fff\b/gi, '#1f0610').replace(/UA ART/g, 'CARIX');
  const f = path.join(OUT, `themed_step${n}.html`);
  fs.writeFileSync(f, html);
  return f;
};
const EMB = `<svg width="0" height="0" style="position:absolute"><defs>
 <linearGradient id="pt" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8a1f47"/><stop offset="1" stop-color="#3a0818"/></linearGradient>
 <symbol id="emb" viewBox="0 0 120 120">
  <circle cx="60" cy="60" r="56" fill="none" stroke="url(#pt)" stroke-width="2.2"/>
  <circle cx="60" cy="60" r="49" fill="none" stroke="url(#pt)" stroke-width=".8" opacity=".7"/>
  <path d="M78 36 A27 27 0 1 0 78 80" fill="none" stroke="url(#pt)" stroke-width="9" stroke-linecap="round"/>
  <path d="M30 99 q7.5 -6 15 0 t15 0 t15 0 t15 0" fill="none" stroke="url(#pt)" stroke-width="2.4" stroke-linecap="round"/>
  <path d="M60 14 l3 6 -3 6 -3 -6z" fill="url(#pt)"/></symbol></defs></svg>`;
const CARIX_TOP = title => EMB + '<div class="frame"></div>' + (title
  ? '<div class="logo-big"><svg width="150" height="150"><use href="#emb"/></svg><div class="wm">CARIX</div><div class="tg">LLC · GEORGIA</div></div>'
  : '<div class="top cx"><svg width="58" height="58"><use href="#emb"/></svg><span class="wm">CARIX</span><span class="beta">BETA</span></div>');
const CARIX_CSS = title => `
body{color:#1f0610;background:#f7f2ec;font-family:Inter,Arial,sans-serif}
.frame{position:absolute;inset:22px;border:3px solid #5e1230;border-radius:10px;pointer-events:none}
.top.cx{left:62px;top:36px;display:flex;align-items:center;gap:16px}
.wm{font-family:"Liberation Serif",serif;font-weight:700;letter-spacing:.3em;color:#4a0d26}
.top.cx .wm{font-size:36px;padding:0;margin:0;border-radius:0;background:none;color:#4a0d26}
.top.cx .beta{font:800 16px Inter,sans-serif;letter-spacing:.2em;color:#5e1230;background:none;border:2px solid #5e1230;border-radius:6px;padding:3px 10px}
.wrap{top:120px;gap:44px}
.title .wrap{top:330px}
.logo-big{position:absolute;left:0;right:0;top:70px;text-align:center}
.logo-big .wm{font-size:60px;margin:6px 0 0 .3em}
.logo-big .tg{font:700 18px Inter,sans-serif;letter-spacing:.45em;color:#4a2a34;margin-top:8px}
.title .txt{text-align:center}
.title ul{display:inline-block;text-align:left}
h1{font-family:Inter,Arial,sans-serif;font-weight:800;letter-spacing:0;color:#1f0610;font-size:${title ? 80 : 66}px;line-height:1.15}
h1 b{color:#7a1638;font-style:normal;font-weight:800}
.chip{color:#5e1230;background:none;border:3px solid #5e1230;border-radius:8px;font:800 30px Inter,sans-serif;padding:6px 20px}
.sub{color:#3a1a24;font:600 34px Inter,sans-serif}
ul{margin-top:30px}
li{color:#1f0610;font-weight:600;border-bottom:2px solid #d9c3ca;font-size:${title ? 36 : 38}px;line-height:1.3;padding-top:${title ? 10 : 14}px;padding-bottom:${title ? 10 : 14}px;padding-left:46px}
li:before{border-radius:0;transform:rotate(45deg);width:15px;height:15px;top:${title ? 27 : 33}px;background:#7a1638;box-shadow:none}
.pn,.crop{border-radius:18px;box-shadow:0 0 0 3px #8a5a68,0 18px 40px rgba(74,13,38,.18)}
.prog{background:#e5d6da;height:6px;bottom:40px;left:90px;right:90px}
.prog i{background:#5e1230}
`;
const esc = s => String(s).replace(/ (%|\$|дня|дней|день)/g, '\u00a0$1').replace(/&/g, '&amp;').replace(/</g, '&lt;');

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({viewport: {width: 1800, height: 1000}, deviceScaleFactor: 2});
  const shots = {};
  for (const s of slides) for (const [n, i] of (s.img || [])) {
    const key = `${n}_${i}`;
    if (shots[key]) continue;
    await p.goto('file://' + themed(n));
    const el = (await p.$$('.ph'))[i];
    const f = path.join(OUT, `panel_${key}.png`);
    await el.screenshot({path: f});
    const bb = await el.boundingBox();
    shots[key] = {f, w: bb.width, h: bb.height};
  }
  const q = await b.newPage({viewport: {width: 1920, height: 1080}, deviceScaleFactor: 1});
  for (let k = 0; k < slides.length; k++) {
    const s = slides[k];
    const prog = `<div class="prog"><i style="width:${((k + 1) / slides.length * 100).toFixed(1)}%"></i></div>`;
    let left = '';
    if (s.img) {
      const H = 900;
      left = '<div class="imgs">' + s.img.map(([n, i, part]) => {
        const sh = shots[`${n}_${i}`];
        if (part) {
          const w = 620, h = sh.h * w / sh.w;
          return `<div class="crop" style="width:${w}px;height:${H}px"><img src="file://${sh.f}" style="width:${w}px;margin-top:${part === 'top' ? 0 : H - h}px"></div>`;
        }
        let sc = Math.min(H / sh.h, (s.img.length > 1 ? (CARIX ? 560 : 520) : (CARIX ? 800 : 700)) / sh.w, CARIX ? 1.9 : 1.45);
        return `<img class="pn" src="file://${sh.f}" style="width:${sh.w * sc}px">`;
      }).join('') + '</div>';
    }
    const bl = (s.bullets || []).map(x => `<li>${esc(x)}</li>`).join('');
    const right = `<div class="txt">${s.chip ? `<div class="chip">${esc(s.chip)}</div>` : ''}
      <h1>${esc(s.title)}<br><b>${esc(s.accent || '')}</b></h1>
      ${s.sub ? `<div class="sub">${esc(s.sub)}</div>` : ''}<ul>${bl}</ul></div>`;
    const title = s.kind === 'title';
    const html = `<!doctype html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0;padding:0}
body{width:1920px;height:1080px;overflow:hidden;font-family:-apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:#e8edf5;
 background:radial-gradient(1200px 700px at 85% 10%,#13233a 0,#0B1524 45%,#060d18 100%)}
.top{position:absolute;left:70px;top:38px;font-size:22px;letter-spacing:.18em;color:#c9a24a;font-weight:800}
.top span{color:#0B1524;background:linear-gradient(90deg,#c9a24a,#f2c867);border-radius:8px;padding:3px 12px;margin-left:14px;letter-spacing:.3em}
.wrap{position:absolute;left:70px;right:70px;top:110px;bottom:70px;display:flex;gap:56px;align-items:center}
.imgs{display:flex;gap:26px;align-items:flex-start;flex:none}
.pn{border-radius:26px;box-shadow:0 30px 80px rgba(0,0,0,.55),0 0 0 1px #2a3b55}
.crop{overflow:hidden;border-radius:26px;box-shadow:0 30px 80px rgba(0,0,0,.55),0 0 0 1px #2a3b55}
.crop img{display:block}
.txt{flex:1;min-width:0}
.chip{display:inline-block;font-size:26px;font-weight:800;color:#0B1524;background:linear-gradient(90deg,#c9a24a,#f2c867);border-radius:14px;padding:8px 22px;margin-bottom:28px}
h1{font-size:${title ? 92 : 64}px;line-height:1.12;font-weight:850;letter-spacing:-.01em}
h1 b{color:#f2b544}
.sub{font-size:36px;color:#9fb0c8;margin-top:26px}
ul{list-style:none;margin-top:38px}
li{font-size:${title ? 38 : 33}px;line-height:1.3;color:#dfe7f2;padding:14px 0 14px 48px;position:relative;border-bottom:1px solid rgba(42,59,85,.7)}
li:before{content:"";position:absolute;left:4px;top:28px;width:18px;height:18px;border-radius:50%;background:#f2b544;box-shadow:0 0 0 6px rgba(242,181,68,.18)}
.prog{position:absolute;left:70px;right:70px;bottom:34px;height:6px;border-radius:3px;background:#1c2f4a}
.prog i{display:block;height:100%;border-radius:3px;background:linear-gradient(90deg,#c9a24a,#f2c867)}
.title .wrap{justify-content:center}.title .txt{flex:none;max-width:1500px}
${CARIX ? CARIX_CSS(title) : ''}</style></head><body class="${title ? 'title' : ''}">${CARIX ? CARIX_TOP(title) : '<div class="top">UA ART<span>BETA</span></div>'}
<div class="wrap">${left}${right}</div>${prog}</body></html>`;
    const hf = path.join(OUT, `slide_${String(k).padStart(2, '0')}.html`);
    fs.writeFileSync(hf, html);
    await q.goto('file://' + hf);
    await q.waitForTimeout(150);
    await q.screenshot({path: hf.replace('.html', '.png')});
  }
  await b.close();
  console.log('slides', slides.length);
})();
