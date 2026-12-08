// Renders video slides (1920x1080 PNG) from slides.json and the approved stepN.html panels.
// Usage: node render.js <slides.json> <outdir>
const {chromium} = require('playwright');
const fs = require('fs'), path = require('path');
const [, , SJ, OUT] = process.argv;
const slides = JSON.parse(fs.readFileSync(SJ, 'utf8'));
const DIR = path.join(__dirname, '..');
// Optional brand theme (env THEME=carix, owner-approved picture 25): Saperavi wine + platinum, logo, panels recoloured.
const CARIX = process.env.THEME === 'carix';
const RECOLOR = {'#0b1524': '#2a0a12', '#060d18': '#16040a', '#0e1621': '#22070e', '#13233a': '#3b0f1c', '#14233a': '#3b0f1c',
  '#14263c': '#3d101d', '#0f1d31': '#310c17', '#1c2f4a': '#4c1625', '#1c2a3e': '#451421', '#182533': '#3b0f1c',
  '#1f2c3a': '#4c1a24', '#22313f': '#4c1a24', '#2a3b55': '#6a3a48', '#2b5278': '#7d1d3f', '#7f91ab': '#c3adb4',
  '#9fb0c8': '#d6c6cb', '#8ea3b8': '#c9b6bc', '#6c7883': '#a68c94', '#5d6f88': '#977a84', '#c7d3e4': '#efe6e8',
  '#b9c5d4': '#e2d6d9', '#e8edf5': '#f8f3ee', '#3a2b55': '#5a2a36', '#2a1f3a': '#3a1420',
  // gold accents -> platinum
  '#f2c867': '#e6e9ee', '#f2b544': '#c9ced6', '#c9a24a': '#9aa1ab', '#fcd34d': '#e6e9ee', '#ffd18c': '#eef0f3',
  '#ffc66b': '#dfe3e8', '#f2b45d': '#c9ced6'};
const themed = (n) => {
  const src = path.join(DIR, `step${n}.html`);
  if (!CARIX) return src;
  const html = fs.readFileSync(src, 'utf8').replace(/#[0-9a-fA-F]{6}\b/g, c => RECOLOR[c.toLowerCase()] || c)
    .replace(/rgba\(242,\s*181,\s*68,/g, 'rgba(216,220,226,').replace(/UA ART/g, 'CARIX');
  const f = path.join(OUT, `themed_step${n}.html`);
  fs.writeFileSync(f, html);
  return f;
};
const EMB = `<svg width="0" height="0" style="position:absolute"><defs>
 <linearGradient id="pt" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff"/><stop offset=".5" stop-color="#d8dce2"/><stop offset="1" stop-color="#8e95a0"/></linearGradient>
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
body{color:#f8f3ee;background:radial-gradient(1300px 800px at 82% 0%,#7a1a3e 0,#4a0d26 42%,#1a040b 100%)}
.frame{position:absolute;inset:22px;border:1px solid rgba(216,220,226,.38);border-radius:10px;pointer-events:none}
.frame:after{content:"";position:absolute;inset:7px;border:1px solid rgba(216,220,226,.13);border-radius:6px}
.top.cx{left:62px;top:36px;display:flex;align-items:center;gap:16px}
.wm{font-family:"Liberation Serif",serif;font-weight:700;letter-spacing:.34em;background:linear-gradient(180deg,#fff,#d8dce2 45%,#8e95a0);-webkit-background-clip:text;color:transparent}
.top.cx .wm{font-size:34px;padding:0;margin:0;border-radius:0;background:linear-gradient(180deg,#fff,#d8dce2 45%,#8e95a0);-webkit-background-clip:text;color:transparent}
.top.cx .beta{font:800 13px Inter,sans-serif;letter-spacing:.3em;color:#2b0716;background:linear-gradient(90deg,#9aa1ab,#f2f4f7,#b9bfc8);border-radius:5px;padding:4px 10px}
.wrap{top:120px}
.title .wrap{top:330px}
.logo-big{position:absolute;left:0;right:0;top:70px;text-align:center}
.logo-big .wm{font-size:60px;margin:6px 0 0 .34em}
.logo-big .tg{font:500 15px Inter,sans-serif;letter-spacing:.55em;color:#c9ced6;margin-top:6px}
.title .txt{text-align:center}
.title ul{display:inline-block;text-align:left}
h1{font-family:"Liberation Serif",serif;font-weight:700;letter-spacing:0;color:#f8f3ee;font-size:${title ? 82 : 68}px}
h1 b{background:linear-gradient(180deg,#fff,#d8dce2 50%,#9aa1ab);-webkit-background-clip:text;color:transparent;font-style:italic}
.chip{color:#2b0716;background:linear-gradient(90deg,#9aa1ab,#f2f4f7,#b9bfc8);border-radius:6px;letter-spacing:.06em;font-family:Inter,sans-serif}
.sub{color:#e2d6d9;font-family:"Liberation Serif",serif;font-style:italic}
li{color:#f3ebe6;border-bottom:1px solid rgba(216,220,226,.2);font-family:Inter,sans-serif;font-size:${title ? 32 : 33}px;padding-top:${title ? 10 : 14}px;padding-bottom:${title ? 10 : 14}px}
li:before{border-radius:0;transform:rotate(45deg);width:13px;height:13px;top:${title ? 24 : 28}px;background:linear-gradient(135deg,#fff,#9aa1ab);box-shadow:0 0 0 5px rgba(216,220,226,.12)}
.pn,.crop{border-radius:18px;box-shadow:0 30px 90px rgba(0,0,0,.6),0 0 0 1px rgba(216,220,226,.45)}
.prog{background:rgba(216,220,226,.14);height:4px;bottom:40px;left:90px;right:90px}
.prog i{background:linear-gradient(90deg,#8e95a0,#f2f4f7)}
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
        let sc = Math.min(H / sh.h, (s.img.length > 1 ? 520 : 700) / sh.w, 1.45);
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
