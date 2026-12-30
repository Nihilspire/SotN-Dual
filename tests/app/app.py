"""tests/app (0.35, from Koudelka Dual's): the real app on the PC. MainActivity and everything it uses runs as it is in the APK, on the PC's Java over a small phone
(fake/Phone.java), with the app's own native library and the test core playing the real disc; the menu's and Link's pages are the real ones, in Chromium, talking to the
app's own bridges. A test presses keys, taps the screen, puts cards, displays and controllers in and out, answers Android's file picker, and looks at what the app, its files
and its pages did. Build first: bash tests/app/build.sh. What it can't show: Android itself, the picture on a real screen, sound, speed. Pictures of the game are measured
here, never kept. What is this game's own is in game.env."""
import atexit, json, os, re, shlex, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request, signal
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, ROOT + '/tests/scripts')
from menu_mock import Checks, WORDS  # noqa: E402
GAME = dict(w.split('=', 1) for l in open(HERE + '/game.env', encoding='utf-8') for w in shlex.split(l, comments=True))
NAME, PKG, PREFS = GAME['NAME'], GAME['PKG'], GAME['PREFS']
WORK = os.environ.get('RIG_WORK') or os.path.expanduser('~/' + GAME['WORK'])
OUT = os.environ.get('RIG_OUT') or WORK + '/rig'; APP = os.environ.get('RIG_SRC') or ROOT + '/app'
SEEN = dict.fromkeys(GAME.get('SEEN', '').split(), '1')                               # the pages' tours count as seen, or their cards would be over everything
DISCS = {int(k[4:]): v for k, v in GAME.items() if re.fullmatch(r'DISC\d', k)}         # a disc's number: its file's usual name
def real(n=1): return os.path.realpath('%s/disc/disc%d.chd' % (WORK, n))               # the player's own disc on this PC
JAVA = '/usr/lib/jvm/java-17-openjdk-amd64/bin/java'
# the screens: the Retroid Pocket Duo's two (369 and 320 dpi), the AYN Thor's two, the Konkr's one, a 4:3 tablet; each in device pixels
SCREENS = {'duo': [(1920, 1080, 369 / 160), (1280, 960, 2)], 'thor': [(1920, 1080, 3), (1240, 1080, 3)], 'konkr': [(960, 640, 1.5)], 'tablet': [(1024, 768, 1)]}
PAD = {'id': 7, 'name': 'Test Pad', 'axes': {'X': [-1, 1], 'Y': [-1, 1], 'Z': [-1, 1], 'RZ': [-1, 1], 'HAT_X': [-1, 1], 'HAT_Y': [-1, 1]}}

BRIDGE = r"""(function(){if(window.__kd||location.href==='about:blank'||/\/pc\/frame\.html$/.test(location.pathname))return;window.__kd=1;var B='http://127.0.0.1:%d',V=%d,J=%s,T=performance.timeOrigin+performance.now();
function call(i,m,a){var x=new XMLHttpRequest();x.open('POST',B+'/js/'+V+'/'+i+'/'+m,false);x.send(JSON.stringify(a,function(k,v){return v===undefined?{undefined:1}:v}));
 if(x.status!==200)throw new Error(i+'.'+m+': '+x.responseText);var r=JSON.parse(x.responseText);return r.u?undefined:r.v}
Object.keys(J).forEach(function(i){var o={};J[i].forEach(function(m){o[m]=function(){return call(i,m,[].slice.call(arguments))}});window[i]=o});
function next(){fetch(B+'/ev/'+V+'?'+T).then(function(r){return r.text().then(function(t){return[r.status,t]})}).then(function(q){if(q[0]!==200||q[1]==='null')return;
 JSON.parse(q[1]).forEach(function(s){try{(0,eval)(s)}catch(e){setTimeout(function(){throw e})}});next()}).catch(function(){setTimeout(next,300)})}
next()})();"""


def inner(px, d): return int(-(-px // d))                                              # a page's width for so many dots: Android rounds up (the Duo's upper screen is 833 x 469)
def version(src):
    """versionName and versionCode, as the manifest of an app/ folder has them"""
    m = open(src + '/AndroidManifest.xml', encoding='utf-8').read()
    return re.search(r'versionName="([^"]+)"', m).group(1), int(re.search(r'versionCode="(\d+)"', m).group(1))
def storage(h):
    """storage as a device has it: its own is storage/emulated/0, sdcard leads there, and nobody may list the folder above it"""
    p = h + '/storage/emulated'; os.makedirs(p + '/0', exist_ok=True)
    if not os.path.lexists(h + '/sdcard'): os.symlink('storage/emulated/0', h + '/sdcard')
    os.chmod(p, 0o311)
def gone(h):
    """a home folder taken away, with the folders nobody may list"""
    if os.path.isdir(h + '/storage'):
        os.chmod(h + '/storage', 0o755)
        for v in os.listdir(h + '/storage'): os.chmod(h + '/storage/' + v, 0o755)
    shutil.rmtree(h, True)
def newhome():
    """a phone's folders, made before the app is on it, so that a test can put files there first"""
    h = tempfile.mkdtemp(prefix='run-', dir=OUT); storage(h)
    if not os.environ.get('RIG_KEEP'): atexit.register(gone, h)
    return h


class Page:
    """one of the app's WebViews, open in Chromium"""
    def __init__(s, app, w):
        s.app, s.id, s.gen, s.size, s.w = app, w['id'], -1, None, w
        s.name = 'menu' if 'App' in w['js'] else 'link'
        s.pg = app.ctx.new_page(); s.cdp = app.ctx.new_cdp_session(s.pg)
        s.pg.on('pageerror', lambda e: s.bad('%s: %s' % (s.name, str(e)[:400])))
        s.pg.on('console', lambda m: s.bad('%s console: %s' % (s.name, m.text[:400])) if m.type == 'error' else None)
        s.pg.add_init_script(BRIDGE % (app.port, s.id, json.dumps(w['js'])))
        if app.kept: s.pg.add_init_script("try{var k=%s;for(var i in k)localStorage[i]=k[i]}catch(e){}" % json.dumps(app.kept))
        s.E, s.late = s.pg.evaluate, []

    def bad(s, m): s.late.append((time.time(), m))
    def fit(s, w):
        z = (w['w'], w['h'], w['density'])
        s.w = w
        if z != s.size and w['w'] > 0 and w['h'] > 0:
            s.size = z
            s.cdp.send('Emulation.setDeviceMetricsOverride', {'width': inner(w['w'], w['density']), 'height': inner(w['h'], w['density']), 'deviceScaleFactor': w['density'], 'mobile': False})
    def go(s, w):
        s.gen = w['gen']
        u = w['url'].replace('file:///android_asset/', 'file://' + s.app.src + '/assets/')
        s.pg.goto(u.replace(' ', '%20'))
        if s.name == 'menu': s.pg.wait_for_function('window.fontReady'); s.E(WORDS.replace('refresh()', 'window.refresh&&refresh()'))

    def finger(s, x, y): s.pg.touchscreen.tap(x, y)

    # ---- the menu's rows (data-key), as tests/scripts/menu_mock.py's
    def cur(s): return s.E('cur()')
    def keys(s): return s.E("[...document.querySelectorAll('.screen.on .mcol [data-key], .screen.on .kbar [data-key]')].map(e=>e.dataset.key)")
    def _q(s, k, js): return s.E("([k])=>{var e=document.querySelector('.screen.on [data-key=\"'+k+'\"]');return e?(%s):null}" % js, [k])
    def label(s, k): return s._q(k, "e.getAttribute('aria-label')")
    def off(s, k): return s._q(k, "e.classList.contains('off')")
    def focus(s): return s.E("document.activeElement&&document.activeElement.dataset?document.activeElement.dataset.key||null:null")
    def line(s): return s.E("[...document.querySelectorAll('.screen.on .line [data-t]')].map(e=>e.dataset.t).join(' ')")
    def words(s, sel='.screen.on'): return s.E("(q)=>[...document.querySelectorAll(q+' [data-t]')].map(e=>e.dataset.t)", sel)
    def at(s, k):
        """the middle of a row, scrolled into view, in the page's pixels"""
        return s._q(k, "(e.scrollIntoView({block:'nearest'}),(r=>[r.x+r.width/2,r.y+r.height/2])(e.getBoundingClientRect()))")


def as_android():
    """an Android app starts with SIGINT at its own action; a job that a shell runs in the background has it ignored, and Java would take that over"""
    signal.signal(signal.SIGINT, signal.SIG_DFL)


class App:
    JVM, CP, ENV, PAGE = [], [], {}, Page                  # what tests/pc puts in front: more for Java, classes that go before the rig's, more environment; its own kind of page
    def __init__(s, device='duo', pads=True, prefs=None, discs=None, home=None, bios=None, card=None, states=None, kept=None, rig=None, src=None, **cfg):
        """discs: their numbers, in the app's own folder under their usual names (all of them); bios: a file for the app's own system folder; kept: what the pages find in
        localStorage besides SEEN; rig, src: another version's build (build.sh with RIG_SRC and RIG_OUT) and its app/ folder; the rest is the phone's (vols, drives, docs, sdk...)"""
        s.old, s.pages, s.kept, s.src = [], {}, {**SEEN, **(kept or {})}, src or APP; rig = rig or OUT
        s.own = home is None; s.home = home or newhome(); storage(s.home)
        s.sd = s.home + '/sdcard/' + NAME
        for d in ('saves', 'states'): os.makedirs(s.sd + '/' + d, exist_ok=True)
        for d in ('files/system', 'prefs'): os.makedirs(s.home + '/' + d, exist_ok=True)
        for n in DISCS if discs is None else discs:
            to = s.sd + '/' + DISCS[n]
            if not os.path.lexists(to): os.symlink(real(n), to)
        if bios: shutil.copyfile(bios, s.home + '/files/system/' + os.path.basename(bios))
        if card: shutil.copyfile(card, '%s/saves/%s.srm' % (s.sd, NAME))
        for n, f in (states or {}).items(): shutil.copyfile(f, '%s/states/%s.%s.state' % (s.sd, NAME, n))
        if prefs is not None: json.dump({k: ['v', v] for k, v in prefs.items()}, open('%s/prefs/%s.json' % (s.home, PREFS), 'w'))
        name, code = version(s.src)
        c = {'home': s.home, 'assets': s.src + '/assets', 'package': PKG, 'activity': PKG + '.MainActivity', 'versionName': name, 'versionCode': code,
             'displays': [{'id': i, 'w': w, 'h': h, 'density': d, 'hz': 60, 'name': 'Screen %d' % i} for i, (w, h, d) in enumerate(SCREENS[device] if isinstance(device, str) else device)],
             'pads': [PAD] if pads is True else (pads or [])}
        c.update(cfg); json.dump(c, open(s.home + '/config.json', 'w'))
        s.err = open(s.home + '/stderr.txt', 'a')
        # no network: any address but this PC's own goes to a closed port
        s.p = subprocess.Popen([JAVA, *s.JVM, '-XX:ErrorFile=' + s.home + '/hs_err_%p.log', '-Xmx700m', '-Djava.awt.headless=true', '-Dsun.net.httpserver.nodelay=true', '-Djava.library.path=' + rig + '/lib', '-Dhttp.proxyHost=127.0.0.1', '-Dhttp.proxyPort=9', '-Dhttps.proxyHost=127.0.0.1',
                                '-Dhttps.proxyPort=9', '-Dhttp.nonProxyHosts=127.0.0.1|localhost', '-cp', ':'.join([*s.CP, *(rig + x for x in ('/phone', '/app', '/sdk.jar'))]), 'fake.Server', s.home + '/config.json'],
                               preexec_fn=as_android, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=s.err, text=True, env={**os.environ, **s.ENV})
        l = s.p.stdout.readline()
        if not l.startswith('READY'): s.p.kill(); raise RuntimeError('the app did not start: ' + l + open(s.home + '/stderr.txt').read()[-3000:])
        s.port = int(l.split()[1]); atexit.register(s.close)
        s.sync()

    # ---- the phone
    def cmd(s, c, **k):
        k['c'] = c
        try: return json.loads(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:%d/do' % s.port, json.dumps(k).encode()), timeout=70).read())['v']
        except urllib.error.HTTPError as e: raise RuntimeError(c + ': ' + e.read().decode())
    def get(s, f): return s.cmd('get', f=f)
    def prefs(s): return s.cmd('prefs', name=PREFS)
    def ram(s, a, n=4): h = s.cmd('ram', a=a, n=n); return bytes.fromhex(h) if h else None
    def u(s, a, n=4): b = s.ram(a, n); return int.from_bytes(b, 'little') if b else -1
    def poke(s, a, v, n=4): return s.cmd('poke', a=a, h=(v if isinstance(v, bytes) else (v & (1 << 8 * n) - 1).to_bytes(n, 'little')).hex())

    # ---- the pages follow the app's WebViews
    B = P = None
    @property
    def errors(s): return s.old + [m for p in s.pages.values() for _, m in p.late]
    @property
    def ctx(s):
        if App.B is None:
            from playwright.sync_api import sync_playwright
            App.P = sync_playwright().start()
            # --process-per-site: an app's WebViews share one process, and with it one page storage. In two, what one page wrote now and then never reached the other
            App.B = App.P.chromium.launch(args=['--process-per-site', '--allow-file-access-from-files', '--disable-web-security', '--autoplay-policy=no-user-gesture-required', '--disable-features=LocalNetworkAccessChecks'])
            atexit.register(App._bye)
        if not hasattr(s, '_ctx'): s._ctx = App.B.new_context(no_viewport=True, has_touch=True)
        return s._ctx
    @staticmethod
    def _bye():
        try: App.B.close(); App.P.stop()
        except Exception: pass
    def sync(s):
        ws = s.cmd('webs')
        for i in [i for i in s.pages if i not in [w['id'] for w in ws]]:
            # closed by the app: on Android its scripts stop at once, here only now, so what its last second said is dropped
            p = s.pages.pop(i); s.old += [m for w, m in p.late if w < time.time() - 1.5]; p.pg.close()
        for w in ws:
            p = s.pages.get(w['id'])
            if p is None: p = s.pages[w['id']] = s.PAGE(s, w)
            p.fit(w)
            if p.gen != w['gen']: p.go(w)
        return ws
    def page(s, name):
        for p in s.pages.values():
            if p.name == name: return p
    @property
    def menu(s): return s.page('menu')
    @property
    def link(s): return s.page('link')
    def pause(s, ms):
        end = time.time() + ms / 1000
        while True:
            left = (end - time.time()) * 1000
            if left <= 0: return
            p = next(iter(s.pages.values()), None)
            if p: p.pg.wait_for_timeout(min(left, 100))
            else: time.sleep(min(left, 100) / 1000)
            s.sync()
    def until(s, cond, ms=15000, step=40):
        """waits for cond() to be true, the pages kept up; its value, or None when the time is up"""
        end = time.time() + ms / 1000
        while True:
            s.sync()
            try: v = cond()
            except Exception as e: v = None; s.last = e
            if v: return v
            if time.time() > end: return None
            s.pause(step)

    # ---- hands
    def key(s, k, ms=70, wait=120): s.cmd('key', k=k); s.pause(ms); s.cmd('key', k=k, down=False); s.pause(wait)
    def down(s, *ks):
        for k in ks: s.cmd('key', k=k)
    def up(s, *ks):
        for k in ks: s.cmd('key', k=k, down=False)
    def repeat(s, k, n=1): s.cmd('key', k=k, repeat=n)
    def axes(s, **to): return s.cmd('axes', to=to)
    def touch(s, x, y, display=0, wait=120):
        """a tap on a screen, in its own pixels: through the app's views, and on into the page it reaches"""
        r = s.cmd('touch', t='down', p=[[0, x, y]], display=display); w = r['web']
        s.pause(40); s.cmd('touch', t='up', p=[[0, x, y]], display=display)
        if w: s.pages[w['web']].finger(w['x'], w['y'])
        s.pause(wait); return r
    def tap(s, page, x, y, wait=150):
        """a tap at a place in a page, as the finger on the screen it's on"""
        w = next(w for w in s.sync() if w['id'] == page.id)
        return s.touch(w['x'] + x * w['density'], w['y'] + y * w['density'], w['display'], wait)
    def press(s, *rows, wait=150):
        """taps the menu's rows one after another"""
        for k in rows:
            want = 's-launch' if s.get('running') else 's-pause'      # the first page the menu can't be on now: it may still be on its way out
            s.until(lambda: s.menu.cur() != want, 3000, 30); xy = s.until(lambda: s.menu.at(k), 4000)
            if not xy: raise RuntimeError('no row %s on %s: %s' % (k, s.menu.cur(), s.menu.keys()))
            r = s.tap(s.menu, *xy, wait=wait)
            if not r['web'] or r['web']['web'] != s.menu.id: raise RuntimeError('the tap on %s went elsewhere: %s' % (k, r))

    # ---- what a test asks most
    def playing(s): return s.get('running') and not s.get('menuVisible')
    def frames(s): return s.get('emu.frameCount')
    def toasts(s, clear=True): return s.cmd('toasts', clear=clear)
    def past(s, clear=True): return s.cmd('past', clear=clear)
    def files(s, sub): d = s.sd + '/' + sub; return sorted(os.listdir(d)) if os.path.isdir(d) else []
    def trail(s):
        try: return open(s.home + '/files/crash/trail.txt', errors='replace').read()
        except OSError: return ''
    def close(s, keep=False):
        if s.p.poll() is None:
            try: s.cmd('exit')
            except Exception: pass
            try: s.p.wait(5)
            except subprocess.TimeoutExpired: s.p.kill()
        if hasattr(s, '_ctx'):
            try: s._ctx.close()
            except Exception: pass
            del s._ctx
        s.pages = {}
        if s.own and not keep and not os.environ.get('RIG_KEEP'): gone(s.home)
