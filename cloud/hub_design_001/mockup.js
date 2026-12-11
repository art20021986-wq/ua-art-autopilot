(() => {
  const css = `
  .rd-sec{background:linear-gradient(180deg,#0f1d33,#0b1628);border:1px solid rgba(240,166,60,.35);border-radius:18px;padding:18px 16px;margin:22px 0}
  .rd-h{display:flex;align-items:center;gap:10px;margin:0 0 12px;font-size:22px;line-height:1.2}
  .rd-num{flex:none;width:30px;height:30px;border-radius:50%;background:#f0a63c;color:#07111e;font:700 16px/30px Arial;text-align:center}
  .rd-grid{list-style:none;padding:0;margin:0;display:grid;gap:10px}
  .rd-grid li{background:#132540;border-radius:12px;padding:12px 12px 12px 44px;position:relative;color:#dfe7f2}
  .rd-grid li:before{content:"✓";position:absolute;left:12px;top:10px;width:22px;height:22px;border-radius:50%;background:#2ecc71;color:#07111e;font:700 14px/22px Arial;text-align:center}
  .rd-strip{display:flex !important;flex-wrap:nowrap !important;overflow-x:auto;gap:12px;scroll-snap-type:x mandatory;padding-bottom:8px;grid-template-columns:none !important}
  .rd-strip>li{flex:0 0 78%;scroll-snap-align:start;margin:0 !important}
  .rd-hint{color:#9fb0c6;font-size:14px;margin:6px 0 0}
  .rd-steps{list-style:none;padding:0;margin:0;counter-reset:s}
  .rd-steps li{counter-increment:s;position:relative;padding:0 0 16px 46px;color:#dfe7f2}
  .rd-steps li:before{content:counter(s);position:absolute;left:0;top:0;width:32px;height:32px;border-radius:50%;background:#f0a63c;color:#07111e;font:700 16px/32px Arial;text-align:center}
  .rd-steps li:after{content:"";position:absolute;left:15px;top:34px;bottom:2px;width:2px;background:rgba(240,166,60,.4)}
  .rd-steps li:last-child:after{display:none}
  .rd-chips{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:1fr 1fr;gap:8px}
  .rd-chips li{background:#132540;border:1px solid rgba(46,204,113,.45);border-radius:12px;padding:10px;color:#dfe7f2;font-size:15px}
  .rd-chips li:before{content:"✓ ";color:#2ecc71;font-weight:700}
  .rd-faq h3{margin:0;background:#132540;border-radius:12px;padding:14px 40px 14px 14px;font-size:16px;position:relative;cursor:pointer}
  .rd-faq h3:after{content:"+";position:absolute;right:14px;top:10px;color:#f0a63c;font-size:22px}
  .rd-faq h3.open:after{content:"–"}
  .rd-faq p{margin:0 0 10px;padding:10px 14px;color:#c9d3e0}
  .rd-faq p.hide{display:none}
  .rd-faq h3+p,.rd-faq h3{margin-top:10px}
  `;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const main = document.querySelector('h1').parentElement;
  const h2s = [...main.querySelectorAll(':scope > h2')];
  h2s.forEach((h, i) => {
    const sec = document.createElement('section'); sec.className = 'rd-sec';
    h.before(sec);
    let n = h.nextSibling; sec.appendChild(h);
    while (n && !(n.nodeType === 1 && (n.tagName === 'H2' || n.classList.contains('rd-sec')))) { const nx = n.nextSibling; sec.appendChild(n); n = nx; }
    const num = document.createElement('span'); num.className = 'rd-num'; num.textContent = i + 1;
    h.classList.add('rd-h'); h.prepend(num);
    const t = h.textContent;
    if (/Почему выбирают/.test(t)) sec.querySelector('ul') && sec.querySelector('ul').classList.add('rd-grid');
    if (/Автомобили в каталоге/.test(t)) { const u = sec.querySelector('ul.cars'); u.classList.add('rd-strip'); const p = document.createElement('p'); p.className = 'rd-hint'; p.textContent = 'Листайте вправо → · 17 авто'; u.after(p); u.querySelectorAll('img').forEach(im => { im.loading = 'eager'; }); }
    if (/Как мы работаем/.test(t)) sec.querySelector('ol') && sec.querySelector('ol').classList.add('rd-steps');
    if (/Из чего складывается/.test(t)) sec.querySelector('ul') && sec.querySelector('ul').classList.add('rd-chips');
    if (/Частые вопросы/.test(t)) { sec.classList.add('rd-faq'); sec.querySelectorAll('h3').forEach((q, k) => { const a = q.nextElementSibling; if (k === 0) q.classList.add('open'); else if (a && a.tagName === 'P') a.classList.add('hide'); }); }
  });
})();
