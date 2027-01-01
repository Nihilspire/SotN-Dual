"""replay.py - the playthrough once more, in the real app with both its screens (tests/pc) and every graphics option on: 16:9 with framed rooms and their borders, HD-2D light, water, shadows and air,
and another SCREEN LOOK from step to step. A step's recording (route.py) goes into the app's own core frame by frame, so the game does exactly what it did there.

  replay.py play [STEP ...]           each step in an app of its own, JOBS at once (5). It stands still at a frame of every room, talk and menu (from watch.py's measurements): there both screens
                                      are kept as pictures, and what the map screen says is compared with the game's memory
  replay.py light [STEP ...]          each step twice more without stops, with the effects and without them, for every frame's brightness on the screen
  replay.py shots STEP FRAME ...      both screens at these frames (it ends with the last of them)
  replay.py scenes [STEP ...]         both screens in the game's own scenes: talks, the shop, warps, a ride (where it lets nobody pause); into STEP_scene_shots
  replay.py say [STEP ...]            what went wrong or stands out: errors, the map screen's faults, flicker and glare that the game itself doesn't have
  replay.py sheet [STEP ...]          the pictures, small, as sheets
  replay.py beside END [STEP ...]     the pictures beside an older version's, kept as STEP + END (mv boot boot_038): which of them are others now, and how far
Build first: bash tests/pc/build.sh. All of it is in ~/sotn-work/play/app/STEP/. DEVICE=duo|thor, LOOK=0-3, PACE=frames a second (0: the screen's own 60).
MORE=1 with play: each room at two more moments, as the camera goes fastest and just after he came in, without the SCREEN LOOK, so that nothing hides behind its lines.
Pictures hold game art: they stay in the work folder."""
import concurrent.futures as cf, json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..', 'pc')]
import numpy as np
from PIL import Image, ImageDraw
APPS = os.path.expanduser(os.environ.get('PLAY', '~/sotn-work/play')) + '/app/'; PLAY = APPS[:-4]
ALL = {'wide': True, 'wideFramed': True, 'borders': 2, 'fxLight': True, 'fxWater': True, 'fxShadow': True, 'fxAir': True, 'mapDs': True}
SMALL = np.dtype([('frame', '<u4'), ('h', '<u2'), ('w', '<u2'), ('core', 'u1', (16, 30)), ('all', 'u1', (16, 30))])   # what the app wrote for each frame


MOVE, CAME, SCENE = 'moving', 'came in', 'scene'


def moments(n, most=400):
    """the frames to look at: the middle of the longest stay in each room, of each talk, menu and map; from watch.py's measurements"""
    from watch import load, runs
    a = load(n); O = {}; play = (a['state'] == 2) & (a['gstep'] == 3) & (a['engine'] == 1); key = np.stack([a['stage'], a['l'], a['t'], a['r'], a['b']], 1); cut = np.nonzero(np.r_[True, (key[1:] != key[:-1]).any(1) | (play[1:] != play[:-1])])[0]
    for i, j in zip(cut, np.r_[cut[1:], len(a)]):
        k = tuple(int(x) for x in key[i])
        if play[i] and j - i > 20 and (k not in O or j - i > O[k][1] - O[k][0]): O[k] = (i, j)
    F = {(i + j) // 2: 'room %02x (%d,%d)-(%d,%d)' % k for k, (i, j) in O.items()}
    for what, m in (('talk', (a['state'] == 2) & (a['pause'] > 0) & (a['engine'] == 1)), ('menu', (a['state'] == 2) & (a['engine'] == 2)), ('map', (a['state'] == 2) & (a['engine'] == 20)), ('level or item', (a['state'] == 2) & (a['engine'] == 5)), ('other', a['state'] != 2)):
        for i, j in runs(m, 30):
            if j - i > (240 if what in ('talk', 'other') else 40): F.setdefault((i + j) // 2, what)
            if j - i > 1500: [F.setdefault(int(i + (j - i) * q / 6), what) for q in (1, 5)]
    F = {int(f): w for f, w in F.items() if 0 < f < len(a)}; F = dict(sorted(F.items())[:most])
    if not os.environ.get('MORE'): return F
    # the same rooms at two more moments: as the camera goes fastest (in a room of one screen: as he is farthest from where he was at the first), and once the picture is light again after the door
    sx, sy, px = (a[c].astype(int) for c in ('sx', 'sy', 'px')); v = np.abs(np.diff(sx, prepend=sx[0])) + np.abs(np.diff(sy, prepend=sy[0])); near = lambda f: any(abs(f - g) < 12 for g in F)
    for k, (i, j) in O.items():
        if j - i < 60: continue
        s = np.convolve(np.where(v[i:j] < 40, v[i:j], 0), np.ones(8), 'same')[24:-8]; f = i + 24 + int(np.argmax(s)) if s.max() > 0 else i + 24 + int(np.argmax(np.abs(px[i + 24:j - 8] - px[(i + j) // 2])))
        for f, w in ((f, MOVE), (i + 18, CAME)):
            if not near(f): F[int(f)] = w + ' %02x (%d,%d)-(%d,%d)' % k
    return dict(sorted(F.items()))


def scenes(n, step=400):
    """where he is in the game's hands: three moments of each such stretch, more of a long one"""
    from watch import load, runs
    a = load(n); F = {}
    for i, j in runs((a['state'] == 2) & (a['gstep'] == 3) & (a['engine'] == 1) & (a['pause'] == 0), 20):
        k = max(3, (j - i) // step)
        if j - i > 45: F.update((int(i + (j - i) * (q + .5) / k), '%s %d of %d-%d' % (SCENE, q + 1, i, j)) for q in range(k))
    return F


# ---------------------------------------------------------------- one step in the app (a process of its own)
PAGE_SAYS = r"""()=>{var t=e=>[...e.querySelectorAll('[data-t]')].map(x=>x.dataset.t).join(' ');var c=null;
try{var o=st.inv?0:1,d=pic.getContext('2d').getImageData(st.rx*4+o,st.ry*4+o,3,3).data;c=[...d]}catch(e){}
return {on:st.on,here:st.here,end:document.body.classList.contains('end'),rx:st.rx,ry:st.ry,inv:st.inv,strip:t($('strip')),quiet:t($('qstats')),tab:tab,view:view,cell:c,map:document.body.classList.contains('map')}}"""


def run(n, stops, look, small=False, out=None, tabs=True, plain=False, cut=False):
    from pc import Pc
    from menu_mock import WORDS
    from route import P, Rec
    out = (out or APPS + n) + '/'; os.makedirs(out, exist_ok=True); dev = os.environ.get('DEVICE', 'duo'); pace = float(os.environ.get('PACE', '1000')); t0 = time.time(); log = {'step': n, 'look': look, 'at': {}, 'device': dev}
    pr = dict(ALL, screen=look) if not plain else {'wide': True}; rec = P + n + '.rec'
    if cut: Rec.write(out + 'cut.rec', Rec.read(rec)[:max(stops) + 1]); rec = out + 'cut.rec'
    st = P + n + '.from.state'; card = P + n + '.from.srm'; st = st if os.path.exists(st) else None
    a = Pc(dev, prefs=pr, states={'slot1': st} if st else None, card=card if os.path.exists(card) else None, pace=pace)
    try:
        film = lambda **k: a.cmd('show', do='film', **k); a.pause(500); a.until(lambda: a.menu.E('!ART.busy&&!!ART.for'), 60000, 100)
        film(load=rec, whence=1 if st else 0, stops=sorted(stops), **({'small': out + 'small'} if small else {}))
        if st: a.press('states', 'sl1'); a.pause(450); a.press('sl1')
        else:
            a.menu.E("go('s-launch')"); a.pause(200); a.press('start' if 'start' in a.menu.keys() else a.menu.keys()[0])
        size = film(at=1)['size']; last, seen = -1, time.time(); log['size'] = size; wordy = None; is_ = look
        def dress(f):
            """the SCREEN LOOK for the next stop: none for one of the added moments"""
            nonlocal is_
            g = min((x for x in stops if x > f), default=None); to = look if g is None or not stops[g].startswith((MOVE, CAME, SCENE)) else 0
            if to != is_ and not plain: is_ = to; a.menu.E("App.setInt('screen',%d)" % to); a.pause(30)
        dress(-1)
        while True:
            q = film(at=1)
            if q['held'] < 0:
                if q['at'] != last: last, seen = q['at'], time.time()
                elif time.time() - seen > 60: log['stuck'] = q; break
                a.pause(15); continue
            f = q['held']; end = f >= size; e = {'why': stops.get(f, 'the end')}
            if small: log['at'][f] = e; film(go=1); break
            if a.link and wordy is not a.link: wordy = a.link; a.link.E(WORDS.replace('refresh()', "lastStrip='-';lastQ='-'"))
            a.pause(330 if a.link else 60)                                                       # the map screen asks the game four times a second
            if a.link:
                e['page'] = a.link.E(PAGE_SAYS); r = a.ram(0x80097400, 0x1000); u = lambda x: int.from_bytes(r[x - 0x80097400:x - 0x80097400 + 4], 'little')
                m = a.ram(0x800730B0, 0x40); w = lambda i: int.from_bytes(m[i:i + 4], 'little')
                e['ram'] = {'hp': u(0x80097BA0), 'hpm': u(0x80097BA4), 'heart': u(0x80097BA8), 'mp': u(0x80097BB0), 'stage': u(0x800974A0), 'state': a.u(0x8003C734), 'step': a.u(0x80073060), 'engine': a.u(0x8003C9A4), 'left': w(0), 'top': w(4), 'px': a.u(0x800973F0), 'py': a.u(0x800973F4), 'rooms': a.u(0x8003C760), 'shown': a.u(0x8013AED0), 'variant': a.u(0x800978B4)}
            for i, im in a.screens().items(): im.save('%s%06d_%d.jpg' % (out, f, i), quality=93)
            if tabs and a.link and e['page']['map'] and len(log['at']) % 25 == 24:                       # now and then its other page and its other view
                for k, js in (('spells', "setTab('spells')"), ('whole', "setTab('map');view='whole';hint();draw()"), ('near', "view='near';hint();draw()")):
                    a.link.E('()=>{%s}' % js); a.pause(330)
                    if k != 'near': a.screens(only=[1])[1].save('%s%06d_%s.jpg' % (out, f, k), quality=93)
            if end and not cut:
                m = a.ram(0x80000000, 0x200000); b = open(P + n + '.ram', 'rb').read(); log['differs'] = sum(x != y for x, y in zip(m, b)) if m != b else 0
            log['at'][f] = e; last, seen = f, time.time(); dress(f); film(go=1)
            if end: break
        a.pause(200); log.update(errors=a.errors, faults=a.cmd('faults'), slow=a.cmd('slow'), toasts=a.toasts(), frames=film(at=1)['at'], seconds=round(time.time() - t0, 1))
        t = a.trail(); log['trail'] = t[-1500:]
    except Exception as x: log['broke'] = repr(x)[:1500]; log['errors'] = a.errors; log['stderr'] = open(a.home + '/stderr.txt').read()[-1500:]
    finally:
        json.dump(log, open(out + 'log.json', 'w'), indent=1)
        try: a.cmd('life', to='pause'); a.pause(150)
        except Exception: pass
        a.close()
    return log


def tell(l): return '%-12s look %d: %s of %s frames, %d pictures, %.0f s; RAM at the end %s; errors %d, faults %d%s' % (l['step'], l['look'], l.get('frames'), l.get('size'), len(l['at']), l.get('seconds', 0),
    {None: 'not compared', 0: 'the same'}.get(l.get('differs'), 'DIFFERS in %s bytes' % l.get('differs')), len(l.get('errors', [])), len(l.get('faults', [])), '; BROKE: ' + l['broke'][:300] if 'broke' in l else '; STUCK at %s' % l['stuck'] if 'stuck' in l else '')


# ---------------------------------------------------------------- what stands out
def flick(b):
    """for each frame the strongest there-and-back of any field: how far it jumped from the one before while the one before that was like this one"""
    b = b.astype(np.int16); o = np.zeros(len(b), np.int16); d1 = np.abs(b[1:-1] - b[:-2]); d2 = np.abs(b[1:-1] - b[2:]); d3 = np.abs(b[2:] - b[:-2]); o[1:-1] = np.maximum(0, np.minimum(d1, d2) - 2 * d3).max((1, 2)); return o


def say(n, more=False):
    from watch import runs
    out = APPS + n + '/'; l = json.load(open(out + 'log.json')); print(tell(l)); O = []
    for e in (l.get('errors') or [])[:8]: print('   error:', e[:300])
    for e in (l.get('faults') or [])[:8]: print('   fault:', str(e)[:300])
    if l.get('slow'): print('   slow:', '; '.join(l['slow'][:6])[:300])
    for f, e in l['at'].items():
        p, r = e.get('page'), e.get('ram')
        if not p or not r: continue
        px, py = (v - (1 << 32) if v >> 31 else v for v in (r['px'], r['py'])); rx, ry = r['left'] + (px >> 8), r['top'] + (py >> 8); over = r['state'] == 9 and 1 <= r['variant'] <= 5; bad = []
        if p['end'] != over: bad.append('an ending runs without THE END' if over else 'THE END shows where no ending runs')
        if r['state'] == 2 and r.get('step', 3) == 3 and r['hpm'] and abs(px) < 1 << 20:
            if not p['on']: bad += ['the map is off in play'] if r['rooms'] else []
            elif not r['shown'] or r['stage'] == 0x1F: bad += ['the map shows him where the game has no map'] if p['here'] else []
            elif (p['rx'], p['ry']) != (rx, ry): bad.append('the map has him at (%s, %s), the game at (%d, %d)' % (p['rx'], p['ry'], rx, ry))
            elif p['cell'] and r.get('engine', 1) != 3 and not any(p['cell'][3::4]): bad.append('his room (%d, %d) is not on the map' % (rx, ry))
            want = 'HP %d MP %d HEART %d' % (r['hp'], r['mp'], r['heart']); w2 = '%.1f%%' % (r['rooms'] * 1000 // 942 / 10)
            if p['on'] and p['strip'] != want + ' ' + w2: bad.append('the strip says "%s", the game "%s %s"' % (p['strip'], want, w2))
        for b in bad: O.append((int(f), 'map screen', 0, b + ' (%s)' % e['why'])); print('   %s %s: %s' % (f, e['why'], b))
    if not all(os.path.exists(APPS + n + k + '/small') for k in ('_lit', '_plain')): return O
    a, z = (np.fromfile(APPS + n + k + '/small', SMALL) for k in ('_lit', '_plain')); m = min(len(a), len(z)); a, z = a[:m], z[:m]; assert (a['frame'] == z['frame']).all()
    wide = a['w'] > 256; c, t = z['all'].astype(np.int16), a['all'].astype(np.int16); same = np.r_[False, np.diff(a['frame'].astype(int)) == 1]
    fc, ft = flick(z['all']), flick(a['all']); ok = same & np.r_[same[1:], False]
    for what, m, v in (('flicker', ok & (ft > 24) & (ft > 2 * fc + 8), ft), ('brighter', wide & ((t - c).max((1, 2)) > 90), (t - c).max((1, 2))), ('much brighter all over', wide & ((t - c).mean((1, 2)) > 30), (t - c).mean((1, 2))), ('darker', wide & ((c - t).max((1, 2)) > 110), (c - t).max((1, 2))),
                       ('jump', same & (np.abs(np.diff(t.mean((1, 2)), prepend=t[0].mean())) > 25) & (np.abs(np.diff(c.mean((1, 2)), prepend=c[0].mean())) < 6), np.abs(np.diff(t.mean((1, 2)), prepend=t[0].mean())))):
        R = runs(m, 20)
        if not R: continue
        R = sorted(((int(i + np.argmax(v[i:j + 1] * m[i:j + 1])), int(i), int(j)) for i, j in R), key=lambda r: -v[r[0]]); print('   %s: %d frames in %d runs, worst %s' % (what, int(m.sum()), len(R), ', '.join('%d (%d)' % (a['frame'][k], v[k]) for k, i, j in R[:6])))
        O += [(int(a['frame'][k]), what, float(v[k]), '') for k, i, j in R[:3]]
    return O


def beside(n, end):
    """each picture against the older one of the same frame: the same file, or how far apart in the mean and in the worst field of 30 x 16"""
    o, w = APPS + n + end + '/', APPS + n + '/'; L = []; same = 0; miss = 0
    if not os.path.exists(o + 'log.json') or not os.path.exists(w + 'log.json'): return print('%-12s nothing to compare' % n)
    A, B = (json.load(open(p + 'log.json'))['at'] for p in (o, w))
    for f, e in A.items():
        if f not in B: miss += 1; continue
        for k in (0, 1):
            p = '%06d_%d.jpg' % (int(f), k); x, y = (d + p for d in (o, w))
            if not (os.path.exists(x) and os.path.exists(y)): miss += os.path.exists(x) != os.path.exists(y); continue
            if open(x, 'rb').read() == open(y, 'rb').read(): same += 1; continue
            x, y = (np.asarray(Image.open(z).convert('RGB'), np.int16) for z in (x, y))
            if x.shape != y.shape: L.append((255., 255., k, int(f), e['why'], (0, 0))); continue
            d = np.abs(x - y).mean(2); h, v = d.shape[0] // 16, d.shape[1] // 30; g = d[:16 * h, :30 * v].reshape(16, h, 30, v).mean((1, 3)); q = np.unravel_index(int(g.argmax()), g.shape); L.append((float(g.max()), float(d.mean()), k, int(f), e['why'], (int(q[1]), int(q[0]))))
    L.sort(reverse=True); print('%-12s %4d pictures the same file, %3d others, %d missing%s' % (n, same, len(L), miss, ''.join('\n     frame %6d %s: field %5.1f at %s, mean %.2f, %s' % (f, ('upper', 'lower')[k], g, at, m, why) for g, m, k, f, why, at in L if g > 1.5)), flush=True); return L


def sheet(n, per=6, rows=5):
    """the pictures of a step, small: the upper screen, the lower one below it"""
    out = APPS + n + '/'; l = json.load(open(out + 'log.json')); C = []; H = []
    for f, e in l['at'].items():
        if not os.path.exists('%s%06d_0.jpg' % (out, int(f))): continue
        u = Image.open('%s%06d_0.jpg' % (out, int(f))); u = u.resize((480, 480 * u.height // u.width), Image.LANCZOS); d = '%s%06d_1.jpg' % (out, int(f)); d = Image.open(d) if os.path.exists(d) else None
        if d is not None: d = d.resize((240, 240 * d.height // d.width), Image.LANCZOS)
        C.append(('%s %s' % (f, e['why']), u, d))
    for k in range(0, len(C), per * rows):
        q = C[k:k + per * rows]; w, h = 484, 270 + 16 + 182; I = Image.new('RGB', (w * per, h * -(-len(q) // per)), (20, 20, 24)); g = ImageDraw.Draw(I)
        for j, (t, u, d) in enumerate(q):
            x, y = j % per * w, j // per * h; g.text((x + 2, y + 1), t, fill=(240, 240, 230)); I.paste(u, (x, y + 14))
            if d is not None: I.paste(d, (x + 120, y + 14 + 272))
        p = '%ssheet_%d.jpg' % (APPS + n + '_', k // (per * rows)); I.save(p, quality=88); H.append(p)
    print('\n'.join(H)); return H


if __name__ == '__main__':
    what, a = sys.argv[1], sys.argv[2:]; from route import STEPS, P
    names = [f.__name__ for f in STEPS if os.path.exists(P + f.__name__ + '.rec')]
    if what == 'one': print(tell(run(a[0], {int(k): v for k, v in json.load(open(a[1])).items()}, int(a[2]), a[3] != '0', a[4], plain=a[4].endswith('_plain'), cut=a[4].endswith('_shots'))), flush=True)
    elif what in ('play', 'shots', 'light', 'scenes'):
        L = [a[0]] if what == 'shots' else a or names; L = [(n, k) for n in L for k in {'play': ('',), 'shots': ('_shots',), 'light': ('_lit', '_plain'), 'scenes': ('_scene_shots',)}[what] if what != 'scenes' or scenes(n)]; os.makedirs(APPS, exist_ok=True)
        def one(nk):
            n, k = nk; S = moments(n) if what == 'play' else scenes(n) if what == 'scenes' else {int(f): 'asked for' for f in a[1:]} if what == 'shots' else {}; p = APPS + n + k + '.json'; json.dump(S, open(p, 'w')); look = int(os.environ.get('LOOK', names.index(n) % 4 if n in names and what != 'light' else 0))
            q = subprocess.run([sys.executable, '-B', os.path.abspath(__file__), 'one', n, p, str(look), str(int(what == 'light')), APPS + n + k], capture_output=True, text=True); return (k + ' ' if k else '') + (q.stdout.strip() or 'NOTHING: ' + q.stderr[-800:])
        with cf.ThreadPoolExecutor(int(os.environ.get('JOBS', '5'))) as X:
            for f in cf.as_completed([X.submit(one, n) for n in L]): print(f.result(), flush=True)
    elif what == 'say': [say(n) for n in a or names if os.path.exists(APPS + n + '/log.json')]
    elif what == 'beside': [beside(n, a[0]) for n in a[1:] or names]
    elif what == 'sheet': [sheet(n) for n in a or names if os.path.exists(APPS + n + '/log.json')]
    else: print(__doc__)
