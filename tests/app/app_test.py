"""The real app, feature by feature (0.35; app.py runs it, after Koudelka Dual's tests/app). One group a run, each well under two minutes, so that they can run side by side:
  python3 tests/app/app_test.py GROUP        with no group it lists them
Most of it is about finding the disc and choosing files, on storage as a device has it, with made-up SD cards, and about a card that goes out or comes in while the app is open (the
groups `card...`); `start`, `life`, `permit`, `small` and `old` show that the rest still does what it did. First: bash tests/app/discs.sh, bash tests/app/build.sh, and for `old` bash
tests/app/old.sh 0.34. The disc is the player's own, linked under whatever name a check wants; the card groups also want a save state from play (SAVE, sotn_play_test.py's kind)."""
import glob, hashlib, json, os, re, shutil, signal, struct, subprocess, sys, time, traceback, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app import App, Checks, DISCS, OUT, WORK, newhome, real
from menu_mock import iso                                  # made-up discs with an ID of our choosing
t = Checks()
ME, DULL = DISCS[1], 'Q-0042.chd'                          # the disc's usual name, and one that says nothing
STEM = ME[:-4]
ID, ES, INIT = '1234-5678', 'content://com.android.externalstorage.documents/document/', 'android.provider.extra.INITIAL_URI'
SOTN, MINE = '/storage/emulated/0/SotN/', 'SLUS00067'
ROW = 'THE USA DISC (SLUS-00067): .CHD, .CUE, .BIN, .ISO OR .PBP'          # the disc page's line with nothing to say
READY = 'THIS IS SYMPHONY OF THE NIGHT (USA). READY TO PLAY.'
NOMUSIC, NOMAP = ' AN .ISO HAS NO MUSIC. A .CHD, OR A .CUE WITH ITS .BIN, DOES.', ' THE MAP, THE MENU ART AND RETROACHIEVEMENTS NEED A .CHD OR A .BIN.'
ASWAS = ' YOUR DISC IS AS IT WAS.'
def wrong(i): return 'THAT DISC IS %s. THE APP PLAYS ONLY SYMPHONY OF THE NIGHT (USA), SLUS00067.' % i


# ---- a phone with this and that on it
def addr(vol, path):
    """a file's address as Android's picker hands it over"""
    return ES + urllib.parse.quote(vol + ':' + path, safe="!'()*")
def put(h, folder, name=ME, file=None):
    """the real disc in a folder of the phone's: a link to this PC's"""
    d = h + '/' + folder; os.makedirs(d, exist_ok=True); os.symlink(file or real(), d + '/' + name)
def shape(sub, ending): return os.path.realpath('%s/disc/%s/%s%s' % (WORK, sub, STEM, ending))
def tracks(h, folder, names=None, cue=STEM + '.cue'):
    """the disc as it comes, a file for each of its two tracks, under their usual names or these, and its .cue (None: none)"""
    n = names or [STEM + ' (Track %d).bin' % k for k in (1, 2)]
    for k in (0, 1): put(h, folder, n[k], shape('tracks', ' (Track %d).bin' % (k + 1)))
    if cue: open('%s/%s/%s' % (h, folder, cue), 'w').write('FILE "%s" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\nFILE "%s" BINARY\n  TRACK 02 AUDIO\n    INDEX 00 00:00:00\n    INDEX 01 00:02:00\n' % tuple(n))
def one(h, folder, name='a', cue=True):
    """the whole disc in one .bin, with its .cue or without"""
    put(h, folder, name + '.bin', shape('one', '.bin'))
    if cue: open('%s/%s/%s.cue' % (h, folder, name), 'w').write(open(shape('one', '.cue')).read().replace(STEM + '.bin', name + '.bin'))
def home():
    """a phone before the app was ever on it"""
    h = newhome(); os.makedirs(h + '/sdcard/SotN'); return h
OPEN = []
def app(*k, **kw): kw.setdefault('prefs', {}); a = App(*k, **kw); OPEN.append(a); a.pause(700); return a
def md5(f): return hashlib.md5(open(f, 'rb').read()).hexdigest()
def begin(a, *rows):
    """from the launcher into the game"""
    a.press(*(rows or ('start',))); return a.until(a.playing, 20000) and a.until(lambda: a.frames() > 60, 9000)
def leave(a):
    """the app away before it ends, as on a device: one that ends on the screen is taken for a crash, and the next start says so in a box that is in front of everything"""
    a.cmd('life', to='pause'); a.pause(150); a.close()
def chosen(a): return a.prefs().get('disc1', '').replace(a.home, '')
def looked(a): return a.until(lambda: a.menu.E('fd.n>0&&!fd.on'), 25000)
def read(a):
    """the menu has its letters and pictures off the disc"""
    return a.until(lambda: a.menu.E('!ART.busy&&!!ART.for'), 60000, 100)
def told(a): return a.toasts()                             # what the app said in passing
def opened(a, end=''):
    """the names of the phone's files that the app has open now"""
    l, p, tops = [], '/proc/%d/fd' % a.p.pid, (a.home, os.path.realpath(WORK) + '/disc/')
    for n in os.listdir(p):
        try: x = os.readlink(p + '/' + n)
        except OSError: continue
        if x.startswith(tops) and x.endswith(end): l.append(os.path.basename(x))
    return sorted(set(l))
def borders(a):
    """what the core says of the borders, with a game loaded: which it draws (0 black, 1 the bronze line, 2 out of the game's graphics), and whether it has the two pictures for that from the menu"""
    q = re.search(r'borders (\d), sides \d+ \((\d+)\)', a.menu.E('App.diagnostics()')); return q and (int(q[1]), int(q[2]) & 12)
def answer(a, code, *uris, away=True):
    """the picker's answer: with the app away meanwhile, as it is on a device"""
    n = a.menu.E('pk.n')
    if away: a.cmd('life', to='pause'); a.pause(150)
    a.cmd('result', code=code, **({'uri': uris[0]} if len(uris) == 1 else {'uris': list(uris)} if uris else {'ok': False}))
    if uris: a.until(lambda: a.menu.E('(n)=>pk.n!==n&&!discsBusy()', n), 20000)
    a.pause(250); return a.menu.line()
def opens(a, row='pick0'):
    """PICK DISC, the folder Android's picker is asked to open in, and closed again"""
    a.press(row); q = a.cmd('question'); answer(a, q['code']); return urllib.parse.unquote(q['extras'].get(INIT) or '').replace(urllib.parse.unquote(ES), '')
def clean(a, name, past=(), errors=()):
    """nothing went wrong behind the screens: no fault in the app, no page error, nothing gone past the app to Android"""
    f = a.cmd('faults'); t(name + ': no fault in the app', not f, f[:3])
    e = [x for x in a.errors if not any(y in x for y in errors)]; t(name + ': no page error', not e, e[:3])
    p = [x for x in a.past() if not any(y in x for y in past)]; t(name + ': nothing went past the app to Android', not p, p[:4])
def card(to, *saves, dex=False):
    """a formatted PS1 memory card, made up, with a save of one block for each name; dex: as a DexDrive file (.gme)"""
    b = bytearray(131072)
    def frame(n, f): f = bytearray(f.ljust(128, b'\0')); x = 0; [x := x ^ c for c in f[:127]]; f[127] = x; b[n * 128:n * 128 + 128] = f
    frame(0, b'MC'); frame(63, b'MC')
    for n in range(1, 16): frame(n, struct.pack('<IIH', 0x51, 8192, 0xFFFF) + saves[n - 1].encode() if n <= len(saves) else struct.pack('<IIH', 0xA0, 0, 0xFFFF))
    for n in range(16, 36): frame(n, struct.pack('<iIH', -1, 0, 0xFFFF))
    for n in range(len(saves)): b[8192 * (n + 1):8192 * (n + 1) + 4] = b'SC\x11\x01'
    open(to, 'wb').write((b'123-456-STD'.ljust(3904, b'\0') if dex else b'') + bytes(b)); return bytes(b)


# ---------------------------------------------------------------- what the app has always done
def letters(a):
    """how many pixels of the letters that the relic boxes and achievement cards are drawn with (CardView) aren't the menu's; None: they have none"""
    import base64, io
    from PIL import Image
    P = [Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))).convert('RGBA') for u in (a.get('cards.atlas'), a.menu.E('FONT.w')) if u]
    if len(P) < 2: return None
    p, q = (i.tobytes() for i in P); return -1 if P[0].size != P[1].size else sum(1 for i in range(0, len(p), 4) if (p[i + 3] or q[i + 3]) and p[i:i + 4] != q[i:i + 4])

def g_start():
    """the disc in the app's own folder: found at the first start, the letters and pictures read off it; the game, the pause menu and every page of the settings; a save state; the launcher again and CONTINUE"""
    a = app(discs=(1,)); m = a.menu; ok = a.until(lambda: chosen(a), 9000); read(a); a.pause(300)
    t('the first start finds the disc in SotN/', ok and chosen(a) == SOTN + ME, chosen(a)); w = told(a); t('and says so once', w == ['Found your disc in SotN'], w)
    t('START GAME first, CHANGE DISC, and the disc is ready', m.keys()[0] == 'start' and not m.off('start') and m.label('discs') == 'CHANGE DISC' and m.line() == 'DISC READY', (m.keys(), m.line()))
    t('the menu has its letters, logo and pictures off the disc', m.E('!ART.err&&!!ART.font&&!!ART.logo&&!!ART.map'), m.E('ART.err')); t('and the map screen has them too', a.until(lambda: a.link.E('!!ART.fblk&&!!ART.logo'), 9000), a.link.E('Object.keys(ART)'))
    t('the boxes over the game have the same letters as the menu, at the first start already', a.until(lambda: letters(a) == 0, 9000), letters(a))
    t('START: the game plays, by its own ID', begin(a) and a.get('gameId') == MINE, a.get('gameId')); f = a.frames(); a.pause(1000); t('at full speed', 50 < a.frames() - f < 75, a.frames() - f); t('the borders have their pictures too, the same first time', borders(a) == (2, 12), borders(a)); a.key('BACK'); t('BACK: the pause menu, and the game stands still', m.cur() == 's-pause' and a.get('emu.paused'), m.cur())
    a.press('states', 'ss1'); ok = a.until(lambda: 'SAVED TO SLOT 1' in ' '.join(m.words('.stmsg')).upper(), 9000); t('SAVE on an empty slot', ok and 'SotN.slot1.state' in a.files('states'), (m.words('.stmsg'), a.files('states'))); a.press('sl1'); a.pause(450)
    a.press('sl1'); t('LOAD, asked for twice: the game goes on', a.until(a.playing, 9000) and 'LOADED SLOT 1' in told(a)); a.key('BACK'); a.press('psettings'); seen = []
    for k in ('picture', 'controls', 'buttons', 'spellkeys', 'runs', 'mods', 'card', 'ra', 'system'): a.press(k); seen.append(m.cur()); a.key('BACK'); a.pause(60)
    t('every page of the settings opens and goes back', seen == ['s-picture', 's-controls', 's-buttons', 's-spellkeys', 's-runs', 's-mods', 's-card', 's-ra', 's-system'] and m.cur() == 's-settings', (seen, m.cur())); a.press('sback', 'tolaunch'); a.pause(500)
    t('QUIT TO TITLE: CONTINUE first', m.keys()[:2] == ['cont', 'start'] and not m.off('cont') and m.line().startswith('LEFT OFF TODAY'), (m.keys(), m.line())); t('CONTINUE', begin(a, 'cont')); clean(a, 'start'); a.close()

def g_life():
    """away and back, in play and in the menu; closed, and killed while away: what the next start has; without the launcher at the start, also with the disc gone"""
    h = home(); a = app(home=h, discs=(1,)); m = a.menu; a.until(lambda: chosen(a), 9000); read(a); told(a); begin(a)
    a.cmd('life', to='pause'); a.pause(150); f = a.frames(); a.pause(500); t('away: not one frame more', a.frames() == f and a.get('emu.paused'), a.frames() - f); t('the place is kept', {'SotN.resume.state', 'SotN.resume.json'} <= set(a.files('states')), a.files('states'))
    a.cmd('life', to='resume'); a.pause(700); t('back: the game goes on by itself', a.playing() and a.frames() > f + 20, a.frames() - f); a.key('BACK'); a.press('psettings', 'mods'); m.E("document.getElementById('mod-name').value='half a name'")
    a.cmd('life', to='pause'); a.pause(200); a.cmd('life', to='resume'); a.pause(500); f = a.frames(); a.pause(300); t('away from the menu and back: the same page, still paused, and what was typed is there', m.cur() == 's-mods' and a.frames() == f and m.E("document.getElementById('mod-name').value") == 'half a name', (m.cur(), a.frames() - f))
    a.cmd('life', to='destroy'); a.pause(400); t('closed: no page and no game left', a.cmd('webs') == [] and not a.get('running'), len(a.cmd('webs'))); clean(a, 'closed'); a.close()
    a = app(home=h, prefs=None); m = a.menu; t('the next start: CONTINUE, no search, nothing said', m.keys()[0] == 'cont' and not m.off('cont') and m.E('fd.n') == 0 and told(a) == [], (m.keys(), m.E('fd.n'))); t('CONTINUE', begin(a, 'cont'))
    a.cmd('life', to='pause'); a.pause(300); a.p.kill(); a.p.wait(); a.close()                             # Android needed the memory
    a = app(home=h, prefs=None); m = a.menu; a.pause(500); t('killed while away: no crash box, and CONTINUE', a.cmd('box') is None and m.keys()[0] == 'cont', (a.cmd('box'), m.keys())); a.press('settings', 'system', 'sas'); a.pause(200); a.cmd('life', to='destroy'); a.pause(200); a.close()
    a = app(home=h, prefs=None); t('SHOW LAUNCHER AT START off: straight into the game', a.until(a.playing, 20000)); a.cmd('life', to='destroy'); a.pause(300); a.close()
    d = h + '/sdcard/SotN/'; os.rename(d + ME, h + '/away.chd'); a = app(home=h, discs=(), prefs=None); m = a.menu; looked(a); a.pause(200)
    t('and with the disc gone: the launcher, which says that it is', not a.get('running') and m.cur() == 's-launch' and m.off('cont') and 'NO SYMPHONY OF THE NIGHT DISC IN' in m.line(), (a.get('running'), m.line())); clean(a, 'life'); a.close()

def g_permit():
    """file access not allowed: refused, then allowed; refused for good, when Android stops asking, and allowed in its settings; FIND MY DISC without it"""
    a = app(discs=(1,), storage=False, askStorage=True); m = a.menu; q = a.cmd('question'); t('the first start asks for file access', q and 'READ_EXTERNAL_STORAGE' in q['permission'][0], q); t('ALLOW FILE ACCESS is first', m.keys()[0] == 'allow' and not a.get('running'), m.keys())
    a.cmd('permit', yes=False); a.pause(300); t('refused: the row is still there, and nothing is looked for', m.keys()[0] == 'allow' and m.E('fd.n') == 0, m.keys()); a.cmd('question', clear=True); a.past(); a.press('allow'); q = a.cmd('question')
    t('pressed: asked again, and no settings page', q is not None and not [x for x in a.past(False) if 'opens' in x], (q, a.past(False))); a.cmd('permit', yes=True); ok = a.until(lambda: chosen(a), 9000); a.pause(300); t('allowed: the disc is found', ok and m.keys()[0] == 'start' and not m.off('start'), (m.keys(), m.line()))
    t('START GAME', begin(a)); clean(a, 'file access'); a.close()
    a = app(discs=(1,), storage=False, neverAsk=True); m = a.menu; t('refused for good: nothing opens by itself', m.keys()[0] == 'allow' and not a.past(False), (m.keys(), a.past(False))); told(a); a.press('allow'); a.pause(300); p, w = a.past(), told(a)
    t("ALLOW FILE ACCESS opens the app's page in Android's settings and says why", any('APPLICATION_DETAILS_SETTINGS package:com.jack.sotndual' in x for x in p) and any('Permissions' in x for x in w), (p, w))
    a.cmd('life', to='pause'); a.cmd('storage', yes=True); a.cmd('life', to='resume'); ok = a.until(lambda: chosen(a), 9000); a.pause(300); t('allowed there: found on coming back', ok and m.keys()[0] == 'start' and not m.off('start'), (m.keys(), m.line())); clean(a, 'refused for good'); a.close()
    # FIND MY DISC without it: Android's question first, the search after a yes
    a = app(discs=(1,), storage=False, askStorage=True); m = a.menu; a.cmd('permit', yes=False); a.pause(300); a.cmd('question', clear=True); a.past(); told(a); a.press('discs', 'find'); q = a.cmd('question'); a.cmd('permit', yes=False); a.pause(300); w = told(a)
    t('FIND MY DISC, refused: it says what is missing, and nothing is looked for', q and 'READ_EXTERNAL_STORAGE' in q['permission'][0] and w == ["Allow file access first. Your disc can't be looked for without it."] and m.E('fd.n') == 0 and not m.off('find'), (q, w, m.E('fd.n')))
    a.cmd('question', clear=True); a.press('find'); q = a.cmd('question'); a.cmd('permit', yes=True); ok = a.until(lambda: chosen(a) and not m.E('fd.on'), 9000); a.pause(300); t('pressed again and allowed: looked for at once, found, and said', q and ok and 'FOUND YOUR DISC IN ' in m.line(), (q, m.line())); clean(a, 'FIND MY DISC without file access'); a.close()
    a = app(discs=(1,), storage=False, neverAsk=True); m = a.menu; a.pause(300); a.past(); told(a); a.press('discs', 'find'); a.pause(300); p, w = a.past(), told(a); t("the same when Android no longer asks: the app's page in its settings", any('APPLICATION_DETAILS_SETTINGS package:com.jack.sotndual' in x for x in p) and any('Permissions' in x for x in w), (p, w))
    a.cmd('life', to='pause'); a.pause(100); a.cmd('life', to='resume'); a.pause(300); t('back without it: nothing is looked for, and FIND MY DISC can be pressed', m.E('fd.n') == 0 and not m.off('find') and not chosen(a), (m.E('fd.n'), m.line())); a.press('find'); a.pause(300); p = a.past(); t('pressed again: its settings again', any('APPLICATION_DETAILS_SETTINGS' in x for x in p), p)
    a.cmd('life', to='pause'); a.cmd('storage', yes=True); a.cmd('life', to='resume'); ok = a.until(lambda: chosen(a), 9000); a.pause(300); t('allowed there: found on coming back', ok and m.cur() == 's-discs', (m.cur(), m.line())); clean(a, 'FIND MY DISC, refused for good'); a.close()


# ---------------------------------------------------------------- finding the disc
def g_find():
    """the disc found by itself: on an SD card only, whatever it's called and however Android tells of the card"""
    h = home(); put(h, 'storage/1234-5678/ROMs/psx'); a = app('thor', home=h, discs=(), vols=[ID]); m = a.menu; ok = a.until(lambda: chosen(a), 20000); read(a); a.pause(300)
    t('on an SD card only: found at the first start', ok and chosen(a) == '/storage/1234-5678/ROMs/psx/' + ME and m.keys()[0] == 'start' and not m.off('start') and m.line() == 'DISC READY', (chosen(a), m.line())); w = told(a); t('said once, with the place', w == ['Found your disc on the SD card, in ROMs/psx'], w)
    t('the letters are read off the card, and the game plays from it', not m.E('ART.err') and m.E('!!ART.font') and begin(a) and a.get('gameId') == MINE, m.E('ART.err')); f = a.frames(); a.pause(1000); t('on and on', a.frames() - f > 40, a.frames() - f); clean(a, 'from a card'); a.close()
    for what, shut, kw in (('Android 11 and later: no app may list /storage', True, {}), ('a card Android gives the app no folder on: by its ID', True, {'noDirs': True}), ('Android 6: by listing /storage', False, {'noDirs': True, 'noVolumes': True, 'sdk': 23})):
        h = home(); put(h, 'storage/1234-5678/Stuff/more', DULL)
        if shut: os.chmod(h + '/storage', 0o311)
        a = app('thor', home=h, discs=(), vols=[ID], **kw); ok = a.until(lambda: chosen(a), 20000); t('%s, and the disc called %s' % (what, DULL), ok and chosen(a) == '/storage/1234-5678/Stuff/more/' + DULL, (chosen(a), a.menu.line())); clean(a, what); a.close()

def g_findcue():
    """the disc as .bin files: found by a length or by a name, and it's the .cue that is chosen, since only that has the second track's place in it"""
    for what, folder, make, want, files in (('one .bin called a, with a.cue: by its length', 'x', lambda h, d: one(h, d), 'a.cue', 1), ('Q01.bin and Q02.bin, and a .cue of another name: by the first track\'s length', 'x', lambda h, d: tracks(h, d, ('Q01.bin', 'Q02.bin'), 'the whole.cue'), 'the whole.cue', 2),
                                            ('two files under their usual names: by the name', 'ROMs/psx', lambda h, d: tracks(h, d), STEM + '.cue', 2), ('only the tracks under their usual names: by theirs', 'ROMs/psx', lambda h, d: tracks(h, d, cue='list.cue'), 'list.cue', 2)):
        h = home(); make(h, 'storage/%s/%s' % (ID, folder)); a = app('thor', home=h, discs=(), vols=[ID]); m = a.menu; ok = a.until(lambda: chosen(a), 20000); read(a); a.pause(300); t(what + ': the .cue', ok and chosen(a) == '/storage/%s/%s/%s' % (ID, folder, want) and m.line() == 'DISC READY' and not m.E('ART.err'), (chosen(a), m.line(), m.E('ART.err')))
        ok = begin(a); l = opened(a, '.bin'); t(what + ': it plays, with every file of the disc open', ok and a.get('gameId') == MINE and len(l) == files, (a.get('gameId'), l)); clean(a, what); a.close()
    h = home(); one(h, 'storage/1234-5678/x', cue=False); a = app('thor', home=h, discs=(), vols=[ID]); m = a.menu; looked(a); read(a); a.pause(200); t('a .bin with no .cue anywhere: found all the same, and plays', chosen(a) == '/storage/1234-5678/x/a.bin' and m.line() == 'DISC READY' and begin(a) and a.get('gameId') == MINE, (chosen(a), m.line())); clean(a, 'a .bin alone'); a.close()

def g_findiso():
    """an .iso, which has no music: found, said, and left as soon as there is better; the .cue files it can stand beside, with which the emulator can't start it"""
    h = home(); put(h, 'storage/1234-5678/x', 'a.iso', shape('iso', '.iso')); a = app('thor', home=h, discs=(), vols=[ID]); m = a.menu; looked(a); read(a); a.pause(200); t('an .iso by its length: found, and the map screen gets its art', chosen(a) == '/storage/1234-5678/x/a.iso' and m.line() == 'DISC READY' and m.E('!!ART.map&&!ART.err'), (chosen(a), m.line(), m.E('ART.err')))
    os.rename(h + '/storage/1234-5678/x', h + '/storage/1234-5678/y'); m.E('refresh()'); a.press('discs', 'find'); a.pause(300); looked(a); a.pause(200); t('FIND MY DISC says what it lacks', m.line() == 'FOUND YOUR DISC ON THE SD CARD, IN y.' + NOMUSIC + ' DISC: a.iso', m.line()); a.press('dback'); t('it plays', begin(a) and a.get('gameId') == MINE); clean(a, 'an .iso'); a.close()
    h = home(); put(h, 'sdcard/SotN', 'a.iso', shape('iso', '.iso')); put(h, 'storage/1234-5678/zz/deep', DULL); a = app(home=h, discs=(), vols=[ID]); looked(a); a.pause(200); t('a .chd somewhere else, further on: that one takes its place', chosen(a) == '/storage/1234-5678/zz/deep/' + DULL, (chosen(a), a.trail()[-300:])); clean(a, 'an .iso, and better'); a.close()
    h = home(); d = 'storage/1234-5678/psx'; put(h, d, STEM + '.iso', shape('iso', '.iso')); tracks(h, d); a = app(home=h, discs=(), vols=[ID]); looked(a); read(a); a.pause(200); t('an .iso beside a .cue of its own name with .bin files: the .cue', chosen(a) == '/%s/%s.cue' % (d, STEM), chosen(a)); t('and it plays', begin(a) and a.get('gameId') == MINE, told(a)); a.key('BACK'); a.press('tolaunch', 'discs', 'pick0')
    w = answer(a, 32, addr(ID, 'psx/%s.iso' % STEM)); t('that .iso picked: the .cue too', chosen(a) == '/%s/%s.cue' % (d, STEM) and w.startswith(READY + ' DISC: '), (chosen(a), w)); clean(a, 'an .iso beside a .cue'); a.close()
    h = home(); put(h, d, 'q.iso', shape('iso', '.iso')); open('%s/%s/q.cue' % (h, d), 'w').write('FILE "q.iso" BINARY\n  TRACK 01 MODE1/2048\n    INDEX 01 00:00:00\n'); a = app(home=h, discs=(), vols=[ID]); m = a.menu; looked(a); read(a); a.pause(200); t('a .cue that leads to an .iso: the .iso', chosen(a) == '/%s/q.iso' % d, chosen(a)); t('and it plays', begin(a) and a.get('gameId') == MINE, told(a)); a.key('BACK'); a.press('tolaunch', 'discs', 'pick0')
    w = answer(a, 32, addr(ID, 'psx/q.cue')); t('that .cue picked: the same', chosen(a) == '/%s/q.iso' % d and w == READY + NOMUSIC + ' DISC: q.iso', (chosen(a), w)); clean(a, 'a .cue to an .iso'); a.close()

def g_findmore():
    """FIND MY DISC: a card put in later, a disc that was moved; what it says when there is none, another country's, another game of the series, a packed one, one it can't look into"""
    h = home(); a = app(home=h, discs=()); m = a.menu; looked(a); t('no disc anywhere: the launcher says so and what to do', re.fullmatch(r"NO SYMPHONY OF THE NIGHT DISC IN \d+ FOLDERS?\. PICK IT IN ANDROID'S FILE PICKER\.", m.line()) and told(a) == [] and m.label('discs') == 'PICK DISC', m.line())
    put(h, 'storage/1234-5678/Games', DULL); a.cmd('vols', ids=[ID]); a.press('discs', 'find'); ok = a.until(lambda: chosen(a) and not m.E('fd.on'), 15000); a.pause(200); w = m.line()
    t('a card put in, FIND MY DISC: found by its own ID', ok and chosen(a) == '/storage/1234-5678/Games/' + DULL and 'FOUND YOUR DISC ON THE SD CARD, IN Games.' in w and told(a) == [], (chosen(a), w)); t('there is nothing left to find, so the row is dim, and the pointer is on BACK', m.off('find') and m.focus() == 'dback', (m.off('find'), m.focus()))
    a.press('dback'); t('the launcher: START GAME, and not a word of it', m.keys()[0] == 'start' and not m.off('start') and m.line() == 'DISC READY', (m.keys(), m.line())); a.press('discs'); t('nor on the disc page the next time', m.line() == 'DISC: ' + DULL, m.line()); clean(a, 'none, then a card'); a.close()
    h = home(); put(h, 'storage/1234-5678/new place'); a = app(home=h, discs=(), vols=[ID], prefs={'disc1': h + '/storage/1234-5678/old place/' + ME}); ok = a.until(lambda: 'new place' in chosen(a), 15000); a.pause(300); t('moved to another folder: found again at the start', ok and not a.menu.off('start'), (chosen(a), a.menu.line())); a.close()
    h = home(); f = h + '/storage/emulated/0/Download'; os.makedirs(f); open(f + '/Castlevania Chronicles (USA).iso', 'wb').write(iso('SLUS_013.84', 600)); a = app(home=h, discs=()); m = a.menu; looked(a); a.pause(100); eu = 'Castlevania - Symphony of the Night (Europe).iso'
    t('Castlevania Chronicles is another game: not a word of it', not chosen(a) and m.line().startswith('NO SYMPHONY OF THE NIGHT DISC IN '), (chosen(a), m.line())); open(f + '/' + eu, 'wb').write(iso('SLES_005.24', 600)); a.press('discs', 'find'); a.pause(300); looked(a); a.pause(100)
    t("another country's: named, with its number, and not chosen", 'FOUND SYMPHONY OF THE NIGHT, BUT NOT THE USA DISC: ' + eu + ' IS SLES00524.' in m.line() and not chosen(a) and not m.off('find'), (m.line(), chosen(a))); os.remove(f + '/' + eu)
    with open(f + '/SotN (USA).7z', 'wb') as z: z.truncate(400 << 20)
    a.press('find'); a.pause(300); looked(a); a.pause(100); t('a packed disc: what to do with it', 'SotN (USA).7z IS PACKED. UNPACK IT, THEN PRESS FIND MY DISC.' in m.line(), m.line())
    open(f + '/SotN.pbp', 'wb').write(b'\0PBP' + bytes(2 << 20)); a.press('find'); a.until(lambda: chosen(a), 9000); a.pause(300); looked(a); a.pause(200); t("one this app can't look into, by its name, while there's nothing better, and what goes without it", chosen(a) == '/storage/emulated/0/Download/SotN.pbp' and 'FOUND YOUR DISC IN Download.' + NOMAP in m.line(), (chosen(a), m.line())); clean(a, 'none of use'); a.close()
    h2 = home(); shutil.copytree(f, h2 + '/storage/emulated/0/Download'); put(h2, 'storage/1234-5678/Games', DULL); a = app(home=h2, discs=(), vols=[ID]); ok = a.until(lambda: DULL in chosen(a), 15000); a.pause(300); looked(a)
    t('with all of those there, the one on the card that it can read is the one chosen', ok and chosen(a) == '/storage/1234-5678/Games/' + DULL, (chosen(a), a.menu.line())); clean(a, 'one among many'); a.close()

def g_findbig():
    """a card with more folders than the search goes through; STOP LOOKING; a game started meanwhile"""
    h = home(); c = h + '/storage/1234-5678'
    for i in range(41):
        for k in range(500): os.makedirs('%s/set %d/one %d' % (c, i, k))
    a = app(home=h, discs=(), vols=[ID]); m = a.menu; looked(a); a.pause(100); w = m.line(); t("20,541 folders on it: it stops at 20,000 and says that wasn't all", 'NO SYMPHONY OF THE NIGHT DISC IN 20,000 FOLDERS (NOT ALL OF THEM).' in w, w)
    # this PC is through 20,000 empty folders in a second or two, so what comes in the middle of a search is asked for in one breath with it (menu_pick_test.py has the page's side)
    last = lambda: a.trail().split('looking for the disc (FIND MY DISC)')[-1]; off = lambda: a.until(lambda: 'the search ended' in last() and ', called off' in last(), 5000)
    a.press('discs'); m.E('App.findDiscs();App.findStop()'); t('STOP LOOKING ends it at once', off() and not a.until(lambda: m.E('fd.on'), 700), last()); put(h, 'sdcard/SotN'); a.press('pick0'); answer(a, 32, addr('primary', 'SotN/' + ME)); t('the disc picked', chosen(a).endswith(ME), (chosen(a), m.line()))
    read(a); m.E('App.findDiscs();App.start()'); ok = a.until(a.playing, 20000); t('START in the middle of one: the game starts and the search ends', ok and off(), (ok, last()[-400:])); a.pause(500); a.key('BACK'); a.press('tolaunch'); a.pause(600)
    t('back on the launcher: not a word of it', 'LOOKING' not in m.line() and 'FOLDERS' not in m.line() and 'LEFT OFF' in m.line(), m.line()); clean(a, 'many folders'); a.close()


# ---------------------------------------------------------------- choosing it in Android's own file picker
def g_pick():
    """PICK DISC in Android's own picker: what it's asked for; a disc on a card; none, a wrong one; from Downloads and a file manager; what isn't a disc"""
    h = home(); a = app('thor', home=h, discs=()); m = a.menu; looked(a); on = 'My stuff/K & x/' + DULL; put(h, 'storage/1234-5678/My stuff/K & x', DULL); a.cmd('vols', ids=[ID])
    a.press('discs', 'pick0'); q = a.cmd('question'); x = q['extras']; t("PICK DISC opens Android's own picker: any kind of file, one, at the card", q['action'] == 'android.intent.action.OPEN_DOCUMENT' and q['code'] == 32 and q['type'] == '*/*' and 'OPENABLE' in str(q['cats']) and 'android.intent.extra.ALLOW_MULTIPLE' not in x and x[INIT] == ES + '1234-5678%3A', q)
    w = answer(a, 32, addr(ID, on)); t('picked on the card: played from where it is', chosen(a) == '/storage/1234-5678/' + on and w == READY + ' DISC: ' + DULL and m.cur() == 's-discs' and m.focus() == 'pick0', (chosen(a), w, m.focus())); read(a)
    a.press('dback'); t('the game plays from there', begin(a)); a.key('BACK'); a.press('tolaunch', 'discs'); t('the line about the pick went with the page', m.line() == 'DISC: ' + DULL, m.line()); w = opens(a); t('the next time it opens in that disc\'s folder', w == '1234-5678:My stuff/K & x', w)
    was = chosen(a); t('closed without a pick: nothing said, nothing changed', chosen(a) == was and m.line() == 'DISC: ' + DULL and not m.off('pick0'), (chosen(a), m.line())); open(h + '/storage/1234-5678/other.iso', 'wb').write(iso('SLUS_901.01', 600)); a.press('pick0'); w = answer(a, 32, addr(ID, 'other.iso'))
    t('another game: refused by its number', chosen(a) == was and wrong('SLUS90101') + ASWAS in w, w); open(h + '/storage/1234-5678/eu.iso', 'wb').write(iso('SLES_005.24', 600)); a.press('pick0'); w = answer(a, 32, addr(ID, 'eu.iso')); t("another country's: the same, since the app can't start it", chosen(a) == was and wrong('SLES00524') + ASWAS in w, w)
    open(h + '/storage/1234-5678/broken.chd', 'wb').write(b'MComprHD' + bytes(900000)); a.press('pick0'); w = answer(a, 32, addr(ID, 'broken.chd')); t('a broken file: not chosen', chosen(a) == was and 'NOT CHOSEN: ' in w and ASWAS in w, w)
    put(h, 'sdcard/Download', 'dl.chd'); a.press('pick0'); w = answer(a, 32, addr('primary', 'Download/dl.chd')); t("in the device's own storage", chosen(a) == '/storage/emulated/0/Download/dl.chd' and READY in w, (chosen(a), w))
    dl = 'content://com.android.providers.downloads.documents/document/'; f = h + '/storage/1234-5678/' + on; there = '/storage/1234-5678/' + on
    ways = (('Downloads, by where the open file is', dl + 'msf%3A1000000033', {'file': f, 'name': DULL, 'link': '/mnt/user/0/1234-5678/' + on}), ('Downloads, by its path', dl + 'raw%3A%2Fstorage%2F1234-5678%2FMy%20stuff%2FK%20%26%20x%2F' + DULL, {'file': f, 'name': DULL}),
            ('a file manager that gives neither name nor size', 'content://org.made.up.files/root/storage/1234-5678/My%20stuff/K%20&%20x/' + DULL, {'file': f, 'noRow': True, 'pipe': True, 'link': 'pipe:[1234]'}))
    a.cmd('docs', map={u: d for _, u, d in ways})
    for what, u, _ in ways:
        m.E("App.setDisc(0,'');refresh()"); a.press('pick0'); w = answer(a, 32, u); t(what, chosen(a) == there and READY in w, (chosen(a), w))
    m.E("App.setDisc(0,'');refresh()"); a.press('pick0'); w = answer(a, 32, addr(ID, 'eu.iso')); t("another country's with no disc chosen: not chosen either", not chosen(a) and w == wrong('SLES00524') + ' DISC: NOT CHOSEN', (chosen(a), w)); m.E("(p)=>{App.setDisc(0,p);refresh()}", h + was)
    open(h + '/storage/1234-5678/twin.iso', 'wb').write(iso('SLUS_000.67', 600)); open(h + '/far.iso', 'wb').write(iso('SLUS_000.67', 700)); u = addr(ID, 'twin.iso'); a.cmd('docs', map={u: {'file': h + '/far.iso', 'name': 'twin.iso', 'link': 'pipe:[7]'}}); was = chosen(a); a.press('pick0'); w = answer(a, 32, u)
    t('a file of that name there, but of another length: not the one picked, so the page asks to copy', m.keys() == ['faryes', 'farno'] and chosen(a) == was and "twin.iso IS WHERE THE APP CAN'T PLAY FROM." in w, (m.keys(), chosen(a), w)); a.press('farno')
    for f, want in (('SotN (USA).zip', 'IS PACKED. UNPACK IT FIRST.'), ('holiday.jpg', 'IS NOT A DISC IMAGE (.CHD, .CUE, .BIN, .ISO, .IMG OR .PBP).')):
        open(h + '/storage/1234-5678/' + f, 'wb').write(b'x' * 5000); was = chosen(a); a.press('pick0'); w = answer(a, 32, addr(ID, f)); t(f + ': the line says what it is', f + ' ' + want in w and chosen(a) == was, w)
    x = a.trail(); t("the trail has what happened, and nobody's folders", 'picked for the disc: 1 file, 1 with a path, 1 on a card' in x and 'My stuff' not in x and DULL not in x, [l for l in x.split('\n') if 'My stuff' in l or DULL in l][:3]); clean(a, 'the picker'); a.close()

def g_pickcue():
    """a .cue picked; and a .bin or a track picked: the .cue beside it that has it is chosen; the second track alone is no disc"""
    h = home(); a = app('thor', home=h, discs=(), vols=[ID]); m = a.menu; looked(a); c = 'storage/1234-5678/'; one(h, c + 'one'); tracks(h, c + 'all', ('Q01.bin', 'Q02.bin'), 'the whole.cue'); tracks(h, c + 'usual'); one(h, c + 'alone', cue=False); put(h, c + 'first', 'q.bin', shape('tracks', ' (Track 1).bin')); put(h, c + 'music', 'q2.bin', shape('tracks', ' (Track 2).bin'))
    a.press('discs'); pick = lambda p: (a.press('pick0'), answer(a, 32, addr(ID, p)))[1]; T = 'a file of a set was picked: the .cue is taken'
    w = pick('one/a.cue'); t('a .cue: the .bin it names is what is looked at', chosen(a) == '/' + c + 'one/a.cue' and w == READY + ' DISC: a.cue' and T not in a.trail(), (chosen(a), w)); read(a); a.press('dback'); t('and it plays', begin(a) and a.get('gameId') == MINE, a.get('gameId')); a.key('BACK'); a.press('tolaunch', 'discs'); m.E("App.setDisc(0,'');refresh()")
    w = pick('one/a.bin'); t('its .bin: the .cue is chosen', chosen(a) == '/' + c + 'one/a.cue' and w == READY + ' DISC: a.cue' and T in a.trail(), (chosen(a), w)); w = opens(a); t('and the picker opens there again', w == ID + ':one', w)
    w = pick('all/Q01.bin'); t("the first of two tracks, the .cue under another name: the .cue", chosen(a) == '/' + c + 'all/the whole.cue' and w == READY + ' DISC: the whole.cue', (chosen(a), w)); a.press('dback'); ok = begin(a); l = opened(a, '.bin'); t('it plays, with both open', ok and a.get('gameId') == MINE and l == ['Q01.bin', 'Q02.bin'] or l == sorted(os.path.basename(shape('tracks', ' (Track %d).bin' % k)) for k in (1, 2)), (a.get('gameId'), l)); a.key('BACK'); a.press('tolaunch', 'discs')
    w = pick('usual/%s (Track 2).bin' % STEM); t('the track of music, under the usual names: the same', chosen(a) == '/%susual/%s.cue' % (c, STEM) and READY in w, (chosen(a), w)); w = pick('alone/a.bin'); t('a whole .bin with no .cue: chosen, and nothing is missing', chosen(a) == '/' + c + 'alone/a.bin' and w == READY + ' DISC: a.bin', (chosen(a), w)); a.press('dback'); t('and it plays', begin(a) and a.get('gameId') == MINE); a.key('BACK'); a.press('tolaunch', 'discs')
    w = pick('first/q.bin'); t('the first track alone: chosen (all the game\'s own music is in it)', chosen(a) == '/' + c + 'first/q.bin' and w == READY + ' DISC: q.bin', (chosen(a), w)); was = chosen(a); w = pick('music/q2.bin'); t('the second track alone: no disc', chosen(a) == was and w.startswith('NOT CHOSEN: ') and ASWAS in w, (chosen(a), w)); clean(a, 'a .cue'); a.close()

def g_pickplace():
    """where Android's picker opens once the disc is gone: not at a place that's gone too; and coming back to the app with the card pulled out, and put in again"""
    h = home(); os.makedirs(h + '/sdcard/ROMs/psx'); open(h + '/sdcard/ROMs/psx/other.txt', 'w').write('x'); a = app('thor', home=h, discs=(), vols=[ID]); m = a.menu; looked(a); put(h, 'storage/1234-5678/My stuff', DULL); mine, c = h + '/storage/1234-5678/My stuff', h + '/storage/1234-5678'
    a.press('discs'); w = opens(a); t('nothing picked yet: in the PlayStation folder the search came across', w == 'primary:ROMs/psx', w); a.press('pick0'); answer(a, 32, addr(ID, 'My stuff/' + DULL)); t('picked on the card', chosen(a).endswith(DULL), chosen(a)); read(a)
    os.rename(mine, c + '/away'); m.E('refresh()'); t('it goes while the page is up: START is off, and "ready to play" goes with it', READY not in m.line() and ROW in m.line() and not m.off('find'), m.line()); w = opens(a); t("the disc moved, its folder gone: in the PlayStation folder, not at a place that isn't there", w == 'primary:ROMs/psx', w)
    os.makedirs(mine); w = opens(a); t('its folder is there without it: in it', w == '1234-5678:My stuff', w); os.rmdir(mine); os.rename(c + '/away', mine); w = opens(a); t('the disc back: in its folder', w == '1234-5678:My stuff', w)
    # the card pulled out while the app is away: the page shows it without a press
    a.press('dback'); t('ready', not m.off('start') and m.line() == 'DISC READY', m.line()); a.cmd('life', to='pause'); a.pause(200); os.rename(c, h + '/pulled'); a.cmd('vols', ids=[]); a.cmd('life', to='resume'); a.pause(300)
    t('back in the app with the card gone: START GAME is dim, by itself', m.cur() == 's-launch' and m.off('start') and 'CHOOSE THE DISC AGAIN' in m.line(), (m.off('start'), m.line())); a.press('discs'); w = opens(a); t('and the picker opens in the PlayStation folder', w == 'primary:ROMs/psx', w)
    a.press('dback'); a.cmd('life', to='pause'); a.pause(200); os.rename(h + '/pulled', c); a.cmd('vols', ids=[ID]); a.cmd('life', to='resume'); a.pause(300); t('the card in again: ready again', not m.off('start') and m.line() == 'DISC READY', m.line()); t('and it plays', begin(a)); a.key('BACK'); a.press('tolaunch')
    # "Downloads" gives a number: the folder is remembered by the path that the open file has
    put(h, 'sdcard/Download/new', 'dl.chd'); d = h + '/sdcard/Download/new'; dl = 'content://com.android.providers.downloads.documents/document/msf%3A1000000033'; a.cmd('docs', map={dl: {'file': d + '/dl.chd', 'name': 'dl.chd', 'link': '/mnt/user/0/emulated/0/Download/new/dl.chd'}})
    m.E("App.setDisc(0,'');refresh()"); a.press('discs', 'pick0'); answer(a, 32, dl); t('picked through Downloads, by its number', chosen(a).endswith('Download/new/dl.chd'), chosen(a)); read(a); os.remove(d + '/dl.chd'); w = opens(a); t('the file gone: in the folder it was in', w == 'primary:Download/new', w)
    os.rmdir(d); w = opens(a); t('and the folder too: in the PlayStation folder', w == 'primary:ROMs/psx', w); shutil.rmtree(h + '/sdcard/ROMs'); w = opens(a); t('and that one too: at the card', w == '1234-5678:', w); a.press('dback', 'settings', 'system', 'bios')
    q = a.cmd('question'); f = h + '/sdcard/tmp/x.bin'; os.makedirs(h + '/sdcard/tmp'); open(f, 'wb').write(b'x'); a.cmd('result', code=q['code'], uri=addr('primary', 'tmp/x.bin')); a.pause(400); told(a)
    b = lambda: (a.press('bios'), urllib.parse.unquote(a.cmd('question')['extras'].get(INIT) or '').replace(urllib.parse.unquote(ES), ''), a.cmd('result', code=17, ok=False))[1]; w = b(); os.remove(f); x = b(); os.rmdir(h + '/sdcard/tmp'); y = b()
    t('BIOS the same: its folder while that is there, then the top of the storage', (w, x, y) == ('primary:tmp', 'primary:tmp', 'primary:'), (w, x, y)); clean(a, 'where it opens'); a.close()
    # a drive that Android keeps to itself: the app can't look, so it goes by whether Android still has the drive
    h = home(); os.makedirs(h + '/away'); open(h + '/away/one.iso', 'wb').write(iso('SLUS_000.67', 600)); u = addr('AAAA-BBBB', 'psx/one.iso'); a = app(home=h, discs=(), drives=['AAAA-BBBB'], docs={u: {'file': h + '/away/one.iso', 'link': '/mnt/media_rw/AAAA-BBBB/psx/one.iso'}}); m = a.menu; looked(a)
    a.press('discs', 'pick0'); answer(a, 32, u); a.press('farno'); w = opens(a); t("a drive apps can't read: there again, while it's in", w == 'AAAA-BBBB:psx', w); a.cmd('drives', ids=[]); w = opens(a); t("and not once it's out", w == 'primary:', w)
    cl = 'content://org.made.up.cloud/document/acc%3D1%3Bdoc%3D99'; a.cmd('docs', map={cl: {'file': h + '/away/one.iso', 'name': 'one.iso', 'link': 'pipe:[99]'}}); a.press('pick0'); answer(a, 32, cl); a.press('farno'); w = opens(a); t('a cloud: only Android can tell, so its address as it was', w == urllib.parse.unquote(cl), w); clean(a, 'drives'); a.close()


# ---------------------------------------------------------------- a disc that has to be copied in
def far(h):
    """a drive that only Android can read, with made-up discs and the real one on it: (its folder, a file's address, docs for the phone, the app's folder, the halves of copies in it)"""
    d = h + '/away'; os.makedirs(d); sd = h + SOTN
    for f, i in (('one.iso', 'SLUS_000.67'), ('two.iso', 'SLUS_000.67'), ('three.iso', 'SLUS_000.67'), ('other.iso', 'SLUS_901.01')): open(d + '/' + f, 'wb').write(iso(i, 600))
    open(d + '/three.iso', 'ab').write(bytes(2048)); os.symlink(real(), d + '/real.chd'); open(d + '/list.cue', 'w').write('FILE "one.iso" BINARY\n'); U = lambda f: addr('AAAA-BBBB', f)
    return d, U, lambda f, **k: {U(f): dict({'file': d + '/' + f, 'link': '/mnt/media_rw/AAAA-BBBB/' + f}, **k)}, sd, lambda: glob.glob(sd + '*.copying')

def g_pickcopy():
    """a disc on a drive that apps can't read: asked about, copied in, played; stopped, broken off, no room, another game's, a .cue, a cloud's"""
    h = home(); d, U, D, sd, halves = far(h); a = app(home=h, discs=(), drives=['AAAA-BBBB'], docs={**D('one.iso', kbps=500), **D('two.iso'), **D('three.iso', breaks=600000), **D('other.iso'), **D('real.chd'), **D('list.cue')}); m = a.menu; looked(a); a.press('discs', 'pick0'); w = answer(a, 32, U('one.iso'))
    t('a drive Android keeps to itself: the page asks before it copies', m.keys() == ['faryes', 'farno'] and m.label('faryes') == 'COPY IT (1 MB)' and "one.iso IS WHERE THE APP CAN'T PLAY FROM. COPY IT INTO ITS FOLDER?" in w and ' FREE.' in w and w.endswith(NOMUSIC.strip()) and not chosen(a) and m.focus() == 'faryes', (m.keys(), m.label('faryes'), w))
    a.key('BACK'); t('Back is NO', m.keys()[0] == 'pick0' and 'NOT COPIED, SO NOT CHOSEN.' in m.line() and m.cur() == 's-discs', m.line()); a.press('pick0'); answer(a, 32, U('one.iso')); a.press('faryes'); seen = set(); a.until(lambda: seen.add(m.line()) or chosen(a), 15000, 60); a.pause(300)
    t("COPY IT: the count, then it is chosen from the app's folder, the same to the byte", any(re.search(r'COPYING one\.iso \d+%, \d+ [KM]B OF 1 MB', x) for x in seen) and chosen(a) == SOTN + 'one.iso' and open(sd + 'one.iso', 'rb').read() == open(d + '/one.iso', 'rb').read() and not halves() and READY in m.line(), (sorted(seen)[:3], chosen(a), halves(), m.line()))
    a.press('pick0'); answer(a, 32, U('one.iso')); t0 = time.time(); a.press('faryes'); a.until(lambda: m.keys()[0] == 'pick0' and not m.E('discsBusy()'), 9000); t("picked again: the copy that's there is used, and it stays", time.time() - t0 < 2 and glob.glob(sd + 'one*') == [sd + 'one.iso'] and chosen(a).endswith('/one.iso'), (time.time() - t0, glob.glob(sd + 'one*')))
    open(sd + 'two.iso', 'wb').write(b'something else'); a.press('pick0'); answer(a, 32, U('two.iso')); a.press('faryes'); a.until(lambda: 'two' in chosen(a), 9000); t('another file of that name is there: it stays, and the copy gets a number', chosen(a) == SOTN + 'two (2).iso' and open(sd + 'two.iso', 'rb').read() == b'something else', chosen(a))
    a.press('pick0'); w = answer(a, 32, U('list.cue')); t('a .cue there: it only points to the disc, and that has to be picked itself', 'list.cue ONLY POINTS TO THE DISC. PICK THE .CHD OR THE .BIN.' + ASWAS in w and m.keys()[0] == 'pick0' and 'two (2)' in chosen(a), (w, chosen(a)))
    a.press('pick0'); answer(a, 32, U('three.iso')); a.press('faryes'); a.until(lambda: 'NOT COPIED' in m.line(), 9000); t('a drive pulled out in the middle: said, no half of it left, and the disc as it was', 'NOT COPIED: THE FILE COULD NOT BE READ TO THE END.' + ASWAS in m.line() and not halves() and not os.path.exists(sd + 'three.iso') and 'two (2)' in chosen(a), (m.line(), halves()))
    a.press('pick0'); answer(a, 32, U('other.iso')); a.press('faryes'); a.until(lambda: 'THAT DISC IS' in m.line(), 9000); t('a copy that turns out to be another game is thrown away', wrong('SLUS90101') + ASWAS in m.line() and not os.path.exists(sd + 'other.iso') and os.path.exists(sd + 'two (2).iso'), (m.line(), glob.glob(sd + '*')))
    a.cmd('docs', map=D('three.iso', size=os.path.getsize(d + '/three.iso') + 2048)); a.press('pick0'); answer(a, 32, U('three.iso')); a.press('faryes'); a.until(lambda: 'NOT COPIED' in m.line(), 9000)
    t('one that ends too soon with no error: the same', 'NOT COPIED: THE FILE COULD NOT BE READ TO THE END.' + ASWAS in m.line() and not halves() and not os.path.exists(sd + 'three.iso') and 'two (2)' in chosen(a), (m.line(), halves(), chosen(a)))
    a.cmd('docs', map={**D('three.iso', kbps=200), **D('one.iso', size=9 << 50), **D('real.chd')}); a.press('pick0'); answer(a, 32, U('three.iso')); a.press('faryes'); a.until(lambda: m.label('find') == 'STOP COPYING', 3000); a.pause(500); a.press('find'); a.until(lambda: 'STOPPED' in m.line(), 5000)
    t('STOP COPYING does, and leaves nothing', 'THE COPY WAS STOPPED.' in m.line() and a.until(lambda: not halves(), 3000) and not os.path.exists(sd + 'three.iso'), (m.line(), halves())); a.press('pick0'); answer(a, 32, U('one.iso')); a.press('faryes'); a.until(lambda: 'NOT COPIED' in m.line(), 5000)
    t('no room for it: how much is needed and how much there is', re.search(r'NOT COPIED: NOT ENOUGH ROOM: [\d.]+ GB NEEDED, [\d.]+ GB FREE\.', m.line()) and not halves(), m.line())
    cl = 'content://org.made.up.cloud/document/acc%3D1%3Bdoc%3D99'; a.cmd('docs', map={cl: {'file': d + '/three.iso', 'name': 'three.iso', 'link': 'pipe:[99]', 'holds': 9000}, **D('real.chd')}); a.press('pick0'); t0 = time.time(); answer(a, 32, cl); took = time.time() - t0
    t('a cloud that fetches the whole file before it opens: not waited for, the page asks after six seconds', m.keys() == ['faryes', 'farno'] and 5 < took < 9, (took, m.keys(), m.line())); a.press('faryes'); a.until(lambda: m.label('find') == 'STOP COPYING', 3000); a.pause(450); t0 = time.time(); a.press('find', wait=0); a.until(lambda: 'STOPPED' in m.line(), 5000)
    t("STOP COPYING doesn't wait for it either", 'THE COPY WAS STOPPED.' in m.line() and time.time() - t0 < 2 and not m.off('pick0'), (time.time() - t0, m.line())); a.press('pick0'); answer(a, 32, U('real.chd')); a.press('faryes'); ok = a.until(lambda: chosen(a).endswith('real.chd') and not m.E('discsBusy()'), 60000, 100); read(a)
    a.press('dback'); t('the real disc copied in: the game plays from it', ok and begin(a) and a.get('gameId') == MINE, (chosen(a), m.line())); a.pause(6500); t('and the one that was stopped leaves nothing when it opens at last', not halves() and not os.path.exists(sd + 'three.iso'), glob.glob(sd + '*')); clean(a, 'copies'); a.close()

def g_copykeep():
    """what is deleted, and what never is: only what the last copy made, and not when the disc is chosen from it, however its path is written; the app closed or made anew in the middle of a copy"""
    h = home(); d, U, D, sd, halves = far(h); a = app(home=h, discs=(), drives=['AAAA-BBBB'], docs={**D('one.iso'), **D('two.iso'), **D('three.iso', kbps=200), **D('other.iso')}); m = a.menu; looked(a); a.press('discs'); o = SOTN; drop = lambda p: (m.E('(p)=>App.copyDrop(p)', p), a.pause(60))
    def copy(f, code=32): a.press('pick0'); answer(a, code, U(f)); a.press('faryes'); a.until(lambda: not m.E('discsBusy()') and 'pick0' in m.keys(), 9000); a.pause(250)
    copy('other.iso'); t('another game with no disc there: not chosen either, and its copy goes', not chosen(a) and wrong('SLUS90101') in m.line() and not os.path.exists(sd + 'other.iso'), (chosen(a), m.line(), glob.glob(sd + '*'))); copy('one.iso'); drop(h + o + 'one.iso'); t('the copy the disc is chosen from: it stays', chosen(a) == o + 'one.iso' and os.path.exists(sd + 'one.iso'), (chosen(a), glob.glob(sd + '*')))
    drop(h + '/sdcard/SotN/one.iso'); drop(h + '/storage/emulated/0/SotN/../SotN/one.iso'); t('by its other paths too', os.path.exists(sd + 'one.iso'), glob.glob(sd + '*')); m.E("(p)=>{App.setDisc(0,p);refresh()}", h + '/sdcard/SotN/one.iso'); drop(h + o + 'one.iso'); t('and chosen by one of those: it stays', os.path.exists(sd + 'one.iso'), glob.glob(sd + '*'))
    open(sd + 'mine.iso', 'wb').write(b'the player\'s own'); drop(h + o + 'mine.iso'); t("a file no copy made: it stays", os.path.exists(sd + 'mine.iso')); copy('two.iso'); drop(h + o + 'one.iso'); t('an earlier copy, once there is a later one: it stays', os.path.exists(sd + 'one.iso') and chosen(a) == o + 'two.iso', (chosen(a), glob.glob(sd + '*')))
    m.E("(p)=>App.setDisc(0,p)", h + o + 'one.iso'); m.E('refresh()'); drop(h + o + 'two.iso'); t('the last copy, with no disc chosen from it: it goes', not os.path.exists(sd + 'two.iso') and os.path.exists(sd + 'one.iso'), glob.glob(sd + '*'))
    copy('one.iso'); drop(h + o + 'one.iso'); m.E("App.setDisc(0,'')"); drop(h + o + 'one.iso'); t('one that was there already and served again is not the last copy\'s: it stays', os.path.exists(sd + 'one.iso'), glob.glob(sd + '*')); m.E("(p)=>{App.setDisc(0,p);refresh()}", h + o + 'one.iso'); shutil.copyfile(d + '/other.iso', sd + 'other.iso'); copy('other.iso')
    t("another game's file that was there already, picked on the drive: not chosen, and it stays", chosen(a) == o + 'one.iso' and wrong('SLUS90101') in m.line() and os.path.exists(sd + 'other.iso'), (chosen(a), m.line(), glob.glob(sd + '*')))
    # the screen made anew in the same process with a copy under way: that one ends, and the new screen can start its own
    a.press('pick0'); answer(a, 32, U('three.iso')); a.press('faryes'); a.until(halves, 5000); a.cmd('life', to='again'); a.cmd('life', to='resume'); a.pause(700); m = a.menu; t('the screen made anew in the middle of a copy: it ends and leaves nothing', a.until(lambda: not halves(), 4000) and not m.E('discsBusy()') and a.cmd('webs') and len(a.cmd('webs')) == 2, (halves(), len(a.cmd('webs'))))
    a.press('discs'); copy('two.iso'); t('and the new one copies', chosen(a) == o + 'two.iso' and not halves(), (chosen(a), m.line())); clean(a, 'what is kept'); leave(a)
    a = app(home=h, discs=(), prefs=None, drives=['AAAA-BBBB'], docs=D('three.iso', kbps=200)); m = a.menu; a.press('discs', 'pick0'); answer(a, 32, U('three.iso')); a.press('faryes'); a.until(halves, 5000); a.p.kill(); a.p.wait(); t('the app gone in the middle: half a copy is there', len(halves()) == 1, halves()); a.close()
    a = app(home=h, discs=(), prefs=None); a.pause(400); t('the next start throws it away, and whole files stay', not halves() and all(os.path.exists(sd + f) for f in ('one.iso', 'two.iso', 'mine.iso', 'other.iso')), glob.glob(sd + '*')); a.close()


# ---------------------------------------------------------------- without what the picker needs, and what else is picked
def g_pickno():
    """no picker, only the older kind, no permission to read the storage; the app closed by Android while the picker is up, for good or only its screen"""
    h = home(); a = app('thor', home=h, discs=(), noFileBox=True); m = a.menu; looked(a); put(h, 'storage/1234-5678/deep', DULL); a.cmd('vols', ids=[ID]); a.press('discs', 'pick0'); a.pause(300); names = lambda: m.E('fileItems.map(e=>e.name)'); row = lambda n: (a.press('f%d' % names().index(n)), a.pause(200))
    t("no picker on the device: the app's own list, and the card is in it", m.cur() == 's-files' and names() == ['THIS DEVICE', 'SD CARD 1234-5678'] and 'STORAGES' in m.words() and m.off('up'), (m.cur(), names(), m.words()[:4])); row('SD CARD 1234-5678'); t('into the card; UP goes back to the storages', 'deep' in names() and not m.off('up'), names()); a.press('up'); a.pause(150)
    ok = names() == ['THIS DEVICE', 'SD CARD 1234-5678']; row('SD CARD 1234-5678'); row('deep'); row(DULL); a.until(lambda: chosen(a) and not m.E('discsBusy()'), 9000); a.pause(200); t('the disc picked there', ok and chosen(a) == '/storage/1234-5678/deep/' + DULL and m.cur() == 's-discs' and READY in m.line(), (chosen(a), m.cur(), m.line())); clean(a, 'no picker'); a.close()
    a = app(home=home(), discs=(), noAction='android.intent.action.OPEN_DOCUMENT'); a.press('discs', 'pick0'); q = a.cmd('question'); t('only the older kind of picker: that one', q and q['action'] == 'android.intent.action.GET_CONTENT' and q['code'] == 32, q); a.close()
    h = home(); f = h + '/away.iso'; open(f, 'wb').write(iso('SLUS_000.67', 600)); u = addr(ID, 'psx/one.iso'); a = app(home=h, discs=(), vols=[ID], storage=False, askStorage=True, docs={u: {'file': f, 'name': 'one.iso', 'link': '/storage/1234-5678/psx/one.iso'}}); m = a.menu; a.cmd('permit', yes=False); a.pause(300); a.cmd('question', clear=True)
    a.press('discs', 'pick0'); q = a.cmd('question'); t('no file access: PICK DISC asks for it first', q and 'READ_EXTERNAL_STORAGE' in q.get('permission', [''])[0], q); a.cmd('permit', yes=False); a.pause(200); q = a.cmd('question'); t('refused: the picker opens all the same', q.get('action') == 'android.intent.action.OPEN_DOCUMENT', q)
    w = answer(a, 32, u); t('and the page says what allowing it would save', 'OR ALLOW FILE ACCESS AND PICK AGAIN: NO COPY IS NEEDED THEN.' in w and m.keys() == ['faryes', 'farno'], w); a.press('farno'); told(a); a.press('find'); a.cmd('permit', yes=False); a.pause(200); w = told(a); t("FIND MY DISC asks too, and says why it can't", any('Allow file access first' in x for x in w), w)
    put(h, 'storage/1234-5678/psx', DULL); a.press('find'); a.cmd('permit', yes=True); ok = a.until(lambda: chosen(a), 15000); a.pause(200); t('allowed: found', ok and chosen(a) == '/storage/1234-5678/psx/' + DULL, (chosen(a), m.line())); clean(a, 'no file access'); a.close()
    a = app(home=home(), discs=(), storage=False, neverAsk=True); a.pause(300); a.past(); a.press('discs', 'pick0'); a.pause(300); q, p = a.cmd('question'), a.past(); t('refused for good: straight to the picker, no settings page', q.get('action') == 'android.intent.action.OPEN_DOCUMENT' and not [x for x in p if 'opens' in x], (q, p)); a.close()

def g_pickanew():
    """Android needed the memory while its picker was up: the app is made anew, with what it had kept, and gets the answer then"""
    h = home(); put(h, 'storage/1234-5678/psx', DULL); mine = h + '/sdcard/SotN/' + ME; a = app(home=h, discs=(1,), vols=[ID], prefs={'disc1': mine, 'showAtStart': False, 'resume': False}); a.until(a.playing, 20000); a.key('BACK'); a.press('tolaunch', 'discs', 'pick0'); a.cmd('life', to='pause'); b = a.cmd('keep'); a.p.kill(); a.p.wait(); a.close(); t('what it keeps meanwhile', b.get('picking') is True, b)
    a = app(home=h, discs=(1,), vols=[ID], prefs=None, saved=b, result={'code': 32, 'ok': True, 'uri': addr(ID, 'psx/' + DULL)}); m = a.menu; ok = a.until(lambda: DULL in chosen(a), 15000); a.pause(300); t("made anew: the pick isn't lost, and the disc page says so, with SHOW LAUNCHER AT START off too", ok and m.cur() == 's-discs' and not a.get('running') and READY in m.line(), (m.cur(), a.get('running'), chosen(a), m.line())); clean(a, 'made anew'); leave(a)
    # only its screen, in the same process
    a = app(home=h, discs=(1,), vols=[ID], prefs={'disc1': mine, 'showAtStart': False, 'resume': False}); a.until(a.playing, 20000); a.key('BACK'); a.press('tolaunch', 'discs', 'pick0'); a.cmd('life', to='pause'); a.cmd('life', to='again'); a.pause(500); a.cmd('result', code=32, uri=addr(ID, 'psx/' + DULL)); m = a.menu; ok = a.until(lambda: DULL in chosen(a), 15000); a.pause(300)
    t('only the screen made anew: the same', ok and m.cur() == 's-discs' and not a.get('running') and READY in m.line() and len(a.cmd('webs')) == 2, (m.cur(), a.get('running'), chosen(a), m.line(), len(a.cmd('webs')))); read(a); a.press('dback'); t('and the game starts there', begin(a)); clean(a, 'the screen made anew'); a.close()

def g_small():
    """BIOS and IMPORT CARD: picked in Android's picker, wrong files, with a game on, made anew under the picker, and from the app's own list on a device without one"""
    IN, NOBIOS = 'Memory card imported. Backup in saves/backup.', "That isn't a 512 KB PlayStation BIOS file."
    def cardline(a): a.menu.E('document.activeElement.blur()'); a.menu.E('refresh()'); a.pause(100); return a.menu.line()
    h = home(); os.makedirs(h + '/picked'); p = h + '/picked/'; open(p + 'zeros.bin', 'wb').write(bytes(512 << 10)); open(p + 'short.bin', 'wb').write(b'\x13\0\x08\x3c\x3f'.ljust(5000, b'\0')); open(p + 'My BIOS.bin', 'wb').write(b'\x13\0\x08\x3c\x3f'.ljust(512 << 10, b'\0')); a = app(home=h, discs=(1,)); m = a.menu; a.until(lambda: chosen(a), 9000); read(a); told(a); a.press('settings', 'system')
    for f, want, val in (('zeros.bin', NOBIOS, 'BIOS: BUILT-IN'), ('short.bin', NOBIOS, 'BIOS: BUILT-IN'), ('My BIOS.bin', 'BIOS added', 'BIOS: My BIOS.bin')):
        a.press('bios'); q = a.cmd('question'); a.cmd('result', code=q['code'], uri='content://test/' + urllib.parse.quote(f)); a.pause(500); w = told(a); t('BIOS, %s: %s' % (f, want), q['code'] == 17 and w == [want] and m.label('bios') == val, (q, w, m.label('bios')))
    os.remove(h + '/files/system/My BIOS.bin'); a.press('syback', 'card'); old = card(a.sd + '/saves/SotN.srm', 'BASLUS-00067OLD'); w = cardline(a); t('the card page: the card there is', '1 OF 15 BLOCKS USED BASLUS-00067OLD' in w, w); new = card(p + 'new.gme', 'BASLUS-00067ONE', 'BASLUS-00067TWO', dex=True)
    def imp(name): a.press('imp'); q = a.cmd('question'); a.cmd('life', to='pause'); a.pause(100); a.cmd('result', code=q['code'], uri='content://test/' + name); a.pause(500); return q, told(a)
    q, w = imp('new.gme'); t('IMPORT CARD, a DexDrive file: one file asked for, and it is in', q['code'] == 18 and q['action'].endswith('OPEN_DOCUMENT') and w == [IN] and open(a.sd + '/saves/SotN.srm', 'rb').read() == new, (q, w))
    w = cardline(a); t('both its saves are named', '2 OF 15 BLOCKS USED BASLUS-00067ONE BASLUS-00067TWO' in w, w); b = [f for f in glob.glob(a.sd + '/saves/backup/*') if os.path.isfile(f)]; t('the old card is in saves/backup, whole', len(b) == 1 and open(b[0], 'rb').read() == old, b)
    open(p + 'notes.txt', 'w').write('no card'); q, w = imp('notes.txt'); t('a file that is no card: said, and nothing changes', len(w) == 1 and w[0].startswith("That file isn't a PS1 memory card") and open(a.sd + '/saves/SotN.srm', 'rb').read() == new, w); t('the picker opened where the last one was', q['extras'][INIT] == 'content://test/new.gme', q['extras'])
    a.press('cdback', 'sback'); begin(a); a.key('BACK'); a.press('psettings', 'card'); told(a); three = card(p + 'three.mcr', 'BASLUS-00067A', 'BASLUS-00067B', 'BASLUS-00067C'); t0 = time.time(); a.press('imp'); q = a.cmd('question'); a.cmd('life', to='pause'); a.pause(100); a.cmd('result', code=18, uri='content://test/three.mcr'); w = []; a.until(lambda: w.extend(told(a)) or w, 9000, 30); took = time.time() - t0
    l = cardline(a); t('with a game on: into the running game, and soon', w == [IN] and '3 OF 15 BLOCKS USED' in l and took < 2.5, (w, l, took)); a.press('cdback', 'sback', 'resume'); f = a.frames(); a.pause(600); t('the game goes on', a.playing() and a.frames() - f > 15, a.frames() - f)
    a.key('BACK'); a.press('tolaunch'); a.pause(300); t('and it is what the game saved', open(a.sd + '/saves/SotN.srm', 'rb').read()[128:142] == three[128:142]); clean(a, 'BIOS and card'); leave(a)
    a = app(home=h, prefs=None, saved={'picking': True}, result={'code': 18, 'ok': True, 'uri': 'content://test/new.gme'}); a.pause(500); w = told(a); t('the app made anew under the picker: the card is in', w == [IN], w); clean(a, 'made anew'); leave(a)
    a = app(home=h, prefs=None, noFileBox=True); m = a.menu; card(a.sd + '/mine.mcd', 'BASLUS-00067MINE'); shutil.copyfile(p + 'My BIOS.bin', a.sd + '/scph.bin'); names = lambda: m.E('fileItems.map(e=>e.name)'); row = lambda n: (a.press('f%d' % names().index(n)), a.pause(200)); told(a); a.press('settings', 'card', 'imp'); a.pause(200); row('SotN'); files = [n for n in names() if '.' in n]; row('mine.mcd'); a.pause(300); w = told(a)
    t("a device with no picker: the app's own list, cards only, and it works from there", files == ['mine.mcd'] and w == [IN] and m.cur() == 's-card', (files, w, m.cur())); a.press('cdback', 'system', 'bios'); a.pause(200); row('SotN'); files = [n for n in names() if '.' in n]; row('scph.bin'); a.pause(300); w = told(a)
    t('and the BIOS the same', files == ['scph.bin'] and w == ['BIOS added'] and m.label('bios') == 'BIOS: scph.bin', (files, w, m.label('bios'))); clean(a, 'the own list'); a.close()


# ---------------------------------------------------------------- a card that goes out, or comes in, while the app is open (after Koudelka Dual 0.19's)
MEDIA, WENT, KEPT, BACK = 'android.intent.action.MEDIA_', 'THE SD CARD CAME OUT, SO THE GAME WAS CLOSED.', ' YOUR PLACE IS KEPT.', 'PUT THE SD CARD BACK TO CONTINUE'
OUTSAY, CHOOSE = 'Your disc is on the SD card, which is out. Put the card back first.', 'PUT THE SD CARD BACK, OR CHOOSE THE DISC AGAIN'
SAVE = os.environ.get('SOTN_STATE') or os.path.expanduser('~/sotn-work/states/1782_f4760.state')          # Alucard in a room, made in the driver from a save (SOTN_STATE: another one)
def room(a): return tuple(a.u(x) for x in (0x800974A0, 0x800730B0, 0x800730B4))                           # the stage, and where in the castle the room is
def at(a): return tuple(a.u(x) for x in (0x800973F0, 0x800973F4))                                         # Alucard in the room
def apart(p, q): return max(abs(x - y) for x, y in zip(p, q))
def walks(a):
    """a few steps in whatever direction is free, so that the spot is one no save has"""
    p, n = at(a), room(a)
    for k in ('DPAD_RIGHT', 'DPAD_LEFT'):
        a.down(k); a.pause(450); a.up(k); a.pause(400)
        if apart(p, at(a)) > 8: return room(a) == n
    return False
def part(f):
    """one scene of a group: what stops it is a failed check of its own, and the next scene still runs. PARTS=name,name: only those"""
    n = len(OPEN); only = [x for x in os.environ.get('PARTS', '').split(',') if x]
    if only and f.__name__ not in only: return
    try: f()
    except Exception as e: t('%s: to its end' % f.__doc__, False, '%s: %s; lines %s' % (type(e).__name__, str(e)[:300], [x.lineno for x in traceback.extract_tb(e.__traceback__) if x.filename.endswith('app_test.py')]))
    for a in OPEN[n:]: a.close()
def oncard(h, folder='psx', own=False):
    """the disc's file on the card itself, so that an open one is open there: this PC's under another name (a hard link), or a copy of the card's own, to cut short"""
    d = '%s/storage/%s/%s' % (h, ID, folder); os.makedirs(d, exist_ok=True); (shutil.copyfile if own else os.link)(real(), d + '/' + ME); return d
def alive(a): return a.p.poll() is None
def rest(a, ms):
    try: a.pause(ms)
    except OSError: time.sleep(ms / 1000)
def there(a, vol=ID):
    """the app's files on the card, open or mapped: what Android's volume daemon looks for in /proc before it takes a card away"""
    if not alive(a): return []
    p, tops, l = '/proc/%d' % a.p.pid, ('%s/storage/%s/' % (a.home, vol), a.home + '/pulled/'), []
    for n in os.listdir(p + '/fd'):
        try: l.append(os.readlink(p + '/fd/' + n))
        except OSError: pass
    l += [x.split(None, 5)[5].strip() for x in open(p + '/maps') if a.home in x]
    return sorted({os.path.basename(x) for x in l if x.startswith(tops)})
def tell(a, what, state=None, vol=ID, path=True):
    """Android's word of a card: what it answers when it's asked about it, and the message to the apps that listen (since Android 7 with the volume in it). How many heard"""
    if state: a.cmd('volstate', id=vol, state=state)
    return a.cmd('say', a=MEDIA + what, uri='file://%s/storage/%s' % (a.home, vol) if path else 'file:///dev/null', **({} if getattr(a, 'six', False) else {'uuid': vol}))
def takes(a, say=True, sig=True, watch=1500):
    """Android takes the card, as its volume daemon does: the word of it (say), SIGINT to whoever has a file open there (sig), a second look five seconds later, SIGTERM for whoever still has. What was open, for how long (s), and what was opened there again in the time after"""
    was, t0, again = there(a), time.time(), []; a.cmd('volstate', id=ID, state='ejecting')
    if say: tell(a, 'EJECT')
    if sig and alive(a): os.kill(a.p.pid, signal.SIGINT)
    while alive(a) and there(a) and time.time() - t0 < 5: rest(a, 40)
    took, end = round(time.time() - t0, 2), time.time() + watch / 1000
    while alive(a) and time.time() < end: again += there(a); rest(a, 60)
    if there(a): a.p.terminate(); a.p.wait(10)
    return was, took, again
def out(a, pulled=False):
    """and it's gone. It's still in the slot and in Android's list then ("unmounted"), or pulled out of it"""
    os.rename('%s/storage/%s' % (a.home, ID), a.home + '/pulled'); tell(a, 'UNMOUNTED', 'unmounted')
    if pulled: a.cmd('vols', ids=[]); tell(a, 'BAD_REMOVAL', path=False)
    a.pause(300)
def back(a):
    if os.path.isdir(a.home + '/pulled'): os.rename(a.home + '/pulled', '%s/storage/%s' % (a.home, ID))
    a.cmd('vols', ids=[ID]); tell(a, 'MOUNTED', 'mounted')
def inplay(a): return a.playing() and a.link.E('st.on')
def loads(a):
    """slot 2, asked for twice"""
    a.press('states', 'sl2'); a.pause(450); a.press('sl2'); return a.until(a.playing, 15000) and a.until(lambda: inplay(a), 6000)
def fromcard(what, save=None, own=False, **kw):
    """the app with the disc on the card and nowhere else, found by itself; save: it's in slot 2, loaded, and played for a moment"""
    h = home(); oncard(h, own=own); a = app(home=h, discs=(), vols=[ID], states={'slot2': save} if save else None, **kw); ok = a.until(lambda: chosen(a), 20000) and read(a); a.pause(200); told(a)
    if save: ok = ok and loads(a); a.pause(300); told(a)
    t(what + ': found there' + (' and played from there' if save else ''), ok and chosen(a) == '/storage/%s/psx/%s' % (ID, ME), (chosen(a), a.menu.line())); return a, a.menu
def closed(a, n, r):
    """what the five seconds are for"""
    t(n + ': the file open on it is closed in time, none is opened again, and the app is still there', r[0] == [ME] and r[1] < 3 and not r[2] and alive(a), r + (alive(a),))

def g_cardout():
    """the card with the disc goes out in play: the game is closed with the place kept, the launcher says why, and with the card back CONTINUE goes on from there"""
    def out_():
        """the card out in play"""
        n = out_.__doc__; a, m = fromcard(n, SAVE); h = a.home; ok = walks(a); a.pause(300); p, was = at(a), room(a); r = takes(a); closed(a, n, r)
        t(n + ': the launcher, which says why and that the place is kept', ok and a.until(lambda: m.cur() == 's-launch' and not a.get('running'), 3000) and m.line() == WENT + KEPT + ' ' + BACK and m.keys()[:2] == ['cont', 'start'] and m.off('cont') and m.off('start') and not told(a), (ok, m.cur(), m.line(), m.keys(), m.off('cont'), m.off('start'))); t(n + ': the pointer waits on CONTINUE', m.focus() == 'cont', m.focus())
        f, q = a.sd + '/states/SotN.resume.', a.files('states'); t(n + ': the place and its picture are kept', abs(os.path.getmtime(f + 'state') - time.time()) < 60 and json.load(open(f + 'json')).get('disc') == 0 and len([x for x in q if x.startswith('SotN.resume.')]) == 3, q)
        a.press('states', 'sl2'); a.pause(450); a.press('sl2'); w = told(a); t(n + ': a slot says what it needs', w == [OUTSAY] and not a.get('running'), w); a.key('BACK')
        a.press('discs'); t(n + ': the disc page says where it is', 'YOUR DISC IS ON THE SD CARD, WHICH IS OUT. DISC: ' + ME[:12] in m.line() and not m.off('find'), m.line()); a.press('dback'); out(a); t(n + ', and gone: the launcher as before', m.line() == WENT + KEPT + ' ' + BACK and m.off('cont'), m.line())
        back(a); ok = a.until(lambda: not m.off('cont'), 6000); t(n + ', and in again: ready by itself, and not a word more of it', ok and m.line().startswith('LEFT OFF TODAY') and 'CARD' not in m.line() and m.E('fd.n') == 1, (m.line(), m.E('fd.n')))
        [a.key('DPAD_UP') for _ in range(4) if m.focus() != 'cont']; t(n + ': the pad gets up to CONTINUE', m.focus() == 'cont', m.focus()); a.key('BUTTON_A')
        t(n + ': CONTINUE, the same room, the same spot', a.until(a.playing, 15000) and a.until(lambda: inplay(a), 6000) and room(a) == was and apart(p, at(a)) < 8, (room(a), was, p, at(a))); a.pause(500); f = a.frames(); a.pause(1000); t(n + ': it plays on', a.frames() - f > 40 and walks(a), a.frames() - f)
        x = a.trail(); t(n + ': the trail has it, and neither the card nor a folder by name', all(w in x for w in ('a card is going out, with a file of ours open on it', 'the card with the disc goes out: the game was closed, the place kept', 'a card is out', 'a card is in')) and ID not in x and 'psx' not in x, x[-900:]); clean(a, n)
        # if Android ends the app after all, that's no crash
        tell(a, 'EJECT', 'ejecting'); a.p.kill(); a.p.wait(); a.close(); a = app(home=h, prefs=None, discs=(), vols=[ID]); a.pause(1500); t(n + ', the app ended all the same: the next start has no crash box and no report', a.cmd('box') is None and not a.files('reports') and a.menu.keys()[0] == 'cont', (a.cmd('box'), a.files('reports'), a.menu.keys()))
    def paused():
        """the signal alone, with a page of the pause menu up"""
        n = paused.__doc__; a, m = fromcard(n, SAVE); was = room(a); a.key('BACK'); a.press('psettings', 'picture'); r = takes(a, say=False); closed(a, n, r)
        t(n + ': the launcher, the pointer on CONTINUE', a.until(lambda: m.cur() == 's-launch' and not a.get('running'), 3000) and m.E('stack.length') == 1 and m.focus() == 'cont' and WENT + KEPT in m.line(), (m.cur(), m.E('stack.length'), m.focus(), m.line()))
        out(a, pulled=True); t(n + ', and pulled out of the slot: the same', m.line() == WENT + KEPT + ' ' + BACK and m.off('cont'), m.line()); put(a.home, 'sdcard/Download', 'dl.chd'); a.press('discs', 'pick0'); w = answer(a, 32, addr('primary', 'Download/dl.chd')); a.press('dback')
        t(n + ': another copy of the disc picked: ready, and nothing more of the card', READY in w and not m.off('cont') and 'CARD' not in m.line(), (w, m.line())); read(a); a.press('cont'); t(n + ': CONTINUE goes on with that one', a.until(a.playing, 15000) and a.until(lambda: inplay(a), 6000) and room(a) == was and not there(a), (room(a), was, told(a))); clean(a, n)
    def away():
        """the app away, the game waiting in it"""
        n = away.__doc__; a, m = fromcard(n, SAVE); a.cmd('life', to='pause'); a.pause(300); r = takes(a); closed(a, n, r); a.cmd('life', to='resume'); a.pause(500)
        t(n + ': back in the app, the launcher says it', m.cur() == 's-launch' and not a.get('running') and a.get('menuVisible') and m.line() == WENT + KEPT + ' ' + BACK, (m.cur(), a.get('running'), m.line())); out(a); a.cmd('life', to='pause'); a.pause(200); back(a); a.pause(900); a.cmd('life', to='resume'); a.pause(400)
        t(n + ': the card in again meanwhile, ready, the pointer on CONTINUE', not m.off('cont') and WENT not in m.line() and m.focus() == 'cont', (m.line(), m.focus())); a.key('BUTTON_A'); t(n + ': A, and it goes on', a.until(a.playing, 15000) and a.until(lambda: inplay(a), 6000), told(a)); clean(a, n)
    part(out_); part(paused); part(away)

def g_cardout2():
    """the same with a game begun a moment ago over an older place, with a list (.m3u) on the device that leads to the disc on the card, and with the disc as a .cue and two .bin files"""
    def short():
        """a game begun a moment ago over an older place"""
        n = short.__doc__; h = home(); oncard(h); a = app(home=h, discs=(), vols=[ID], states={'resume': SAVE}); m = a.menu; f = a.sd + '/states/SotN.resume.state'; a.until(lambda: chosen(a), 20000); read(a); a.pause(200); told(a); one = md5(f)
        a.press('start'); ok = a.until(a.playing, 15000) and a.until(lambda: a.frames() > 150, 9000); r = takes(a); closed(a, n, r); a.until(lambda: m.cur() == 's-launch', 3000)
        t(n + ': the older one stays, and nothing is said of a place kept', ok and md5(f) == one and m.line() == WENT + ' ' + BACK and m.off('cont'), (ok, md5(f) == one, m.line(), m.off('cont'))); out(a); back(a); a.until(lambda: not m.off('cont'), 6000); a.press('cont')
        t(n + ': CONTINUE goes there', a.until(a.playing, 15000) and a.until(lambda: inplay(a), 6000), (room(a), told(a))); clean(a, n)
    def listed():
        """a list (.m3u) on the device that leads to the disc on the card"""
        n = listed.__doc__; h = home(); d = oncard(h); f = h + '/sdcard/SotN/a.m3u'; open(f, 'w').write(d + '/' + ME + '\n'); a = app(home=h, discs=(), vols=[ID], prefs={'disc1': f}); m = a.menu; read(a); ok = begin(a) and a.until(lambda: a.frames() > 200, 9000); r = takes(a); closed(a, n, r)
        t(n + ': the launcher says why', ok and a.until(lambda: m.cur() == 's-launch' and not a.get('running'), 3000) and WENT + KEPT in m.line(), (ok, m.line())); out(a); told(a); a.press('cont'); a.pause(400); w = told(a); t(n + ", and gone: still, and CONTINUE says that it can't be loaded", WENT + KEPT in m.line() and w == ["Couldn't load a.m3u"] and not a.get('running'), (m.line(), w))
        back(a); t(n + ', and in again: no more', a.until(lambda: WENT not in m.line(), 6000), m.line()); a.press('cont'); t(n + ': CONTINUE', a.until(a.playing, 15000) and a.until(lambda: a.frames() > 60, 5000), told(a)); clean(a, n)
    def cue():
        """the disc on the card as a .cue and two .bin files"""
        n = cue.__doc__; h = home(); d = h + '/storage/%s/psx' % ID; os.makedirs(d); bins = [STEM + ' (Track %d).bin' % k for k in (1, 2)]; [os.link(shape('tracks', ' (Track %d).bin' % k), d + '/' + b) for k, b in zip((1, 2), bins)]
        open('%s/%s.cue' % (d, STEM), 'w').write('FILE "%s" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\nFILE "%s" BINARY\n  TRACK 02 AUDIO\n    INDEX 00 00:00:00\n    INDEX 01 00:02:00\n' % tuple(bins)); a = app(home=h, discs=(), vols=[ID], states={'slot2': SAVE}); m = a.menu; ok = a.until(lambda: chosen(a), 20000) and read(a) and loads(a); a.pause(300); told(a); r = takes(a)
        t(n + ': both files are closed in time', ok and r[0] == bins and r[1] < 3 and not r[2] and alive(a), (ok, r)); t(n + ': the launcher says why', a.until(lambda: m.cur() == 's-launch', 3000) and m.line() == WENT + KEPT + ' ' + BACK and m.off('cont'), m.line()); out(a); back(a); a.until(lambda: not m.off('cont'), 6000); a.press('cont'); t(n + ': CONTINUE', a.until(a.playing, 15000) and a.until(lambda: inplay(a), 6000) and there(a) == bins, (told(a), there(a))); clean(a, n)
    part(short); part(listed); part(cue)

def g_cardstay():
    """what a card's going leaves alone: a game whose disc is elsewhere; a card that stays after all; a signal that's about no card. And Android 6, which can't be asked"""
    def other():
        """a card that the disc isn't on"""
        n = other.__doc__; h = home(); oncard(h); a = app(home=h, discs=(1,), vols=[ID], states={'slot2': SAVE}); m = a.menu; a.until(lambda: chosen(a), 9000); read(a); ok = loads(a); a.pause(300); told(a); r = takes(a, sig=False); f = a.frames(); a.pause(700); w = told(a)
        t(n + ': the game goes on, and not a word', ok and chosen(a).startswith('/storage/emulated/0/') and not r[0] and not r[2] and a.playing() and a.frames() - f > 25 and not w, (ok, chosen(a), r, a.playing(), a.frames() - f, w)); out(a); back(a); a.pause(900); f = a.frames(); a.pause(500); t(n + ', gone, and in again: the same, and nothing is looked for', a.playing() and a.frames() - f > 15 and not told(a) and m.E('fd.on') is False, (a.playing(), a.frames() - f))
        a.key('BACK'); a.press('tolaunch'); a.pause(300); t(n + ': nor in the launcher', m.line().startswith('LEFT OFF TODAY') and 'CARD' not in m.line(), m.line()); clean(a, n)
    def stays():
        """a card that stays after all"""
        n = stays.__doc__; a, m = fromcard(n); takes(a, sig=False, watch=500); d = m.off('start') and CHOOSE in m.line(); a.cmd('volstate', id=ID, state='mounted'); ok = a.until(lambda: not m.off('start'), 7000); t(n + ': its disc is away for a few seconds, then back', d and ok and m.line() == 'DISC READY' and not told(a), (d, ok, m.line())); t(n + ': and plays', begin(a)); clean(a, n)
    def nocard():
        """a signal that is about no card"""
        n = nocard.__doc__; a = app(home=home(), discs=(1,)); a.pause(300); t0 = time.time(); os.kill(a.p.pid, signal.SIGINT)
        try: c = a.p.wait(6)
        except subprocess.TimeoutExpired: c = None
        t(n + ': ends the app, as it always did', c == -signal.SIGINT and time.time() - t0 < 3, (c, round(time.time() - t0, 2)))
    def six():
        """Android 6"""
        n = six.__doc__; a, m = fromcard(n, SAVE, noDirs=True, noVolumes=True, sdk=23); was = room(a); a.six = True; r = takes(a, say=False); closed(a, n, r); t(n + ': the launcher says why', a.until(lambda: m.cur() == 's-launch', 3000) and WENT + KEPT in m.line() and m.off('cont'), m.line()); tell(a, 'EJECT'); out(a); t(n + ', and gone', BACK in m.line(), m.line())
        back(a); t(n + ', and in again', a.until(lambda: not m.off('cont'), 6000) and WENT not in m.line(), m.line()); a.press('cont'); t(n + ': CONTINUE', a.until(a.playing, 15000) and a.until(lambda: inplay(a), 6000) and room(a) == was, (room(a), was)); clean(a, n)
    part(other); part(stays); part(nocard); part(six)

def pos(a):
    """where the disc's file is being read: each of the app's open ones"""
    p, l = '/proc/%d/' % a.p.pid, []
    for n in os.listdir(p + 'fd'):
        try:
            if os.readlink(p + 'fd/' + n).endswith('/' + ME): l.append(int(open(p + 'fdinfo/' + n).readline().split()[1]))
        except OSError: pass
    return l or [0]
def yank(a, m, n, ms=700):
    """the card pulled out of the slot: its files can't be read any more, and Android says so a moment later. The place is kept; then the card is back, whole, and CONTINUE pressed: does it play?"""
    c = '%s/storage/%s/psx/%s' % (a.home, ID, ME); was = pos(a); os.truncate(c, 1 << 16); a.pause(ms); r = takes(a); closed(a, n, r); t(n + ': the place is kept', a.until(lambda: m.cur() == 's-launch', 3000) and m.line() == WENT + KEPT + ' ' + BACK, m.line()); out(a, pulled=True)
    c = c.replace('/storage/' + ID, '/pulled'); os.remove(c); os.link(real(), c); back(a); a.until(lambda: not m.off('cont'), 6000); a.press('cont'); return a.until(a.playing, 15000), was
# the start of the game, by the disc's place in the .chd that chdman makes: the opening film at 34.4 to 36.6 million bytes, and the title after it at 40.8
def pulledat(at_, what):
    def f():
        n = f.__doc__; h = home(); oncard(h, own=True); a = app(home=h, discs=(), vols=[ID]); m = a.menu; a.until(lambda: chosen(a), 20000); read(a); a.pause(200); a.press('start'); a.until(lambda: a.frames() > at_, 40000, 10); ok, was = yank(a, m, n); title = lambda l: any(x > 40.5e6 for x in l); end, l = time.time() + 25, []
        while time.time() < end and not title(l[-1:]): a.pause(300); l += pos(a)
        film = {x for x in l if 34.2e6 < x < 36.7e6}; t(n + ': CONTINUE, and the film runs on to the title', ok and len(film) > 4 and title(l), (ok, was, len(film), l[:4], l[-4:], a.frames(), told(a))); clean(a, n)
    f.__doc__ = what; f.__name__ = 'at%d' % at_; return f

def g_cardpull():
    """a card pulled out of the slot, so that its files can't be read any more before Android says a word: while the game starts, and while the castle loads its next part. The place kept then goes on with the card back: nothing wrong was given to the game meanwhile (core/ws/patch_core.py, how the disc is read)"""
    def nextpart():
        """pulled out while the castle loads its next part"""
        n = nextpart.__doc__; a, m = fromcard(n, SAVE, own=True); step = lambda: a.u(0x80073060)          # the game's step: 3 play, 4 to 10 the next part's loading
        a.poke(0x80073060, 4); ok = a.until(lambda: step() == 8, 5000, 10); f = a.frames(); a.until(lambda: a.frames() > f + 20, 5000, 10); ok = ok and 4 < step() < 11; on, was = yank(a, m, n); on = on and a.until(lambda: step() == 3, 15000); a.pause(1500); l = []
        for _ in range(12): a.pause(250); l.append(max(pos(a)))
        t(n + ': CONTINUE, it is loaded to the end, and its music plays', ok and on and len(set(l)) > 8, (ok, on, step(), was, l[:3], l[-3:])); clean(a, n)
    part(pulledat(70, 'pulled out while the game starts')); part(nextpart)

def g_cardpull2():
    """the same while the game loads its first part, and in the opening film"""
    part(pulledat(380, 'pulled out while the game loads its first part')); part(pulledat(700, 'pulled out in the opening film'))

def g_cardmenu():
    """the card goes out and comes in with the launcher up: the page follows by itself; the picker isn't sent there; nothing stays open there after a game; the app started without its card; FIND MY DISC with the disc back in its place"""
    def launcher():
        """the launcher up"""
        n = launcher.__doc__; h = home(); os.makedirs(h + '/sdcard/ROMs/psx'); open(h + '/sdcard/ROMs/psx/other.txt', 'w').write('x'); oncard(h, 'My stuff'); a = app('thor', home=h, discs=(), vols=[ID]); m = a.menu; a.until(lambda: chosen(a), 20000); read(a); a.pause(300); told(a)
        r = takes(a, sig=False); t(n + ': START GAME dims by itself as the card goes, and the line says what to do', r[1] < 3 and not r[2] and m.off('start') and m.line() == CHOOSE and not told(a), (r, m.off('start'), m.line())); out(a); a.press('discs'); t(n + ': the disc page says where it is', 'YOUR DISC IS ON THE SD CARD, WHICH IS OUT.' in m.line(), m.line())
        w = opens(a); t(n + ": Android's picker isn't sent to a card that is out, though it's still in the slot", w == 'primary:ROMs/psx', w); a.press('dback'); back(a); t(n + ', and in again: ready by itself', a.until(lambda: not m.off('start'), 6000) and m.line() == 'DISC READY', m.line()); a.press('discs'); w = opens(a); t(n + ': the picker opens in its folder again', w == ID + ':My stuff', w); a.press('dback')
        # Android's word that says only which card, not where
        tell(a, 'EJECT', 'ejecting', path=False); a.pause(200); d = m.off('start'); a.cmd('volstate', id=ID, state='mounted'); tell(a, 'MOUNTED', path=False); t(n + ': a word with no folder in it does as well, and at once', d and a.until(lambda: not m.off('start'), 1500), (d, m.line())); clean(a, n)
    def silent():
        """gone without a word, and START pressed"""
        n = silent.__doc__; a, m = fromcard(n); a.cmd('volstate', id=ID, state='unmounted'); os.rename(a.home + '/storage/' + ID, a.home + '/pulled'); a.press('start'); a.pause(300); w = told(a); t(n + ': it says so, and the page is right again', w == [OUTSAY] and m.off('start') and m.line() == CHOOSE, (w, m.off('start'), m.line())); clean(a, n)
    def found():
        """a card put in while no disc is there"""
        n = found.__doc__; h = home(); oncard(h); os.rename(h + '/storage/' + ID, h + '/pulled'); a = app(home=h, discs=(), vols=[]); m = a.menu; looked(a); a.pause(100); ok = 'NO SYMPHONY OF THE NIGHT DISC IN' in m.line(); told(a); back(a); got = a.until(lambda: chosen(a), 15000); read(a); a.pause(400); w = told(a)
        t(n + ': found by itself', ok and got and m.line() == 'DISC READY' and not m.off('start') and w == ['Found your disc on the SD card, in psx'], (ok, chosen(a), m.line(), w)); clean(a, n)
    def without():
        """the app started with the card not in"""
        n = without.__doc__; h = home(); c = oncard(h); os.rename(h + '/storage/' + ID, h + '/pulled'); a = app(home=h, discs=(), vols=[], prefs={'disc1': c + '/' + ME}); m = a.menu; looked(a); a.pause(200); t(n + ': the launcher knows where the disc is', m.line() == CHOOSE and m.off('start') and m.label('discs') == 'CHANGE DISC' and not told(a), (m.line(), m.label('discs')))
        a.press('discs'); w = m.line(); a.press('find'); a.pause(200); looked(a); a.pause(200); t(n + ': so does the disc page, and FIND MY DISC finds no other', w.startswith('YOUR DISC IS ON THE SD CARD, WHICH IS OUT.') and re.match(r"NO OTHER SYMPHONY OF THE NIGHT DISC IN \d+ FOLDERS?\. PUT THE SD CARD BACK, OR PICK IT IN ANDROID'S FILE PICKER\. ", m.line()), (w, m.line()))
        back(a); t(n + ', and put in: there, by itself', a.until(lambda: m.off('find'), 6000) and m.line() == 'DISC: ' + ME and m.focus() == 'dback', (m.line(), m.off('find'), m.focus())); read(a); a.press('dback'); t(n + ': and it plays', begin(a)); clean(a, n)
    def twice():
        """another copy on the device, the card not in"""
        n = twice.__doc__; h = home(); c = oncard(h); os.rename(h + '/storage/' + ID, h + '/pulled'); put(h, 'sdcard/Download', DULL); a = app(home=h, discs=(), vols=[], prefs={'disc1': c + '/' + ME}); m = a.menu; looked(a); a.pause(300)
        t(n + ": it isn't put in the card's place by itself", chosen(a) == '/storage/%s/psx/%s' % (ID, ME) and m.line() == CHOOSE and m.off('start') and not told(a), (chosen(a), m.line())); a.press('discs', 'find'); looked(a); ok = a.until(lambda: chosen(a).endswith(DULL), 15000); a.pause(300)
        t(n + ': FIND MY DISC takes it', ok and 'FOUND YOUR DISC IN Download.' in m.line() and 'CARD' not in m.line(), (chosen(a), m.line())); clean(a, n); a.close(); h = home(); c = oncard(h); os.rename(h + '/storage/' + ID, h + '/pulled'); put(h, 'sdcard/Download', ME)
        a = app(home=h, discs=(), vols=[], prefs={'disc1': c + '/' + ME}); ok = a.until(lambda: chosen(a) == '/storage/emulated/0/Download/' + ME, 15000); a.pause(300); t('the same file on the device, the card not in: found by itself', ok and not a.menu.off('start') and 'CARD' not in a.menu.line(), (chosen(a), a.menu.line())); clean(a, 'the same file')
    def played():
        """a game played from the card and closed"""
        n = played.__doc__; a, m = fromcard(n, SAVE); l = [there(a)]; a.key('BACK'); a.press('tolaunch'); a.pause(300); l.append(there(a)); a.press('start'); a.until(a.playing, 15000); a.pause(800); l.append(there(a)); a.key('BACK'); a.press('tolaunch'); a.pause(300); l.append(there(a)); t(n + ': after QUIT TO TITLE nothing is open there', l == [[ME], [], [ME], []], l)
        m.E("App.disc1Read(0,2048)"); l = [there(a)]; a.cmd('life', to='pause'); a.pause(300); l.append(there(a)); t(n + ': nor once the app is away, if a page had read from it', l == [[ME], []], l); a.cmd('life', to='resume'); a.pause(200); clean(a, n)
    def whole():
        """FIND MY DISC with the disc back in its place"""
        n = whole.__doc__; h = home(); a = app(home=h, discs=(1,)); m = a.menu; d = h + '/sdcard/SotN/'; a.until(lambda: chosen(a), 20000); read(a); a.pause(300); told(a); os.rename(d + ME, h + '/away.chd'); m.E('refresh()'); a.press('discs'); off = not m.off('find'); os.rename(h + '/away.chd', d + ME); a.press('find'); a.until(lambda: not m.E('fd.on'), 20000); a.pause(300)
        t(n + ": it says that it's there", off and 'YOUR DISC IS THERE. DISC: ' + ME in m.line() and m.off('find') and m.focus() == 'dback' and not a.toasts(False), (off, m.line(), m.off('find'), m.focus(), told(a))); clean(a, n)
    part(launcher); part(silent); part(found); part(without); part(twice); part(played); part(whole)

def slower(page, what, ms):
    """this PC reads a disc in no time: a page's reads take so many ms here, so that a card can go out in the middle"""
    page.E("([w,ms])=>{const [o,f]=w.split('.'),r=window[o][f];window[o][f]=function(){const t=performance.now();while(performance.now()-t<ms);return r.apply(window[o],arguments)}}", [what, ms])
def g_cardread():
    """the card goes while a page reads from it: the menu's letters and pictures, the disc's hash, a copy, a search. Closed in time, no failure of any of them, and it goes on by itself once the card is back"""
    def letters():
        """the menu's letters and pictures being read"""
        n = letters.__doc__; h = home(); oncard(h); os.rename(h + '/storage/' + ID, h + '/pulled'); a = app(home=h, discs=(), vols=[]); m = a.menu; looked(a); a.pause(100); told(a); slower(m, 'App.disc1Read', 120); back(a); ok = a.until(lambda: m.E('ART.busy') and there(a), 20000, 10); a.pause(250); ok = ok and m.E('ART.busy'); r = takes(a); closed(a, n, r); out(a); a.pause(3200)
        t(n + ': no failure, and what to do', ok and m.E('[ART.err,ART.busy]') == ['', False] and m.line() == CHOOSE, (ok, m.E('[ART.err,ART.busy]'), m.line())); back(a); t(n + ', the card back: read', read(a) and a.until(lambda: m.E('!!ART.font&&!!ART.logo&&!!ART.map') and m.line() == 'DISC READY', 3000), (m.E('ART.err'), m.line()))
        t(n + ': the map screen has them too', a.until(lambda: a.link.E('!!ART.fblk&&!!ART.map'), 9000), a.link.E('Object.keys(ART)')); clean(a, n)
    def hashes():
        """the disc's hash for RetroAchievements"""
        n = hashes.__doc__; a, m = fromcard(n, prefs={'raUser': 'somebody', 'raToken': 'made-up'}); got = lambda: bool(a.prefs().get('raHash0')); slower(m, 'App.raDiscRead', 60); m.E('App.raOn(true)'); t0 = time.time(); ok = False
        while not ok and time.time() - t0 < 5: ok = bool(there(a)); time.sleep(.01)      # asked from outside: the page doesn't answer while it reads
        r = takes(a); g = got(); out(a); a.pause(3000); t(n + ': closed in time, and not given up', ok and not g and r[1] < 3 and not r[2] and alive(a) and not m.E('rh.busy') and m.E('Object.keys(rh.done).length') == 0, (ok, r, g, m.E('[rh.busy,Object.keys(rh.done).length]'))); back(a); t(n + ', the card back: there', a.until(got, 30000, 100), told(a)); clean(a, n)
    def copy():
        """a disc being copied in from a drive"""
        n = copy.__doc__; V = 'AAAA-BBBB'; h = home(); d, U, D, sd, halves = far(h); a = app(home=h, discs=(), drives=[V], docs=D('one.iso', kbps=200)); m = a.menu; looked(a); a.press('discs', 'pick0'); answer(a, 32, U('one.iso')); a.press('faryes'); ok = a.until(lambda: m.label('find') == 'STOP COPYING', 3000); a.pause(500); tell(a, 'EJECT', 'ejecting', V); a.until(lambda: 'NOT COPIED' in m.line(), 4000)
        t(n + ', which goes out: said, and no half of it left', ok and 'NOT COPIED: THE SD CARD OR DRIVE CAME OUT.' in m.line() and a.until(lambda: not halves(), 3000) and not os.path.exists(sd + 'one.iso'), (ok, m.line(), halves())); tell(a, 'UNMOUNTED', 'removed', V); a.cmd('drives', ids=[]); a.pause(300)
        a.cmd('drives', ids=[V]); a.cmd('volstate', id=V, state='mounted'); a.cmd('docs', map=D('three.iso', breaks=600000)); a.press('pick0'); answer(a, 32, U('three.iso')); a.cmd('volstate', id=V, state='ejecting'); a.press('faryes'); a.until(lambda: 'NOT COPIED' in m.line(), 9000); t(n + ", the read failing before Android's word: the same", 'NOT COPIED: THE SD CARD OR DRIVE CAME OUT.' in m.line(), m.line()); clean(a, n)
    def search():
        """a search through the card"""
        n = search.__doc__; h = home(); c = h + '/storage/' + ID; [os.makedirs('%s/set %d/one %d' % (c, i, k)) for i in range(20) for k in range(500)]; a = app(home=h, discs=(), vols=[ID]); m = a.menu; looked(a); oncard(h, 'zz/yy/deep'); a.press('discs'); m.E('App.findDiscs()'); tell(a, 'EJECT', 'ejecting'); a.pause(300); ok = a.until(lambda: not m.E('fd.on'), 20000); a.pause(300); k = m.E('fd.dirs')
        t(n + ', which goes out in the middle: the rest of it is left out, and its disc isn\'t chosen, nor open', ok and k < 9000 and not chosen(a) and not there(a), (ok, k, chosen(a), there(a), m.line())); out(a); back(a); t(n + ', and is back: found by itself', a.until(lambda: chosen(a), 20000), (chosen(a), m.line())); clean(a, n)
    part(letters); part(hashes); part(copy); part(search)


# ---------------------------------------------------------------- from an older version
def g_old():
    """0.34's own app, then this one over it: what was chosen and saved is still there. And the faults that were mended, in that version: it can neither find nor reach a disc that only a card has under a name that says nothing, and it's ended when the card goes out. First: bash tests/app/old.sh 0.34"""
    O = OUT + '/old/0.34'; was = lambda: dict(rig=O, src=glob.glob(O + '/src/*/app')[0]); now = json.loads(json.dumps(__import__('app').version(__import__('app').APP)))[0]
    if not os.path.isdir(O + '/app'): print('SKIPPED: bash tests/app/old.sh 0.34 first'); sys.exit(2)
    h = home(); a = app(home=h, discs=(1,), **was()); m = a.menu; a.until(lambda: chosen(a), 15000); read(a); t('0.34: its first start finds the disc in SotN/', chosen(a).endswith(ME) and m.E('S.version') == '0.34', (chosen(a), m.E('S.version')))
    a.press('settings', 'picture', 'smooth', 'pback', 'sback'); begin(a); a.key('BACK'); a.press('states', 'ss2'); a.until(lambda: 'SAVED TO SLOT 2' in ' '.join(m.words('.stmsg')).upper(), 9000); a.press('stback', 'tolaunch'); a.pause(400); old = card(a.sd + '/saves/SotN.srm', 'BASLUS-00067OLD'); p = a.prefs(); a.cmd('life', to='destroy'); a.pause(300); a.close()
    a = app(home=h, discs=(), prefs=None); m = a.menu; q = a.prefs(); t(now + ' over it: the same disc, nothing looked for, nothing said', chosen(a).endswith(ME) and m.E('fd.n') == 0 and told(a) == [] and m.E('S.version') == now, (chosen(a), m.E('fd.n'), m.E('S.version'))); t('the settings as they were', q.get('smooth') is False and all(q.get(k) == v for k, v in p.items()), (p, q))
    t('CONTINUE, slot 2 and the card are there', m.keys()[0] == 'cont' and not m.off('states') and open(a.sd + '/saves/SotN.srm', 'rb').read() == old, m.keys()); t('CONTINUE plays on', begin(a, 'cont')); a.key('BACK'); a.press('states', 'sl2'); a.pause(450); a.press('sl2'); t('and slot 2 loads', a.until(a.playing, 9000))
    read(a); a.key('BACK'); a.press('psettings', 'picture'); t("BORDERS, never touched: out of the game's graphics", m.label('wbord') == 'BORDERS: GALLERY' and borders(a) == (2, 12), (m.label('wbord'), borders(a))); clean(a, now + ' over 0.34'); a.close()
    h = home(); put(h, 'storage/1234-5678/ROMs/psx', DULL); a = app('thor', home=h, discs=(), vols=[ID], **was()); m = a.menu; a.pause(2500); t('the fault: 0.34 goes by the name alone, so it misses this one', not chosen(a) and m.off('start'), (chosen(a), m.line())); r = json.loads(m.E("App.listDir('')")); t("and its list begins at the device's storage, with no way out", r['path'].endswith('/storage/emulated/0') and r['parent'] == '', (r['path'], r['parent'])); a.press('settings', 'picture', 'wbord'); t('its BORDERS set to BLACK', m.label('wbord') == 'BORDERS: BLACK', m.label('wbord')); leave(a)
    a = app('thor', home=h, discs=(), vols=[ID], prefs=None); ok = a.until(lambda: chosen(a), 15000); a.pause(300); t(now + ' on the same device: found at the first start', ok and chosen(a) == '/storage/1234-5678/ROMs/psx/' + DULL, (chosen(a), a.menu.line()))
    m = a.menu; read(a); ok = begin(a); a.key('BACK'); a.press('psettings', 'picture'); u = [m.label('wbord'), borders(a)]; t('it plays, and BORDERS is still at BLACK', ok and u == ['BORDERS: BLACK', (0, 12)], (ok, u)); u = []
    for k in range(3): a.press('wbord'); u += [m.label('wbord'), borders(a)]
    t('from there: the other two, and BLACK again', u == ['BORDERS: GALLERY', (2, 12), 'BORDERS: GILDED', (1, 12), 'BORDERS: BLACK', (0, 12)], u); clean(a, 'the fault'); a.close()
    # a card that goes out in play, and what Android's signal did to 0.34
    h = home(); oncard(h); a = app(home=h, discs=(), vols=[ID], states={'slot2': SAVE}, prefs={'disc1': '%s/storage/%s/psx/%s' % (h, ID, ME)}, **was()); read(a); ok = loads(a); f = a.sd + '/states/SotN.resume.state'; os.kill(a.p.pid, signal.SIGINT)
    try: c = a.p.wait(6)
    except subprocess.TimeoutExpired: c = None
    t('the fault: 0.34 is gone as the card goes out in play, and the place with it', ok and c in (-signal.SIGINT, 130) and not os.path.exists(f), (ok, c, os.path.exists(f))); a.close(); a = app(home=h, prefs=None, discs=(), vols=[ID], **was()); a.pause(1500); t('and its next start takes that for a crash', a.cmd('box') is not None, a.cmd('box')); a.close()


GROUPS = {k[2:]: v for k, v in list(globals().items()) if k.startswith('g_')}
if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] not in GROUPS: print('groups: ' + ' '.join(GROUPS)); sys.exit(2)
    t0 = time.time(); GROUPS[sys.argv[1]](); print('%.0f s' % (time.time() - t0)); sys.exit(t.end())
