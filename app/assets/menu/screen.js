/* 0.21: Screen look on the pages (Dual Playbook 05): Off, LCD grid, CRT curved, CRT flat, the game's own look (GameFx.SCREEN) laid over
   the menu and the map screen. These pages are HTML, not one canvas a shader could redraw, so the pattern is two still pictures blended
   over them, one that only brightens (color-dodge: colour / (1 - s)) and one that only darkens (multiply), so each colour is multiplied
   and black stays black: the same stripes, lines and mask, as bright on the whole as without. CRT curved adds the shade and the round black corners, but the page itself isn't bent, so taps land where they look.
   screenLook(v, host): v 0..3; host is what it covers (the map's panel on one screen, else the page). */
(function(){
  var box = [], now = 0, at = null, was = '';
  /* the pattern's light at (px, py), device pixels: c 0 red, 1 green, 2 blue */
  function light(v, n, px, py, c){
    if (v === 1) {
      var fx = px / n % 1, fy = py / n, d = Math.abs(fx - [.1667, .5, .8333][c]); d = Math.min(d, 1 - d);
      return (.64 + .86 * Math.exp(-d * d * 17.4)) * (.62 + .38 * Math.min(1, Math.min(fx, 1 - fx) * 6)) * (.45 + .55 * Math.min(1, Math.min(fy, 1 - fy) * 6)) * 1.21;   /* 0.23: 1.30 was a twentieth too bright */
    }
    var p = py / n - .5, g = function(q){ return Math.exp(-q * q / .1764); };
    return (g(p) + g(p - 1) + g(p + 1)) * (.78 + (Math.floor(px / 2) === c ? .52 : 0)) * 1.42;
  }
  /* how much light goes through each device pixel of one tile, r g b, about 1 in all. n: device pixels to a page pixel (1rem) */
  function tile(v, n){
    var k = Math.max(0, Math.min(1, (n - 1.5) / 1.5)), w = v === 1 ? n : 6, a = [], x, y, c;
    for (y = 0; y < n; y++) for (x = 0; x < w; x++) for (c = 0; c < 3; c++) {
      var m = 0, i, j;   /* over the whole device pixel: a line thinner than one still darkens it */
      for (i = 0; i < 4; i++) for (j = 0; j < 4; j++) m += light(v, n, x + (i + .5) / 4, y + (j + .5) / 4, c) / 16;
      a.push(1 + (m - 1) * k);
    }
    return { w: w, h: n, m: a };
  }
  function draw(){
    var d = window.devicePixelRatio || 1, n = Math.max(1, Math.round(parseFloat(document.documentElement.style.fontSize) * d));
    var key = now + ' ' + n + ' ' + d; if (key === was && box[0] && box[0].parentNode === at) return; was = key;
    box.forEach(function(e){ e.remove(); }); box = [];
    if (!now) return;
    var t = tile(now, n);
    function layer(css){
      var e = document.createElement('div'); e.className = 'look'; e.setAttribute('aria-hidden', 'true');
      e.style.cssText = 'position:absolute;inset:0;pointer-events:none;overflow:hidden;z-index:90;' + css; at.appendChild(e); box.push(e); return e;
    }
    /* repeated until it is a whole number of CSS pixels (the Duo has 2.25 device pixels to one): a background's tile of a broken size drifts off the lines */
    function whole(px){ var best = 1, off = 9, k, e; for (k = 1; k <= 48; k++) { e = Math.abs(px * k / d - Math.round(px * k / d)); if (px * k / d >= 1 && e < off - 1e-4) { off = e; best = k; } } return best * px; }
    var tw = whole(t.w), th = whole(t.h);
    ['color-dodge', 'multiply'].forEach(function(mode, up){
      var c = document.createElement('canvas'), g, im, i, j, a; c.width = tw; c.height = th; g = c.getContext('2d'); im = g.createImageData(tw, th);
      for (i = 0; i < tw * th; i++) { for (j = 0; j < 3; j++) { a = Math.sqrt(t.m[((Math.floor(i / tw) % t.h) * t.w + i % tw % t.w) * 3 + j]); im.data[i * 4 + j] = Math.round(255 * (up ? Math.min(1, a) : Math.max(0, 1 - 1 / a))); } im.data[i * 4 + 3] = 255; }
      g.putImageData(im, 0, 0);
      layer('mix-blend-mode:' + mode + ';image-rendering:pixelated;background:url(' + c.toDataURL() + ') 0 0/' + Math.round(tw / d * 1000) / 1000 + 'px ' + Math.round(th / d * 1000) / 1000 + 'px');
    });
    if (now === 2) {   /* the shade towards the corners, and the corners themselves */
      var s = document.createElement('div');
      s.style.cssText = 'position:absolute;inset:0;border-radius:3.5% / 5%;box-shadow:0 0 0 100vmax #000;background:radial-gradient(farthest-corner,rgba(0,0,0,0) 60%,rgba(0,0,0,.14) 100%)';
      layer('').appendChild(s);
    }
  }
  window.screenLook = function(v, host){ now = v | 0; if (now < 0 || now > 3) now = 0; if (host) at = host; if (!at) at = document.body; draw(); };
  window.screenTile = tile;
  addEventListener('resize', function(){ setTimeout(draw, 0); });
})();