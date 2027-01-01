"""duo.py - the playthrough on a real handheld, over adb: the recordings of tests/playthrough in a copy of the app (build.sh) with every graphics option on, and both screens photographed
as the device shows them, at the same frames as in the PC app (replay.py), so that the two can be laid side by side (compare.py).

  duo.py setup               installs the copy and gives it the disc, from the file that is on the device already (DISC=its .cue there)
  duo.py play [STEP ...]     each step from the state it began with; at a frame of every room, talk, menu and map it stands still for the pictures and for what the map screen says
  duo.py live [STEP ...]     at real speed with the recompiler, sound and REWIND as the app has them: SECS (35) of each step, for the time a frame takes, late refreshes, warmth and
                             battery (play/device/live.json). The game goes other ways than the recording soon; for this it doesn't matter
  duo.py say [STEP ...]      what the logs tell: memory at the end, the map screen against the game's memory, errors, time, battery
  duo.py clean               takes the copy and everything it was given off the device again
ADB=adb's path; PLAY=the folder ~/sotn-work/play as this system sees it; BUDGET=milliseconds a refresh may spend on frames (30); LIGHT=how bright the copy's own windows are (0.08).
It needs nothing but Python, so it runs beside adb wherever that is. Pictures hold game art: they stay in the work folder (play/device/STEP/)."""
import base64, json, os, re, socket, subprocess, sys, threading, time
ADB = os.environ.get('ADB', 'adb'); PKG = 'com.jack.sotndual.playtest'; PLAY = os.environ.get('PLAY', os.path.expanduser('~/sotn-work/play')).rstrip('/\\') + '/'; OUT = PLAY + 'device/'
THERE = '/sdcard/Android/data/%s/files' % PKG; DISC = os.environ.get('DISC', '/sdcard/PSX/Castlevania - Symphony of the Night (USA).cue')
ALL = {'wide': True, 'wideFramed': True, 'borders': 2, 'fxLight': True, 'fxWater': True, 'fxShadow': True, 'fxAir': True, 'mapDs': True}
ORDER = 'boot richter gate entrance laboratory gallery wall library tower keep chapel quarters colosseum caverns scyllas ferry mine catacombs center brothers rkeep rtower rwall forbidden rgallery necromancy rentrance cave floating rcaverns deathwing rcolosseum antichapel shaft dracula ending fall'.split()
PAGE_SAYS = r"""(()=>{var t=e=>[...e.querySelectorAll('[data-t]')].map(x=>x.dataset.t).join(' ');var c=null;
try{var o=st.inv?0:1,d=pic.getContext('2d').getImageData(st.rx*4+o,st.ry*4+o,3,3).data;c=[...d]}catch(e){}
return {on:st.on,here:st.here,end:document.body.classList.contains('end'),rx:st.rx,ry:st.ry,inv:st.inv,strip:t($('strip')),quiet:t($('qstats')),tab:tab,view:view,cell:c,map:document.body.classList.contains('map')}})()"""
WORDS = r"""(()=>{if(window.__words)return 1;window.__words=1;var T0=T;T=window.T=function(s,c){return '<span data-t="'+String(s).replace(/&/g,'&amp;').replace(/"/g,'&quot;')+'">'+T0(s,c)+'</span>'};lastStrip='-';lastQ='-';return 2})()"""   # each word drawn in the game's letters also says itself
RAM = {'hp': 0x80097BA0, 'hpm': 0x80097BA4, 'heart': 0x80097BA8, 'mp': 0x80097BB0, 'stage': 0x800974A0, 'state': 0x8003C734, 'step': 0x80073060, 'engine': 0x8003C9A4, 'left': 0x800730B0, 'top': 0x800730B4,
       'px': 0x800973F0, 'py': 0x800973F4, 'rooms': 0x8003C760, 'shown': 0x8013AED0, 'variant': 0x800978B4}


def adb(*a, raw=False, ok=False):
    p = subprocess.run([ADB, *a], capture_output=True)
    if p.returncode and not ok: raise RuntimeError('adb %s: %s' % (' '.join(a)[:200], (p.stderr or p.stdout).decode('utf-8', 'replace')[:400]))
    return p.stdout if raw else p.stdout.decode('utf-8', 'replace').strip()


def sh(c, **k): return adb('shell', c, **k)


class App:
    """the copy, running"""
    def __init__(s): s.f = None; s.lock = threading.Lock(); s.ids = {}
    def open(s, tries=80):
        s.port = int(adb('forward', 'tcp:0', 'localabstract:sotnplay'))
        for _ in range(tries):
            try:
                c = socket.create_connection(('127.0.0.1', s.port), 5); c.settimeout(60); c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1); s.c = c; s.f = c.makefile('rwb'); h = s.ask('hello')
                if h.get('version'): return h
            except (OSError, ValueError): pass
            time.sleep(.25)
        raise RuntimeError('the copy does not answer')
    def ask(s, do, **k):
        with s.lock:
            s.f.write((json.dumps(dict(k, do=do)) + '\n').encode()); s.f.flush(); l = s.f.readline()
        if not l: raise OSError('the copy has gone')
        r = json.loads(l)
        if 'error' in r: raise RuntimeError('%s: %s' % (do, r['error']))
        return r
    def js(s, code, page='link', ms=10000): r = s.ask('js', page=page, code=code, ms=ms); return None if r['is'] is None else json.loads(r['is'])
    def until(s, code, page='menu', most=60, every=.15):
        t = time.time()
        while time.time() - t < most:
            if s.js(code, page): return True
            time.sleep(every)
        return False
    def start(s, look=None, **prefs):
        """the app anew; settings are written before it goes, so that it comes up with them"""
        if s.f:
            try: s.ask('stop')
            except (OSError, RuntimeError): s.f = None
        if prefs and not s.f: s.fresh()
        if prefs: s.ask('prefs', set=prefs)
        s.fresh(); h = s.hello; s.ask('bright', v=float(os.environ.get('LIGHT', '0.08'))); return h
    def fresh(s):
        if s.f: s.f.close(); s.c.close(); adb('forward', '--remove', 'tcp:%d' % s.port, ok=True)
        sh('am force-stop ' + PKG); sh('input keyevent KEYCODE_WAKEUP'); sh('am start -n %s/com.jack.sotndual.MainActivity' % PKG); s.hello = s.open()
    def u32s(s, at):
        """{name: number} of these addresses, all of one moment"""
        v = s.ask('ram', of=[[a, 4] for a in at.values()])['is']; return {k: int.from_bytes(base64.b64decode(b), 'little') for k, b in zip(at, v)}
    def screens(s):
        """the ids of the two displays, the game's first (1920 x 1080 on the Pocket Duo), the lower one second"""
        if not s.ids:
            ids = {}
            for i in re.findall(r'^Display (\d+)', sh('dumpsys SurfaceFlinger --display-id'), re.M):
                b = adb('exec-out', 'screencap', '-p', '-d', i, raw=True); w, h = int.from_bytes(b[16:20], 'big'), int.from_bytes(b[20:24], 'big'); ids[0 if w * 3 > h * 4 + 9 else 1] = (i, w, h)
            s.ids = ids
        return s.ids
    def shot(s, which, path): b = adb('exec-out', 'screencap', '-p', '-d', s.screens()[which][0], raw=True); open(path, 'wb').write(b); return len(b)


def power():
    b = sh('dumpsys battery'); g = lambda k: int(re.search(r'^\s*%s: (\d+)' % k, b, re.M).group(1)); return {'level': g('level'), 'temp': g('temperature') / 10, 'charging': g('status') == 2}


def setup():
    here = os.path.dirname(os.path.abspath(__file__)); apk = os.environ.get('APK', PLAY[:-5] + 'twin/SotN Dual TEST.apk'); print(adb('install', '-r', apk)); sh("mkdir -p %s/disc %s/play" % (THERE, THERE))
    d, c = DISC.rsplit('/', 1); names = [c] + re.findall(r'FILE "([^"]+)"', sh("cat '%s'" % DISC))
    for n in names: sh("[ -s '%s/disc/%s' ] || cp '%s/%s' '%s/disc/%s'" % (THERE, n, d, n, THERE, n))
    print(sh('ls -la %s/disc' % THERE)); a = App(); a.fresh(); print(a.hello)
    a.ask('prefs', set=dict(ALL, disc1='%s/disc/%s' % (THERE, c), rewind=False, playExact=True)); a.js("localStorage.setItem('sotnmenutour','1');localStorage.setItem('sotnlinktour','1');1", 'menu'); a.start()
    print('the art is read off the disc:', a.until('!ART.busy&&!!ART.for', 'menu', 120)); print('screens:', a.screens())


def play(a, n):
    out = OUT + n + '/'; os.makedirs(out, exist_ok=True); pc = json.load(open(PLAY + 'app/%s/log.json' % n)); stops = {int(f): e['why'] for f, e in pc['at'].items()}; size = pc['size']; t0 = time.time()
    log = {'step': n, 'look': pc['look'], 'at': {}, 'power': [power()]}
    for f in ('.rec', '.from.state', '.from.srm', '.ram'):
        if os.path.exists(PLAY + n + f) and sh("stat -c %%s '%s/play/%s%s' 2>/dev/null" % (THERE, n, f), ok=True) != str(os.path.getsize(PLAY + n + f)): adb('push', PLAY + n + f, '%s/play/%s%s' % (THERE, n, f))
    st = os.path.exists(PLAY + n + '.from.state'); P = '%s/play/%s' % (THERE, n)
    try:
        log['app'] = a.start(**dict(ALL, screen=pc['look'], rewind=False, playExact=True)); assert a.until('!ART.busy&&!!ART.for'), 'no art'
        r = a.ask('load', rec=P + '.rec', whence=1 if st else 0, stops=[f for f in sorted(stops) if f < size]); assert r['size'] == size, r
        a.screens(); a.ask('budget', ms=int(os.environ.get('BUDGET', '30'))); a.ask('pace'); a.ask('start', **dict({'state': P + '.from.state'} if st else {}, **({'card': P + '.from.srm'} if os.path.exists(PLAY + n + '.from.srm') else {})))
        a.ask('bright', v=float(os.environ.get('LIGHT', '0.08'))); worded = None; last, seen = -1, time.time(); tp = time.time()
        while True:
            q = a.ask('wait', ms=5000)
            if q['held'] < 0:
                if q['at'] != last: last, seen = q['at'], time.time()
                elif time.time() - seen > 60: log['stuck'] = q; break
                continue
            f = q['held']; e = {'why': stops.get(f, 'the end'), 'pace': a.ask('pace')}; time.sleep(.05); up = threading.Thread(target=a.shot, args=(0, '%s%06d_0.png' % (out, f))); up.start()
            a.js(WORDS); time.sleep(.36); e['page'] = a.js(PAGE_SAYS); e['ram'] = a.u32s(RAM); a.shot(1, '%s%06d_1.png' % (out, f)); up.join(); log['at'][f] = e; last, seen = f, time.time()
            if time.time() - tp > 60: log['power'].append(power()); tp = time.time()
            if f >= size: log['differs'] = a.ask('differs', **{'from': P + '.ram'})['n']; break
            a.ask('go')
        log['summed'] = a.ask('sums', to=P + '.sum')['n']; adb('pull', P + '.sum', out + 'sum'); log['frames'] = a.ask('at')['at']
    except Exception as x: log['broke'] = repr(x)[:1500]
    log['seconds'] = round(time.time() - t0, 1); log['power'].append(power()); log['errors'] = [l for l in sh('logcat -d -v brief --pid=%s *:W' % a.hello['pid'], ok=True).splitlines() if not re.search(r'chatty|beginning of', l)][-60:]
    json.dump(log, open(out + 'log.json', 'w'), indent=1); return log


def live(a, N):
    """each step's beginning at the app's own pace, one after the other in one app"""
    secs = float(os.environ.get('SECS', '35')); L = []; a.start(**dict(ALL, screen=int(os.environ.get('LOOK', '0')), rewind=True, playExact=False)); a.until('!ART.busy&&!!ART.for')
    for n in N:
        st = os.path.exists(PLAY + n + '.from.state'); P = '%s/play/%s' % (THERE, n)
        for f in ('.rec', '.from.state', '.from.srm'):
            if os.path.exists(PLAY + n + f) and sh("stat -c %%s '%s%s' 2>/dev/null" % (P, f), ok=True) != str(os.path.getsize(PLAY + n + f)): adb('push', PLAY + n + f, P + f)
        a.ask('load', rec=P + '.rec', whence=1 if st else 0, stops=[]); a.ask('budget', ms=0); a.ask('start', **dict({'state': P + '.from.state'} if st else {}, **({'card': P + '.from.srm'} if st else {}))); a.ask('bright', v=float(os.environ.get('LIGHT', '0.08')))
        time.sleep(3); a.ask('pace'); t = a.ask('at')['at']; time.sleep(secs); q = a.ask('at')['at']; e = dict(a.ask('pace'), step=n, frames=q - t, power=power()); L.append(e); c = e['core']
        print('%-11s %5d refreshes, %5d frames; between them %.2f ms (99 of 100 within %.1f, most %.1f), late %d, very late %d; core %.1f ms (most %.1f); battery %d%% %.1f°' % (n, e['n'], e['frames'], e['mean'] / 1000, e['p99'] / 1000, e['most'] / 1000, e['late'], e['later'], c['mean'] / 1000, c['most'] / 1000, e['power']['level'], e['power']['temp']), flush=True)
        json.dump(L, open(OUT + 'live.json', 'w'))
    return L

def faults(l):
    """the map screen against the game's memory, as replay.py's say()"""
    O = []
    for f, e in l['at'].items():
        p, r = e.get('page'), e.get('ram')
        if not p or not r: O.append((int(f), 'no answer from the map screen')); continue
        px, py = (v - (1 << 32) if v >> 31 else v for v in (r['px'], r['py'])); rx, ry = r['left'] + (px >> 8), r['top'] + (py >> 8); over = r['state'] == 9 and 1 <= r['variant'] <= 5; bad = []
        if p['end'] != over: bad.append('an ending runs without THE END' if over else 'THE END shows where no ending runs')
        if r['state'] == 2 and r['step'] == 3 and r['hpm'] and abs(px) < 1 << 20:
            if not p['on']: bad += ['the map is off in play'] if r['rooms'] else []
            elif not r['shown'] or r['stage'] == 0x1F: bad += ['the map shows him where the game has no map'] if p['here'] else []
            elif (p['rx'], p['ry']) != (rx, ry): bad.append('the map has him at (%s, %s), the game at (%d, %d)' % (p['rx'], p['ry'], rx, ry))
            elif p['cell'] and r['engine'] != 3 and not any(p['cell'][3::4]): bad.append('his room (%d, %d) is not on the map' % (rx, ry))
            want = 'HP %d MP %d HEART %d %.1f%%' % (r['hp'], r['mp'], r['heart'], r['rooms'] * 1000 // 942 / 10)
            if p['on'] and p['strip'] != want: bad.append('the strip says "%s", the game "%s"' % (p['strip'], want))
        O += [(int(f), b + ' (%s)' % e['why']) for b in bad]
    return O


def tell(l):
    at = l['at']; c = [e['pace']['core'] for e in at.values() if e['pace']['core']['n']]; n = sum(x['n'] for x in c) or 1
    return '%-11s look %d: %s frames, %d stops, %.0f s; RAM at the end %s; core %.1f ms a frame (most %.0f); battery %d%% %.0f°; map screen faults %d; log lines %d%s' % (l['step'], l['look'], l.get('frames'), len(at), l['seconds'],
        {None: 'not compared', 0: 'the same'}.get(l.get('differs'), 'DIFFERS in %s bytes' % l.get('differs')), sum(x['n'] * x['mean'] for x in c) / n / 1000, max([x['most'] for x in c] or [0]) / 1000, l['power'][-1]['level'], l['power'][-1]['temp'], len(faults(l)), len(l['errors']),
        '; BROKE: ' + l['broke'][:300] if 'broke' in l else '; STUCK at %s' % l['stuck'] if 'stuck' in l else '')


if __name__ == '__main__':
    what, arg = sys.argv[1], sys.argv[2:]
    if what == 'setup': setup()
    elif what == 'play':
        a = App(); low = int(os.environ.get('LOW', '12'))
        for n in arg or ORDER:
            p = power()
            if p['level'] < low: print('the battery is at %d%%: stopping before %s' % (p['level'], n), flush=True); break
            l = play(a, n); print(tell(l), flush=True); [print('     %d: %s' % f, flush=True) for f in faults(l)[:6]]
            if 'broke' in l: a = App()
        if a.f: a.ask('stop')
        sh('am force-stop ' + PKG)
    elif what == 'live':
        a = App(); live(a, arg or ORDER); a.ask('stop'); sh('am force-stop ' + PKG)
    elif what == 'say':
        for n in arg or ORDER:
            if os.path.exists(OUT + n + '/log.json'): l = json.load(open(OUT + n + '/log.json')); print(tell(l)); [print('     %d: %s' % f) for f in faults(l)]
    elif what == 'clean': print(adb('uninstall', PKG, ok=True)); print(sh('ls -d %s 2>/dev/null; echo gone' % THERE[:-6], ok=True))
    else: print(__doc__)
