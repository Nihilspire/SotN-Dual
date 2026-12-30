/* tests/disc_find/lengths.js (0.35, after Tomb Raider Dual's): the lengths DiscFinder knows the disc by (SECTORS: whole, and its first track alone) held against the disc itself. A .cue has to match
   to the sector, any other kind within NEAR (a .chd rounds every track up). The disc's ID is read as the menu page reads it. Only numbers are read.
   node tests/disc_find/lengths.js [disc ...] (.cue, .chd, .bin or .iso); with none, the .cue that tests/sotn_workarea.sh sets up in ~/sotn-work/disc. */
'use strict';
const fs = require('fs'), path = require('path'), os = require('os'), ROOT = path.join(__dirname, '..', '..');
const RH = require(path.join(ROOT, 'app', 'assets', 'menu', 'rahash.js')), src = fs.readFileSync(path.join(ROOT, 'app', 'src', 'com', 'jack', 'sotndual', 'DiscFinder.java'), 'utf8');
const SECTORS = /SECTORS = \{([^}]*)\}/.exec(src)[1].split(',').map(Number), NEAR = +/NEAR = (\d+)/.exec(src)[1], SERIAL = /SERIALS = \{ "([^"]*)"/.exec(src)[1];
const files = process.argv.length > 2 ? process.argv.slice(2) : [path.join(os.homedir(), 'sotn-work', 'disc', 'sotn.cue')];
/* a .cue: its first file, how long all of them are, and where the second track begins (its INDEX 00 where it has one) */
function cue(f){
  let first = null, total = 0, base = 0, track = 0, two = 0;
  for (const l of fs.readFileSync(f, 'utf8').split('\n')) {
    let m = /^\s*FILE\s+"([^"]+)"/.exec(l);
    if (m) { const p = path.join(path.dirname(f), m[1]); first = first || p; base = total; total += fs.statSync(p).size / 2352; continue; }
    if ((m = /^\s*TRACK\s+(\d+)/.exec(l))) { track = +m[1]; continue; }
    if (track === 2 && !two && (m = /^\s*INDEX\s+\d+\s+(\d+):(\d+):(\d+)/.exec(l))) two = base + (+m[1] * 60 + +m[2]) * 75 + +m[3];
  }
  return {first, total, one: two || total};
}
(async () => {
  let bad = 0, seen = 0;
  for (const f of files) {
    if (!fs.existsSync(f)) { console.log('skip ' + path.basename(f) + ' (not here)'); continue; }
    const c = /\.cue$/i.test(f) ? cue(f) : null, h = fs.openSync(c ? c.first : f, 'r'), size = fs.fstatSync(h).size;
    const read = async (off, len) => { const b = Buffer.alloc(len), n = fs.readSync(h, b, 0, len, off); return new Uint8Array(b.buffer, b.byteOffset, n); };
    const id = String(await RH.id(read, size)), long = c ? [c.total, c.one] : [(await RH.open(read, size)).count]; fs.closeSync(h);
    const ok = id.toLowerCase() === SERIAL && (c ? long.every((n, i) => n === SECTORS[i]) : SECTORS.some(s => Math.abs(s - long[0]) <= NEAR));
    console.log((ok ? 'PASS' : 'FAIL') + ' ' + path.basename(f) + ': ' + id + ', ' + (c ? long[0] + ' sectors, its first track ' + long[1] : long[0] + ' sectors') + ' (DiscFinder has ' + SECTORS + ')'); seen++; if (!ok) bad++;
  }
  console.log(bad ? bad + ' FAILED' : seen ? 'ALL PASS' : 'no disc here'); process.exit(bad || !seen ? 1 : 0);
})();
