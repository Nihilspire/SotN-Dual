#!/usr/bin/env python3
"""The two app tours (0.31, Dual Playbook 14): the launcher's (menu/index.html) and the map screen's (link/index.html), the card of both from
menu/tour.js, in headless Chromium.
  python3 tests/scripts/sotn_tour_test.py TRACK1.bin [OUTDIR] [shapes] [play] [words]      (WSL; starts tests/menutest/serve.py itself)
shapes: every step in every case at every device's size: the card is on the screen and off its frame, the frame is round its part, the words
        are whole, the letters large enough and the buttons big enough for a finger.
play:   when each tour starts, waits, hides, comes back and ends, with real touches and the pad's keys.
words:  prints each tour as it reads, case by case.
All three without a name. The map screen is fed RAM dumps of the game (sotn_map_probe.py makes them). OUTDIR's pictures hold game art: local only."""
import io, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = '8776'; URL = 'http://127.0.0.1:' + PORT
PARTS = [a for a in sys.argv[2:] if a in ('shapes', 'play', 'words')] or ['shapes', 'play', 'words']
OUT = ([a for a in sys.argv[2:] if a not in ('shapes', 'play', 'words')] + [None])[0]
DUO = 1920 / 832
MENU = [('Duo upper', 1920, 1080, DUO), ('Duo lower', 1280, 960, 2), ('Thor upper', 1920, 1080, 3), ('Thor lower', 1240, 1080, 3), ('Pocket S', 2560, 1440, 3),
        ('beside the game', 960, 1080, DUO), ('phone across', 2400, 1080, 2.625), ('phone upright', 1080, 2400, 2.625), ('small 4-3', 640, 480, 1.5)]
LINK = [('Duo lower', 1280, 960, 2, 0), ('Duo upper, swapped', 1920, 1080, DUO, 0), ('Thor lower', 1240, 1080, 3, 0), ('beside the game', 960, 1080, DUO, 0), ('small 4-3', 640, 480, 1.5, 0),
        ('Duo, one screen', 1920, 1080, DUO, 1), ('Thor, one screen', 1920, 1080, 3, 1), ('Pocket S, one screen', 2560, 1440, 3, 1), ('phone, one screen', 2400, 1080, 2.625, 1)]
DISC, GONE = [{'name': 'Castlevania - Symphony of the Night (USA).cue', 'ok': ok, 'path': '/x.cue'} for ok in (True, False)]; OUT_ = {**GONE, 'card': True, 'out': True}   # the last: on an SD card that isn't in
PLACE = {'t': 1766000000000, 'disc': 0}; SLOTS = [{'t': 1766000000000, 'img': '', 'w': 256, 'h': 240}, {'t': 0}, {'t': 0}, {'t': 0}]
RA = {'on': True, 'game': 'Castlevania: Symphony of the Night', 'user': 'someone', 'points': 1, 'unlocked': 2, 'total': 5, 'state': 'in'}
BASE = {'storage': True, 'discs': [DISC, {}], 'secondScreen': True, 'controller': True, 'opts': {}}
CASES = {   # the launcher as it can be: what App.state() says, over BASE
    'first start': {'storage': False, 'discs': [{}, {}]}, 'Android no longer asks': {'storage': False, 'allowIn': 'Files and media', 'discs': [{}, {}]}, 'no disc': {'discs': [{}, {}]}, 'disc gone': {'discs': [GONE, {}], 'resume': PLACE, 'slots': SLOTS}, 'its card is out': {'discs': [OUT_, {}], 'resume': PLACE, 'slots': SLOTS},
    'disc ready': {}, 'everything': {'resume': PLACE, 'slots': SLOTS, 'ra': RA}, 'place not kept': {'resume': PLACE, 'opts': {'resume': False}},
    'map over the game': {'secondScreen': False, 'opts': {'layout': 1}}, 'beside the game': {'secondScreen': False, 'linkOnPhone': True}, 'one screen': {'secondScreen': False}, 'map off': {'opts': {'link': False}},
    'touch controls': {'controller': False}, 'no touch controls': {'controller': False, 'opts': {'touchMode': 2}}}
WRAP = """()=>{ const st = App.state; window.__s = {}; window.__calls = []; App.state = () => { const s = JSON.parse(st()), o = Object.assign(s.opts, __s.opts); s.version = '0.0'; Object.assign(s, __s); s.opts = o; return JSON.stringify(s); };
 ['start', 'continueGame', 'exitApp', 'resume', 'requestStorage', 'startFromSlot', 'pickFile'].forEach(k => { App[k] = () => { __calls.push(k); }; }); }"""
# what is wrong with the card on the screen now. part: what the step is about, a selector; ring: marked in another way
AUDIT = """([part, room]) => { const L = document.getElementById('tour'), c = L && L.className === 'on' && L.querySelector('.tcard'); if (!c) return ['no card'];
 const R = e => e.getBoundingClientRect(), o = R(L), k = R(c), bad = [], say = (x, m) => { if (x) bad.push(m); }, px = v => Math.round(v * 10) / 10;
 const out = (a, b, m) => a.left < b.left - m || a.top < b.top - m || a.right > b.right + m || a.bottom > b.bottom + m, hit = (a, b) => a.left < b.right - .5 && a.right > b.left + .5 && a.top < b.bottom - .5 && a.bottom > b.top + .5;
 const inf = tourUI.info(), f = L.querySelector('.tfr'), fr = f.style.display === 'none' ? null : R(f), dim = L.querySelector('.tdim').style.display !== 'none';
 say(out(k, {left: Math.max(0, o.left), top: Math.max(0, o.top), right: Math.min(innerWidth, o.right), bottom: Math.min(innerHeight, o.bottom)}, -1), 'the card runs off the screen'); say(!!fr === dim, 'dimmed twice or not at all');
 const p = room ? tourHere() : part && R(document.querySelector(part));
 if (part || room) { if (!fr) bad.push('no frame'); else { say(hit(fr, k), 'the card covers its frame'); say(out(fr, o, .5), 'the frame runs off the screen');
   say(Math.abs(fr.left - Math.max(o.left + 4, p.left) + 4) > 1 || Math.abs(fr.right - Math.min(o.right - 4, p.right) - 4) > 1 || Math.abs(fr.top - Math.max(o.top + 4, p.top) + 4) > 1 || Math.abs(fr.bottom - Math.min(o.bottom - 4, p.bottom) - 4) > 1, 'the frame is not round its part'); } } else say(fr, 'a frame round nothing');
 if (room) { const m = R(map), d = devicePixelRatio, b = st.room, q = {left: m.left + b[0] / d, top: m.top + b[1] / d, right: m.left + (b[0] + b[2]) / d, bottom: m.top + (b[1] + b[2]) / d}; say(!fr || out(q, fr, -2), 'his room is not in the frame'); }
 const w = [...c.querySelectorAll('.twd .g')], all = [...c.querySelectorAll('.g')], inner = {left: k.left + 3, top: k.top + 3, right: k.right - 3, bottom: k.bottom - 3}, s = Math.min(...all.map(e => R(e).width));
 say(w.length !== inf.words.replace(/ /g, '').length, 'letters missing'); say([...inf.title + inf.words].some(x => x !== ' ' && !GL[x]), 'a sign the font has not'); say(all.some(e => out(R(e), inner, 0)), 'letters outside the card'); say(s < 6, 'letters of ' + px(s) + ' px');
 const kids = [...c.children].map(R); say(kids.some((a, i) => kids.some((b, j) => j > i && hit(a, b))), 'parts of the card overlap'); const h = [...c.querySelectorAll('.thd .t')].map(R); say(hit(h[0], h[1]), 'the title runs into its number');
 const ws = [...c.querySelectorAll('.twd .t')].map(R); say(ws.some((a, i) => i && hit(a, ws[i - 1])), 'words overlap');
 const b = [...c.querySelectorAll('.tbn')]; say(b.length !== 2, b.length + ' buttons'); b.forEach(e => { const r = R(e); say(r.width < 47.5 || r.height < 47.5, 'a button of ' + px(r.width) + ' x ' + px(r.height) + ' px'); say(out(R(e.firstChild), r, 0), 'a button too small for its word'); });
 return bad; }"""
# ALLOW FILE ACCESS on the launcher, with no tour over it: its note, and what is wrong with the line that shows it
NOTE = """()=>{ const e = document.querySelector('#s-launch [data-key="allow"]'), l = document.querySelector('#s-launch .line'), f = document.querySelector('#s-launch .foot'), R = x => x.getBoundingClientRect(), bad = []; e.blur(); e.focus();
 const n = e.dataset.note, rows = [...l.children].filter(d => d.querySelector('.g')), g = [...l.querySelectorAll('.g')].map(R), room = parseFloat(getComputedStyle(l).minHeight);
 if (rows.reduce((a, d) => a + d.querySelectorAll('.g').length, 0) !== n.length - rows.length + 1) bad.push('letters missing'); if ([...n].some(x => x !== ' ' && !GL[x])) bad.push('a sign the font has not');
 if (rows.length > 2 || R(l).height > room + 1) bad.push(rows.length + ' lines, or more room than is kept for them'); if (g.some(r => r.left < 0 || r.right > innerWidth || r.bottom > R(f).top + 1) || R(f).bottom > innerHeight + 1) bad.push('it runs off its place'); return [n, bad]; }"""
LOOK = "()=>{ const i = tourUI.info(); return {pos: i.pos, zoom: document.querySelector('#tour .twd').style.zoom || '1', lines: new Set([...document.querySelectorAll('#tour .twd .t')].map(e => Math.round(e.getBoundingClientRect().top))).size}; }"

class Page:
    def __init__(s, ctx, addr):
        s.g = ctx.new_page(); s.err = []; s.miss = []; s.g.on('pageerror', lambda e: s.err.append(str(e))); s.cdp = ctx.new_cdp_session(s.g); s.g.goto(URL + addr); s.ev = s.g.evaluate; s.wait = s.g.wait_for_timeout
    def tap(s, x, y, n=1):
        for i in range(n):
            s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]}); s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); s.wait(60)
    def mid(s, q): return s.ev("q=>{ const r = document.querySelector(q).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }", q)
    def press(s, name, n=1):
        q = '#tour .tbn[aria-label="%s"]' % name
        if s.ev("q=>!!document.querySelector(q)", q): s.tap(*s.mid(q), n)
        else: s.miss.append(name)
    def shot(s): return Image.open(io.BytesIO(s.g.screenshot())).convert('RGB')
def context(b, W, H, dpr): return b.new_context(viewport={'width': round(W / dpr), 'height': round(H / dpr)}, device_scale_factor=dpr, has_touch=True)
def menu(ctx):   # the launcher, its art read from the disc, its tour not yet seen
    p = Page(ctx, '/menu/index.html?tour'); p.g.wait_for_function("localStorage.getItem('sotnart')", timeout=60000); p.wait(500); p.ev(WRAP); return p
def link(ctx, tag, panel, more=''):
    p = Page(ctx, '/link/index.html?tour&ram=%s%s%s' % (tag, '&panel=1' if panel else '', more)); p.g.wait_for_function("document.body.classList.contains('map')"); p.wait(300); return p
CLOCK = "()=>{ let t = 5000; clearInterval(window.__ck); window.__ck = setInterval(() => __poke(0x8003C998, t += 6), 100); }"   # the game's own clock runs
def sheet(name, pics):   # one picture of all the steps
    if not OUT or not pics: return
    w = 640; ims = [p.resize((w, round(p.height * w / p.width)), Image.LANCZOS) for p in pics]; n = 3 if len(ims) > 4 else 2; h = max(i.height for i in ims); s = Image.new('RGB', (n * w + (n - 1) * 6, -(-len(ims) // n) * (h + 6)), (90, 90, 90))
    for i, im in enumerate(ims): s.paste(im, (i % n * (w + 6), i // n * (h + 6)))
    s.save(os.path.join(OUT, name + '.png'))

def shapes_menu(size):
    name, W, H, dpr = size; bad, n, look, words = [], 0, [], {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--disable-gpu']); p = menu(context(b, W, H, dpr))
        for case, over in CASES.items():
            p.ev("s=>{ __s = s; refresh(); _menuTourGo(0); }", {**BASE, **over}); steps = p.ev('_menuTour().steps'); pics = []; words[case] = [s[1:3] for s in steps]
            for i, s in enumerate(steps):
                p.ev('i=>_menuTourGo(i)', i); n += 1; r = p.ev(AUDIT, ['#s-launch [data-key="%s"]' % s[3] if s[3] else None, False]); look.append(p.ev(LOOK))
                if s[3] and p.ev("k=>{ const e = document.querySelector('#s-launch [data-key=\"' + k + '\"]'); return e.getAttribute('aria-label').replace(/:.*/, ''); }", s[3]) != s[1]: r.append('its title is not the button\'s name')
                bad += [('%s, %s' % (case, s[1]), x) for x in r]
                if OUT: pics.append(p.shot())
            sheet('launcher, %s, %s' % (name, case), pics); p.ev('_menuTourGo(-1)')
        bad += [('page error', e) for e in p.err[:3]]; b.close()
    return name, n, bad, look, words
def shapes_link(size):
    name, W, H, dpr, panel = size; bad, n, look, words = [], 0, [], {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--disable-gpu']); ctx = context(b, W, H, dpr); menu(ctx).g.close()
        for case, tag in (('spells known', '1782'), ('no spells yet', '2666')):
            p = link(ctx, tag, panel); rail = panel and p.ev("()=>{ railOpen(true); }")
            for view in ('near', 'whole'):
                p.ev("v=>{ view = v; hint(); draw(); _linkTourGo(0); }", view); p.wait(320 if panel else 40); steps = p.ev('_linkTour().steps'); pics = []; words[case + (', one screen' if panel else '')] = [s[1:3] for s in steps]
                part = {'strip': '#strip', 'view': '#hint', 'tabs': '#tabs', 'spells': '#spells .spr' if tag == '1782' else '#spnone'}
                for i, s in enumerate(steps):
                    p.ev('i=>_linkTourGo(i)', i); n += 1; r = p.ev(AUDIT, [part.get(s[0]), s[0] == 'here']); look.append(p.ev(LOOK))
                    if p.ev('tab') != s[3]: r.append('on the wrong tab')
                    if s[0] == 'arrow' and p.ev("()=>{ const r = railBtn.getBoundingClientRect(); return !getComputedStyle(railBtn).boxShadow.includes('rgb(255, 210, 60)') || r.left < 2 || r.right > innerWidth; }"): r.append('the arrow is not marked')
                    bad += [('%s, %s, %s' % (case, view, s[1]), x) for x in r]
                    if OUT and view == 'near': p.wait(140); pics.append(p.shot())
                sheet('map screen, %s, %s' % (name, case), pics); p.ev('_linkTourGo(-1)')
            bad += [('page error', e) for e in p.err[:3]]; p.g.close()
        b.close()
    return name, n, bad, look, words

def play_menu(size, res):
    name, W, H, dpr = size; t = lambda what, ok, info='': res.append(('launcher, %s: %s' % (name, what), bool(ok), info))
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--disable-gpu']); ctx = context(b, W, H, dpr); p = menu(ctx); T = lambda: p.ev('_menuTour()'); S = lambda s: p.ev("s=>{ __s = s; refresh(); }", {**BASE, **s}); key = lambda k, held=False: p.ev("([k, h])=>navKey(k, h)", [k, held])
        t('starts by itself', T()['on'] and T()['i'] == 0 and not T()['seen']); S({'storage': False, 'discs': [{}, {}]}); k = len(T()['steps'])
        q = p.mid('[data-key="settings"]'); p.tap(*q); t('a tap on a button under it does nothing', p.ev('cur()') == 's-launch' and T()['i'] == 0)
        p.press('NEXT'); t('NEXT', T()['i'] == 1 and T()['steps'][1][0] == 'allow'); p.press('BACK'); t('BACK', T()['i'] == 0); key('ok'); key('right'); t('A and right go on', T()['i'] == 2 and T()['steps'][2][0] == 'discs'); key('left'); key('up'); key('down'); key('start'); t('left goes back, up, down and START do nothing', T()['i'] == 1 and not p.ev('__calls'))
        no = {'storage': False, 'discs': [{}, {}]}; card = lambda: T()['steps'][T()['i']]; t('file access: the card says that Android asks', card()[0] == 'allow' and 'Allow when Android asks' in card()[2] and 'settings' not in card()[2], card())
        S({**no, 'allowIn': 'Files'}); t('Android no longer asks: the same card, now with the way through its settings', T()['i'] == 1 and card()[0] == 'allow' and 'settings: choose Permissions there, then Files, and allow it' in card()[2] and 'asks' not in card()[2] and T()['card']['words'] == card()[2], card()); S(no)
        key('ok'); [key('ok', True) for _ in range(6)]; t('a button held down counts once', T()['i'] == 2)
        S({}); s = T(); t('the disc found meanwhile: the same step, further on', s['steps'][s['i']][0] == 'discs' and s['steps'][s['i']][1] == 'CHANGE DISC' and len(s['steps']) < k, s['i'])
        p.ev("()=>{ __s.running = true; openPause(); }"); t('a game\'s pause menu takes it away, unseen', not T()['on'] and not T()['seen'] and p.ev("document.getElementById('tour').className") != 'on')
        p.ev("()=>{ __s.running = false; openLauncher(); }"); p.wait(60); t('back in the launcher it starts again', T()['on'] and T()['i'] == 0)
        key('back'); p.wait(300); t('B on the first step is SKIP', not T()['on'] and T()['seen'] and p.ev("document.getElementById('tour').className") == ''); t('the pointer is on the launcher after it', p.ev("document.activeElement.dataset.key") == 'start', p.ev("document.activeElement.dataset.key"))
        p.ev('refresh()'); t('it stays away', not T()['on'])
        for row in ('', 'Storage', 'Files and media', 'Files'):   # the button itself: its note is whole and in its place, and a press asks the app
            S({**no, 'allowIn': row}); n, bad = p.ev(NOTE); t('ALLOW FILE ACCESS, %s: its note' % (row or 'Android asks'), not bad and (n == 'Opens Android\'s settings. Under Permissions, allow %s.' % row if row else n == 'The app needs it to find and read your disc.'), (n, bad)); p.wait(40)
            p.tap(*p.mid('#s-launch [data-key="allow"]')); t('... and a press asks the app once', p.ev('__calls.splice(0)') == ['requestStorage'] and p.ev('cur()') == 's-launch')
        S(no); p.ev("()=>{ go('s-discs'); }"); p.wait(40); p.tap(*p.mid('#s-discs [data-key="pick0"]')); t('PICK DISC without file access opens Android\'s picker all the same', p.ev('__calls.splice(0)') == ['pickFile'] and p.ev('cur()') == 's-discs'); p.ev('back()'); S({})
        p.ev("()=>{ go('s-settings'); go('s-system'); }"); p.wait(40); e = p.ev("()=>{ const e = document.querySelector('#s-system [data-key=apptour]'); if (!e) return null; e.scrollIntoView({block: 'nearest'}); return e.getAttribute('aria-label'); }"); t('SYSTEM has APP TOUR', e == 'APP TOUR' and p.ev("!document.querySelector('#s-system [data-key=maptour]')")); p.wait(40); p.tap(*p.mid('#s-system [data-key="apptour"]')); p.wait(60)
        t('APP TOUR shows it again, on the launcher', T()['on'] and T()['i'] == 0 and p.ev('cur()') == 's-launch')
        for _ in range(len(T()['steps']) - 1): p.press('NEXT')
        s = T(); t('the last step has DONE', s['i'] == len(s['steps']) - 1 and [x[0] for x in s['card']['buttons']] == ['BACK', 'DONE']); x, y = p.mid('#tour .tbn[aria-label="DONE"]')
        p.ev("([x, y])=>{ const e = document.createElement('div'); e.id = 'under'; e.style.cssText = 'position:fixed;z-index:30;width:60px;height:60px;left:' + (x - 30) + 'px;top:' + (y - 30) + 'px'; e.onclick = () => __calls.push('under'); document.body.appendChild(e); }", [x, y]); p.tap(x, y, 2)
        t('DONE, tapped twice, ends it and presses nothing under it', not T()['on'] and T()['seen'] and p.ev('cur()') == 's-launch' and not p.ev('__calls'), p.ev('__calls')); p.wait(300); p.tap(x, y); t('then taps go through', p.ev('__calls') == ['under'], p.ev('__calls')); p.ev("()=>{ under.remove(); __calls.length = 0; }")
        p.ev("()=>{ tourAgain(); for (let i = 0; i < 40 && _menuTour().on; i++) navKey('ok'); navKey('ok', true); navKey('ok', true); }"); t('A held through the end presses nothing', not T()['on'] and not p.ev('__calls')); key('ok'); p.wait(40); t('and the next press counts', len(p.ev('__calls')) == 1 or p.ev('cur()') != 's-launch', p.ev('__calls')); p.ev("()=>{ __calls.length = 0; stack = ['s-launch']; show('s-launch'); }")
        # the map screen's row, only where that screen is
        rows = "()=>{ stack = ['s-pause']; refresh(); show('s-pause'); go('s-settings'); go('s-system'); const e = document.querySelector('#s-system [data-key=maptour]'); return [e && e.getAttribute('aria-label'), !!document.querySelector('#s-system [data-key=apptour]')]; }"
        for what, over, want in (('a second screen', {}, True), ('the panel', {'secondScreen': False, 'panel': True, 'opts': {'layout': 1}}, True), ('the map beside the game', {'secondScreen': False, 'linkOnPhone': True}, True), ('one screen', {'secondScreen': False}, False), ('LINK off', {'opts': {'link': False}}, False)):
            S({**over, 'running': True}); r = p.ev(rows); t('in a game, %s: %s' % (what, 'MAP SCREEN TOUR' if want else 'no row'), r == ['MAP SCREEN TOUR' if want else None, False], r)
        S({'running': True}); p.ev(rows); p.wait(40); p.ev("()=>{ const e = document.querySelector('#s-system [data-key=maptour]'); e.scrollIntoView({block: 'nearest'}); e.click(); }"); t('MAP SCREEN TOUR asks for it and goes back to the game', p.ev("localStorage.getItem('sotnlinktour')") == 'again' and p.ev('__calls') == ['resume'])
        p.ev("()=>{ localStorage.removeItem('sotnmenutour'); }"); p2 = Page(ctx, '/menu/index.html?tour'); p2.wait(300); t('not seen: it starts with the page', p2.ev('_menuTour().on')); p2.press('SKIP'); p2.g.reload(); p2.wait(300); t('SKIP: it doesn\'t', not p2.ev('_menuTour().on')); t('no errors, every button there', not p.err + p2.err + p.miss + p2.miss, p.err + p2.err + p.miss + p2.miss); b.close()
def play_link(size, res):
    name, W, H, dpr, panel = size; t = lambda what, ok, info='': res.append(('map screen, %s: %s' % (name, what), bool(ok), info))
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--disable-gpu']); ctx = context(b, W, H, dpr); menu(ctx).g.close(); p = link(ctx, '1782', panel); T = lambda: p.ev('_linkTour()'); up = "()=>_linkTour().up"
        p.ev("()=>{ localStorage.setItem('sotntab', 'spells'); setTab('spells'); }"); p.ev(CLOCK)
        if panel: p.wait(3700); t('it waits for the panel', not T()['on'] and T()['seen'] is None); p.tap(*p.mid('#railBtn')); p.wait(300)
        p.g.wait_for_function(up, timeout=9000); t('and starts when the panel is out' if panel else 'starts by itself', not panel or p.ev('railIsOpen'))
        t('starts at its first step, on the map', T()['i'] == 0 and T()['tab'] == 'map' and p.ev("localStorage.getItem('sotntab')") == 'spells')
        v = p.ev('view'); p.tap(*p.mid('#mapwin')); p.tap(*p.mid('#tabs [data-t="spells"]')); t('taps on the map and the tabs do nothing', p.ev('view') == v and T()['tab'] == 'map' and T()['i'] == 0)
        p.press('NEXT'); p.press('NEXT'); t('NEXT', T()['i'] == 2); p.press('BACK'); t('BACK', T()['i'] == 1); p.press('NEXT'); i = T()['i']
        p.ev("()=>{ window.__run = XenoLink.running; XenoLink.running = () => false; clearInterval(__ck); }"); p.wait(600); p.press('NEXT'); t('it goes on while the game is paused', T()['up'] and T()['i'] == i + 1); p.press('BACK'); p.ev("()=>{ XenoLink.running = __run; }"); p.ev(CLOCK)
        p.ev("__ram('end5')"); p.g.wait_for_function("document.body.classList.contains('end')"); p.wait(60); t('an ending\'s card hides it, unseen', T()['on'] and not T()['up'] and T()['seen'] is None and p.ev("document.getElementById('tour').className") != 'on')
        p.ev("()=>{ END.live = false; endClose(); END = null; localStorage.removeItem('sotnend'); __ram('1782'); }"); p.wait(700)
        if panel: t('nor does it show with the panel shut', not T()['up']); p.ev('railOpen(true)')
        p.wait(350); t('then it is back at the same step', T()['up'] and T()['i'] == i, T()['i'])
        if panel: x = p.mid('#railBtn'); p.tap(*x); p.wait(400); t('the arrow takes it away with the panel', not T()['up'] and T()['on']); p.tap(*p.mid('#railBtn')); p.wait(400); t('and brings it back', T()['up'] and T()['i'] == i)
        w = p.g.viewport_size; p.g.set_viewport_size({'width': w['height'], 'height': w['width']}); p.wait(350); r = p.ev(AUDIT, [None, True]); t('turned round, it is drawn again', T()['i'] == i and not r, r); p.g.set_viewport_size(w); p.wait(350)
        ids = [s[0] for s in T()['steps']]
        while T()['steps'][T()['i']][0] != 'spells': p.press('NEXT')
        t('SPELLS shows that tab', T()['tab'] == 'spells' and p.ev("localStorage.getItem('sotntab')") == 'spells'); p.tap(*p.mid('#spells .spr')); t('a tap on a spell under it casts nothing', p.ev('window.__cast') is None); p.press('NEXT'); t('and the map is back after it', T()['tab'] == 'map')
        while T()['i'] < len(ids) - 1: p.press('NEXT')
        x, y = p.mid('#tour .tbn[aria-label="DONE"]'); p.tap(x, y, 2); t('DONE, tapped twice, ends it and presses nothing under it', not T()['on'] and T()['seen'] == '1' and p.ev('view') == v and p.ev('window.__cast') is None)
        t('the player\'s tab is back', T()['tab'] == 'spells'); p.wait(3600); t('it stays away', not T()['on'])
        if panel: p.ev('railOpen(false)')
        p.wait(300); p.ev("()=>{ localStorage.setItem('sotnlinktour', 'again'); }"); p.wait(700); t('asked for in the menu, it starts at once', T()['up'] and T()['i'] == 0 and T()['seen'] == '1' and (not panel or p.ev('railIsOpen')))
        p.press('NEXT'); p.ev("()=>{ localStorage.setItem('sotnlinktour', 'again'); }"); p.wait(400); t('asked for while it is on, it starts over', T()['up'] and T()['i'] == 0); p.press('SKIP'); p.wait(60); t('SKIP ends it', not T()['on'] and T()['tab'] == 'spells'); t('no errors, every button there', not p.err + p.miss, p.err + p.miss); b.close()
def play_calm(_, res):   # at one size: what keeps the map screen's tour waiting, each on a page of its own, all at the same time
    t = lambda what, ok, info='': res.append(('map screen: ' + what, bool(ok), info)); on = "()=>{ still.t = 0; __t1 = 0; window.__t0 = performance.now(); }"
    WAIT = {'he walks': "setInterval(() => __poke(0x800973F0, 60 + Date.now() / 50 % 40), 40)", 'the game\'s clock stands': 'clearInterval(__ck)', 'the game\'s menu is up': '__poke(0x800974A4, 1)', 'a scene': '__poke(0x8003C8B8, 0)',
            'at a door': '__poke(0x8003C9A4, 3)', 'an area loads': '__poke(0x80073060, 6)', 'the title': '__poke(0x8003C734, 1)', 'nothing': '0'}
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--disable-gpu']); ctx = context(b, 1280, 960, 2); menu(ctx).g.close(); pages = {}
        for k, js in WAIT.items():
            q = pages[k] = link(ctx, '1782', 0); q.ev(CLOCK); q.ev("()=>{ " + js + "; window.__t1 = 0; setInterval(() => { if (!__t1 && _linkTour().on) __t1 = performance.now(); }, 20); }"); q.ev(on)
        pages['nothing'].wait(4300)
        for k, q in pages.items():
            d = q.ev('__t1 ? Math.round(__t1 - __t0) : 0')
            if k == 'nothing': t('calm play: it starts after 3 seconds', 2900 < d < 3900, d)
            else: t('it waits: ' + k, not d, d)
        q = pages['the game\'s menu is up']; q.ev('__poke(0x800974A4, 0)'); q.ev(on); q.wait(4300); d = q.ev('__t1 ? Math.round(__t1 - __t0) : 0'); t('and starts 3 seconds after', 2900 < d < 3900, d); b.close()

def played(f, size):
    res = []
    try: f(size, res)
    except Exception as e: res.append(('%s, %s: stopped after "%s"' % (f.__name__, size and size[0], res[-1][0] if res else ''), False, str(e).split('\n')[0]))
    return res

def crowd():   # how many browsers at once: one for each GB that is free, as other work may share the machine
    try: return max(2, min(9, int(next(l for l in open('/proc/meminfo') if l.startswith('MemAvailable')).split()[1]) // 1000000))
    except OSError: return 4

if __name__ == '__main__':
    if OUT: os.makedirs(OUT, exist_ok=True)
    srv = subprocess.Popen([sys.executable, HERE + '/menutest/serve.py', os.path.join(os.path.dirname(HERE), 'app/assets'), sys.argv[1], PORT]); time.sleep(.6); flaws = 0; T0 = time.time(); said = {}
    try:
        with ThreadPoolExecutor(crowd()) as ex:
            if 'shapes' in PARTS or 'words' in PARTS:
                a = [('launcher', ex.submit(shapes_menu, s)) for s in MENU] + [('map screen', ex.submit(shapes_link, s)) for s in LINK]
                for tour, f in a:
                    name, n, bad, look, words = f.result(); said.setdefault(tour, {}).update(words)
                    if 'shapes' not in PARTS: continue
                    count = lambda k: ', '.join('%s %d' % (v, sum(1 for l in look if l[k] == v)) for v in sorted({l[k] for l in look}, key=str)); flaws += len(bad)
                    print('%s %s, %s: %d cards (%s; size %s; up to %d lines)' % ('FAIL' if bad else 'PASS', tour, name, n, count('pos'), count('zoom'), max(l['lines'] for l in look)))
                    for where, what in bad[:12]: print('       %-44s %s' % (where, what))
                    if len(bad) > 12: print('       and %d more' % (len(bad) - 12))
            if 'play' in PARTS:
                for f in [ex.submit(played, play_menu, s) for s in (MENU[0], MENU[3], MENU[7], MENU[8])] + [ex.submit(played, play_link, s) for s in (LINK[0], LINK[2], LINK[5], LINK[8])] + [ex.submit(played, play_calm, 0)]:
                    for what, ok, info in f.result(): flaws += not ok; print('%s %s%s' % ('PASS' if ok else 'FAIL', what, '' if ok or info == '' else '  (%s)' % (info,)))
    finally: srv.kill()
    if 'words' in PARTS:
        for tour, cases in said.items():
            seen = set()
            for case, steps in cases.items():
                print('\n== %s, %s' % (tour, case))
                for i, (title, w) in enumerate(steps): print('  %2d/%d  %-20s %s' % (i + 1, len(steps), title, '(the same)' if (title, w) in seen else w)); seen.add((title, w))
    print('\n%s, %.0f s' % ('%d flaws' % flaws if flaws else 'all passed', time.time() - T0)); sys.exit(1 if flaws else 0)
