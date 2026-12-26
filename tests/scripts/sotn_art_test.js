// Node check of sotnart.js: reads the two files off the real .bin through RH.open + find, builds the pictures with a stub canvas,
// writes raw RGBA to ~/sotn-work/look/js_*.rgba (local only) and the file bytes' match against the extracted files.
const fs = require('fs'), os = require('os');
const M = require('path').join(__dirname, '../../app/assets/menu') + '/';
const L = os.homedir() + '/sotn-work/look/';
const out = {};
function canvas(){ const c = { width:0, height:0, img:null,
  getContext(){ return {
    createImageData(w, h){ return { width:w, height:h, data:new Uint8ClampedArray(w * h * 4) }; },
    putImageData(im){ c.img = im; },
    getImageData(){ return c.img; },
    drawImage(src, dx, dy){ // only the trim: copy src offset
      const w = c.width, h = c.height, d = new Uint8ClampedArray(w * h * 4);
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const sx = x - dx, sy = y - dy;
        if (sx < 0 || sy < 0 || sx >= src.width || sy >= src.height) continue;
        const so = (sy * src.width + sx) * 4, o = (y * w + x) * 4; for (let k = 0; k < 4; k++) d[o + k] = src.img.data[so + k]; }
      c.img = { width:w, height:h, data:d }; } }; },
  toDataURL(){ const n = 'c' + Object.keys(out).length; out[n] = c; return n; } }; return c; }
globalThis.document = { createElement: () => canvas() };
globalThis.localStorage = { getItem(){ return null; }, setItem(){} };
globalThis.window = globalThis;
require(M + 'rahash.js'); require(M + 'sotnart.js');
const bin = process.argv[2], fd = fs.openSync(bin, 'r'), size = fs.fstatSync(fd).size;
const reader = async (off, len) => { const b = Buffer.alloc(len); fs.readSync(fd, b, 0, len, off); return new Uint8Array(b); };
(async () => {
  const ok = await ART.build(reader, size, 'test');
  console.log('build', ok, ART.err);
  for (const k of ['font', 'logo', 'back']) { const c = out[ART[k]]; fs.writeFileSync(L + 'js_' + k + '.rgba', Buffer.from(c.img.data)); console.log(k, c.width, c.height); }
})();
