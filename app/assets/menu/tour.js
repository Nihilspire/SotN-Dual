/* tour.js - the card of both app tours (0.31, Dual Playbook 14): the launcher's (menu/index.html) and the map screen's (link/index.html).
   One step at a time: the part it is about in a gold frame, the rest dimmed, and a card in the game's menu window with the step's title,
   its number, its words and two buttons. The card never covers its frame: it goes in the bigger space above or below it, else beside it,
   with smaller words where they don't fit. The layer lies over the whole host and takes every tap, so only the two buttons answer.
   Each page has its own steps and says when they show. Letters: sotnfont.js's T(). 1rem = one game pixel. */
(function(){
  'use strict';
  var CSS = '#tour{position:absolute;inset:0;z-index:50;display:none;overflow:hidden;touch-action:none}'
    + '#tour.on,#tour.spent{display:block}'
    + '#tour .tdim{position:absolute;inset:0;background:rgba(0,0,0,.6)}'
    + '#tour .tfr{position:absolute;border:2px solid #ffd23c;box-shadow:0 0 0 9999px rgba(0,0,0,.6);pointer-events:none}'
    + '#tour .tcard{position:absolute;display:flex;flex-direction:column;gap:4rem;padding:5rem 8rem 6rem;border:2rem solid #a8acc8;outline:1rem solid #20204a;background:linear-gradient(#10106a,#000028)}'
    + '#tour .thd{display:flex;align-items:center;min-height:9rem;gap:8rem}'
    + '#tour .thd i.sp{flex:1}'
    + '#tour .twd{display:flex;flex-wrap:wrap;gap:2rem 8rem;align-items:flex-start}'
    + '#tour .tbtns{display:flex;justify-content:space-between;gap:6rem;margin-top:2rem}'
    + '#tour .tbn{display:flex;align-items:center;justify-content:center;min-width:max(44rem,48px);min-height:max(15rem,48px);padding:0 6rem;border:1rem solid #9ea2c4;background:#08083a;cursor:pointer}'
    + '#tour .tbn.go{border-color:#ffd866;background:#24247a}'
    + '#tour .tbn:active{background:#3a3aa0}';
  /* host: what the layer covers. back(), next(): what the two buttons do.
     show({title, words, i, n, part}): part is a rectangle on the screen (left, top, right, bottom) or null; i counts from 0.
     hide(). info(): the last card, for the tests: its frame, its box, the words' box, where it went, its buttons. */
  window.tourCard = function(host, back, next){
    var el = null, what = '', where = '', info = null, spent = 0;
    function make(){
      if (el) return;
      document.head.appendChild(document.createElement('style')).textContent = CSS;
      el = document.createElement('div'); el.id = 'tour'; host.appendChild(el);
      el.addEventListener('click', function(e){ e.stopPropagation(); var b = e.target.closest ? e.target.closest('.tbn') : null; if (b) (b.getAttribute('data-go') ? next : back)(); });
    }
    function say(s){ return String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;'); }   /* the letters are pictures: this is for a screen reader */
    function btn(label, go){ return '<span class="tbn' + (go ? ' go' : '') + '" role="button" aria-label="' + label + '"' + (go ? ' data-go="1"' : '') + '>' + T(label, go ? 'y' : 'w') + '</span>'; }
    function show(s){
      make(); clearTimeout(spent);
      if (el.className !== 'on') { el.className = 'on'; what = where = ''; }
      var W = el.clientWidth, H = el.clientHeight, o = el.getBoundingClientRect(), rem = parseFloat(document.documentElement.style.fontSize) || 1, fr = null, p = s.part;
      if (p) {   /* the part, no nearer than 4 px to the edge, or its gold line (2 px, 2 px off) would run off */
        var x0 = Math.round(Math.max(4, p.left - o.left)), y0 = Math.round(Math.max(4, p.top - o.top)), x1 = Math.round(Math.min(W - 4, p.right - o.left)), y1 = Math.round(Math.min(H - 4, p.bottom - o.top));
        if (x1 > x0 + 2 && y1 > y0 + 2) fr = [x0, y0, x1 - x0, y1 - y0];
      }
      /* built again only when the step or the screen changes, placed again only when the part moves: a button redrawn under a finger loses the tap */
      var a = [s.title, s.words, s.i, s.n, W, H, rem].join('|'), b = a + '|' + (fr || '');
      if (a !== what) {
        what = a;
        el.innerHTML = '<div class="tdim"></div><div class="tfr"></div><div class="tcard" role="dialog" aria-label="' + say(s.title + '. ' + s.words) + '"><div class="thd">' + T(s.title, 'y') + '<i class="sp"></i>' + T((s.i + 1) + '/' + s.n, 'g')
          + '</div><div class="twd">' + s.words.split(' ').map(function(w){ return T(w, 'w'); }).join('') + '</div><div class="tbtns">' + btn(s.i ? 'BACK' : 'SKIP', false) + btn(s.i === s.n - 1 ? 'DONE' : 'NEXT', true) + '</div></div>';
      }
      if (b !== where) { where = b; place(s, W, H, rem, fr); }
    }
    function place(s, W, H, rem, fr){
      var card = el.querySelector('.tcard'), wd = card.querySelector('.twd'), full = Math.min(W - 12 * rem, 300 * rem), G = 6, to = null, ch, cw, left, top, sp;
      function size(px, z){ card.style.width = Math.floor(px) + 'px'; wd.style.zoom = z === 1 ? '' : z; ch = card.offsetHeight; cw = card.offsetWidth; }
      function first(list, px, ok){ for (var i = 0; i < list.length; i++) { size(px, list[i]); var r = ok(); if (r) return r; } return null; }
      if (fr) {
        sp = [['above', 2, fr[1] - G], ['below', fr[1] + fr[3] + G, H - 2]].sort(function(a, b){ return (b[2] - b[1]) - (a[2] - a[1]); });
        to = first([1, .85, .72], full, function(){ return sp.filter(function(q){ return q[2] - q[1] >= ch; })[0]; });
        if (to) { top = (to[1] + to[2]) / 2 - ch / 2; left = Math.max(2, Math.min(W - 2 - cw, fr[0] + fr[2] / 2 - cw / 2)); }
        else {
          sp = [['right', fr[0] + fr[2] + G, W - 2], ['left', 2, fr[0] - G]].sort(function(a, b){ return (b[2] - b[1]) - (a[2] - a[1]); })[0];
          to = first([1, .85, .72], Math.min(full, sp[2] - sp[1]), function(){ return ch <= H - 4 && card.scrollWidth <= card.clientWidth ? sp : null; });
          if (to) { left = (to[1] + to[2]) / 2 - cw / 2; top = Math.max(2, Math.min(H - 2 - ch, fr[1] + fr[3] / 2 - ch / 2)); }
        }
      }
      if (!to) { fr = null; first([1, .85, .72], full, function(){ return ch <= H - 4; }); left = (W - cw) / 2; top = Math.max(2, (H - ch) / 2); }   /* no part, or no room beside it */
      el.querySelector('.tdim').style.display = fr ? 'none' : '';
      var f = el.querySelector('.tfr'); f.style.display = fr ? '' : 'none';   /* its shadow is the dim */
      if (fr) f.style.cssText = 'left:' + (fr[0] - 4) + 'px;top:' + (fr[1] - 4) + 'px;width:' + (fr[2] + 8) + 'px;height:' + (fr[3] + 8) + 'px;box-sizing:border-box';
      card.style.left = Math.round(left) + 'px'; card.style.top = Math.round(top) + 'px';
      var o = el.getBoundingClientRect(), box = function(e){ var r = e.getBoundingClientRect(); return [r.left - o.left, r.top - o.top, r.width, r.height]; };
      info = { title: s.title, words: s.words, i: s.i, n: s.n, frame: fr, card: box(card), wordsBox: box(wd), pos: to ? to[0] : 'middle', size: [W, H],
        buttons: [].map.call(card.querySelectorAll('.tbn'), function(b){ return [b.getAttribute('aria-label')].concat(box(b)); }) };
    }
    /* gone at once, but for a quarter of a second the empty layer still takes taps: the second tap of a double tap on DONE isn't for what was under it */
    function hide(){ if (!el || el.className !== 'on') return; el.innerHTML = ''; el.className = 'spent'; what = where = ''; info = null; spent = setTimeout(function(){ el.className = ''; }, 250); }
    return { show: show, hide: hide, info: function(){ return info; } };
  };
})();
