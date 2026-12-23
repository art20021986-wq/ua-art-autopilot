/* PHOTO-STRIP (LOT-CARD-LANDSCAPE-001, owner 2026-11-29: «all our cards the same»): on a phone or tablet every photo
   gallery of the site (.um-gallery: the auction lot cards of Korea, Japan, USA and our catalogue cards UA-xxxx) shows
   its photos as one vertical strip, full width, no black bars and no arrows; the thumbnail rail stays at the bottom and
   follows the strip both ways: scrolling the strip lights up its thumbnail and brings it into view, a tap on a thumbnail
   scrolls the strip to that photo. It only adds the strip to the page's own gallery: the gallery's code, counter,
   thumbnails and full-screen view stay as they are. Native scrolling, IntersectionObserver, no library.
   Computers keep the gallery as it is. One file for every page: <script src="/video/order/photo-strip.js" defer>. */
(function () {
  'use strict';
  if (!window.IntersectionObserver || !window.matchMedia || !window.MutationObserver) return;
  var PHONE = window.matchMedia('(max-width: 760px), (orientation: landscape) and (max-height: 500px), ' +
                                '(pointer: coarse) and (max-width: 1024px)');
  var CSS = '.ps-on .um-stage{display:none}' +
    '.ps-strip{display:flex;flex-direction:column;gap:4px}' +
    '.ps-strip img{display:block;width:100%;height:auto;aspect-ratio:4/3;object-fit:contain;' +
    'scroll-margin-top:calc(64px + env(safe-area-inset-top))}' +
    '.ps-on .um-view{overflow:clip}' +
    '.ps-on .um-thumbs{position:sticky;bottom:0;z-index:3;background:#0B1524}' +
    '.um-dialog .ps-strip{display:none}.ps-on .um-dialog .um-stage{display:grid}' +
    '@media (orientation:landscape) and (max-height:500px){' +
    '.ps-strip img{width:auto;max-width:100%;margin:0 auto;max-height:calc(100vh - 116px - env(safe-area-inset-top));' +
    'max-height:calc(100dvh - 116px - env(safe-area-inset-top))}' +
    '.ps-on .um-thumbs{padding:6px 8px}.ps-on .um-thumb{flex-basis:64px;height:46px}}';
  var built = [];

  function photos(root, rail) {
    // The catalogue gallery lists its photos (a medium size for the screen); a lot gallery shows them as thumbnails.
    var data = root.querySelector('script.um-data');
    if (data) {
      try {
        return JSON.parse(data.textContent).map(function (p) { return p.preview || p.src; });
      } catch (e) { /* the thumbnails below */ }
    }
    return Array.prototype.map.call(rail.querySelectorAll('.um-thumb img'), function (img) { return img.getAttribute('src'); });
  }

  function scroller(root) {
    var dialog = root.closest('dialog');
    return dialog && dialog.classList.contains('kl-dialog') ? dialog : null;  // a lot card scrolls itself; a page scrolls the window
  }

  function strip(root) {
    var view = root.querySelector('.um-view'), rail = root.querySelector('.um-thumbs');
    var counter = root.querySelector('.um-counter');
    if (!view || !rail || root.querySelector('.ps-strip')) return null;
    var box = document.createElement('div');
    box.className = 'ps-strip';
    view.insertBefore(box, rail);
    root.classList.add('ps-on');
    var images = [], current = -1;

    function mark(index) {
      if (index < 0 || index === current) return;
      current = index;
      var tabs = rail.querySelectorAll('.um-thumb');
      Array.prototype.forEach.call(tabs, function (tab, i) { tab.setAttribute('aria-selected', String(i === index)); });
      var tab = tabs[index];
      if (tab) rail.scrollTo({left: tab.offsetLeft - (rail.clientWidth - tab.offsetWidth) / 2, behavior: 'smooth'});
      if (counter) counter.textContent = counter.textContent.replace(/\d+(\s*\/)/, (index + 1) + '$1');
    }
    var seen = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) { if (entry.isIntersecting) mark(images.indexOf(entry.target)); });
    }, {root: scroller(root), rootMargin: '-30% 0px -69% 0px'});  // the photo at the upper third of the screen

    function add() {
      photos(root, rail).forEach(function (src, i) {
        if (images[i] || !src) return;
        var img = document.createElement('img');
        img.src = src;
        img.alt = '';
        img.decoding = 'async';
        img.loading = i < 2 ? 'eager' : 'lazy';
        img.draggable = false;
        // a photo keeps its place before it loads (4:3, then its own proportions): no jumps, the right counter
        img.addEventListener('load', function () {
          if (img.naturalWidth) img.style.aspectRatio = img.naturalWidth + ' / ' + img.naturalHeight;
        });
        box.appendChild(img);
        images[i] = img;
        seen.observe(img);
      });
    }
    add();
    var more = new MutationObserver(add);
    more.observe(rail, {childList: true});
    rail.addEventListener('click', function (event) {
      var tabs = Array.prototype.slice.call(rail.querySelectorAll('.um-thumb'));
      var tab = event.target.closest && event.target.closest('.um-thumb');
      var img = tab && images[tabs.indexOf(tab)];
      if (img) img.scrollIntoView({behavior: 'smooth', block: 'start'});
    });
    return {root: root, stop: function () {
      seen.disconnect(); more.disconnect();
      root.classList.remove('ps-on');
      if (box.parentNode) box.parentNode.removeChild(box);
    }};
  }

  function update() {
    var live = PHONE.matches ? Array.prototype.filter.call(document.querySelectorAll('.um-gallery'), function (root) {
      var dialog = root.closest('dialog');
      return !dialog || dialog.open;  // a closed lot card waits until it opens
    }) : [];
    built = built.filter(function (b) {
      if (live.indexOf(b.root) < 0 || !b.root.isConnected) { b.stop(); return false; }
      return true;
    });
    live.forEach(function (root) {
      if (!built.some(function (b) { return b.root === root; })) {
        var b = strip(root);
        if (b) built.push(b);
      }
    });
  }

  var style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);
  new MutationObserver(update).observe(document.body, {childList: true, subtree: true, attributes: true,
                                                       attributeFilter: ['open']});
  if (PHONE.addEventListener) PHONE.addEventListener('change', update);
  update();
}());
