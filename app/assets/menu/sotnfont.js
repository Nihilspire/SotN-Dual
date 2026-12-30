/* sotnfont.js - the menu's text in Symphony of the Night's own 8x8 font (sotnart.js makes it from the player's disc).
   Same T(text, colour) as Xenogears Dual's xgfont.js, which it replaces. The game's sheet is 16 glyphs a row from ' ' (0x20), so a
   character's cell is its code - 0x20. Until a disc has been read the letters come from a plain font drawn here (no game art). */
var GL = {}, FONT = {}, fontReady = false;
(function(){ for (var c = 0x20; c < 0x7F; c++) { var i = c - 0x20; GL[String.fromCharCode(c)] = [i % 16, i >> 4]; }
  delete GL[' ']; })();   /* a space is a gap */
/* the game writes none of these signs and has kanji in their cells, so they are drawn here (0.29; until then the back button of some
   pages was one): 8 rows from the top, a number each, 128 the leftmost of its 8 pixels */
var SIGNS = {'*':[0,16,84,56,84,16,0,0], ';':[0,48,48,0,48,48,96,0], '<':[4,8,16,32,16,8,4,0], '>':[32,16,8,4,8,16,32,0], '@':[60,66,90,90,76,64,60,0],
  '\\':[0,64,32,16,8,4,2,0], '^':[24,36,66,0,0,0,0,0], '`':[32,16,8,0,0,0,0,0], '{':[12,16,16,32,16,16,12,0], '|':[16,16,16,16,16,16,16,0], '}':[48,8,8,4,8,8,48,0]};
function fontSigns(x){ x.fillStyle = '#fff'; Object.keys(SIGNS).forEach(function(s){ var g = GL[s], X = g[0] * 8, Y = g[1] * 8; x.clearRect(X, Y, 8, 8);
  SIGNS[s].forEach(function(r, k){ for (var b = 0; b < 8; b++) if (r & (128 >> b)) x.fillRect(X + b, Y + k, 1, 1); }); }); }
var COLORS = {w:null, y:'#ffd866', c:'#9fc8ff', r:'#ff6a5a', g:'#8a8aa8', n:'#9cf58a', o:'#e0a878', k:'#10183a'};   /* k: dark letters on a chosen (gold) choice */
/* the stand-in sheet: monospace letters in the same 16 x 6 cells */
function fontFallback(){
  var c = document.createElement('canvas'); c.width = 128; c.height = 128; var x = c.getContext('2d');
  /* drawn 4x up and shrunk, so the letters keep their shapes at 8 pixels */
  var big = document.createElement('canvas'); big.width = 512; big.height = 512; var b = big.getContext('2d');
  b.fillStyle = '#fff'; b.font = 'bold 30px sans-serif'; b.textBaseline = 'middle'; b.textAlign = 'center';
  for (var k = 0x21; k < 0x7F; k++) { var i = k - 0x20; b.fillText(String.fromCharCode(k), (i % 16) * 32 + 16, (i >> 4) * 32 + 17, 28); }
  x.imageSmoothingEnabled = true; x.drawImage(big, 0, 0, 128, 128);
  /* hard edges, as the game's would be */
  var d = x.getImageData(0, 0, 128, 128); for (var p = 3; p < d.data.length; p += 4) d.data[p] = d.data[p] > 90 ? 255 : 0;
  x.putImageData(d, 0, 0); return c.toDataURL();
}
/* (re)makes one coloured copy of the sheet per colour, as CSS backgrounds; called again when the disc's font arrives. Then the page's onFont, if it has one */
function fontBuild(src){
  var im = new Image(); im.onload = function(){
    var base = document.createElement('canvas'); base.width = 128; base.height = 128; base.getContext('2d').drawImage(im, 0, 0);
    if (window.ART && src === ART.font) fontSigns(base.getContext('2d'));   /* the stand-in has them all */
    Object.keys(COLORS).forEach(function(k){ var c = document.createElement('canvas'); c.width = 128; c.height = 128; var x = c.getContext('2d');
      x.drawImage(base, 0, 0);
      if (COLORS[k]) { x.globalCompositeOperation = 'multiply'; x.fillStyle = COLORS[k]; x.fillRect(0, 0, 128, 128);
        x.globalCompositeOperation = 'destination-in'; x.drawImage(base, 0, 0); }
      FONT[k] = c.toDataURL(); });
    var st = document.getElementById('fontcss') || document.head.appendChild(Object.assign(document.createElement('style'), {id:'fontcss'}));
    st.textContent = Object.keys(FONT).map(function(k){ return '.f' + k + ' .g{background-image:url(' + FONT[k] + ')}'; }).join('');
    fontReady = true; if (window.onFont) onFont();
  };
  im.src = src;
}
fontBuild((window.ART && ART.font) || fontFallback());
/* thousands commas for gold, EXP and prices */
function cm(n){ return n == null ? '-' : String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
/* text in the game's font: one span per letter, in colour col (see COLORS) */
function T(s, col){ s = String(s); var h = '<span class="t f' + (col || 'w') + '">';
  for (var i = 0; i < s.length; i++) { var g = GL[s[i]];
    h += g ? '<i class="g" style="background-position:-' + g[0] * 8 + 'rem -' + g[1] * 8 + 'rem"></i>' : '<i class="g" style="background:none"></i>'; }
  return h + '</span>'; }
