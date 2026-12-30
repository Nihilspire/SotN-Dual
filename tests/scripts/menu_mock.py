"""A stand-in for Symphony of the Night Dual's app, for the menu page's tests (0.35, from Alundra Dual's menu_mock.py). state() is what MainActivity's App.state() reports, with
made-up values; MOCK is window.App: it answers state(), keeps what the page changes the way the app does and writes every other call down in __calls. Menu() opens the page with it.
Every drawn word gets its text in data-t, since the game's letters are pictures. iso() and raw() make up a PlayStation disc with any ID: nothing here is from a game. art()
reads the menu's letters, logo and backdrop off the player's own disc, for the tests of how it looks; that stays in memory. AUDIT holds a page to the playbook's layout rules."""
import json, os, socket, struct, subprocess, sys, time
ROOT = os.environ.get('SOTNROOT') or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
PAGE = 'file://' + ROOT.replace(' ', '%20') + '/app/assets/menu/index.html'
DISC = os.environ.get('SOTN_DISC') or os.path.expanduser('~/sotn-work/disc/Castlevania - Symphony of the Night (USA) (Track 1).bin')
# the screens the app is used on, in the page's own pixels: the Pocket Duo's top and bottom, the AYN Thor's two, the Konkr, 4:3, a phone on its side and upright, a very wide
# one and a square one
SIZES = {'duo-top': (832, 468, 1920 / 832), 'duo-bottom': (640, 480, 2), 'thor-top': (640, 360, 3), 'thor-bottom': (413, 360, 3), 'konkr': (640, 427, 1.5),
         '4x3': (1024, 768, 1), 'phone': (915, 412, 2.625), 'portrait': (412, 915, 2.625), 'wide': (1280, 400, 1.5), 'square': (720, 720, 2)}
PADS = (('Cross', 'A'), ('Circle', 'B'), ('Square', 'X'), ('Triangle', 'Y'), ('L1', 'L1'), ('R1', 'R1'), ('L2', 'L2'), ('R2', 'R2'), ('L3', 'L3'), ('R3', 'R3'),
        ('Start', 'START'), ('Select', 'SELECT'), ('Up', 'DPAD UP'), ('Down', 'DPAD DOWN'), ('Left', 'DPAD LEFT'), ('Right', 'DPAD RIGHT'))
GOOD, NAME = '/sdcard/ROMs/psx/Castlevania - Symphony of the Night (USA).chd', 'Castlevania - Symphony of the Night (USA).chd'
SPELLS = ('Dark Metamorphosis', 'Summon Spirit', 'Hellfire', 'Tetra Spirit', 'Wolf Charge', 'Soul Steal', 'Wing Smash', 'Sword Brothers')


def disc(path=GOOD, ok=True): return {'path': path, 'name': path.split('/')[-1], 'ok': ok, 'raKey': path + '|1|1' if ok else '', 'raHash': True}
NONE = [{'path': '', 'name': '', 'ok': False, 'raKey': '', 'raHash': False}] * 2


def state(**kw):
    s = {'version': '0.35', 'storage': True, 'allowIn': '', 'folder': '/storage/emulated/0/SotN', 'running': False, 'gameId': '', 'discs': [disc(), NONE[1]], 'bootDisc': 0, 'inserted': -1, 'discCount': 0,
         'bios': [], 'spanned': False, 'secondScreen': True, 'linkOnPhone': False, 'panel': False, 'customLink': False, 'fastForward': False, 'controller': True, 'analogOn': False, 'analogState': -1,
         'opts': {'showAtStart': True, 'stickDpad': True, 'smooth': True, 'integer': False, 'hires': False, 'wide': True, 'wideFramed': True, 'borders': 2, 'rewind': True, 'hleBios': False, 'link': True,
                  'swapScreens': False, 'muted': False, 'resume': True, 'maps3d': True, 'mapDs': True, 'fxLight': False, 'fxWater': False, 'fxShadow': False, 'fxAir': False, 'screen': 0, 'touchMode': 0, 'stickMode': 0, 'opacity': 55, 'padType': 0, 'layout': 0, 'stickThreshold': 40},
         'mods': [], 'binds': [{'bit': b, 'name': n, 'key': k} for b, (n, k) in enumerate(PADS)], 'hotkeys': [{'i': i, 'name': n, 'key': ''} for i, n in enumerate(('Quick save', 'Quick load', 'Fast forward', 'Link panel', 'Rewind'))],
         'combos': [{'i': i - 1, 'name': n, 'key': k} for i, (n, k) in enumerate((('Combo key', 'L3'), ('Save slot 1', 'L3 & L1'), ('Load slot 1', 'L3 & L2'), ('Fast forward', 'L3 & R1'), ('Rewind', 'L3 & X')))]
                   + [{'i': 4 + i, 'spell': i, 'name': n, 'key': k} for i, (n, k) in enumerate(zip(SPELLS, ('L3 & Up', 'L3 & Y', 'L3 & Left', 'L3 & Down', 'L3 & R2', 'L3 & Right', 'L3 & A', 'L3 & B')))],
         'bindWait': -1, 'bindMsg': '', 'card': {'exists': True, 'formatted': True, 'blocksUsed': 2, 'saves': ['Made-up save one', 'Made-up save two']}, 'bezel': 'off', 'bezels': [],
         'slots': [{'t': 0, 'img': ''}] * 4, 'room3d': {'ready': False}, 'crash': '',
         'ra': {'on': False, 'user': '', 'points': '0', 'state': 'out', 'saved': '', 'err': '', 'loading': False, 'noSet': False, 'noSetWhy': '', 'gameErr': '', 'reading': False, 'hashErr': ''}}
    s = json.loads(json.dumps(s))
    s['opts'].update(kw.pop('opts', {})); s.update(json.loads(json.dumps(kw)))
    return s


MOCK = """window.__S=%s;window.__calls=[];window.__files={};window.__dirs={};window.__cues={};
/* __picks: what the next calls of the file picker hand back, each a list of files ({name,path,uri,size,slot}), or null for one that's closed; with none left the device has no
   picker and the page's own list opens. __finds: what the search hands over at each asking. __cues: a track's .cue, as discAt gives it */
window.__picks=[];window.__pn=0;window.__finds=[];window.__fn=0;window.__room=5e9;window.__copy='';
window.__hand=function(files,more){window.__S.picked=Object.assign({n:++window.__pn,slot:0,files:files,copied:false,err:''},more||{});setTimeout(function(){refresh()},0)};
window.App=new Proxy({},{get:function(t,k){if(typeof k!=='string')return undefined;return function(){var a=[].slice.call(arguments),S=window.__S;
 if(k==='state')return JSON.stringify(S);if(k==='menuUp')return true;if(k==='raFont'||k==='borderArt'||k==='disc1Size')return 0;if(k==='raList')return 'null';
 if(k==='listDir')return JSON.stringify(window.__dirs[a[0]]||{path:a[0],parent:'',entries:[]});
 if(k==='discAt')return window.__cues[a[0]]?JSON.stringify(window.__cues[a[0]]):'';
 if(k==='copyRoom')return window.__room;if(k==='copyState')return window.__copy;
 if(k==='findTake'){if(a[0]!==window.__fn)return JSON.stringify({over:true,off:true});var r=window.__finds.shift()||{over:true,off:true};if(r.over)delete S.find;return JSON.stringify(r)}
 window.__calls.push([k].concat(a));
 if(k==='setBool'||k==='setInt')S.opts[a[0]]=a[1];
 else if(k==='pickFile'){if(!window.__picks.length)setTimeout(function(){pickOwn(a[0])},0);else{var q=window.__picks.shift();if(q)window.__hand(q)}}
 else if(k==='pickedTaken')delete S.picked;else if(k==='findStop')delete S.find;else if(k==='findDiscs'){S.find={n:++window.__fn,asked:true};setTimeout(function(){refresh()},0)}
 else if(k==='setDisc')S.discs[a[0]]={path:a[1],name:a[1].split('/').pop(),ok:!!a[1],raKey:a[1],raHash:true};
 else if(k==='importBios')return true;
 else if(k==='pickSize'){var f=window.__files[a[0]];return f?f.length:0}
 else if(k==='pickRead'){var g=window.__files[a[0]];if(!g)return 'ERR:made-up read error';var u=g.subarray(a[1],a[1]+a[2]),s='';for(var i=0;i<u.length;i+=8192)s+=String.fromCharCode.apply(null,u.subarray(i,i+8192));return btoa(s)}
 return ''}}});"""
WORDS = """window.__T0=T;T=function(s,c){const h=__T0(s,c),t=String(s).replace(/&/g,'&amp;').replace(/"/g,'&quot;');return h.replace('<span class="t',()=>'<span data-t="'+t+'" class="t')};refresh()"""


class Menu:
    """the menu page open with a state; errs collects the page's errors; art: art()'s, for the game's own letters; tour: the launcher's tour hasn't been seen yet"""
    def __init__(s, b, st, size='duo-bottom', errs=None, art=None, wait=250, tour=False):
        w, h, d = SIZES[size]
        s.ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=d, has_touch=True); s.pg = s.ctx.new_page(); s.E = s.pg.evaluate
        if errs is not None: s.pg.on('pageerror', lambda e: errs.append(str(e)[:300]))
        s.pg.add_init_script(MOCK % json.dumps(st) + ('' if tour else "try{localStorage.setItem('sotnmenutour','1')}catch(e){}"))
        if art: s.pg.add_init_script("try{localStorage.setItem('sotnart',%s)}catch(e){}" % json.dumps(art))
        s.pg.goto(PAGE); s.pg.wait_for_function('window.fontReady' + (' && ART.font' if art else '')); s.pg.wait_for_timeout(wait); s.E(WORDS)

    def close(s): s.ctx.close()
    def wait(s, ms): s.pg.wait_for_timeout(ms)
    def cur(s): return s.E('cur()')
    def keys(s): return s.E("[...document.querySelectorAll('.screen.on .mcol [data-key], .screen.on .kbar [data-key]')].map(e=>e.dataset.key)")
    def _q(s, k, js): return s.E("([k])=>{var e=document.querySelector('.screen.on [data-key=\"'+k+'\"]');return e?(%s):null}" % js, [k])
    def label(s, k): return s._q(k, "e.getAttribute('aria-label')")
    def off(s, k): return s._q(k, "e.classList.contains('off')")
    def focus(s): return s.E("document.activeElement&&document.activeElement.dataset?document.activeElement.dataset.key||null:null")
    def on(s, k): s._q(k, "(e.focus(),1)"); s.wait(30)
    def press(s, k, wait=130):
        """a press on a row: the calls it made"""
        s.E('__calls.length=0'); s._q(k, "(e.focus(),e.click(),1)"); s.wait(wait); return s.calls()
    def calls(s, *names): return [c for c in s.E('__calls') if not names or c[0] in names]
    def key(s, k, wait=40): s.E("(k)=>navKey(k)", k); s.wait(wait)
    def line(s): return s.E("[...document.querySelectorAll('.screen.on .line [data-t]')].map(e=>e.dataset.t).join(' ')")
    def words(s): return s.E("[...document.querySelectorAll('.screen.on [data-t]')].map(e=>e.dataset.t)")
    def set(s, js): s.E(js + ';refresh()'); s.wait(80)
    def go(s, *pages):
        """from the launcher, or the pause menu while a game runs, to a page"""
        s.E("__S.running?openPause():openLauncher()"); s.wait(60)
        for p in pages: s.E("(p)=>go(p)", p); s.wait(60)


class Checks:
    def __init__(s): s.all = []
    def __call__(s, name, cond, extra=''):
        s.all.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + name, extra if not cond else '', flush=True); return bool(cond)
    def end(s, errs=()):
        s('no page errors', not errs, list(errs)[:3]); n = s.all.count(False)
        print('ALL PASS (%d checks)' % len(s.all) if not n else '%d of %d FAILED' % (n, len(s.all))); return 1 if n else 0


def art(p):
    """the letters, the logo and the backdrop the menu reads off the player's own disc (sotnart.js keeps them in localStorage), or None without the disc"""
    if not os.path.isfile(DISC): return None
    k = socket.socket(); k.bind(('127.0.0.1', 0)); port = k.getsockname()[1]; k.close()       # a free one, so that several tests can run side by side
    srv = subprocess.Popen([sys.executable, ROOT + '/tests/menutest/serve.py', ROOT + '/app/assets', DISC, str(port)]); time.sleep(1)
    try:
        b = p.chromium.launch(args=['--disable-gpu']); g = b.new_page(); g.goto('http://127.0.0.1:%d/menu/index.html' % port)
        g.wait_for_function("window.ART && ART.font && window.fontReady && localStorage.getItem('sotnart')", timeout=180000); s = g.evaluate("localStorage.getItem('sotnart')"); b.close(); return s
    finally: srv.terminate(); srv.wait()


def iso(name, sectors=64):
    """a made-up PlayStation disc, 2048-byte sectors: an ISO 9660 folder with SYSTEM.CNF and the program NAME"""
    S = 2048; b16 = lambda v: struct.pack('<H', v) + struct.pack('>H', v); b32 = lambda v: struct.pack('<I', v) + struct.pack('>I', v)
    def rec(lba, size, ident, flags):
        r = bytes([0, 0]) + b32(lba) + b32(size) + bytes(7) + bytes([flags, 0, 0]) + b16(1) + bytes([len(ident)]) + ident
        if len(r) % 2: r += b'\0'
        return bytes([len(r)]) + r[1:]
    exe = (b'PS-X EXE' + bytes(20) + struct.pack('<I', 2048)).ljust(S, b'\0') + bytes(i * 37 & 255 for i in range(S)); cnf = ('BOOT = cdrom:\\%s;1\r\nTCB = 4\r\n' % name).encode()
    root = (rec(18, S, b'\0', 2) + rec(18, S, b'\1', 2) + rec(19, len(cnf), b'SYSTEM.CNF;1', 0) + rec(20, len(exe), name.encode() + b';1', 0)).ljust(S, b'\0')
    pvd = bytearray(S); pvd[0:7] = b'\x01CD001\x01'; pvd[80:88] = b32(sectors); pvd[128:132] = b16(S); pvd[156:190] = rec(18, S, b'\0', 2)
    return (bytes(16 * S) + bytes(pvd) + b'\xffCD001\x01'.ljust(S, b'\0') + root + cnf.ljust(S, b'\0') + exe).ljust(sectors * S, b'\0')


def raw(img):
    """the same as a .bin: 2352-byte sectors, mode 2 form 1"""
    o = bytearray()
    for n in range(len(img) // 2048): o += b'\0' + b'\xff' * 10 + b'\0' + bytes([n // 4500, n // 75 % 60, n % 75, 2]) + bytes([0, 0, 8, 0] * 2) + img[n * 2048:n * 2048 + 2048] + bytes(280)
    return bytes(o)


# the page that's showing, held to the playbook's rules (05 "Menus"): rows at least 42 px tall, 6 px apart and all one width, their words inside them; no word cut off, off the
# screen or over another; every row reached by scrolling, with its whole note in the line under it; nothing moves as the cursor does
AUDIT = r"""()=>{
 const sc=document.querySelector('.screen.on'),W=innerWidth,H=innerHeight,o=[],R=e=>e.getBoundingClientRect(),lab=e=>e.getAttribute('aria-label')||e.dataset.key;
 const std=sc.classList.contains('std'),body=sc.querySelector('.body'),scrolls=e=>{let p=e.parentElement;while(p&&p!==sc){const c=getComputedStyle(p).overflowY;if((c==='auto'||c==='scroll')&&p.scrollHeight>p.clientHeight+1)return p;p=p.parentElement}return null};
 const words=()=>{const l=[...sc.querySelectorAll('[data-t]')].filter(e=>e.dataset.t.trim()&&R(e).width>0&&getComputedStyle(e).visibility!=='hidden'),z=[];
  for(const e of l){const r=R(e),s=scrolls(e);if(r.left<-.6||r.right>W+.6)z.push('off the side: '+e.dataset.t);if(!s&&(r.top<-.6||r.bottom>H+.6))z.push('off the screen: '+e.dataset.t);
   if(e.scrollWidth>e.clientWidth+1.5&&getComputedStyle(e).overflowX!=='visible')z.push('cut: '+e.dataset.t);
   let p=e.parentElement;while(p&&p!==sc){if(getComputedStyle(p).overflowX!=='visible'){const q=R(p);if(r.left<q.left-.8||r.right>q.right+.8||getComputedStyle(p).overflowY==='hidden'&&(r.top<q.top-.8||r.bottom>q.bottom+.8)){z.push('cut by '+(p.id||p.className)+': '+e.dataset.t);break}}p=p.parentElement}}
  for(const e of sc.querySelectorAll('.line [data-t]'))if(/\.\.$/.test(e.dataset.t)&&!/\.\.\.$/.test(e.dataset.t))z.push('a line cut short: '+e.dataset.t);
  for(let i=0;i<l.length;i++)for(let j=i+1;j<l.length;j++){const a=R(l[i]),b=R(l[j]);if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>1.5&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1.5&&scrolls(l[i])===scrolls(l[j]))z.push('over each other: '+l[i].dataset.t+' / '+l[j].dataset.t)}
  return z};
 o.push(...words());
 if(std){
  const bs=[...sc.querySelectorAll('.mcol .mb')],ws=[...new Set(bs.map(e=>Math.round(R(e).width)))];if(ws.length>1)o.push('widths '+ws);
  for(const e of bs){const r=R(e);if(r.height<41.5)o.push(lab(e)+': '+r.height.toFixed(1)+' px tall');for(const t of e.querySelectorAll('[data-t]')){const q=R(t);if(q.left<r.left-.6||q.right>r.right+.6)o.push('words out of the button: '+lab(e))}}
  for(let i=0;i<bs.length;i++)for(let j=i+1;j<bs.length;j++){const a=R(bs[i]),b=R(bs[j]);if(scrolls(bs[i])===scrolls(bs[j])&&Math.min(a.right,b.right)-Math.max(a.left,b.left)>2){const g=Math.max(b.top-a.bottom,a.top-b.bottom);if(g<5.5)o.push(lab(bs[i])+' and '+lab(bs[j])+': '+g.toFixed(1)+' px apart')}}
 }
 const col=sc.querySelector('.mcol'),at=()=>col&&body?R(col).top+body.scrollTop:0;let was=null;
 for(const e of [...sc.querySelectorAll('[data-nav]:not(.off)')]){
  e.focus({preventScroll:true});e.scrollIntoView({block:'nearest'});const n=e.getAttribute('data-note'),l=sc.querySelector('.line');
  if(std&&l){const got=[...l.querySelectorAll('[data-t]')].map(x=>x.dataset.t).join(' ').replace(/\s+/g,' ').trim();if(n&&!lineMsg[sc.id]&&got!==n.replace(/\s+/g,' ').trim())o.push('note cut: '+lab(e)+': '+got);
   if(R(l).bottom>H+.6||R(sc.querySelector('.foot')).bottom>H+.6)o.push('the line pushes the foot off: '+lab(e))}
  if(was!==null&&Math.abs(at()-was)>1)o.push('the buttons move as the cursor reaches '+lab(e)+': '+(at()-was).toFixed(1));was=at();
  e.scrollIntoView({block:'nearest'});const r=R(e),s=scrolls(e),q=s?R(s):{top:0,bottom:H};if(r.top<q.top-1.5||r.bottom>q.bottom+1.5)o.push('out of reach: '+lab(e)+' '+[r.top,r.bottom,q.top,q.bottom].map(Math.round));
 }
 return [...new Set(o)]}"""
