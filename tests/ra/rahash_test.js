/* tests/ra/rahash_test.js: the menu page's RetroAchievements hash (app/assets/menu/rahash.js) on the PC.
   node tests/ra/rahash_test.js [disc files...]     (track 1's .bin, an .iso or a .chd; with none: MD5 and the messages only)
   Symphony of the Night (USA, SLUS-00067) has to give the hash below, whatever kind of file holds it. With RAHASH=<a PC tool round
   rcheevos' rc_hash_generate_from_file> the .cue beside a .bin is hashed by rcheevos too and has to agree. A .chd is hashed a second
   time with only the scripts the menu page loads, in its order and with no require(), as the app's WebView runs them, and one with
   Zstandard hunks must really have gone through zstd.js. Also: MD5's own test vectors, and what the page says of a .cue and of a file
   that is no disc. */
'use strict';
const fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process'), vm = require('vm');
const ASSETS = path.join(__dirname, '..', '..', 'app', 'assets', 'menu');
const ZSTD = require(path.join(ASSETS, 'zstd.js'));   // chd.js takes the global one: counted below
let zstdCalls = 0;
{ const z = ZSTD.decompress; ZSTD.decompress = (s, n) => { zstdCalls++; return z(s, n); }; }
const RH = require(path.join(ASSETS, 'rahash.js'));
const CHD = require(path.join(ASSETS, 'chd.js'));     // the one rahash.js reads a .chd with
const KNOWN = 'bf7e0e90d8e8d5738c7332bc6af666da';   // rcheevos 12.3's for track 1 with MD5 acbb3a2e4a8f865f363dc06df147afa2
let bad = 0;
const say = (ok, what) => { console.log((ok ? 'PASS ' : 'FAIL ') + what); if (!ok) bad++; };

function reader(file) {
  const fd = fs.openSync(file, 'r');
  return { size: fs.fstatSync(fd).size, read: async (off, len) => {
    const b = Buffer.alloc(len); const n = fs.readSync(fd, b, 0, len, off); return new Uint8Array(b.buffer, b.byteOffset, n); },
    close: () => fs.closeSync(fd) };
}

async function hashFile(file, rh) {
  const r = reader(file);
  try { return await rh.psx(r.read, r.size); } finally { r.close(); }
}

(async () => {
  // MD5 (RFC 1321's vectors), and in pieces as the hash feeds it
  const enc = s => new Uint8Array(Buffer.from(s, 'latin1'));
  const v = [['', 'd41d8cd98f00b204e9800998ecf8427e'], ['abc', '900150983cd24fb0d6963f7d28e17f72'],
    ['message digest', 'f96b697d7cb7938d525a2f31aaf161d0'],
    ['12345678901234567890123456789012345678901234567890123456789012345678901234567890', '57edf4a22be3c955ac49da2e2107b67a']];
  say(v.every(([s, h]) => RH.md5(enc(s)) === h), 'MD5 test vectors');
  const big = new Uint8Array(1 << 20); for (let i = 0; i < big.length; i++) big[i] = (i * 7 + (i >> 9)) & 255;
  const want = require('crypto').createHash('md5').update(Buffer.from(big)).digest('hex');
  say(RH.md5(big) === want, 'MD5 of 1 MB agrees with Node\'s');
  // the same bytes fed in pieces of every awkward size (the hash feeds a name, then 2048-byte sectors, then a part one)
  let pieced = true;
  for (const p of [1, 7, 63, 64, 65, 2047, 2048, 100000]) {
    const m = new RH.MD5();
    for (let o = 0; o < big.length; o += p) m.update(big.subarray(o, Math.min(big.length, o + p)));
    if (m.hex() !== want) { pieced = false; console.log('  pieces of ' + p + ' differ'); }
  }
  say(pieced, 'MD5 fed in pieces of 1 to 100000 bytes agrees');

  // the messages the page shows
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'rahash-'));
  const cue = path.join(tmp, 'x.cue'); fs.writeFileSync(cue, 'FILE "x.bin" BINARY\n  TRACK 01 MODE2/2352\n');
  const junk = path.join(tmp, 'x.bin'); fs.writeFileSync(junk, Buffer.alloc(150001, 7));
  const iso = path.join(tmp, 'blank.iso'); fs.writeFileSync(iso, Buffer.alloc(2048 * 64));
  for (const [f, re, what] of [[cue, /\.cue file/, 'a .cue file'], [junk, /not a disc image/, 'a file that isn\'t a disc'],
                               [iso, /boot file/, 'a blank .iso (no SYSTEM.CNF, no PSX.EXE)']]) {
    let e = ''; try { await hashFile(f, RH); } catch (x) { e = String(x.message); }
    say(re.test(e), 'message for ' + what + ': ' + e);
  }
  fs.rmSync(tmp, { recursive: true, force: true });

  // the discs
  const menu = path.join(ASSETS, 'index.html'), srcs = [];
  for (const m of fs.readFileSync(menu, 'utf8').matchAll(/<script src="([^"]+)"><\/script>/g))
    if (['zstd.js', 'chd.js', 'rahash.js'].includes(path.basename(m[1]))) srcs.push(path.resolve(ASSETS, m[1]));
  say(srcs.length === 3, 'the menu page loads ' + srcs.map(s => path.basename(s)).join(', '));
  for (const f of process.argv.slice(2)) {
    const t = Date.now(), z0 = zstdCalls; let h = '', codecs = '';
    if (/\.chd$/i.test(f)) {   // the codecs the file says it uses (opening it decodes no hunk)
      const r = reader(f);
      try { codecs = ' [' + (await CHD.open(r.read)).codecs.filter(Boolean).join(' ') + ']'; } catch (e) { codecs = ' [' + e.message + ']'; } finally { r.close(); }
    }
    try { h = await hashFile(f, RH); } catch (e) { h = 'ERR ' + e.message; }
    say(h === KNOWN, path.basename(f) + codecs + ': ' + h + ' (' + (Date.now() - t) + ' ms)');
    if (codecs) {
      if (/cdzs/.test(codecs)) say(zstdCalls > z0, '  ' + (zstdCalls - z0) + ' of its hunks went through Zstandard');
      const g = { console }; g.window = g; vm.createContext(g); let w = '';
      try { for (const s of srcs) vm.runInContext(fs.readFileSync(s, 'utf8'), g, { filename: s }); w = await hashFile(f, g.RH); } catch (e) { w = 'ERR ' + e.message; }
      say(w === KNOWN, '  with the menu page\'s scripts only: ' + w);
    }
    const tool = process.env.RAHASH, c = f.replace(/ \(Track 1\)\.bin$|\.(bin|iso)$/i, '.cue');
    if (tool && c !== f && fs.existsSync(c)) {
      const run = cp.spawnSync(tool, [c], { encoding: 'utf8' });
      const o = ((run.stdout || '').match(/\b[0-9a-f]{32}\b/) || [''])[0];   // its verbose lines go to stderr
      say(o === h, '  rcheevos\' C on ' + path.basename(c) + ' agrees: ' + o);
    }
  }
  console.log(bad ? bad + ' FAILED' : 'ALL PASS');
  process.exit(bad ? 1 : 0);
})();
