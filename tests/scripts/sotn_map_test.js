// Checks app/assets/menu/sotnmap.js against the game: builds the map from F_MAP.BIN and a RAM dump, compares it with the
// map the game drew in VRAM (0x340, 0x100) in the same state. Files come from tests/scripts' map probe (~/sotn-work/look/map):
//   node tests/scripts/sotn_map_test.js [tag: play_<tag>.state and ram_<tag>.bin, default 1782 (inverted castle); 2666 is the castle]
const fs = require('fs'), os = require('os'), path = require('path');
const SM = require(path.join(__dirname, '../../app/assets/menu/sotnmap.js'));
const L = os.homedir() + '/sotn-work/look/map/';
const blue = fs.readFileSync(L + 'F_MAP.BIN'), TAG = process.argv[2] || '1782', ram = fs.readFileSync(L + 'ram_' + TAG + '.bin');
const st = fs.readFileSync(L + 'play_' + TAG + '.state'), VOFF = 0x299745;
const inv = !!(ram.readUInt32LE(SM.STAGE) & 0x20);
const mine = SM.build(blue, ram.subarray(SM.CASTLE_MAP, SM.CASTLE_MAP + 0x800), ram.subarray(SM.FLAGS, SM.FLAGS + 0x300), inv);
let diff = 0;
for (let y = 0; y < 256; y++) for (let x = 0; x < 64; x++) {
  const o = VOFF + (0x100 + y) * 2048 + (0x340 + x) * 2;
  if (st[o] !== mine[y * 128 + x * 2] || st[o + 1] !== mine[y * 128 + x * 2 + 1]) diff++;
}
console.log('inverted', inv, 'halfwords different', diff, 'of 16384', 'bounds', SM.bounds(ram.subarray(SM.CASTLE_MAP), inv));
process.exit(diff ? 1 : 0);
