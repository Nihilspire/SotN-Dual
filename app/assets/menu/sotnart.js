/* sotnart.js - the menu's font, title logo and backdrop, made from the player's own Symphony of the Night disc, so none of the
   game's pictures ship with the app (Dual Playbook rule 2). Runs in the menu page; a test under Node gives it a reader of its own.

   Where they are (found 2026-12-16 with sotn-decomp's src/st/sel/title.c and src/pc/sim_pc.c, checked against VRAM in a title state):
   - BIN/F_GAME.BIN, 0x30000-0x31FFF: the game's 8x8 font, a 128x128 4-bit page, 16 glyphs a row from ' ' (0x20); rows 6+ kana,
     row 14 arrows and the circle, cross, square and triangle. Pixel value 0 is empty.
   - BIN/F_TITLE0.BIN (256 KB): the title's half of VRAM, x 512-1023 and y 0-255 in halfwords, in 8 KB blocks of 32 halfwords x 128
     rows. Block t sits at x = 512 + (t >> 2) * 64 + (t & 1) * 32, y = ((t >> 1) & 1) * 128.
       the backdrop: 8-bit, 4 sprites of 128 x 240 from x 512 + i*64, palette VRAM (512, 241); the game tints it r 3/4, g 7/8, b 3/4.
       the logo: 8-bit, 4 sprites of 128 x 0x88 from x 768 + i*64, drawn at y 0x18, palette VRAM (512, 240).
     The palettes are in the same file (rows 240 and 241 of blocks 2, 3, 6, 7 ...).
   - F_MAP.BIN (32 KB, in the disc's root): the castle map's blueprint, and F_GAME.BIN 0x41800: its 16 colours (sotnmap.js).
   ART.font, ART.logo, ART.back are PNG data URLs once made, ART.map and ART.mpal base64; kept in localStorage under KEY with the
   disc's name and size. VERSION 2 (0.2) added the map; VERSION 3 (0.3) the map's ornate frame: F_GAME.BIN block 29
     (0x3A000, 8 KB; its filigree corner at (65, 65), 32 x 32, the band and inner line repeating every 8) and the HUD palette
     0x173 (F_GAME.BIN 0x40e60, bronze), as ART.fblk and ART.fpal. */
(function(G){
'use strict';
var KEY = 'sotnart', VERSION = 3;
var ART = G.ART = { font:null, logo:null, back:null, map:null, mpal:null, fblk:null, fpal:null, busy:false, err:'', for:'' };
try { var c = JSON.parse(G.localStorage.getItem(KEY) || 'null');
  if (c && c.v === VERSION) { ART.font = c.font; ART.logo = c.logo; ART.back = c.back; ART.map = c.map; ART.mpal = c.mpal; ART.fblk = c.fblk; ART.fpal = c.fpal; ART.for = c.for; } } catch (e) {}
function b64(u){ var s = ''; for (var i = 0; i < u.length; i += 8192) s += String.fromCharCode.apply(null, u.subarray(i, i + 8192)); return G.btoa ? G.btoa(s) : Buffer.from(s, 'latin1').toString('base64'); }
ART.bytes = function(s){ var b = G.atob ? G.atob(s) : Buffer.from(s, 'base64').toString('latin1'), u = new Uint8Array(b.length); for (var i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; };

function u32(b, o){ return (b[o] | b[o+1] << 8 | b[o+2] << 16 | b[o+3] << 24) >>> 0; }
function ascii(b, o, n){ var s = ''; for (var i = 0; i < n; i++) s += String.fromCharCode(b[o+i]); return s; }

/* a file on the disc by its path ('BIN/F_GAME.BIN'), through RH.open's sector reader: {sector, size} or null */
async function find(d, path){
  var pvd = await d.sec(16), sector = u32(pvd, 158), size = u32(pvd, 166), parts = path.split('/');
  for (var k = 0; k < parts.length; k++) {
    var want = parts[k].toUpperCase(), hit = null;
    for (var s = 0; s < Math.ceil(size / 2048) && !hit; s++) {
      var b = await d.sec(sector + s), p = 0;
      while (p < 2048 && b[p]) {
        var n = ascii(b, p + 33, b[p + 32]).split(';')[0].toUpperCase();
        if (n === want) { hit = { sector:u32(b, p + 2), size:u32(b, p + 10) }; break; }
        p += b[p];
      }
    }
    if (!hit) return null;
    sector = hit.sector; size = hit.size;
  }
  return { sector:sector, size:size };
}
async function readFile(d, f, from, len){
  var out = new Uint8Array(len), first = Math.floor(from / 2048), last = Math.floor((from + len - 1) / 2048);
  for (var s = first; s <= last; s++) {
    var b = await d.sec(f.sector + s), o = s * 2048, a = Math.max(from, o), z = Math.min(from + len, o + 2048);
    out.set(b.subarray(a - o, z - o), a - from);
  }
  return out;
}
function canvas(w, h){ var c = G.document.createElement('canvas'); c.width = w; c.height = h; return c; }
function c15(v, t){ return [((v & 31) << 3) * t[0], (((v >> 5) & 31) << 3) * t[1], (((v >> 10) & 31) << 3) * t[2]]; }

/* the pictures from the two files' bytes (also used by the PC test) */
ART.make = function(font, title){
  /* font: white letters on clear, as the menu's T() wants (it colours them itself) */
  var fc = canvas(128, 128), fx = fc.getContext('2d'), fi = fx.createImageData(128, 128);
  for (var y = 0; y < 128; y++) for (var x = 0; x < 128; x++) {
    var v = font[y * 64 + (x >> 1)], p = x & 1 ? v >> 4 : v & 15, o = (y * 128 + x) * 4;
    if (p) { fi.data[o] = fi.data[o+1] = fi.data[o+2] = 255; fi.data[o+3] = 255; }
  }
  fx.putImageData(fi, 0, 0);
  /* the title's VRAM, 512 x 256 halfwords */
  var vr = new Uint16Array(512 * 256);
  for (var t = 0; t < 32; t++) {
    var bx = (t >> 2) * 64 + (t & 1) * 32, by = ((t >> 1) & 1) * 128;
    for (var r = 0; r < 128; r++) for (var h = 0; h < 32; h++) {
      var o2 = t * 8192 + r * 64 + h * 2;
      vr[(by + r) * 512 + bx + h] = title[o2] | title[o2 + 1] << 8;
    }
  }
  function tex8(lx, u, v){ var w = vr[v * 512 + lx + (u >> 1)]; return u & 1 ? w >> 8 : w & 255; }
  function pic(w, h, base, clutRow, tint, keep0){
    var c = canvas(w, h), x2 = c.getContext('2d'), im = x2.createImageData(w, h);
    for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
      var i = tex8(base + (x >> 7) * 64, x & 127, y), col = vr[clutRow * 512 + i], o = (y * w + x) * 4;
      if (!keep0 && (i === 0 || col === 0)) continue;   /* palette value 0 is see-through on the PlayStation */
      var rgb = c15(col, tint); im.data[o] = rgb[0]; im.data[o+1] = rgb[1]; im.data[o+2] = rgb[2]; im.data[o+3] = 255;
    }
    x2.putImageData(im, 0, 0); return c;
  }
  var back = pic(512, 240, 0, 241, [0.75, 0.875, 0.75], true);
  var logo = pic(512, 0x88, 256, 240, [1, 1, 1], false);
  /* the logo trimmed to what it draws */
  var lx = logo.getContext('2d').getImageData(0, 0, 512, 0x88).data, x0 = 512, x1 = 0, y0 = 0x88, y1 = 0;
  for (var yy = 0; yy < 0x88; yy++) for (var xx = 0; xx < 512; xx++) if (lx[(yy * 512 + xx) * 4 + 3]) {
    if (xx < x0) x0 = xx; if (xx > x1) x1 = xx; if (yy < y0) y0 = yy; if (yy > y1) y1 = yy; }
  var lt = canvas(Math.max(1, x1 - x0 + 1), Math.max(1, y1 - y0 + 1));
  lt.getContext('2d').drawImage(logo, -x0, -y0);
  return { font:fc.toDataURL(), logo:lt.toDataURL(), back:back.toDataURL() };
};

/* build(reader, size, name): reads the two files off the disc and keeps the pictures. Resolves true when made. */
ART.build = async function(reader, size, name){
  if (ART.busy) return false;
  ART.busy = true; ART.err = '';
  try {
    var d = await G.RH.open(reader, size);
    var fg = await find(d, 'BIN/F_GAME.BIN'), ft = await find(d, 'BIN/F_TITLE0.BIN');
    var fm = await find(d, 'F_MAP.BIN');
    if (!fg || !ft || !fm || fg.size < 0x41820 || ft.size < 0x40000 || fm.size < 0x8000) throw new Error('This disc has no Symphony of the Night title files.');
    var made = ART.make(await readFile(d, fg, 0x30000, 0x2000), await readFile(d, ft, 0, 0x40000));
    ART.font = made.font; ART.logo = made.logo; ART.back = made.back; ART.for = name + '|' + size;
    ART.map = b64(await readFile(d, fm, 0, 0x8000)); ART.mpal = b64(await readFile(d, fg, 0x41800, 32));
    ART.fblk = b64(await readFile(d, fg, 29 * 0x2000, 0x2000)); ART.fpal = b64(await readFile(d, fg, 0x40e60, 32));
    try { G.localStorage.setItem(KEY, JSON.stringify({ v:VERSION, font:ART.font, logo:ART.logo, back:ART.back, map:ART.map, mpal:ART.mpal, fblk:ART.fblk, fpal:ART.fpal, for:ART.for })); } catch (e) {}
    return true;
  } catch (e) { ART.err = String(e && e.message || e); return false; }
  finally { ART.busy = false; }
};
})(typeof window !== 'undefined' ? window : globalThis);
