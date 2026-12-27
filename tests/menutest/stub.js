// stand-in for MainActivity's App bridge: one disc chosen, reads go to the test server
(function(){
  // 0.31: the launcher's tour counts as seen, or it would lie over every other test's page; a "tour" in the address leaves its mark alone
  if (!/tour/.test(location.search)) localStorage.setItem('sotnmenutour', '1');
  var withDisc = !/nodisc/.test(location.search);
  var size = withDisc ? +(function(){ var x = new XMLHttpRequest(); x.open('GET', '/discsize', false); x.send(); return x.responseText; })() : 0;
  function b64(s){ var o = ''; for (var i = 0; i < s.length; i += 8192) o += String.fromCharCode.apply(null, s.subarray(i, i + 8192)); return btoa(o); }
  window.__reads = 0;
  window.App = new Proxy({
    state: function(){ return JSON.stringify({ version:'0.1', storage:true, running:false, opts:{ link:true, showAtStart:true, resume:true, rewind:true, mapDs:true },
      discs: withDisc ? [{ name:'Castlevania - Symphony of the Night (USA).cue', ok:true, path:'/x.cue' }, {}] : [{}, {}], bootDisc:0, card:{}, binds:[{bit:0,name:'Cross',key:'A'},{bit:1,name:'Circle',key:'B'},{bit:2,name:'Square',key:'X'},{bit:3,name:'Triangle',key:'Y'},{bit:4,name:'L1',key:'L1'},{bit:5,name:'R1',key:'R1'},{bit:6,name:'L2',key:'L2'},{bit:7,name:'R2',key:'R2'},{bit:8,name:'L3',key:'L3'},{bit:9,name:'R3',key:'R3'},{bit:10,name:'Start',key:'START'},{bit:11,name:'Select',key:'SELECT'},{bit:12,name:'Up',key:'DPAD UP'},{bit:13,name:'Down',key:'DPAD DOWN'},{bit:14,name:'Left',key:'DPAD LEFT'},{bit:15,name:'Right',key:'DPAD RIGHT'}], hotkeys:[{i:0,name:'Quick save',key:''},{i:1,name:'Quick load',key:''},{i:2,name:'Fast forward',key:''},{i:3,name:'Link panel',key:''},{i:4,name:'Rewind',key:''}], combos:[{i:-1,name:'Combo key',key:'L3'},{i:0,name:'Save slot 1',key:'L3 & L1'},{i:1,name:'Load slot 1',key:'L3 & L2'},{i:2,name:'Fast forward',key:'L3 & R1'},{i:3,name:'Rewind',key:'L3 & X'},{i:4,spell:0,name:'Dark Metamorphosis',key:'L3 & Up'},{i:5,spell:1,name:'Summon Spirit',key:'L3 & Y'},{i:6,spell:2,name:'Hellfire',key:'L3 & Left'},{i:7,spell:3,name:'Tetra Spirit',key:'L3 & Down'},{i:8,spell:4,name:'Wolf Charge',key:'L3 & R2'},{i:9,spell:5,name:'Soul Steal',key:'L3 & Right'},{i:10,spell:6,name:'Wing Smash',key:'L3 & A'},{i:11,spell:7,name:'Sword Brothers',key:'L3 & B'}], bindWait:-1 }); },
    disc1Size: function(){ return size; },
    disc1Read: function(off, len){ window.__reads++;
      var x = new XMLHttpRequest(); x.open('GET', '/disc', false); x.overrideMimeType('text/plain; charset=x-user-defined');
      x.setRequestHeader('Range', 'bytes=' + off + '-' + (off + len - 1)); x.send();
      var t = x.responseText, u = new Uint8Array(t.length); for (var i = 0; i < t.length; i++) u[i] = t.charCodeAt(i) & 255; return b64(u); },
    licence: function(name){ var x = new XMLHttpRequest(); x.open('GET', '/licenses/' + name, false); x.send(); return x.status === 200 ? x.responseText : ''; },
    menuUp: function(){ return true; }
  }, { get: function(o, k){ return k in o ? o[k] : function(){ return ''; }; } });
})();
