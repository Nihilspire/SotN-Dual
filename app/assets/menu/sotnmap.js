/* sotnmap.js - the castle map as the game draws it, from its own parts: the blueprint off the player's disc
   (BIN/../F_MAP.BIN, 256 x 256, 4-bit, 64 x 64 rooms of 4 x 4 pixels; each room reads 5 x 5 so neighbours share walls), its
   palette (F_GAME.BIN 0x41800, which the game puts at VRAM row 252) and, live from RAM, what has been seen.
   The rules are sotn-decomp's dra/5087C.c: func_800F2120 (redraw all), func_800F1B08 (one room), repaintMapTilesOnCastleBlueprint
   (the Underground Caverns' ferryman routes) and RevealSecretPassageOnMap. Checked against the game's own VRAM in a state of the
   inverted castle on 2026-12-16: 0 pixels of 65536 off (tests/scripts/sotn_map_test.js).
   RAM (USA): g_CastleMap 0x8006BB74 (0x800: 2 bits a room, 0x55 bits seen, 0xAA bits from the bought map; the second 0x400 is the
   inverted castle), g_CastleFlags 0x8003BDEC (0x300), g_StageId 0x800974A0 (0x20: inverted), g_Tilemap.left/top 0x800730B0/B4,
   g_PlayerX/Y 0x800973F0/F4 (room = left + x >> 8, top + y >> 8), g_RoomCount 0x8003C760 (percent = rooms / 942 * 100),
   g_canRevealMap 0x8013AED0 (0 where the room he is in is on no map: the dream, Dracula's room; in the prologue, stage 0x1F, the game has no map),
   g_GameStep 0x80073060 (3 in play; anything else while an area loads: his place is the new one then, and the room still the old). */
(function(G){
'use strict';
var SM = G.SM = {
  CASTLE_MAP: 0x6BB74, FLAGS: 0x3BDEC, STAGE: 0x974A0, LEFT: 0x730B0, TOP: 0x730B4, PX: 0x973F0, PY: 0x973F4, ROOMS: 0x3C760, ONMAP: 0x13AED0, PROLOGUE: 0x1F, STEP: 0x73060
};
function get(b, x, y){ var v = b[y * 128 + (x >> 1)]; return x & 1 ? v >> 4 : v & 15; }
function put(b, x, y, c){ var i = y * 128 + (x >> 1); b[i] = x & 1 ? (b[i] & 0x0F) | (c << 4) : (b[i] & 0xF0) | c; }
var TOP = 1, LEFT = 2, BOTTOM = 3, RIGHT = 4;
/* x, y, wall, flag in the castle, flag in the inverted castle (D_800A2BC0) */
var SECRETS = [[12,34,LEFT,129,136],[12,34,BOTTOM,130,137],[32,40,RIGHT,80,88],[37,41,LEFT,81,89],[43,11,LEFT,161,169],
  [50,11,RIGHT,162,170],[11,41,LEFT,58,61],[21,22,BOTTOM,178,185],[20,21,TOP,179,184],[29,22,RIGHT,32,40],[19,19,TOP,33,41],
  [35,8,TOP,148,155],[39,39,BOTTOM,196,202],[36,27,LEFT,198,203],[32,26,BOTTOM,0,228]];
var CAVERNS = [[14,43,0],[16,43,1],[43,42,2],[44,42,2],[45,42,2],[48,42,2]];

/* build(blueprint 32768 bytes, castleMap 0x800, flags 0x300, inverted): the map picture as the game has it in VRAM, 4-bit,
   128 bytes a row (unrotated: the game turns it round on screen in the inverted castle) */
SM.build = function(blue, cmap, flags, inv){
  var bp = new Uint8Array(blue), out = new Uint8Array(128 * 256), tx, ty, x, y;
  CAVERNS.forEach(function(c){
    for (y = 0; y < 4; y++) for (x = 0; x < 5; x++) {
      var v = !inv ? 0 : c[2] === 1 && x === 0 ? 0 : c[2] !== 2 && x === 4 ? 0 : 1;
      put(bp, c[0] * 4 + x, c[1] * 4 + y, v); } });
  function room(tx, ty, bought){
    if (inv) { tx = 63 - tx; ty = 63 - ty; }
    for (var y = 0; y < 5; y++) for (var x = 0; x < 5; x++) {
      var X = tx * 4 + x, Y = ty * 4 + y; if (X > 255 || Y > 255) continue;
      var cur = get(out, X, Y), b = get(bp, X, Y);
      if (!bought) { if (cur === 0 || cur === 3 || cur === 13) put(out, X, Y, b === 0 ? 14 : b === 2 ? 1 : b); }
      else if (cur === 0) put(out, X, Y, b === 0 ? 13 : 3);
    }
  }
  function secret(tx, ty){
    if (inv) { tx = 63 - tx; ty = 63 - ty; }
    SECRETS.forEach(function(s){
      var f = inv ? s[4] : s[3];
      if (s[0] !== tx || s[1] !== ty || f === 0xFF || !flags[f]) return;
      var bx = s[0] * 4, by = s[1] * 4;
      if (s[2] === TOP) put(out, bx + 2, by, get(out, bx + 2, by + 1));
      if (s[2] === LEFT) put(out, bx, by + 2, get(out, bx + 1, by + 2));
      if (s[2] === BOTTOM) put(out, bx + 2, by + 4, get(out, bx + 2, by + 3));
      if (s[2] === RIGHT) put(out, bx + 4, by + 2, get(out, bx + 3, by + 2));
    });
  }
  for (ty = 0; ty < 64; ty++) for (tx = 0; tx < 64; tx++) {
    var sub = 3 << ((3 - (tx & 3)) * 2), v = cmap[(tx >> 2) + ty * 16 + (inv ? 0x400 : 0)];
    if (v & sub & 0x55) { room(tx, ty, false); secret(tx, ty); }
    else if (v & sub & 0xAA) room(tx, ty, true);
  }
  return out;
};
/* is this room seen, or shown by the bought map? hc: castleMap in hex */
SM.seen = function(hc, tx, ty, inv){ return !!(parseInt(hc.substr(((tx >> 2) + ty * 16 + (inv ? 0x400 : 0)) * 2, 2), 16) & (3 << ((3 - (tx & 3)) * 2))); };
/* the rooms seen (or shown by the bought map) in castle coordinates, for framing the whole-castle view: [x0, y0, x1, y1] or null */
SM.bounds = function(cmap, inv){
  var b = null;
  for (var ty = 0; ty < 64; ty++) for (var tx = 0; tx < 64; tx++) {
    if (!(cmap[(tx >> 2) + ty * 16 + (inv ? 0x400 : 0)] & (3 << ((3 - (tx & 3)) * 2)))) continue;
    if (!b) b = [tx, ty, tx, ty]; else { b[0] = Math.min(b[0], tx); b[1] = Math.min(b[1], ty); b[2] = Math.max(b[2], tx); b[3] = Math.max(b[3], ty); }
  }
  return b;
};
/* 16 PlayStation colours (32 bytes) to [r, g, b, a]; 0x0000 is see-through, as on the console */
SM.palette = function(p){
  var out = [];
  for (var i = 0; i < 16; i++) { var v = p[i * 2] | p[i * 2 + 1] << 8;
    out.push([(v & 31) << 3, ((v >> 5) & 31) << 3, ((v >> 10) & 31) << 3, v === 0 ? 0 : 255]); }
  return out;
};
/* The DS Castlevanias' colours for the same entries (0.33): the map of Portrait of Ruin and Order of Ecclesia, which have the same 16. 1 is a
   room, 14 its walls, 4 a save room, 5 a warp room, 3 a room known only from the bought map, 13 its walls. SM.build uses no others. */
SM.DS = { 1: 0xA04080, 3: 0x400040, 4: 0xF80000, 5: 0x0000F8, 13: 0xF8F8F8, 14: 0xF8F8F8 };
SM.dsPalette = function(pal){ return pal.map(function(c, i){ var v = SM.DS[i]; return v === undefined ? c : [v >> 16, v >> 8 & 255, v & 255, 255]; }); };
SM.get = get;
if (typeof module !== 'undefined') module.exports = SM;
})(typeof window !== 'undefined' ? window : globalThis);
