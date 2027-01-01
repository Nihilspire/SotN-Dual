#!/usr/bin/env python3
"""link_test.py - the lower screen by hand: the real app in play, with taps and buttons as a player gives them, and the game's own memory to say whether each did what it should.

  python3 tests/pc/link_test.py [duo|thor|one] [PART ...]      each part in an app of its own, under a minute; without a part all of them
  parts: map walk spells forms combos rewind pause swap place end relic leave

`one` has a single screen: with LINK at THIS SCREEN the map lies in a panel over the game there (as the app comes it is hidden on one screen). It needs what tests/pc needs and the save state 1782_f4760.state (every spell and form known), relic 2666_f4288.state too.
OUT=folder keeps a picture of both screens at the places marked with see(). They have game art in them: they stay on this PC."""
import os, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pc import Pc
import app as rig
rig.SCREENS['one'] = [(1920, 1080, 369 / 160)]
S = os.path.expanduser('~/sotn-work/states/'); SAVE, EARLY = S + '1782_f4760.state', S + '2666_f4288.state'; OUT = os.environ.get('OUT'); DEV = 'duo'; bad = []
HP, HPM, HEART, MP, MPM = 0x80097BA0, 0x80097BA4, 0x80097BA8, 0x80097BB0, 0x80097BB4
NAMES = ['DARK METAMORPHOSIS', 'SUMMON SPIRIT', 'HELLFIRE', 'TETRA SPIRIT', 'WOLF CHARGE', 'SOUL STEAL', 'WING SMASH', 'SWORD BROTHERS']


def t(what, ok, *more):
    if not ok: bad.append(what)
    print(('  ok   ' if ok else '  FAIL ') + what + ('' if ok else '   ' + str(more)[:700]), flush=True)


class Hand(Pc):
    """the app in play, and what a player does and sees"""
    def __init__(s, state=SAVE, dev=None, prefs=None, **k):
        super().__init__(dev or DEV, prefs={'wide': True, **({'layout': 1} if (dev or DEV) == 'one' else {}), **(prefs or {})}, states={'slot3': state}, **k); s.one = (dev or DEV) == 'one'
        s.pause(500); s.until(lambda: s.menu.E('!ART.busy&&!!ART.for'), 60000, 100)
    def begin(s, slot='sl3'):
        s.press('states', slot); s.pause(450); s.press(slot); ok = s.until(lambda: s.playing() and s.link and s.link.E('st.on'), 15000, 60); s.pause(700); return bool(ok)
    def see(s, name): OUT and (os.makedirs(OUT, exist_ok=True), s.both('%s/%s_%s.png' % (OUT, DEV, name)))
    # ---- the page
    def L(s, js): return s.link.E(js)
    def mid(s, q, fx=.5, fy=.5): return s.link.E("([q,x,y])=>{var e=document.querySelector(q),r=e&&e.getBoundingClientRect();return r&&r.width?[r.x+r.width*x,r.y+r.height*y]:null}", [q, fx, fy])
    def on(s, q, fx=.5, fy=.5, wait=200):
        """a finger on a part of the page; whether the page got it"""
        p = s.mid(q, fx, fy)
        if not p: return False
        r = s.tap(s.link, *p, wait=wait); return bool(r['web']) and r['web']['web'] == s.link.id
    def word(s, q): return s.link.E("q=>{var e=document.querySelector(q);return e?[...e.querySelectorAll('i.g')].length:-1}", q)
    def view(s): return s.L('view')
    # ---- the game
    def room(s):
        v = [s.u(x) for x in (0x800730B0, 0x800730B4, 0x800973F0, 0x800973F4)]; return v[0] + (v[2] >> 8), v[1] + (v[3] >> 8)
    def here(s): return tuple(s.L('[st.rx,st.ry]'))
    def same(s, ms=900):
        """the map has him where the game has him (it asks four times a second)"""
        return bool(s.until(lambda: s.L('st.here') and s.here() == s.room(), ms, 40))
    def osd(s):
        """the line over the game, '' when it is away"""
        def walk(n):
            if not n['on']: return
            if n['c'] == 'TextView' and n.get('text'): yield n['text']
            for k in n.get('kids', []): yield from walk(k)
        return ' | '.join(x for w in s.cmd('tree') for x in walk(w['root']))
    def said(s, want, ms=1600): return bool(s.until(lambda: want in s.osd(), ms, 40))
    def combo(s, k, ms=90): s.cmd('key', k='BUTTON_THUMBL'); s.pause(60); s.key(k, ms, 60); s.cmd('key', k='BUTTON_THUMBL', down=False); s.pause(60)
    def calm(s, ms=6000):
        """he stands on the ground in his own form, free to act"""
        return bool(s.until(lambda: s.u(0x8003C9A4) == 1 and not s.u(0x80072F2C) & 7 and s.u(0x80073404, 2) <= 1 and s.L('u32(0x72F2C)') >= 0, ms, 60))
    def menu_up(s):
        """the pause menu: BACK is one step a press, so with the panel out it slides that in first"""
        if s.one and s.L('railIsOpen'): s.key('BACK'); s.pause(400)
        s.key('BACK')
    def end(s, name):
        t(name + ': no error on a page, no fault in the app', not s.errors and not s.cmd('faults'), s.errors[:3], s.cmd('faults')[:3]); s.cmd('life', to='pause'); s.close()


def p_map():
    """a tap on the map: NEAR and WHOLE, wherever the finger lands; the choice is kept"""
    a = Hand(); t('in play, the map is up', a.begin()); a.see('near')
    if a.one: t('one screen: the panel is in, its arrow slides it out', not a.L('railIsOpen') and a.on('#railBtn') and a.L('railIsOpen')); a.pause(400); a.see('panel')
    t('it begins as NEAR, he is where the game has him', a.view() == 'near' and a.same(), a.view(), a.here(), a.room()); w = []
    for i, (x, y) in enumerate(((.5, .5), (.04, .06), (.96, .06), (.04, .94), (.97, .97), (.5, .02), (.02, .5), (.25, .75))): ok = a.on('#mapwin', x, y); w.append((ok, a.view()))
    t('eight taps all over it: each one turns the view', w == [(True, ('whole', 'near')[i % 2]) for i in range(8)], w); a.on('#hint'); t('a tap on the word itself turns it too', a.view() == 'whole', a.view()); t('the word says WHOLE', a.word('#hint') == 5, a.word('#hint')); a.see('whole')
    # every room he has seen lies inside the frame, and his own is drawn where the game has it: the picture itself, with and without the blink
    q = a.L("""()=>{var c=$('map'),x=c.getContext('2d'),r=st.room,o=[];for(var i=0;i<2;i++){var d=Date.now;Date.now=()=>i<<8;draw();Date.now=d;o.push([...x.getImageData(r[0]+(r[2]>>1),r[1]+(r[2]>>1),1,1).data].join())}return {o:o,room:r,w:c.width,h:c.height}}""")
    t('his room blinks white, inside the picture', q['o'][1] == '248,248,248,255' and q['o'][0] != q['o'][1] and 0 < q['room'][0] < q['w'] and 0 < q['room'][1] < q['h'], q)
    a.menu_up(); a.press('tolaunch'); a.pause(700); t('the launcher: no map, the quiet screen', not a.L('st.on') and not a.L("document.body.classList.contains('map')")); a.see('quiet'); t('CONTINUE brings the map back', bool(a.press('cont') or a.until(lambda: a.playing() and a.L('st.on'), 15000, 60))); a.pause(500); t('and it is still WHOLE', a.view() == 'whole', a.view())
    if not a.one or a.L('railIsOpen'): a.on('#mapwin'); t('a tap: NEAR', a.view() == 'near' and a.word('#hint') == 4, a.view())
    a.end('map')


def p_walk():
    """he walks, jumps and goes through doors: the map keeps up; the strip has the game's numbers"""
    a = Hand(); a.begin(); seen = [a.room()]; off = []; t0 = time.time()
    def look():
        r = a.room(); h = a.here(); ok = r == h or a.same(700)
        if not ok: off.append((r, h))
        if r != seen[-1]: seen.append(r)
    for k, sec in (('DPAD_LEFT', 9), ('DPAD_RIGHT', 14), ('DPAD_LEFT', 5)):
        a.down(k); e = time.time() + sec; n = 0
        while time.time() < e:
            a.pause(160); look(); n += 1
            if n % 4 == 0: a.key('BUTTON_A', 260, 30)
        a.up(k); a.pause(250); look()
    t('%d rooms on the way, the map right in each' % len(seen), not off and len(seen) >= 4, off[:4], seen)
    want = lambda: 'HP %d MP %d HEART %d %.1f%%' % (a.u(HP), a.u(MP), a.u(HEART), a.u(0x8003C760) * 1000 // 942 / 10); a.link.E(__import__('menu_mock').WORDS.replace('refresh()', "lastStrip='-'")); a.pause(400)
    got = lambda: a.L("[...document.querySelectorAll('#strip [data-t]')].map(e=>e.dataset.t).join(' ')"); t('the strip has the game\'s numbers', a.until(lambda: got() == want(), 1500), got(), want())
    m = a.u(HPM); a.poke(HP, max(1, m // 10)); a.pause(450); b = a.L("[...document.querySelectorAll('#strip .bar i')].map(e=>e.getBoundingClientRect().width/e.parentNode.getBoundingClientRect().width)"); t('hurt: number and bar go down together', got() == want() and abs(b[0] - round(100 * (m // 10) / m) / 100) < .02, got(), want(), b); a.poke(HP, m); a.see('walk'); a.end('walk')


def p_spells():
    """SPELLS: the tab, the list, and a tap casts each spell that he can cast as he is"""
    a = Hand(); a.begin()
    if a.one: a.on('#railBtn'); a.pause(400)
    t('a tap on the SPELLS tab shows the list', a.on('#tabs [data-t=spells]') and a.L('tab') == 'spells' and a.L("document.body.classList.contains('sp')")); a.pause(400); a.see('spells')
    r = a.L("[...document.querySelectorAll('#spells .spr')].map(e=>{var b=e.getBoundingClientRect(),p=$('spells').getBoundingClientRect();return [+e.dataset.id,e.classList.contains('off'),e.querySelectorAll('.mv img').length,b.top>=p.top&&b.bottom<=p.bottom&&b.right<=p.right]})")
    known = [x & 127 for x in a.ram(0x80097982, 8) if x & 128]; t('all he knows, in the game\'s order, each whole in the window and with its arrows', [x[0] for x in r] == known and len(r) == 8 and all(x[3] and x[2] for x in r), r, known); t('dimmed are the two for a wolf and a bat', [x[0] for x in r if x[1]] == [i for i in known if i in (4, 6)], r)
    D = a.ram(0x800A8410, 8 * 0x1C); cost = [D[i * 0x1C + 12] for i in range(8)]; top = a.u(MPM)
    for i in [x for x in known if x not in (4, 6)]:
        a.calm(); a.poke(MP, top); a.pause(350); m = a.u(MP); ok = a.on('#spells [data-id="%d"]' % i, wait=30); said = a.said(NAMES[i], 1200); down = a.until(lambda: a.u(MP) <= m - cost[i] + 2, 4500, 40)
        t('%s: a tap casts it, %d MP gone' % (NAMES[i], cost[i]), ok and said and bool(down), ok, a.osd(), m, a.u(MP)); i == 2 and a.see('hellfire'); a.pause(1500)
    a.calm(); m = a.u(MP); a.on('#spells [data-id="4"]', wait=30); w = a.said('WOLF CHARGE: AS A WOLF'); a.pause(300); a.on('#spells [data-id="6"]', wait=30); b = a.said('WING SMASH: AS A BAT'); t('Wolf Charge and Wing Smash as a man: the line says what is missing', w and b, a.osd())
    a.calm(); a.poke(MP, 0); ok = a.until(lambda: a.L("document.querySelectorAll('#spells .spr.off').length") == 8, 1200); a.on('#spells [data-id="2"]', wait=30); t('no MP: all are dimmed, and a tap says so', ok and a.said('HELLFIRE: NOT ENOUGH MP'), ok, a.osd()); a.poke(MP, top); a.pause(1700)
    step = lambda: a.u(0x8003C9A4); row = lambda: a.u(0x8003C9A8)                 # 2: the game's own menu is up; the line its cursor is on
    def menu(up):
        """START until it is up, or gone: it doesn't open while a spell is still at work"""
        for _ in range(6):
            if (step() == 2) == up: return True
            a.key('BUTTON_START', 90, 900)
        return (step() == 2) == up
    a.calm(); up = menu(True); r0 = row(); a.on('#spells [data-id="2"]', wait=30); said = a.said('HELLFIRE: NOT NOW', 900); o = a.osd(); a.pause(1900); t('in the game\'s own menu: NOT NOW, and the menu\'s cursor stays where it is', up and said and row() == r0, up, o, r0, row()); a.see('menu'); menu(False)
    for _ in range(4):
        a.calm(); r0 = row(); a.on('#spells [data-id="7"]', wait=30); said = a.said(NAMES[7], 900); a.key('BUTTON_START', 90, 900); up = step() == 2
        if up: break
        a.pause(2500)
    a.pause(1500); t('START in the middle of a long motion: the rest of it doesn\'t move the menu\'s cursor', said and up and row() == r0, said, up, r0, row()); menu(False)
    a.calm(); m = a.u(MP); a.poke(0x80072EFC, 150); a.on('#spells [data-id="2"]', wait=30); said = a.said('HELLFIRE: NOT NOW', 900); o = a.osd(); a.until(lambda: not a.u(0x80072EFC), 5000); t('while a scene moves him: NOT NOW, and nothing is cast', said and a.u(MP) >= m, o, m, a.u(MP))
    a.on('#tabs [data-t=map]'); t('the MAP tab: the map again', a.L('tab') == 'map' and a.same()); a.end('spells')


def p_forms():
    """as a wolf and as a bat: their own spells come on, the others go dim; mist"""
    a = Hand(); a.begin()
    if a.one: a.on('#railBtn'); a.pause(400)
    a.on('#tabs [data-t=spells]'); off = lambda: a.L("[...document.querySelectorAll('#spells .spr.off')].map(e=>+e.dataset.id).sort().join()"); top = a.u(MPM)
    for key, bit, spell, name in (('BUTTON_R2', 4, 4, 'WOLF CHARGE'), ('BUTTON_R1', 1, 6, 'WING SMASH')):
        a.calm(); a.poke(MP, top); a.key(key, 120, 1500); f = a.u(0x80072F2C); t('%s: the form is on, its spell alone is not dimmed' % name, f & bit and a.until(lambda: off() == ','.join(str(i) for i in range(8) if i != spell), 1500), hex(f), off()); a.see(name.split()[0].lower())
        m = a.u(MP); a.on('#spells [data-id="%d"]' % spell, wait=30); s = a.said(name); d = a.until(lambda: a.u(MP) < m - 1, 4500, 40); t('%s: a tap casts it' % name, s and bool(d), a.osd(), m, a.u(MP)); a.pause(1500); a.key(key, 120, 1500)
        if a.u(0x80072F2C) & 7: a.key(key, 120, 1500)
    t('a man again: the two are dimmed', a.calm() and a.until(lambda: off() == '4,6', 1500), hex(a.u(0x80072F2C)), off()); a.end('forms')


def p_combos():
    """the L3 combos: save, load, fast forward, REWIND, a spell; the map goes along"""
    a = Hand(); a.begin(); home = a.room(); a.combo('BUTTON_L1'); t('L3 + L1 saves', a.said('SAVED TO SLOT 1')); x0 = a.u(0x800973F0)
    a.down('DPAD_LEFT'); a.pause(3500); a.up('DPAD_LEFT'); a.pause(200); far = a.room(), a.u(0x800973F0); a.combo('BUTTON_L2'); t('L3 + L2 loads: back in the place, and on the map', a.said('LOADED SLOT 1') and a.same(1500) and a.room() == home and abs(a.u(0x800973F0) - x0) < 24, a.osd(), a.room(), home, far)
    a.combo('BUTTON_R1'); t('L3 + R1: fast forward', a.said('FAST FORWARD') and a.get('emu.fastForward')); f = a.frames(); a.pause(1000); n = a.frames() - f; a.combo('BUTTON_R1'); t('and back to normal speed', a.said('NORMAL SPEED') and not a.get('emu.fastForward')); print('       %d frames in that second' % n)
    way = [(a.room(), a.u(0x800973F0))]; a.down('DPAD_LEFT')
    for k in range(16): a.pause(220); way.append((a.room(), a.u(0x800973F0)))
    a.up('DPAD_LEFT'); a.cmd('key', k='BUTTON_THUMBL'); a.pause(60); a.cmd('key', k='BUTTON_X'); a.pause(1300); said = 'REWIND' in a.osd(); r = [a.same(1200)]; a.pause(900); a.see('rewind'); a.cmd('key', k='BUTTON_X', down=False); a.cmd('key', k='BUTTON_THUMBL', down=False); a.pause(250); now = a.room(), a.u(0x800973F0)
    t('L3 + X goes back while it is held, the map too', said and r[0] and a.same() and abs(now[1] - way[0][1]) < abs(way[-1][1] - way[0][1]) or now[0] != way[-1][0], said, way[0], way[-1], now); a.pause(600); t('and lets go: the line is away', 'REWIND' not in a.osd(), a.osd())
    a.calm(); a.poke(MP, a.u(MPM)); a.pause(100); m = a.u(MP); a.combo('DPAD_LEFT'); t('L3 + Left: Hellfire', a.said('HELLFIRE') and bool(a.until(lambda: a.u(MP) < m - 5, 3000, 40)), a.osd(), m, a.u(MP)); a.end('combos')


def p_rewind():
    """REWIND held for some seconds: the map and its numbers stay. The page asks for the game's memory as fast as it can, so that no empty moment is missed: until 0.39 one look in ten found nothing but zeros"""
    a = Hand(); a.begin(); a.down('DPAD_LEFT'); a.pause(7000); a.up('DPAD_LEFT'); a.pause(200)
    look = lambda ms: a.link.E("""async ms=>{var e=performance.now()+ms,n=0,z=0,off=0;while(performance.now()<e){for(var i=0;i<20;i++,n++)if(u32(0x97BA4)<1)z++;if(!document.body.classList.contains('map'))off++;await new Promise(r=>setTimeout(r,0))}return [n,z,off]}""", ms)
    q = look(1500); t('he stands: the memory is always there, and so is the map', q[0] > 200 and not q[1] and not q[2], q)
    a.cmd('key', k='BUTTON_THUMBL'); a.pause(60); a.cmd('key', k='BUTTON_X'); a.pause(150); q = look(5000); o = a.osd(); a.cmd('key', k='BUTTON_X', down=False); a.cmd('key', k='BUTTON_THUMBL', down=False)
    t('REWIND held for five seconds: not one of %d looks finds it empty, and the map stays' % q[0], ('REWIND' in o or 'NO FURTHER BACK' in o) and q[0] > 500 and not q[1] and not q[2], o, q); a.pause(300); t('let go: the map is right', a.same(1500), a.here(), a.room()); a.end('rewind')


def p_pause():
    """the pause menu and the app away and back: the map stays, and goes on"""
    a = Hand(); a.begin()
    if a.one: a.on('#railBtn'); a.pause(400)
    a.menu_up(); a.pause(400); t('the pause menu is up, the game stands still', a.get('menuVisible') and a.frames() == (a.pause(300) or a.frames())); a.see('pause')
    if not a.one: t('the map is still there, and a tap still turns it', a.L("document.body.classList.contains('map')") and a.on('#mapwin') and a.view() == 'whole', a.view()); a.on('#mapwin'); a.on('#tabs [data-t=spells]'); a.on('#spells [data-id="2"]'); t('a spell tapped now: nothing is cast, nothing goes wrong', not a.errors); a.on('#tabs [data-t=map]')
    a.press('psettings', 'picture'); old = a.L("(()=>{var x=pic.getContext('2d').getImageData(0,0,256,256).data,s=0;for(var i=0;i<x.length;i++)s=(s*31+x[i])>>>0;return s})()"); a.press('mapds'); a.pause(200); new = a.L("(()=>{var x=pic.getContext('2d').getImageData(0,0,256,256).data,s=0;for(var i=0;i<x.length;i++)s=(s*31+x[i])>>>0;return s})()"); t('MAP COLORS changes the map at once', old != new); a.see('original'); a.press('mapds', 'look'); a.pause(200); t('SCREEN LOOK goes over the map too', a.L("!!document.querySelector('[id*=look],[class*=look]')") or a.L('typeof screenLook') == 'function'); a.see('look'); a.press('look', 'look', 'look', 'pback', 'sback'); a.key('BACK'); a.pause(500); t('BACK: on with the game', a.playing() and a.same())
    v = a.link.id; a.cmd('life', to='pause'); a.pause(900); a.cmd('life', to='resume'); ok = a.until(lambda: a.link and a.L("document.readyState") == 'complete', 8000); a.pause(700); a.get('menuVisible') and a.key('BACK'); t('away and back: the map is up and right', bool(ok) and bool(a.until(lambda: a.playing() and a.L('st.on'), 6000)) and a.same(1500), a.get('menuVisible'), a.link and a.link.id, v); a.see('back'); a.end('pause')


def p_swap():
    """SWAP SCREENS: the game below, the map above, and the fingers follow"""
    if DEV == 'one': return print('  one screen: nothing to swap')
    a = Hand(); a.begin(); a.key('BACK'); a.press('psettings', 'swap'); a.pause(900); a.press('sback'); a.key('BACK'); a.pause(900); w = {x['id']: x['display'] for x in a.sync()}; t('the map is on the upper screen now', w.get(a.link.id) == 0 and bool(a.until(lambda: a.playing() and a.L('st.on'), 5000)), w); a.see('swap')
    p = a.screens(); g = [d for d in a.layers['displays'] if any(o['k'] == 'gl' for o in d['layers'])]; t('and the game on the lower one', len(g) == 1 and g[0]['id'] == 1, [d['id'] for d in g]); t('a tap on the map up there', a.on('#mapwin') and a.view() == 'whole' and a.on('#mapwin') and a.view() == 'near', a.view()); a.on('#tabs [data-t=spells]'); a.calm(); a.poke(MP, a.u(MPM)); a.pause(300); m = a.u(MP); a.on('#spells [data-id="2"]', wait=30); t('a spell from up there', a.said('HELLFIRE') and bool(a.until(lambda: a.u(MP) < m - 5, 3000, 40)), a.osd(), m, a.u(MP)); a.on('#tabs [data-t=map]')
    a.key('BACK'); a.pause(400); a.see('swap_pause'); a.press('psettings', 'swap'); a.pause(900); a.press('sback'); a.key('BACK'); a.pause(900); w = {x['id']: x['display'] for x in a.sync()}; t('back again: the map below, right', w.get(a.link.id) == 1 and bool(a.until(lambda: a.playing() and a.L('st.on'), 5000)) and a.same(1500), w); a.see('swap_back'); a.end('swap')


def p_place():
    """LINK: SECOND SCREEN, THIS SCREEN, OFF"""
    a = Hand(); a.begin(); lk = lambda: a.menu.label('link')
    if not a.one:
        a.key('BACK'); a.press('psettings'); t('it is on SECOND SCREEN', lk() == 'LINK: SECOND SCREEN', lk()); a.press('link'); a.pause(900); t('THIS SCREEN', lk() == 'LINK: THIS SCREEN', lk()); a.press('sback'); a.key('BACK'); a.pause(900)
    t('the page lies over the game, its panel in', bool(a.until(lambda: a.playing() and a.L('PANEL') and a.L('st.on'), 6000)) and not a.L('railIsOpen')); a.see('arrow'); r = a.touch(300, 500); t('a tap beside the arrow is the game\'s, not the page\'s', not r['web'], r); t('the arrow slides the panel out', a.on('#railBtn', wait=500) and a.L('railIsOpen')); t('the map in it is right, and a tap turns it', a.same() and a.on('#mapwin') and a.view() == 'whole' and a.on('#mapwin') and a.view() == 'near', a.view()); a.see('panel')
    r = a.touch(200, 500); t('left of the panel the taps are still the game\'s', not r['web'], r); a.on('#tabs [data-t=spells]'); a.calm(); a.poke(MP, a.u(MPM)); a.pause(300); m = a.u(MP); a.on('#spells [data-id="2"]', wait=30); t('a spell out of the panel', a.said('HELLFIRE') and bool(a.until(lambda: a.u(MP) < m - 5, 3000, 40)), a.osd()); a.on('#tabs [data-t=map]'); a.on('#railBtn', wait=500); t('the arrow slides it away', not a.L('railIsOpen'))
    a.key('BACK'); a.press('panel'); a.pause(600); t('LINK PANEL in the pause menu slides it out', bool(a.until(lambda: a.L('railIsOpen'), 2500))); a.get('menuVisible') and a.key('BACK'); a.pause(400); a.key('BACK'); a.pause(500); t('BACK slides it in first, and no menu comes', not a.L('railIsOpen') and not a.get('menuVisible'))
    a.key('BACK'); a.press('psettings', 'link'); a.pause(900); t('OFF: no map anywhere', lk() == 'LINK: OFF' and not any(w['seen'] and a.link and w['id'] == a.link.id for w in a.sync()), lk()); a.press('sback'); a.key('BACK'); a.pause(600); a.see('off'); t('and the game plays on', a.playing())
    if not a.one: a.key('BACK'); a.press('psettings', 'link'); a.pause(900); a.press('sback'); a.key('BACK'); t('SECOND SCREEN again: the map is back below', bool(a.until(lambda: a.playing() and a.link and a.L('st.on'), 8000)) and a.same(1500))
    a.end('place')


def pen(a, strokes):
    """a finger that writes in the open field: points as shares of it"""
    q = a.link; b = q.E("(()=>{var r=document.querySelector('#padbox').getBoundingClientRect();return [r.x,r.y,r.width,r.height]})()"); z = q.size[2] / 2; at = lambda p: [{'x': (b[0] + p[0] * b[2]) * z, 'y': (b[1] + p[1] * b[3]) * z, 'id': 0}]
    for s in strokes:
        q.cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': at(s[0])})
        for p in s[1:]: q.cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': at(p)})
        q.cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})


def p_end():
    """each of the five endings brings THE END; signed, saved, closed, and kept in SIGNED RUNS"""
    import math
    a = Hand(); a.begin(); name = {1: 'worst', 2: 'bad', 3: 'good', 4: 'Richter', 5: 'best'}
    for v in (5, 1, 2, 3, 4):
        if v != 5: a.key('BACK'); a.press('states', 'sl3'); a.pause(450); a.press('sl3'); a.until(lambda: a.playing() and a.L('st.on'), 15000, 60); a.pause(500)
        a.poke(0x800978B4, v); a.poke(0x80073060, 0); a.poke(0x8003C734, 9); up = a.until(lambda: a.L("document.body.classList.contains('end')"), 4000, 60); a.pause(400); t('ending %d (%s): the card is up' % (v, name[v]), bool(up)); a.see('end%d' % v)
        t('   its field opens', a.on('#sigbox', wait=500) and a.L('padUp')); pen(a, [[(.2 + .6 * i / 30, .5 + .2 * math.sin(i / 3)) for i in range(31)], [(.3, .75), (.7, .75)]]); a.pause(120); v == 5 and a.see('signing'); n = a.L('END.s.length'); a.on('#padbtn .chip:nth-child(3)', wait=500); t('   signed with a finger and saved', n == 2 and a.L('END.saved') and not a.L('padUp'), n, a.L('[END.saved,padUp,END.msg]')); v == 5 and a.see('signed')
        if a.one: t('   one screen: it shrinks to a small box, and a tap opens it again', a.L('compact') and a.on('#endmini', wait=500) and not a.L('compact'))
        a.pause(300); a.on('#sigbtn .chip:nth-child(2)', wait=500); a.pause(700); t('   CLOSE: it stays away while the ending plays on', not a.L("document.body.classList.contains('end')") and a.u(0x8003C734) == 9, a.u(0x8003C734))
    a.key('BACK'); a.press('tolaunch'); a.pause(700); a.press('settings'); t('SIGNED RUNS: 5', a.menu.label('runs') == 'SIGNED RUNS: 5', a.menu.label('runs')); a.press('runs'); a.pause(400); a.see('runs'); a.end('end')


def p_relic():
    """a relic picked up: its text over the game, once, and gone by itself"""
    a = Hand(EARLY); a.begin(); w = struct.unpack('<%dI' % 0x20000, a.ram(0x80180000, 0x80000)); site = next(i for i, x in enumerate(w) if x == 0x24E7FFDA); fn = next(i for i in range(site, site - 300, -1) if w[i] >> 16 == 0x27BD and w[i] & 0x8000); orb = w[next(i for i, x in enumerate(w) if x == 0x80180000 + 4 * fn) - 0x17 + 0x0A]
    ENT, Z = 0x800733D8, 0xBC; have = a.ram(0x80097964, 30); shown = lambda: a.get('relicBox.shown') if False else [o for d in (a.screens() and a.layers['displays']) for o in d['layers'] if o['k'] == 'pic' and o.get('part', [0, 0, 0, 0])[3] > 40 and d['id'] == 0]
    for r in [i for i in (0, 13, 26) if not have[i] & 1][:2]:
        slot = next(e for e in range(160, 255) if a.u(ENT + e * Z + 0x28) == 0); e = ENT + slot * Z; x, y = a.ram(ENT + 2, 2), a.ram(ENT + 6, 2); b = bytearray(Z)
        for o, v in ((2, x), (6, y), (0x26, struct.pack('<H', 0x0B)), (0x28, struct.pack('<I', orb)), (0x30, struct.pack('<H', r))): b[o:o + len(v)] = v
        a.poke(e, bytes(b)); up = a.until(lambda: a.ram(0x80097964 + r, 1)[0] & 1 and shown(), 5000, 60); t('relic %d: its text is up' % r, bool(up)); a.see('relic%d' % r); gone = a.until(lambda: not shown(), 9000, 200); t('relic %d: and gone by itself' % r, bool(gone)); a.pause(600)
    a.end('relic')


def p_leave():
    """a tour of the map screen again, and out of the game: the quiet screen"""
    a = Hand(); a.begin(); a.menu_up(); a.press('psettings', 'system'); k = a.menu.keys(); row = next((x for x in k if 'tour' in x and x != 'tour'), None) or 'tour'; a.press(row); a.pause(900); up = a.until(lambda: a.L('_linkTour().up'), 5000); t('MAP SCREEN TOUR comes up over the map', bool(up), k); a.see('tour'); n = a.L('_linkTour().steps.length')
    for i in range(n): a.L('_linkTour().up') and a.link.E("()=>{var c=[...document.querySelectorAll('[data-k=next],.tournext,.tour .go')];return c.length}"); a.link.E('_linkTourGo(%d)' % i); a.pause(120)
    a.link.E('tourStep(1)'); a.pause(300); t('its last card ends it', not a.L('_linkTour().up') and a.L('_linkTour().seen') == '1', a.L('_linkTour()')); a.get('menuVisible') and a.key('BACK')
    a.menu_up(); a.press('tolaunch'); a.pause(900); t('out of the game: the quiet screen', not a.L("document.body.classList.contains('map')") and a.L("getComputedStyle($('quiet')).display") != 'none'); a.end('leave')


PARTS = {k[2:]: v for k, v in list(globals().items()) if k.startswith('p_')}
if __name__ == '__main__':
    A = sys.argv[1:]
    if A and A[0] in ('duo', 'thor', 'one'): DEV = A.pop(0)
    for n in A or PARTS:
        t0 = time.time(); print('%s, %s: %s' % (DEV, n, PARTS[n].__doc__), flush=True); k = len(bad)
        try: PARTS[n]()
        except Exception as x: t('%s broke off: %r' % (n, x), False)
        print('  %.0f s, %d wrong' % (time.time() - t0, len(bad) - k), flush=True)
    print('%d wrong%s' % (len(bad), ': ' + '; '.join(bad) if bad else '')); sys.exit(1 if bad else 0)
