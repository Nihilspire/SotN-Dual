"""tests/pc: the app in a window of this PC, both of a handheld's screens at once, to play and to look at. It builds what is older than the source, starts the app with a phone of
its own that stays (<work>/pc/home: saves, states and settings are kept between starts) and opens the window; with the window shut the app ends by itself.
python3 tests/pc/live.py [duo|thor|one] [--no-window] [--no-build]      then http://127.0.0.1:47067/ in any browser of this PC"""
import json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(0, HERE + '/../app')
import app as rig
from app import OUT, ROOT, WORK, real
PORT = int(os.environ.get('PC_PORT', 47067))
rig.SCREENS['one'] = [(1920, 1080, 1920 / 832)]
C = '/mnt/c'       # Windows' drive, as WSL shows it
BROWSERS = [C + '/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', C + '/Program Files/Microsoft/Edge/Application/msedge.exe', C + '/Program Files/Google/Chrome/Application/chrome.exe']
# a browser for this one page. Edge signs a new profile in by itself with the PC's account and brings in that account's extensions, and those open windows of their own
PLAIN = ['--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-component-extensions-with-background-pages', '--disable-default-apps', '--disable-sync', '--allow-browser-signin=false',
         '--disable-background-networking', '--disable-search-engine-choice-screen', '--disable-features=msForceBrowserSignIn,msImplicitSignin']


def newest(*tops):
    t = 0
    for top in tops:
        for d, _, f in os.walk(top): t = max([t] + [os.path.getmtime(d + '/' + n) for n in f])
    return t
def build():
    """what is built, up to date with the source"""
    done = OUT + '/pc/tape.js'; core = os.path.expanduser('~/' + rig.GAME['CORE'])
    if not os.path.exists(core): sys.exit('the test core is missing: build it first (BUILDING.md)')
    if not os.path.exists(real()): sys.exit('no disc at %s/disc/disc1.chd' % WORK)
    if os.path.exists(done) and os.path.getmtime(done) > max(newest(ROOT + '/app/src', ROOT + '/app/jni', ROOT + '/tests/app', HERE), os.path.getmtime(core)): return
    print('Building ...', flush=True); r = subprocess.run(['bash', HERE + '/build.sh'], capture_output=True, text=True)
    if r.returncode: sys.exit(r.stdout[-3000:] + r.stderr[-3000:])


def main():
    k = [x for x in sys.argv[1:] if not x.startswith('--')]; home = WORK + '/pc/home'; keep = WORK + '/pc/device'; os.makedirs(home, exist_ok=True)
    from pc import Pc, PC
    class Live(Pc):
        JVM = ['-Drig.gl=tape', '-Drig.pc=' + PC, '-Djava.net.preferIPv4Stack=true']      # WSL shows Windows only what listens in plain IPv4
        def sync(s): return []                          # its pages are the window's
    dev = k[0] if k else open(keep).read() if os.path.exists(keep) else 'duo'
    if '--no-build' not in sys.argv: build()
    shown = '--no-window' in sys.argv
    while True:
        open(keep, 'w').write(dev); a = Live(dev, home=home, prefs=None if os.path.exists(home + '/prefs/%s.json' % rig.PREFS) else {}, hand=dev, port=PORT, wire=PORT + 1, wait=30, title=rig.GAME.get('TITLE', rig.NAME + ' Dual'))
        print('The app runs as a %s: http://127.0.0.1:%d/   Close its window to end it.' % ({'duo': 'Pocket Duo', 'thor': 'Thor', 'one': 'one-screen handheld'}[dev], PORT), flush=True)
        if not shown:
            shown = True; b = next((b for b in BROWSERS if os.path.exists(b)), None)
            if b: subprocess.Popen([b, '--app=http://127.0.0.1:%d/' % PORT, '--user-data-dir=' + profile(), '--autoplay-policy=no-user-gesture-required', *PLAIN, '--window-size=1500,1400'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else: print('No Edge or Chrome found: open the address above yourself.')
        to = None
        for l in a.p.stdout:
            if l.startswith('DEVICE '): to = l.split()[1]
            elif l.strip() and not l.startswith('CLOSED'): print(l.rstrip(), flush=True)
        a.p.wait(); a.close(keep=True)
        if to is None: break
        dev = to if to in rig.SCREENS else dev; time.sleep(.3)
def profile():
    """a browser profile of its own, or the window would join the one that's open, with that one's settings"""
    d = subprocess.run(['cmd.exe', '/c', 'echo %LOCALAPPDATA%'], capture_output=True, text=True, cwd=C).stdout.strip()
    return d + '\\' + rig.NAME + ' Dual PC'


if __name__ == '__main__':
    try: main()
    except KeyboardInterrupt: pass
