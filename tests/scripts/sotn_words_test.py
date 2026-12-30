#!/usr/bin/env python3
"""The launcher's words (0.39): on every page and at every screen size nothing the app says is cut short, no letter stands outside its box or the screen, and no row
moves as the pointer goes from one to the next: a note takes two lines at most where 38 letters fit in one (the Duo's lower screen), or its page keeps room for three.
  python3 tests/scripts/sotn_words_test.py TRACK1.bin [list]     (starts tests/menutest/serve.py itself; about a minute. list: every note with its lines at 38, 42, 49 and 58 letters)
With each setting both ways, and in the states a device can be in. Names from outside (a file's, a code's, a server's words) may be shortened, but not where a page can show
them whole: an achievement's text and a code's name are."""
import os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sotn_pointer_test import FILL, HERE, PAGES, SIZES, WORDS
PORT = '8776'; URL = 'http://127.0.0.1:' + PORT
SIZES = SIZES + [('Duo upper at 4:3', 1920, 1440, 1920 / 832), ('Konkr', 1920, 1080, 2.25), ('Pocket S', 2560, 1440, 3)]
LONG = 'Defeat Slogra and Gaibon in the Alchemy Laboratory without being hit once, using only the Short Sword and no sub-weapon, before the clock in the Marble Gallery has struck, and then save the game in the room below it'
# wrapC says when it leaves lines out, and which text that was; every note and line is kept for "list"
SPY = """()=>{ window.__w = {}; window.__cuts = {}; window.__said = {}; const st = App.state, w = wrapC, l = lines, al = App.raList;
 App.state = () => { const s = JSON.parse(st()); Object.assign(s, __w); return JSON.stringify(s); };
 App.raList = () => { const a = JSON.parse(al()); a.list[0].title = 'A Miserable Little Pile of Secrets, and What Came of It'; a.list[1].desc = '%s'; a.unlocked = 104; a.total = 121; a.points = 905; a.pointsTotal = 1060; return JSON.stringify(a); };
 wrapC = function(s, n, max){ const r = w(s, n, max), full = w(s, n).length; if (max && full > max) __cuts[s] = full + ' lines, room for ' + max + ', ends "' + r[r.length - 1].slice(-20) + '"'; return r; };
 lines = function(a){ if (a) (Array.isArray(a) ? a : [[a]]).forEach(([t]) => { __said[t] = 'line'; }); return l(a); };
 window.__all = () => document.querySelectorAll('.screen.on [data-note]').forEach(e => { if (e.dataset.note) __said[e.dataset.note] = e.dataset.key; }); }""" % LONG
# letters outside the screen or a box that cuts them, and where the rows are
LOOK = """()=>{ const s = document.querySelector('.screen.on'), out = new Set(), col = s.querySelector('.mcol'), body = s.querySelector('.body'), foot = s.querySelector('.foot');
 s.querySelectorAll('[data-t]').forEach(e => { const r = e.getBoundingClientRect(); if (!r.width || !e.dataset.t.trim()) return; let a = [0, innerWidth, 0, innerHeight], rolls = false;
  for (let p = e.parentElement; p; p = p.parentElement) { const c = getComputedStyle(p); if (c.overflowX === 'visible' && c.overflowY === 'visible') continue; const q = p.getBoundingClientRect(); a[0] = Math.max(a[0], q.left); a[1] = Math.min(a[1], q.right);
   if (/auto|scroll/.test(c.overflowY)) rolls = true; if (!rolls) { a[2] = Math.max(a[2], q.top); a[3] = Math.min(a[3], q.bottom); } }
  if (r.left < a[0] - .6 || r.right > a[1] + .6 || (!rolls && (r.top < a[2] - .6 || r.bottom > a[3] + .6))) out.add(e.dataset.t); });
 return [[...out], col && body ? Math.round((col.getBoundingClientRect().top + body.scrollTop) * 2) / 2 : null, !foot || foot.getBoundingClientRect().bottom <= innerHeight + .6]; }"""
FLIP = [{k: v} for k in ('resume', 'showAtStart', 'link', 'wide', 'wideFramed', 'mapDs', 'hires', 'hleBios', 'swapScreens', 'rewind', 'smooth', 'integer', 'muted', 'stickDpad') for v in (True, False)] + [
    {'layout': 1}, {'borders': 0}, {'borders': 1}, {'touchMode': 1}, {'padType': 2}, {'screen': 1}, {'screen': 2}, {'screen': 3}]
SET = ('settings', 'picture', 'effects', 'controls', 'system')
RA = {'on': True, 'game': 'Castlevania: Symphony of the Night', 'user': 'someone_with_a_long_name', 'points': 123456, 'unlocked': 104, 'total': 121, 'state': 'in'}
NAMES = ['Start with every relic and all eight spells known from the first room on', 'InfiniteHealthInfiniteMagicInfiniteHeartsAndEverySpellFromTheStart', 'Max hearts', 'A code out of mods.txt with a name that is longer than a line']
SERVER = 'The server could not be reached: failed to connect to retroachievements.org/104.26.1.20 (port 443) after 15000 ms'
# what a device can be in besides: (what, what the app's state says, which pages show it)
STATES = [('one screen', {'secondScreen': False}, SET), ('both halves', {'secondScreen': False, 'spanned': True}, SET), ('the map on this screen', {'secondScreen': False, 'linkOnPhone': True}, SET), ('a controller', {'controller': True}, ('controls',)),
    ('no effects here', {'fxFailed': True}, ('effects',)), ('a crash report', {'crash': 'CRASH REPORT IN ANDROID/DATA/COM.JACK.SOTNDUAL/FILES/REPORTS'}, ('launch',)), ('no card yet', {'card': {'exists': False}}, ('card',)),
    ('a card not formatted', {'card': {'exists': True, 'formatted': False}}, ('card',)), ('no codes', {'mods': []}, ('settings', 'mods')), ('codes with long names', {'mods': [{'id': str(i), 'name': n, 'on': i == 0, 'removable': i < 3} for i, n in enumerate(NAMES)]}, ('mods',)), ('ra, a name', {'ra': RA}, ('settings', 'ra', 'launch')), ('ra, no login', {'ra': {'on': True, 'state': 'failed', 'err': SERVER}}, ('ra',)),
    ('ra, not logged in', {'ra': {'on': False}}, ('ra', 'settings')), ('ra, no set', {'ra': dict(RA, game='', noSet=True, noSetWhy='RetroAchievements lists this disc as not working with its set.')}, ('ra',)),
    ('ra, the set did not load', {'ra': dict(RA, game='', gameErr=SERVER)}, ('ra',)), ('ra, the disc was not read', {'ra': dict(RA, game='', hashErr='The disc could not be read.')}, ('ra',))]
RESET = "()=>{ __run = false; __s = {}; __w = {}; pk.far = null; fd.on = false; delete __o.screen; delete __o.borders; refresh(); stack = ['s-launch']; show('s-launch'); }"

def run(size):
    name, W, H, dpr = size; bad = {}; n = 0
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--disable-gpu']); g = b.new_context(viewport={'width': round(W / dpr), 'height': round(H / dpr)}, device_scale_factor=dpr, has_touch=True).new_page(); err = []
        g.on('pageerror', lambda e: err.append(str(e))); g.goto(URL + '/menu/index.html'); g.wait_for_function("localStorage.getItem('sotnart')", timeout=60000); g.wait_for_timeout(700)
        for js in (FILL, WORDS, SPY): g.evaluate(js)
        def flaw(what, where): bad.setdefault(what, set()).add(where)
        def sweep(page, stay=True):
            nonlocal n; g.evaluate('__all()'); at = {}
            for i in range(g.evaluate('navItems().length')):
                key = g.evaluate("i=>{ const e = navItems()[i]; if (!e) return null; e.focus({preventScroll:true}); return e.dataset.key || e.id; }", i); out, top, foot = g.evaluate(LOOK); n += 1
                for t in out: flaw('outside its box: ' + t, page)
                if not foot: flaw('the foot line is off the screen', '%s > %s' % (page, key))
                if top is not None: at.setdefault(top, key)
            if page.startswith('mods, codes'):
                got = g.evaluate("[...document.querySelectorAll('.screen.on .lns')].map(e => [...e.querySelectorAll('[data-t]')].map(x => x.dataset.t).join(' '))")
                if got != NAMES: flaw('names not whole: ' + str(got), page)
            if len(at) > 1: flaw('the rows move by %s px' % (max(at) - min(at)), '%s > %s' % (page, ', '.join(map(str, at.values()))))
        for page, js in PAGES: g.evaluate(RESET); g.evaluate('()=>{' + js + '}'); g.wait_for_timeout(30); sweep(page)
        for o in FLIP:
            for page in SET: g.evaluate("([o, p])=>{ (%s)(); Object.assign(__o, o); refresh(); stack = ['s-launch', 's-settings']; go('s-' + p); }" % RESET, [o, page]); sweep('%s, %s' % (page, o))
            g.evaluate("o=>{ Object.keys(o).forEach(k => { delete __o[k]; }); }", o)
        for what, s, pages in STATES:
            for page in pages: g.evaluate("([s, p])=>{ (%s)(); __w = s; refresh(); if (p === 'ra') openRa(); else if (p !== 'launch') { stack = ['s-launch', 's-settings']; go('s-' + p); } }" % RESET, [s, page]); sweep('%s, %s' % (page, what))
        g.evaluate("()=>{ (%s)(); localStorage.removeItem('sotnhall'); refresh(); go('s-settings'); }" % RESET); sweep('settings, no signed runs')
        for s, how in g.evaluate('()=>Object.entries(__cuts)'): flaw('cut short, %s: %s' % (how, s), 'a line')
        said = g.evaluate("()=>Object.entries(__said).map(([s, k]) => [s, k, [38, 42, 49, 58].map(n => wrapC(s, n).length)])"); per = g.evaluate('lineLen()')
        for e in err[:3]: flaw('an error: ' + e, 'the page')
        b.close()
    return name, per, n, bad, said

if __name__ == '__main__':
    srv = subprocess.Popen([sys.executable, HERE + '/menutest/serve.py', os.environ.get('ASSETS') or os.path.join(os.path.dirname(HERE), 'app/assets'), sys.argv[1], PORT], stderr=subprocess.DEVNULL); time.sleep(.6); flaws = 0
    try:
        with ThreadPoolExecutor(5) as ex:
            for name, per, n, bad, said in ex.map(run, SIZES):
                print('%s %s, %d letters a line: %d items' % ('FAIL' if bad else 'PASS', name, per, n)); flaws += len(bad)
                for k, v in sorted(bad.items()): print('       %s   [%s%s]' % (k, '; '.join(sorted(v)[:3]), '; and %d more' % (len(v) - 3) if len(v) > 3 else ''))
                if 'list' in sys.argv[2:] and name == 'Duo lower':
                    for s, k, c in sorted(said, key=lambda r: (-r[2][0], r[1])): print('       %s  %-10s %s' % (' '.join(map(str, c)), k, s))
    finally: srv.kill()
    print('%d flaws' % flaws if flaws else 'all passed'); sys.exit(1 if flaws else 0)
