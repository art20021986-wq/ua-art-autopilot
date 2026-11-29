/* LOT-CARD-LANDSCAPE-001 (owner 2026-11-29): on a phone or tablet the opened lot card shows its photos as one
   vertical strip, full width, no black bars; the thumbnail rail stays at the bottom and follows the strip both ways:
   scrolling the strip lights up its thumbnail and brings it into view, a tap on a thumbnail scrolls the strip to that photo.
   It only adds the strip to the page's own gallery (.kg-gallery in #kl-card): the gallery's code, counter, thumbnails and
   full-screen view stay as they are. Native scrolling, IntersectionObserver, no library. Computers keep the gallery. */
(function () {
  'use strict';
  var card = document.getElementById('kl-card');
  if (!card || !window.IntersectionObserver || !window.matchMedia) return;
  var PHONE = window.matchMedia('(max-width: 760px), (orientation: landscape) and (max-height: 500px), ' +
                                '(pointer: coarse) and (max-width: 1024px)');
  var built = null;

  function strip(root) {
    var view = root.querySelector('.um-view'), rail = root.querySelector('.um-thumbs');
    var counter = root.querySelector('.um-counter');
    if (!view || !rail || root.querySelector('.lc-strip')) return null;
    var box = document.createElement('div');
    box.className = 'lc-strip';
    view.insertBefore(box, rail);
    root.classList.add('lc-on');
    var images = [], current = -1;

    function mark(index) {
      if (index === current) return;
      current = index;
      var tabs = rail.querySelectorAll('.um-thumb');
      Array.prototype.forEach.call(tabs, function (tab, i) { tab.setAttribute('aria-selected', String(i === index)); });
      var tab = tabs[index];
      if (tab) rail.scrollTo({left: tab.offsetLeft - (rail.clientWidth - tab.offsetWidth) / 2, behavior: 'smooth'});
      if (counter) counter.textContent = counter.textContent.replace(/\d+(\s*\/)/, (index + 1) + '$1');
    }
    var seen = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) mark(images.indexOf(entry.target));
      });
    }, {root: card, rootMargin: '-30% 0px -69% 0px'});  // the photo at the upper third of the screen is the current one

    function add() {
      Array.prototype.forEach.call(rail.querySelectorAll('.um-thumb img'), function (thumb, i) {
        if (images[i]) return;
        var img = document.createElement('img');
        img.src = thumb.getAttribute('src');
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
      var tab = event.target.closest && event.target.closest('.um-thumb');
      var img = tab && images[Number(tab.dataset.index)];
      if (img) img.scrollIntoView({behavior: 'smooth', block: 'start'});
    });
    return {root: root, stop: function () { seen.disconnect(); more.disconnect(); }};
  }

  function update() {
    var root = card.open && PHONE.matches ? card.querySelector('.kg-gallery') : null;
    if (built && built.root !== root) { built.stop(); built = null; }
    if (root && !built) built = strip(root);
  }
  new MutationObserver(update).observe(card, {childList: true, subtree: true, attributes: true, attributeFilter: ['open']});
  update();
  if (PHONE.addEventListener) PHONE.addEventListener('change', function () {
    var root = card.querySelector('.kg-gallery.lc-on');
    if (root && !PHONE.matches) {  // a phone turned into a wide window: back to the gallery as it was
      root.classList.remove('lc-on');
      var box = root.querySelector('.lc-strip');
      if (box) box.remove();
      if (built) { built.stop(); built = null; }
    }
    update();
  });
}());
