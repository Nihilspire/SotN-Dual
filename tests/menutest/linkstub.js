// stand-in for MainActivity's XenoLink bridge on the Link page: RAM from a dump (?ram=<tag> -> ~/sotn-work/look/map/ram_<tag>.bin),
// served by serve.py. ?walk=1 moves Alucard one room right every 2 s, to see the map follow.
// 0.10: window.__ram(tag) swaps in another dump (play -> ending -> credits), window.__poke(addr, value) sets a u32, castSpell is a no-op.
(function(){
  // 0.31: the map screen's tour counts as seen, or it would lie over every other test's page; a "tour" in the address leaves its mark alone
  if (!/tour/.test(location.search)) localStorage.setItem('sotnlinktour', '1');
  var m = /ram=(\w+)/.exec(location.search); if (!m) return;
  var ram;
  function load(tag){
    var x = new XMLHttpRequest(); x.open('GET', '/ram/' + tag, false); x.overrideMimeType('text/plain; charset=x-user-defined'); x.send();
    var t = x.responseText, r = new Uint8Array(t.length); for (var i = 0; i < t.length; i++) r[i] = t.charCodeAt(i) & 255; ram = r;
  }
  load(m[1]);
  window.__ram = load;
  window.__poke = function(addr, v){ var o = addr & 0x1FFFFF; ram[o] = v & 255; ram[o+1] = v >> 8 & 255; ram[o+2] = v >> 16 & 255; ram[o+3] = v >>> 24; };
  if (/map=0/.test(location.search)) window.__poke(0x8013AED0, 0);   // 0.36: he is where the game has no map (the dream), from the page's first look on
  if (/walk=1/.test(location.search)) setInterval(function(){ var a = 0x730B0, v = ram[a] + 1; ram[a] = v & 255; }, 2000);
  function a(addr){ return addr & 0x1FFFFF; }
  window.XenoLink = {
    gameId: function(){ return 'SLUS00067'; }, running: function(){ return true; }, screenLook: function(){ return +(/look=(\d)/.exec(location.search) || [0, 0])[1]; },
    mapDs: function(){ return !/mapds=0/.test(location.search); },   // 0.33: &mapds=0 is MAP COLORS: ORIGINAL
    u32: function(addr){ var o = a(addr); return (ram[o] | ram[o+1] << 8 | ram[o+2] << 16) + ram[o+3] * 16777216; },
    u16: function(addr){ var o = a(addr); return ram[o] | ram[o+1] << 8; },
    readHex: function(addr, len){ var o = a(addr), s = ''; for (var i = 0; i < len; i++) s += (ram[o+i] < 16 ? '0' : '') + ram[o+i].toString(16); return s; },
    castSpell: function(id){ window.__cast = id; }
  };
  // 0.11: MainActivity.LinkNative's single-screen calls. &panel=1 is the THIS SCREEN layout; what the page reports is kept in __rail.
  window.__rail = { drawer: false, geom: null };
  window.Native = {
    panelOn: function(){ return /panel=1/.test(location.search); },
    railOn: function(){ return false; },
    railDrawer: function(open){ window.__rail.drawer = open; },
    panelFull: function(on){ window.__rail.full = on; },
    railGeom: function(pw, aw, ah){ window.__rail.geom = [pw, aw, ah]; }
  };
})();
