"""tests/pc: the real app on the PC (tests/app) with everything its screens show. Pc() is App() whose GL view draws on a real driver and whose other views draw themselves;
screens() puts each display together as Android does, in the handheld's own pixels: the game's picture, the app's pages (Chromium at that density), its boxes and texts.
Build first: bash tests/pc/build.sh.   python3 tests/pc/pc.py OUTDIR [duo|thor|konkr|tablet] [STATE]   starts the app, continues from a save state and keeps a picture of each screen.
Pictures have game art in them: they stay on this PC."""
import atexit, base64, io, os, shutil, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
import app as rig
from app import App, OUT
from PIL import Image
import numpy as np
PC = OUT + '/pc'


class Exact(rig.Page):
    """a page with the device's own dots: in a frame whose zoom, times the browser's real density of 2, is the device's. To the page that is the device's density, and its boxes,
    pictures and letters come out as at that density, to the dot. Chromium's own emulation (what tests/app uses) isn't that: it moves every box to a whole page pixel"""
    def __init__(s, app, w):
        super().__init__(app, w); s.pg.goto('file://' + PC + '/frame.html'); s.fr = next(f for f in s.pg.frames if f != s.pg.main_frame); s.E = s.fr.evaluate
    def fit(s, w):
        z = (w['w'], w['h'], w['density']); s.w = w
        if z != s.size and w['w'] > 0 and w['h'] > 0: s.size = z; s.pg.evaluate("([w,h,d])=>{var s=document.querySelector('iframe').style;s.width=w+'px';s.height=h+'px';s.zoom=d/devicePixelRatio}", [rig.inner(z[0], z[2]), rig.inner(z[1], z[2]), z[2]])
    def go(s, w):
        s.gen = w['gen']; s.fr.goto(w['url'].replace('file:///android_asset/', 'file://' + s.app.src + '/assets/').replace(' ', '%20'))
        if s.name == 'menu': s.fr.wait_for_function('window.fontReady'); s.E(rig.WORDS.replace('refresh()', 'window.refresh&&refresh()'))
    def finger(s, x, y): s.pg.touchscreen.tap(x * s.size[2] / 2, y * s.size[2] / 2)


class Pc(App):
    PAGE, Q = Exact, None
    @property
    def ctx(s):
        if App.P is None:
            from playwright.sync_api import sync_playwright
            App.P = sync_playwright().start(); atexit.register(App._bye)
        if Pc.Q is None:
            Pc.Q = App.P.chromium.launch(args=['--force-device-scale-factor=2', '--window-size=960,540', '--disable-lcd-text', '--process-per-site', '--allow-file-access-from-files', '--disable-web-security', '--autoplay-policy=no-user-gesture-required', '--disable-features=LocalNetworkAccessChecks'])
        if not hasattr(s, '_ctx'): s._ctx = Pc.Q.new_context(no_viewport=True, has_touch=True)
        return s._ctx
    JVM = ['-Drig.gl=egl', '-Drig.gllib=' + PC + '/libriggl.so', '-Drig.pc=' + PC]
    CP = [PC + '/cls']
    # the graphics card when WSL has it (GPU=0: the processor, as any PC draws it)
    ENV = {'GALLIUM_DRIVER': 'd3d12', 'MESA_D3D12_DEFAULT_ADAPTER_NAME': 'NVIDIA'} if os.path.exists('/dev/dxg') and os.environ.get('GPU', '1') != '0' else {'GALLIUM_DRIVER': 'llvmpipe', 'LP_NUM_THREADS': '4'}

    def __init__(s, *k, **kw):
        s.dir = tempfile.mkdtemp(prefix='rigshot-', dir='/dev/shm')
        kw.setdefault('show', 'Screen'); super().__init__(*k, **kw)
    def close(s, keep=False): super().close(keep); shutil.rmtree(s.dir, True)

    def page_picture(s, p, clear, size):
        """a page as its WebView shows it; clear: what is behind it shows through"""
        if getattr(p, 'clear', None) != clear: p.clear = clear; p.cdp.send('Emulation.setDefaultBackgroundColorOverride', {'color': {'r': 0, 'g': 0, 'b': 0, 'a': 0}} if clear else {})
        im = Image.open(io.BytesIO(base64.b64decode(p.cdp.send('Page.captureScreenshot', {'format': 'png'})['data']))).convert('RGBA')
        return im if im.size == size else im.crop((0, 0, *size))
    def screens(s, only=None, pages=True):
        """{display: its picture}, now. only: these displays; pages False: without the app's pages (quick)"""
        s.sync(); l = s.cmd('show', do='shot', to=s.dir); s.layers = l; out = {}
        gl = Image.frombuffer('RGBA', tuple(l['gl']), open(s.dir + '/gl', 'rb').read(), 'raw', 'RGBA', 0, 1).convert('RGB') if l.get('gl') else None
        for d in l['displays']:
            if only is not None and d['id'] not in only: continue
            im = Image.new('RGBA', (d['w'], d['h']), (0, 0, 0, 255))
            for o in d['layers']:
                k, at = o['k'], (o['x'], o['y'])
                if k == 'fill': c = int(o['c'], 16); t = Image.new('RGBA', (o['w'], o['h']), (c >> 16 & 255, c >> 8 & 255, c & 255, c >> 24))
                elif k == 'gl':
                    if gl is None: continue
                    t = gl.convert('RGBA')
                elif k == 'web':
                    p = s.pages.get(o['id'])
                    if p is None or not pages: continue
                    t = s.page_picture(p, o.get('clear', False), (o['w'], o['h']))
                else:
                    x, y, w, h = o['part']; t = Image.frombuffer('RGBA', (w, h), open('%s/pic%d' % (s.dir, o['id']), 'rb').read(), 'raw', 'RGBA', 0, 1); at = (at[0] + x, at[1] + y)
                if o.get('alpha', 1) < 1: a = np.array(t); a[..., 3] = (a[..., 3] * o['alpha']).round(); t = Image.fromarray(a)
                sx, sy = max(0, -at[0]), max(0, -at[1])
                if sx or sy: t = t.crop((sx, sy, *t.size))
                im.alpha_composite(t.crop((0, 0, min(t.width, d['w'] - at[0] - sx), min(t.height, d['h'] - at[1] - sy))), (at[0] + sx, at[1] + sy))
            out[d['id']] = im.convert('RGB')
        return out
    def both(s, path=None, gap=48):
        """the two screens under each other, as one picture"""
        p = list(s.screens().values()); w = max(i.width for i in p); im = Image.new('RGB', (w, sum(i.height for i in p) + gap * (len(p) - 1)), (27, 29, 34)); y = 0
        for i in p: im.paste(i, ((w - i.width) // 2, y)); y += i.height + gap
        if path: im.save(path)
        return im


if __name__ == '__main__':
    out = sys.argv[1]; dev = sys.argv[2] if len(sys.argv) > 2 else 'duo'; st = sys.argv[3] if len(sys.argv) > 3 else None; os.makedirs(out, exist_ok=True)
    t = time.time(); a = Pc(dev, prefs={}, states={'1': st} if st else None); a.pause(1500)
    if not a.until(lambda: a.menu.E('!ART.busy&&!!ART.for'), 60000, 100): print('the menu has no art yet')
    a.pause(600); a.both(out + '/launcher.png'); print('launcher %.1f s' % (time.time() - t))
    print(a.menu.keys(), a.cmd('faults'), a.errors)
    a.close()
