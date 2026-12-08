// Renders video slides (1920x1080 PNG) from slides.json and the approved stepN.html panels.
// Usage: node render.js <slides.json> <outdir>
const {chromium} = require('playwright');
const fs = require('fs'), path = require('path');
const [, , SJ, OUT] = process.argv;
const slides = JSON.parse(fs.readFileSync(SJ, 'utf8'));
const DIR = path.join(__dirname, '..');
// Optional brand theme (env THEME=carix): wine-and-gold look, panels recoloured, brand name replaced.
const CARIX = process.env.THEME === 'carix';
const RECOLOR = {'#0b1524': '#2a0a12', '#060d18': '#16040a', '#0e1621': '#22070e', '#13233a': '#3b0f1c', '#14233a': '#3b0f1c',
  '#14263c': '#3d101d', '#0f1d31': '#310c17', '#1c2f4a': '#4c1625', '#1c2a3e': '#451421', '#182533': '#3b0f1c',
  '#1f2c3a': '#4c1a24', '#22313f': '#4c1a24', '#2a3b55': '#6e3a2c', '#2b5278': '#7d1d33', '#7f91ab': '#c4a493',
  '#9fb0c8': '#d8c0a8', '#8ea3b8': '#c9ad98', '#6c7883': '#a6887a', '#5d6f88': '#9a7868', '#c7d3e4': '#f0e2cf',
  '#b9c5d4': '#e2d0bc', '#e8edf5': '#fbf3e6', '#3a2b55': '#5a2a36', '#2a1f3a': '#3a1420'};
const themed = (n) => {
  const src = path.join(DIR, `step${n}.html`);
  if (!CARIX) return src;
  const html = fs.readFileSync(src, 'utf8').replace(/#[0-9a-fA-F]{6}\b/g, c => RECOLOR[c.toLowerCase()] || c)
    .replace(/UA ART/g, 'Carix LLC');
  const f = path.join(OUT, `themed_step${n}.html`);
  fs.writeFileSync(f, html);
  return f;
};
const esc = s => String(s).replace(/ (%|\$|дня|дней|день)/g, '\u00a0$1').replace(/&/g, '&amp;').replace(/</g, '&lt;');

const CARIX_TOP = '<div class="frame"></div><div class="top cx">CARIX<small>LLC</small><em>GEORGIA</em></div>';
const CARIX_CSS = title => `
body{color:#f7ecdc;background:radial-gradient(1300px 800px at 82% 0%,#6a1428 0,#3d0a17 42%,#1a0309 100%)}
body:after{content:"";position:absolute;inset:0;pointer-events:none;background:radial-gradient(900px 500px at 0% 100%,rgba(212,175,55,.10),transparent 70%)}
.frame{position:absolute;inset:22px;border:1px solid rgba(212,175,55,.45);border-radius:6px;pointer-events:none}
.frame:after{content:"";position:absolute;inset:7px;border:1px solid rgba(212,175,55,.18);border-radius:3px}
.top.cx{left:70px;top:44px;font-family:"Liberation Serif",serif;font-size:34px;letter-spacing:.32em;font-weight:700;
 background:linear-gradient(180deg,#fbe7a1,#d4af37 55%,#a8801f);-webkit-background-clip:text;color:transparent}
.top.cx small{font-size:17px;letter-spacing:.3em;margin-left:10px}
.top.cx em{font-style:normal;font-family:Inter,sans-serif;font-size:14px;letter-spacing:.5em;margin-left:22px;color:#e8cf8a;-webkit-text-fill-color:#e8cf8a;opacity:.8}
h1{font-family:"Liberation Serif",serif;font-weight:700;letter-spacing:0;color:#fbf1e1;font-size:${title ? 100 : 70}px}
h1 b{background:linear-gradient(180deg,#fff0b8,#e2bb4f 50%,#b88a22);-webkit-background-clip:text;color:transparent;font-style:italic}
.chip{color:#3a0812;background:linear-gradient(90deg,#b88a22,#f3d47a,#c99b2e);border-radius:4px;letter-spacing:.06em;font-family:Inter,sans-serif}
.sub{color:#e3c99a;font-family:"Liberation Serif",serif;font-style:italic}
li{color:#f5e6d0;border-bottom:1px solid rgba(212,175,55,.22);font-family:Inter,sans-serif}
li:before{border-radius:0;transform:rotate(45deg);width:14px;height:14px;top:30px;background:linear-gradient(135deg,#fbe7a1,#c99b2e);box-shadow:0 0 0 5px rgba(212,175,55,.15)}
.pn,.crop{border-radius:18px;box-shadow:0 30px 90px rgba(0,0,0,.6),0 0 0 1px rgba(212,175,55,.55)}
.prog{background:rgba(212,175,55,.15);height:4px;bottom:40px;left:90px;right:90px}
.prog i{background:linear-gradient(90deg,#a8801f,#f3d47a,#d4af37)}
`;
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
${CARIX ? CARIX_CSS(title) : ''}</style></head><body class="${title ? 'title' : ''}">${CARIX ? CARIX_TOP : '<div class="top">UA ART<span>BETA</span></div>'}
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
