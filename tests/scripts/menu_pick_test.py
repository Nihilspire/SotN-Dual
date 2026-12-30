#!/usr/bin/env python3
"""Choosing the disc through Android's file picker, and FIND MY DISC (0.35, from Alundra Dual's menu_pick_test.py), as the menu page does them: what the picker hands back (with a
path the app can read, or without), the wrong-disc guard, the question before a copy and its progress, what the search comes across, what the lines say of it all, and a disc on
an SD card that's out. The app is menu_mock.py's stand-in and the discs are made up, nothing of any game; tests/app does the same with the real app and the real disc.
  python3 tests/scripts/menu_pick_test.py [picker] [guard] [list] [copy] [search] [said] [card] [start] [looks]     all by default; run a few side by side, each is under a minute.
looks: at every screen size, or those named after it (menu_mock.py's SIZES), with plain letters and with the game's own where the disc is there (menu_mock.py's DISC; "plain" or
"own" for one of the two)"""
import base64, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from menu_mock import *
from playwright.sync_api import sync_playwright
check, errs = Checks(), []
US, US2 = iso('SLUS_000.67'), iso('SLUS_000.67', 65)
FILES = {'game.iso': US, 'game.bin': raw(US), 'x1.img': raw(US), 'game.cue': raw(US), 'second.iso': US, 'second.bin': raw(US2), 'europe.bin': raw(iso('SLES_005.24')), 'japan.bin': raw(iso('SLPM_860.23')), 'other.bin': raw(iso('SLUS_901.01')), 'blank.iso': bytes(128 * 2048),
         'tiny.bin': bytes(3000), 'cut short.bin': US[:120001], 'gone.iso': b'', 'old.chd': b'MComprHD' + (108).to_bytes(4, 'big') + (4).to_bytes(4, 'big') + bytes(4000), 'game.pbp': b'\0PBP' + bytes(4000), 'second.pbp': b'\0PBP' + bytes(4000)}
READY, BLIND = 'THIS IS SYMPHONY OF THE NIGHT (USA). READY TO PLAY.', "CHOSEN. THE APP CAN'T LOOK INTO THIS KIND OF FILE FIRST."
NOMUSIC, NOMAP = ' AN .ISO HAS NO MUSIC. A .CHD, OR A .CUE WITH ITS .BIN, DOES.', ' THE MAP, THE MENU ART AND RETROACHIEVEMENTS NEED A .CHD OR A .BIN.'
ASKS, AWAY = 'PICK YOUR OWN SYMPHONY OF THE NIGHT DISC IMAGE', 'PUT THE SD CARD BACK, OR CHOOSE THE DISC AGAIN'
KINDS = 'THE USA DISC (SLUS-00067): .CHD, .CUE, .BIN, .ISO OR .PBP'
def lacks(n): return NOMUSIC if n.endswith('.iso') else NOMAP if n.endswith('.pbp') else ''
def wrong(i): return 'THAT DISC IS %s. THE APP PLAYS ONLY SYMPHONY OF THE NIGHT (USA), SLUS00067.' % i


def f(name, path='/d/', named=False, **kw):
    """a file as the app hands it over; path='' for one it can't read in place"""
    return dict({'name': name, 'path': path + name if path else '', 'uri': 'content://made.up/' + name, 'size': len(FILES.get(name, b'')) or 4096, 'slot': 0, 'named': named, 'where': 'ROMs/psx'}, **kw)
def page(b, size='duo-bottom', go=True, **kw):
    m = Menu(b, state(**dict({'discs': NONE}, **kw)), size, errs)
    m.E("f=>{for(const n in f){const s=atob(f[n]),u=new Uint8Array(s.length);for(let i=0;i<s.length;i++)u[i]=s.charCodeAt(i);if(u.length)__files['/d/'+n]=__files['/copied/'+n]=u}}", {n: base64.b64encode(v).decode() for n, v in FILES.items()})
    if go: m.go('s-discs')
    return m
def picks(m, files, wait=350):
    """PICK DISC, and what Android's picker hands back: the discs set, and the page's line"""
    m.E("(v)=>{__picks=[v]}", files); m.press('pick0', wait); return sets(m), m.line()
def sets(m): return [c[2] for c in m.calls('setDisc')]
def path(m): return m.E("__S.discs[0].path")
def lot(over, dirs, *groups, **kw): return dict({'over': over, 'cut': False, 'dirs': dirs, 'packed': '', 'groups': [list(g) for g in groups]}, **kw)
def toasts(m): return [c[1] for c in m.calls('toast')]
def looks_for(m, finds, asked=False): m.E("([v,a])=>{__finds=v;__S.find={n:++__fn,asked:a};refresh()}", [finds, asked])
HOLD = "window.__hold=1;const old=RH.id;RH.id=async(r,s)=>{while(window.__hold)await new Promise(f=>setTimeout(f,20));return old(r,s)};0"      # reading a disc's ID takes until __hold is 0


def g_picker(b):
    m = page(b)
    check('with no disc: PICK DISC, FIND MY DISC, BACK, and what kinds of file it can be', m.keys() == ['pick0', 'find', 'dback'] and m.label('pick0') == 'PICK DISC' and m.label('find') == 'FIND MY DISC' and not m.off('find')
          and m.line() == KINDS + ' DISC: NOT CHOSEN', (m.keys(), m.line()))
    m.E('__picks=[null]'); m.press('pick0', 200); check('PICK DISC asks the app for the picker; closed again, nothing is changed', m.calls() == [['pickFile', 'disc']] and m.cur() == 's-discs' and path(m) == '' and not m.off('pick0'), (m.calls(), m.cur()))
    for n, what in (('game.iso', 'an .iso, with what it goes without'), ('x1.img', 'raw sectors, and a name that says nothing'), ('game.bin', 'a .bin'), ('game.cue', 'a .cue')):
        s, w = picks(m, [f(n)]); check(what + ': looked at, chosen, and the line says what it is', s == ['/d/' + n] and w == READY + lacks(n) + ' DISC: ' + n and m.focus() == 'pick0', (s, w, m.focus()))
    check('the pick is taken once, and the file let go', len(m.calls('pickedTaken')) == 1 and m.E('__S.picked===undefined') and len(m.calls('pickDone')) == 1, m.calls())
    check('with the disc there: CHANGE DISC, and FIND MY DISC is dim', m.label('pick0') == 'CHANGE DISC' and m.off('find') is True)
    m.key('back'); check('the launcher is ready', m.cur() == 's-launch' and not m.off('start') and m.label('discs') == 'CHANGE DISC' and m.line() == 'DISC READY', m.line()); m.go('s-discs')
    s, w = picks(m, [f('old.chd')]); check('an older .chd, which only the emulator can read, goes through', s == ['/d/old.chd'] and BLIND in w, (s, w))
    s, w = picks(m, [f('Symphony (USA).7z')]); check('a packed disc: unpack it first', s == [] and 'Symphony (USA).7z IS PACKED. UNPACK IT FIRST. YOUR DISC IS AS IT WAS.' in w, w)
    s, w = picks(m, [f('holiday.jpg')]); check('a file that is no disc: the kinds that are', s == [] and 'holiday.jpg IS NOT A DISC IMAGE (.CHD, .CUE, .BIN, .ISO, .IMG OR .PBP).' in w, w)
    s, w = picks(m, []); check("a pick Android won't open at all: the line says so", s == [] and "WHAT YOU PICKED CAN'T BE OPENED." in w, w)
    s, w = picks(m, [f('notes.txt'), f('second.bin'), f('game.bin')]); check('several files at once, from a picker that allows it: the first that is a disc', s == ['/d/second.bin'] and READY in w, (s, w))
    m.E("__S.picking=true;refresh()"); m.wait(60); check('while the app looks at a pick: the line says so, the rows wait, BACK does not', 'LOOKING AT WHAT YOU PICKED...' in m.line() and m.off('pick0') and m.off('find') and not m.off('dback'), m.line()); m.E("delete __S.picking;refresh()")
    # while the page itself is looking: the rows are off, and only the last pick counts
    m.E(HOLD); s, w = picks(m, [f('game.iso')], 150)
    check('while a disc is being looked at: the line says so', 'LOOKING AT game.iso...' in w and m.off('pick0') and s == [], (w, s)); m.E("(v)=>__hand(v)", [f('game.bin')]); m.wait(60); m.E("window.__hold=0"); m.wait(300)
    check('two answers one after the other: the last one counts', sets(m) == ['/d/game.bin'] and not m.off('pick0'), sets(m)); m.close()
    # Android made the app anew while its picker was up: the page starts on the launcher, with a pick waiting
    m = page(b, go=False); m.E("(v)=>__hand(v)", [f('game.bin')]); m.wait(400); check('a pick that waited for the page: the disc page comes up with it', m.cur() == 's-discs' and path(m) == '/d/game.bin', (m.cur(), path(m))); m.key('back'); check('Back goes to the launcher', m.cur() == 's-launch'); m.close()
    m = page(b, go=False, running=True); m.E("(v)=>{openPause();__hand(v)}", [f('game.bin')]); m.wait(400); check('not over a game: it waits', m.cur() == 's-pause' and path(m) == '', (m.cur(), path(m)))
    m.E("__S.running=false;openLauncher()"); m.wait(400); check('and is taken on the launcher', m.cur() == 's-discs' and path(m) == '/d/game.bin', (m.cur(), path(m))); m.close()
    # the BIOS and the memory card go to the picker too, also with a game on
    for run in (False, True):
        m = page(b, go=False, running=run); m.E("__picks=[null,null]"); m.go('s-settings', 's-system'); a = m.press('bios'); m.go('s-settings', 's-card'); c = m.press('imp')
        check('BIOS and IMPORT CARD open the picker' + (', with a game on too' if run else ''), a == [['pickFile', 'bios']] and c == [['pickFile', 'card']], (a, c)); m.close()


def g_guard(b):
    """a wrong disc never takes the place of a good one, and is never chosen at all: the app starts only the USA one"""
    m = page(b); s, w = picks(m, [f('game.bin')]); keep = '/d/game.bin'
    for n, want in (('other.bin', wrong('SLUS90101')), ('europe.bin', wrong('SLES00524')), ('blank.iso', 'NOT CHOSEN: '), ('cut short.bin', 'NOT CHOSEN: THIS FILE IS NOT A DISC IMAGE (.BIN, .ISO OR .CHD).'),
                    ('tiny.bin', 'NOT CHOSEN: THIS FILE IS TOO SMALL TO BE A DISC.'), ('gone.iso', "NOT CHOSEN: THE FILE CAN'T BE OPENED.")):
        s, w = picks(m, [f(n)]); check(n + ': never over a good disc, and the line says why', s == [] and want in w and 'YOUR DISC IS AS IT WAS.' in w and path(m) == keep, (s, w))
    m.E("const r=App;window.App=new Proxy({},{get:(t,k)=>k==='pickRead'?(p,o,l)=>o>35000?'ERR:made-up read error':r.pickRead(p,o,l):r[k]});0")
    s, w = picks(m, [f('second.bin')]); check('a read that fails half way: the reason, nothing changed', s == [] and 'NOT CHOSEN: MADE-UP READ ERROR' in w and path(m) == keep, (s, w)); m.close()
    m = page(b); picks(m, [f('game.bin')]); s, w = picks(m, [f('second.bin')]); check('another copy of the right disc does take its place', s == ['/d/second.bin'], s)
    s, w = picks(m, [f('game.iso')]); check("so does an .iso, which the player picked themselves, and the line says what it lacks", s == ['/d/game.iso'] and READY + NOMUSIC in w, (s, w))
    s, w = picks(m, [f('game.pbp')]); check("and a kind of file the page can't look into, with what that lacks", s == ['/d/game.pbp'] and BLIND + NOMAP in w, (s, w))
    m.E("ART.map='made up'"); s, w = picks(m, [f('second.pbp')]); check("another of its kind takes its place; the map and the art are there from before, so only RetroAchievements are named", s == ['/d/second.pbp'] and BLIND + ' RETROACHIEVEMENTS NEED A .CHD OR A .BIN.' in w and 'MAP' not in w, (s, w))
    s, w = picks(m, [f('europe.bin')]); check('one of those counts as good', s == [] and path(m) == '/d/second.pbp', (s, w)); m.close()
    m = page(b)
    for n, i in (('europe.bin', 'SLES00524'), ('japan.bin', 'SLPM86023'), ('other.bin', 'SLUS90101')):
        s, w = picks(m, [f(n)]); check(n + ' with none chosen: not taken either, and the line says what it is and what is needed', s == [] and path(m) == '' and w == wrong(i) + ' DISC: NOT CHOSEN', (s, w))
    m.key('back'); check('START GAME stays dim', m.off('start') and m.line() == ASKS, m.line()); m.go('s-discs'); s, w = picks(m, [f('game.bin')]); check('the right one is taken after them', s == ['/d/game.bin'] and READY in w, (s, w)); m.close()
    m = page(b, discs=[disc('/d/moved.chd', ok=False), NONE[1]]); s, w = picks(m, [f('blank.iso')]); check("a chosen disc that isn't there any more: a file that can't be read isn't taken, and nothing is said of the old one", s == [] and 'AS IT WAS' not in w and path(m) == '/d/moved.chd', (s, w))
    s, w = picks(m, [f('europe.bin')]); check("another country's isn't either: the old one stays chosen, for when it's back", s == [] and path(m) == '/d/moved.chd' and w == wrong('SLES00524') + ' DISC: moved.chd', (s, w)); m.close()


def g_list(b):
    """the page's own list, for a device without a file picker"""
    m = page(b); m.E("""()=>{const d=(n,p)=>({name:n,path:p,dir:true,size:0}),f=(n,k,s)=>({name:n,path:'/d/'+n,dir:false,size:s||6e8,disc:k==='d',bios:k==='b',card:k==='c'});
      __dirs['']=__dirs[':']={path:'',parent:'',entries:[d('THIS DEVICE','/in'),d('SD CARD 1A2B-3C4D','/card')]};__dirs['/in']={path:'/in',parent:':',entries:[]};
      __dirs['/card']={path:'/card',parent:':',entries:[d('ROMs','/card/ROMs'),f('other.bin','d'),f('game.bin','d'),f('bios.bin','b',524288),f('card.mcr','c',131072)]}}""")
    m.press('pick0', 200); check('no picker: the list opens on the storages', m.cur() == 's-files' and {'STORAGES', '> THIS DEVICE', '> SD CARD 1A2B-3C4D'} <= set(m.words()), (m.cur(), m.words())); check('there is nowhere up from there', m.off('up'))
    m.press('f1', 100); w = m.words(); check('the card: its folders and disc images, nothing else', '> ROMs' in w and 'other.bin' in w and 'game.bin' in w and '600MB' in w and 'bios.bin' not in w and 'card.mcr' not in w, w)
    m.press('up', 80); check('UP goes back to the storages', '> THIS DEVICE' in m.words(), m.words()); m.press('f1', 80); m.press('f2', 300); check('a file: looked at, chosen, back on the disc page', path(m) == '/d/game.bin' and m.cur() == 's-discs' and READY in m.line(), (path(m), m.cur(), m.line()))
    m.press('pick0', 200); check('the next time it opens in the same folder', 'game.bin' in m.words(), m.words()); m.press('f1', 300); check('the guard holds here too', path(m) == '/d/game.bin' and wrong('SLUS90101') in m.line(), m.line())
    m.E("pickOwn('bios')"); m.wait(80); w = m.words(); m.press('f1', 80); check('a BIOS from the list', 'BIOS' in w and [x for x in m.words() if x == 'bios.bin'] == ['bios.bin'], (w, m.words())); m.press('f1', 80); check('is handed to the app', m.calls('importBios') == [['importBios', '/d/bios.bin']] and toasts(m) == ['BIOS added'], m.calls())
    m.E("pickOwn('card')"); m.wait(80); w = m.words(); m.press('f1', 80); m.press('f1', 80); check('and a memory card, under its own title', 'MEMORY CARD' in w and m.calls('importCard') == [['importCard', '/d/card.mcr']], (w, m.calls()))
    m.E("(v)=>{__cues['/d/other.bin']=v}", f('game.cue')); m.go('s-discs'); m.press('pick0', 200); m.press('f1', 300); check('a track that a .cue beside it has: that .cue is taken', sets(m) == ['/d/game.cue'] and READY in m.line(), (sets(m), m.line())); m.close()


def g_copy(b):
    m = page(b); far = f('game.bin', path='', size=600000000)
    s, w = picks(m, [far]); check("a file with no path: the page asks before it's copied", s == [] and m.keys() == ['faryes', 'farno'] and m.label('faryes') == 'COPY IT (600 MB)' and m.focus() == 'faryes'
        and w == "game.bin IS WHERE THE APP CAN'T PLAY FROM. COPY IT INTO ITS FOLDER? 5.0 GB FREE.", (m.keys(), m.label('faryes'), m.focus(), w))
    m.key('back'); check('Back is NO: nothing copied, still on the disc page', m.cur() == 's-discs' and 'NOT COPIED, SO NOT CHOSEN.' in m.line() and m.focus() == 'pick0' and not m.calls('copyPicked'), (m.cur(), m.line(), m.focus()))
    picks(m, [far]); m.press('farno'); check('so is NO', 'NOT COPIED, SO NOT CHOSEN.' in m.line() and m.focus() == 'pick0' and not m.calls('copyPicked'), (m.line(), m.focus()))
    for n in ('game.iso', 'game.pbp'): s, w = picks(m, [f(n, path='', size=500000000)]); check(n + ": the question says what it goes without, before 500 MB are copied", w.endswith(' 5.0 GB FREE.' + lacks(n)), w); m.press('farno')
    picks(m, [far]); m.press('faryes', 60); c = m.calls('copyPicked'); check('COPY IT: the app gets the file', len(c) == 1 and [x['uri'] for x in json.loads(c[0][1])] == [far['uri']], c)
    m.E("__copy=JSON.stringify({name:'game.bin',at:1,of:1,done:150000000,total:600000000});__S.copy=JSON.parse(__copy);refresh()"); m.wait(80); w = m.line()
    check('while it copies: the count, STOP COPYING, the rest waits', 'COPYING game.bin 25%, 150 MB OF 600 MB' in w and m.label('find') == 'STOP COPYING' and m.off('pick0') and not m.off('find'), (w, m.label('find')))
    m.E("__copy=JSON.stringify({name:'game.bin',at:1,of:1,done:552000000,total:600000000})"); m.wait(400); check('the count goes on by itself', '92%, 552 MB OF 600 MB' in m.line(), m.line()); check('STOP COPYING tells the app', m.press('find')[0] == ['copyStop'])
    m.key('back'); check("the launcher shows it too, and doesn't ask for a disc", 'COPYING game.bin' in m.line() and 'PICK YOUR' not in m.line(), m.line())
    m.E("(v)=>{__copy='';delete __S.copy;__hand(v,{copied:true})}", [f('game.bin', path='/copied/')]); m.wait(600); check('done: the copy is looked at and chosen', m.cur() == 's-discs' and path(m) == '/copied/game.bin' and m.label('find') == 'FIND MY DISC' and not m.off('pick0') and not m.calls('copyDrop'), (path(m), m.line(), m.calls()))
    for n, why in (('other.bin', wrong('SLUS90101')), ('blank.iso', 'NOT CHOSEN: ')):
        m.E("(v)=>{__calls.length=0;__hand(v,{copied:true})}", [f(n, path='/copied/')]); m.wait(350); check('a copy of ' + n + ' over a good disc is thrown away again', m.calls('copyDrop') == [['copyDrop', '/copied/' + n]] and why in m.line() and path(m) == '/copied/game.bin', (m.calls(), m.line()))
    m.E("()=>{__calls.length=0;__hand([],{copied:true,err:'NOT ENOUGH ROOM: 600 MB NEEDED, 100 MB FREE.'})}"); m.wait(300); check('no room: the line says so, and nothing is thrown away', 'NOT COPIED: NOT ENOUGH ROOM: 600 MB NEEDED, 100 MB FREE. YOUR DISC IS AS IT WAS.' in m.line() and not m.calls('copyDrop'), (m.line(), m.calls()))
    m.E("()=>__hand([],{copied:true,err:'STOPPED.'})"); m.wait(300); check('stopped: the line says so', 'THE COPY WAS STOPPED. YOUR DISC IS AS IT WAS.' in m.line(), m.line())
    s, w = picks(m, [f('game.cue', path='')]); check('a .cue alone with no path: pick the disc itself', 'game.cue ONLY POINTS TO THE DISC. PICK THE .CHD OR THE .BIN.' in w and 'faryes' not in m.keys(), w); m.close()
    m = page(b); m.E("(v)=>__hand(v,{copied:true})", [f('europe.bin', path='/copied/')]); m.wait(400); check("a copied disc of another country with none chosen: not chosen, so the copy goes too", path(m) == '' and m.calls('copyDrop') == [['copyDrop', '/copied/europe.bin']] and wrong('SLES00524') in m.line(), (path(m), m.calls(), m.line())); m.close()
    m = page(b, storage=False); s, w = picks(m, [far]); check('file access refused: the question says what allowing it would save', w.endswith('FOLDER? OR ALLOW FILE ACCESS AND PICK AGAIN: NO COPY IS NEEDED THEN. 5.0 GB FREE.'), w); m.close()


def g_search(b):
    def start(finds, asked=False, **kw):
        """the launcher with a search the app began by itself, or FIND MY DISC pressed"""
        m = page(b, go=False, **kw); m.E("(v)=>{__finds=v}", finds)
        if asked: m.go('s-discs'); m.press('find', 0)
        else: m.E("__calls.length=0;__S.find={n:++__fn,asked:false};refresh()")
        return m
    m = start([lot(False, 1), lot(False, 1234), lot(False, 1300, [f('game.bin')])]); m.wait(330); w = m.line(); check('at the start: the launcher says it is looking, and how far it is', w == 'LOOKING FOR YOUR DISC: 1,234 FOLDERS', w)
    m.wait(700); check('found: chosen, the search called off, said once in a toast with the place', sets(m) == ['/d/game.bin'] and m.calls('findStop') and toasts(m) == ['Found your disc in ROMs/psx'] and m.line() == 'DISC READY' and not m.off('start'), (m.calls()[-5:], m.line())); m.close()
    m = start([lot(True, 40, [f('x1.img', where='SD card, ROMs/psx')])]); m.wait(600); check('on a card, under a name that says nothing: the toast says where', sets(m) == ['/d/x1.img'] and toasts(m) == ['Found your disc on the SD card, in ROMs/psx'], m.calls()[-3:]); m.close()
    m = start([lot(True, 40, [f('x1.img', where='SD card')])]); m.wait(600); check('at the top of a card', toasts(m) == ['Found your disc on the SD card'], toasts(m)); m.close()
    m = start([lot(True, 40, [f('x1.img', where='')])]); m.wait(600); check("at the top of the device's own storage", toasts(m) == ['Found your disc'], toasts(m)); m.close()
    m = start([lot(False, 9), lot(False, 9), lot(True, 40, [f('game.bin', where='SD card, ROMs/psx')])]); m.go('s-discs'); m.wait(900); check("with the disc page showing: said there, not in a toast", 'FOUND YOUR DISC ON THE SD CARD, IN ROMs/psx. DISC: game.bin' == m.line() and toasts(m) == [], (m.line(), toasts(m))); m.close()
    m = start([lot(False, 9), lot(True, 1234)]); m.wait(600); want = "NO SYMPHONY OF THE NIGHT DISC IN 1,234 FOLDERS. PICK IT IN ANDROID'S FILE PICKER."; check('nothing found: the launcher says in how many folders, and what to do', m.line() == want and toasts(m) == [], m.line())
    m.go('s-discs'); check('the disc page says it too', want in m.line(), m.line()); m.E('__picks=[null]'); m.press('pick0'); check('a press on PICK DISC takes it away', 'NO SYMPHONY' not in m.line(), m.line()); m.close()
    abroad = 'Castlevania - Symphony of the Night (Europe).pbp'
    for name, r, want in (('cut short', lot(True, 20000, cut=True), 'NO SYMPHONY OF THE NIGHT DISC IN 20,000 FOLDERS (NOT ALL OF THEM).'), ('packed', lot(True, 12, packed='Symphony (USA).7z'), 'Symphony (USA).7z IS PACKED. UNPACK IT, THEN PRESS FIND MY DISC.'), ('one folder', lot(True, 1), 'NO SYMPHONY OF THE NIGHT DISC IN 1 FOLDER.'),
                          ("another country's", lot(True, 12, [f('europe.bin', named=True)]), 'FOUND SYMPHONY OF THE NIGHT, BUT NOT THE USA DISC: europe.bin IS SLES00524.'), ("another country's in a file the page can't look into, by its name", lot(True, 12, [f(abroad, named=True)]), 'FOUND SYMPHONY OF THE NIGHT, BUT NOT THE USA DISC: ' + abroad + '. '),
                          ("one that can't be read", lot(True, 12, [f('tiny.bin', named=True)]), "tiny.bin CAN'T BE READ: THIS FILE IS TOO SMALL TO BE A DISC."),
                          ('another game of the same length', lot(True, 5, [f('other.bin'), f('blank.iso')]), 'NO SYMPHONY OF THE NIGHT DISC IN 5 FOLDERS.'), ("a .pbp and an old .chd that only have the length", lot(True, 5, [f('game.pbp'), f('old.chd')]), 'NO SYMPHONY OF THE NIGHT DISC IN 5 FOLDERS.')):
        m = start([r], asked=True); m.wait(500); check('FIND MY DISC, ' + name + ': the line says it, nothing is chosen', want in m.line() and m.label('find') == 'FIND MY DISC' and not m.off('find') and sets(m) == [], (m.line(), m.label('find'))); m.close()
    # one that lacks something is taken, and gives way to one that has more: a .pbp (no map) to an .iso (no music), and either to a file with everything
    m = start([lot(True, 5, [f('game.pbp', named=True)])]); m.wait(500); check("a .pbp with the game's name is taken", sets(m) == ['/d/game.pbp'] and toasts(m) == ['Found your disc in ROMs/psx'], m.calls()); m.go('s-discs'); m.close()
    m = start([lot(False, 5), lot(True, 5, [f('game.iso')])], asked=True); m.wait(800); check('an .iso too, and the line says what it goes without', sets(m) == ['/d/game.iso'] and 'FOUND YOUR DISC IN ROMs/psx.' + NOMUSIC in m.line(), (sets(m), m.line())); m.close()
    m = start([lot(False, 5, [f('game.pbp', named=True), f('second.pbp', named=True)]), lot(False, 8, [f('second.pbp', named=True)]), lot(False, 9, [f('other.bin'), f('game.iso')]), lot(False, 9, [f('second.iso')], [f('second.pbp', named=True)]), lot(False, 10, [f('second.bin')]), lot(False, 11, [f('game.bin')])]); m.wait(1500)
    check('a better one takes its place, another of its kind or a lesser one does not, and the first with everything ends it', sets(m) == ['/d/game.pbp', '/d/game.iso', '/d/second.bin'] and m.calls('findStop') and m.E('__finds.length') == 1, (sets(m), m.E('__finds.length'))); m.close()
    m = start([lot(True, 5, [f('game.pbp', named=True), f('game.iso', named=True), f('game.bin', named=True)])]); m.wait(500); check('in the same folder the one with everything goes first', sets(m) == ['/d/game.bin'], sets(m)); m.close()
    m = start([lot(True, 5, [f(abroad, named=True), f('Symphony of the Night (USA).pbp', named=True)])]); m.wait(500); check("two the page can't look into: the one whose name says another country is left", sets(m) == ['/d/Symphony of the Night (USA).pbp'], sets(m)); m.close()
    # a disc that was chosen and has gone
    m = start([lot(False, 5), lot(False, 6), lot(True, 7, [f('game.bin')])], discs=[disc('/x/moved.chd', ok=False), NONE[1]], resume={'t': 1766500000000, 'img': '', 'disc': 0}); m.wait(100); w = m.line(); check("the chosen disc has gone: it's looked for, and the page doesn't ask meanwhile", 'LOOKING FOR YOUR DISC' in w and 'AGAIN' not in w, w)
    m.wait(900); check('found again: CONTINUE is there', path(m) == '/d/game.bin' and not m.off('cont') and 'LEFT OFF' in m.line(), (path(m), m.line())); m.close()
    m = start([lot(True, 7)], discs=[disc('/x/moved.chd', ok=False), NONE[1]]); m.wait(400); check('not found again: the launcher says so', 'NO SYMPHONY OF THE NIGHT DISC IN 7 FOLDERS.' in m.line(), m.line()); m.close()
    # what the player picked stays
    m = start([lot(False, 5)] * 40, asked=True); m.wait(200); s, w = picks(m, [f('game.bin')]); check('a pick ends the search', m.calls('findStop') and s == ['/d/game.bin'] and m.label('find') == 'FIND MY DISC', (m.calls(), m.label('find'))); n = m.E('__finds.length'); m.wait(500); check('and it asks for no more', m.E('__finds.length') == n); m.close()
    m = start([lot(False, 5), lot(True, 6, [f('second.bin')])]); m.E("__S.discs[0]={path:'/d/game.iso',name:'game.iso',ok:true};refresh()"); m.wait(700); check("a disc that's there already is left alone, whatever it lacks", sets(m) == [], sets(m)); m.close()
    # stopping
    m = start([lot(False, 5), lot(False, 6), lot(False, 7), lot(False, 8)] + [lot(False, 9)] * 30, asked=True); m.wait(120); check('FIND MY DISC turns into STOP LOOKING', m.label('find') == 'STOP LOOKING' and not m.off('pick0'), m.label('find')); m.press('find', 30); check("a double tap doesn't stop it again", m.label('find') == 'STOP LOOKING', m.label('find'))
    m.wait(400); m.press('find'); check('STOP LOOKING does', m.calls('findStop') and m.label('find') == 'FIND MY DISC' and 'STOPPED AFTER' in m.line(), (m.calls(), m.line())); m.close()
    m = start([lot(False, 5), lot(False, 5), {'over': True, 'off': True}]); m.wait(900); check('called off by the app (a game started): nothing is said', m.line() == ASKS and not m.E('fd.on'), m.line()); m.close()


def g_said(b):
    """what the page says goes when it isn't so any more, and the pointer is never left on a dim button or on nothing"""
    def copies(m, files, **more): m.E("([v,x])=>{const r=App;window.App=new Proxy({},{get:(t,k)=>k==='copyPicked'?(a=>{r.copyPicked(a);__hand(v,x)}):r[k]})}", [files, dict({'copied': True}, **more)])
    def again(m): m.key('back'); at = m.cur(); m.E("document.activeElement.blur()"); m.press('discs'); return at == 's-launch' and m.cur() == 's-discs'
    far = f('game.bin', path='', size=600000000)
    # ---- the line
    m = page(b); s, w = picks(m, [f('game.bin')]); ok = READY in w; check('what came of a pick goes when the page is left', ok and again(m) and m.line() == 'DISC: game.bin', m.line())
    s, w = picks(m, [f('other.bin')]); ok = 'THAT DISC IS SLUS90101' in w; check('a refusal too', ok and again(m) and m.line() == 'DISC: game.bin', m.line())
    m.E("__S.picking=true;refresh()"); m.key('back'); m.press('discs'); check('not while a pick is still looked at', 'LOOKING AT WHAT YOU PICKED...' in m.line(), m.line()); m.E("delete __S.picking;refresh()")
    m.E("__S.copy={name:'x1.img',at:1,of:1,done:1e8,total:6e8};__copy=JSON.stringify(__S.copy);refresh()"); m.key('back'); m.press('discs'); check('nor a copy that is under way', 'COPYING x1.img 16%, 100 MB OF 600 MB' in m.line(), m.line()); m.close()
    m = page(b); picks(m, [f('game.bin')]); m.E("__S.discs[0].ok=false;discsWake()"); m.wait(60); check('the disc goes (its card pulled out) while the page is up: "ready to play" goes with it', 'READY' not in m.line() and m.line().endswith(' DISC: game.bin') and not m.off('find'), m.line())
    m.E("__S.discs[0].ok=true;discsWake()"); m.wait(60); check('and comes again: nothing old is said', m.line() == 'DISC: game.bin', m.line()); m.close()
    m = page(b); m.E("(v)=>{__finds=v}", [lot(False, 5), lot(False, 6), lot(False, 7), lot(True, 8, [f('x1.img', where='SD card, ROMs/psx')])]); m.press('find', 60); m.key('back'); m.wait(1300)
    check('FIND MY DISC, then back to the launcher: found, a toast says so there', m.cur() == 's-launch' and toasts(m) == ['Found your disc on the SD card, in ROMs/psx'] and not m.off('start'), (m.cur(), toasts(m)))
    m.press('discs'); check('and the disc page at the next visit', 'FOUND YOUR DISC ON THE SD CARD, IN ROMs/psx.' in m.line(), m.line()); check('only at that one', again(m) and m.line() == 'DISC: x1.img', m.line())
    m.key('back'); m.E("__S.discs[0].ok=false;discsWake()"); m.wait(60); check("the disc has gone: the launcher doesn't say it's found", m.line() == 'CHOOSE THE DISC AGAIN' and m.off('start'), m.line()); m.close()
    m = page(b, discs=[disc('/x/moved.chd', ok=False), NONE[1]], go=False); looks_for(m, [lot(True, 7)]); m.wait(400); ok = 'NO SYMPHONY OF THE NIGHT DISC IN 7 FOLDERS.' in m.line(); m.E("__S.discs[0].ok=true;discsWake()"); m.wait(60)
    check('nothing found, then the card goes in: the launcher is ready', ok and m.line() == 'DISC READY' and not m.off('start'), m.line()); m.E("__S.discs[0].ok=false;discsWake()"); m.wait(60); check('and out again: it asks for the disc', m.line() == 'CHOOSE THE DISC AGAIN', m.line()); m.close()
    m = page(b, go=False); m.go('s-settings', 's-mods'); m.E("$('mod-name').value='half a na';discsWake()"); m.wait(60); check('back in front on another page: what was being typed is still there', m.E("$('mod-name').value") == 'half a na' and m.cur() == 's-mods'); m.close()
    # ---- the pointer
    m = page(b); m.E("(v)=>{__finds=v}", [lot(False, 5), lot(False, 6), lot(True, 8, [f('game.bin')])]); m.press('find', 100); ok = m.focus() == 'find' and m.label('find') == 'STOP LOOKING'; m.wait(900); check('found with the pointer on FIND MY DISC, which goes dim: it goes to BACK', ok and m.off('find') and m.focus() == 'dback', m.focus())
    m.key('ok'); check('and a press there goes back', m.cur() == 's-launch', m.cur()); m.close()
    m = page(b); m.E("(v)=>{__finds=v}", [lot(False, 5), lot(True, 8)]); m.press('find', 700); check('nothing found: it stays on FIND MY DISC', m.focus() == 'find' and not m.off('find'), m.focus()); m.close()
    m = page(b); m.E("(v)=>{__finds=v}", [lot(False, 5)] * 9 + [lot(True, 8, [f('game.bin')])]); m.press('find', 100); m.on('pick0'); m.wait(2600); check('found with the pointer on PICK DISC: it stays there', sets(m) == ['/d/game.bin'] and m.focus() == 'pick0', m.focus()); m.close()
    m = page(b); picks(m, [far]); copies(m, [f('game.bin', path='/copied/')]); m.press('faryes', 500); check('COPY IT, and the copy was there already: chosen, the pointer on BACK', path(m) == '/copied/game.bin' and m.focus() == 'dback', (path(m), m.focus())); m.close()
    m = page(b); picks(m, [far]); m.E("__copy=JSON.stringify({name:'game.bin',at:1,of:1,done:1e8,total:6e8});__S.copy=JSON.parse(__copy)"); m.press('faryes', 120); ok = m.focus() == 'find' and m.label('find') == 'STOP COPYING'
    m.E("(v)=>{__copy='';delete __S.copy;__hand(v,{copied:true})}", [f('game.bin', path='/copied/')]); m.wait(700); check('a copy that takes a while: on STOP COPYING meanwhile, then on BACK', ok and path(m) == '/copied/game.bin' and m.focus() == 'dback', (ok, path(m), m.focus())); m.close()
    m = page(b); picks(m, [far]); copies(m, [f('other.bin', path='/copied/')]); m.press('faryes', 500); check("the copy is another game: not chosen, thrown away, the pointer on a button that works", path(m) == '' and m.calls('copyDrop') and wrong('SLUS90101') in m.line() and m.focus() in ('find', 'dback') and not m.off(m.focus()), (path(m), m.focus(), m.line())); m.close()
    m = page(b); picks(m, [far]); copies(m, [], err='THE FILE COULD NOT BE READ TO THE END.'); m.press('faryes', 500); check('the copy failed: the line says so, and the pointer is on a button that works', 'NOT COPIED: THE FILE COULD NOT BE READ TO THE END.' in m.line() and m.focus() in ('find', 'dback') and not m.off(m.focus()), (m.focus(), m.line())); m.close()
    m = page(b); m.E(HOLD); picks(m, [f('game.bin')], 150); ok = m.off('pick0') and m.focus() == 'pick0'; m.E("window.__hold=0"); m.wait(300)
    check('while a pick is looked at the pointer waits on PICK DISC, and stays', ok and m.focus() == 'pick0' and not m.off('pick0'), (ok, m.focus())); m.close()


def on(out=True):
    """the disc on a card, which is out or in, as the app's state has it"""
    return [dict(disc(ok=not out), card=True, **({'out': True} if out else {})), NONE[1]]
WENT, KEPT = 'THE SD CARD CAME OUT, SO THE GAME WAS CLOSED.', ' YOUR PLACE IS KEPT.'
def g_card(b):
    """the disc on an SD card that's out, and the game that was closed for it"""
    r, IN = {'t': 1766500000000, 'img': '', 'disc': 0}, '__S.discs[0].ok=true;delete __S.discs[0].out'
    m = page(b, discs=on(), go=False); check('the disc on a card that is out: the launcher says what to do', m.line() == AWAY and m.off('start') and m.label('discs') == 'CHANGE DISC', m.line())
    m.press('discs'); check('the disc page says where it is, over its name, and FIND MY DISC can be pressed', m.line() == 'YOUR DISC IS ON THE SD CARD, WHICH IS OUT. DISC: ' + NAME and m.off('find') is False, m.line()); m.close()
    for d, name in ((on(False), 'a card that is in'), ([disc(ok=False), NONE[1]], 'a disc gone from the device')):
        m = page(b, discs=d, go=False); w = m.line(); m.press('discs'); check(name + ': not a word of a card on either page', 'CARD' not in w + m.line() and w == ('DISC READY' if d[0]['ok'] else 'CHOOSE THE DISC AGAIN'), (w, m.line())); m.close()
    m = page(b, discs=on(), resume=r, go=False); check('CONTINUE needs the card: dim, and the line says so', m.off('cont') and m.line() == 'PUT THE SD CARD BACK TO CONTINUE', m.line())
    m.set('__S.cut={kept:true}'); check('the game was closed for it: said first, with the place', m.line() == WENT + KEPT + ' PUT THE SD CARD BACK TO CONTINUE', m.line()); m.set('__S.cut={kept:false}'); check('no place kept: nothing is said of one', m.line() == WENT + ' PUT THE SD CARD BACK TO CONTINUE', m.line())
    m.set('delete __S.cut;' + IN); check('the card back: as it was', 'LEFT OFF' in m.line() and 'CARD' not in m.line() and m.off('cont') is False, m.line()); m.close()
    # the pointer waits on CONTINUE for the card: START GAME was where it stood
    m = page(b, discs=on(), resume=r, go=False); m.set('__S.cut={kept:true}'); m.on('settings'); m.E("openLauncher('cont')"); m.wait(60); f0 = m.focus(); m.E('refresh()'); check('closed for its card: the pointer is on CONTINUE, dim as it is, and stays there', m.off('cont') and (f0, m.focus()) == ('cont', 'cont'), (f0, m.focus()))
    m.set('delete __S.cut;' + IN); f0 = m.focus(); m.E('__calls.length=0'); m.key('ok'); check('the card back, and A: it continues', f0 == 'cont' and ['continueGame'] in m.calls(), (f0, m.calls())); m.close()
    m = page(b, discs=on(), resume=r, go=False); m.E("openLauncher('cont')"); m.wait(60); m.E('__calls.length=0'); m.key('ok'); check('A while the card is out: on to a row that can be pressed, and nothing else', m.focus() not in (None, 'cont', 'start') and not m.off(m.focus()) and not m.calls('continueGame', 'start'), (m.focus(), m.calls()))
    m.on('settings'); m.E('openLauncher()'); m.wait(60); check('without a row named the pointer stays where it was', m.focus() == 'settings', m.focus()); m.close()
    m = page(b, discs=[disc(ok=False), NONE[1]], resume=r, go=False); check('a disc gone from the device: chosen again, no word of a card', m.line() == 'CHOOSE THE DISC AGAIN TO CONTINUE', m.line()); m.close()
    # FIND MY DISC with nothing missing: put back since the page was drawn, or while it looks
    m = page(b, discs=on()); m.on('find'); m.E(IN); c = m.press('find', 200); check("it's back: said, nothing is looked for, and the pointer is on BACK", 'YOUR DISC IS THERE.' in m.line() and not [x for x in c if x[0] == 'findDiscs'] and m.focus() == 'dback', (m.line(), c, m.focus())); m.close()
    m = page(b, discs=on()); m.E('(v)=>{__finds=v}', [lot(False, 5)] * 40); m.press('find', 400); a = m.E('fd.on'); m.E(IN + ';__calls.length=0;refresh()'); m.wait(700)
    check('it comes back while the page looks: that ends, and the page says so', a and not m.E('fd.on') and m.calls('findStop') and not m.calls('setDisc') and 'YOUR DISC IS THERE.' in m.line(), (a, m.calls(), m.line())); m.close()
    # FIND MY DISC with the card still out
    m = page(b, discs=on()); m.E('(v)=>{__finds=v}', [lot(True, 7)]); m.press('find', 400); check('another one is looked for and there is none: the line says both ways out', "NO OTHER SYMPHONY OF THE NIGHT DISC IN 7 FOLDERS. PUT THE SD CARD BACK, OR PICK IT IN ANDROID'S FILE PICKER." in m.line(), m.line())
    m.key('back'); check('the launcher goes on about the card', m.line() == AWAY, m.line()); m.close()
    m = page(b, discs=on()); m.E('(v)=>{__finds=v}', [lot(True, 7, [f('game.bin')])]); m.press('find', 400); check('there is one: chosen', sets(m) == ['/d/game.bin'] and 'FOUND YOUR DISC IN ROMs/psx.' in m.line() and 'CARD' not in m.line(), (sets(m), m.line())); m.close()
    # by itself, with the card out: another copy isn't put in its place, the same file somewhere else is
    m = page(b, discs=on(), go=False); looks_for(m, [lot(False, 5, [f('game.bin')]), lot(True, 7, [f('game.pbp', named=True)])]); m.wait(900)
    check("another copy isn't taken by itself: the card's stays chosen", not m.E('fd.on') and sets(m) == [] and m.line() == AWAY and not toasts(m) and m.off('start'), (sets(m), m.line(), toasts(m)))
    m.go('s-discs'); w = m.line(); m.E('(v)=>{__finds=v}', [lot(True, 7, [f('game.bin')])]); m.press('find', 400); check('FIND MY DISC takes it', w == 'YOUR DISC IS ON THE SD CARD, WHICH IS OUT. DISC: ' + NAME and sets(m) == ['/d/game.bin'] and 'FOUND YOUR DISC IN ROMs/psx.' in m.line(), (w, sets(m), m.line())); m.close()
    m = page(b, discs=[dict(on()[0], name='Game.chd', path='/storage/1234-5678/Game.chd'), NONE[1]], go=False); looks_for(m, [lot(True, 7, [f('second.bin'), f('game.bin')])]); m.wait(500)
    check('one of the same name, whatever its kind, is the disc moved: taken by itself, and said', sets(m) == ['/d/game.bin'] and toasts(m) == ['Found your disc in ROMs/psx'] and 'CARD' not in m.line(), (sets(m), toasts(m), m.line())); m.close()
    m = page(b, go=False); looks_for(m, [lot(False, 5, [f('game.pbp', named=True)]), lot(False, 5), lot(True, 6)]); m.wait(150); a = sets(m); m.E("__S.discs[0]=Object.assign(__S.discs[0],{ok:false,card:true,out:true})"); m.wait(800)
    check('what it found went out again with its card: not said to be found', a == ['/d/game.pbp'] and not toasts(m) and m.line() == AWAY, (a, toasts(m), m.line())); m.close()
    # a second search begins while the page still hears out the first (a card came in): the first is let go, the second's finds are used
    m = page(b, go=False); looks_for(m, [lot(False, 5)] * 40); m.wait(500); looks_for(m, [lot(False, 6), lot(True, 7, [f('game.bin')])]); m.wait(1200)
    check('a new search takes over from one that is still on', path(m) == '/d/game.bin' and not m.E('fd.on') and m.E('fd.n') == m.E('__fn'), (path(m), m.E('[fd.on,fd.n,__fn]'))); m.close()
    # the app's word that a card went or came: the two pages that show the disc are drawn again, any other is left as it is
    m = page(b, discs=on(False), go=False); m.E("__S.discs[0]=Object.assign(__S.discs[0],{ok:false,out:true});discsWake()"); m.wait(60); a = m.line(); m.press('discs'); m.E(IN + ';discsWake()'); m.wait(60); check('the card goes with the launcher up, and comes with the disc page up: both say so at once', a == AWAY and m.line() == 'DISC: ' + NAME, (a, m.line())); m.close()


def g_start(b):
    """the first start, START on a controller with no disc there, what the tour says of the disc, and the disc's art"""
    m = page(b, go=False, storage=False); m.E("document.activeElement.blur()"); m.E("focusFirst()"); check('without file access: that button first, and the line says what it brings', m.keys()[0] == m.focus() == 'allow' and m.E("lineDef['s-launch']!==''") and m.off('start'), (m.keys(), m.focus()))
    m.on('settings'); check('its note stands in the line only while it has the pointer', m.line() == 'ALLOW FILE ACCESS, THEN THE APP LOOKS FOR YOUR DISC', m.line()); m.on('allow'); check('and names both things it is for', m.line() == 'The app needs it to find and read your disc.', m.line())
    m.E("__S.storage=true;document.activeElement.blur();refresh();focusFirst()"); m.wait(40); check('with it: PICK DISC first', m.focus() == 'discs' and m.line() == ASKS, (m.focus(), m.line())); m.close()
    m = page(b, go=False); m.key('start', 100); a = m.cur(); m.key('start', 100); n = m.E('stack.length'); m.key('back', 100); check('START with no disc: the disc page, once however often it is pressed, and Back leads out of it', a == 's-discs' and n == 2 and m.cur() == 's-launch', (a, n, m.cur())); m.close()
    m = page(b, discs=[disc(), NONE[1]], go=False); m.key('start', 100); check('with the disc: the game starts', m.calls('start') == [['start']], m.calls()); m.close()
    m = page(b, discs=on(), go=False, resume={'t': 1766500000000, 'img': '', 'disc': 0}); m.key('start', 100); check('a place kept, its card out: neither the place nor a new game, but the disc page', m.cur() == 's-discs' and not m.calls('start', 'continueGame'), (m.cur(), m.calls())); m.close()
    for d, name, words in ((on(), 'a card that is out', "on an SD card that isn't in"), ([disc(ok=False), NONE[1]], 'a disc that has gone', 'no longer where it was. The app looks for it by itself'), (NONE, 'no disc yet', 'looks for your own USA disc image by itself, on an SD card too')):
        m = Menu(b, state(discs=d), 'duo-bottom', errs, tour=True); t = m.E('_menuTour()'); s = [x for x in t['steps'] if x[0] == 'discs']; check('the tour, ' + name + ': says so at the disc button, before START GAME', t['on'] and len(s) == 1 and words in s[0][2] and s[0][1] == m.label('discs') and [x[0] for x in t['steps']][1] == 'discs', (t['on'], s)); m.close()
    # the art is read from the disc: from one the page can't look into it isn't, which is said in the menu's own words; a card that goes out meanwhile isn't an error
    READS = "([what,size])=>{const r=App;window.App=new Proxy({},{get:(t,k)=>k==='disc1Size'?()=>size:k==='disc1Read'?()=>{window.__n=(window.__n||0)+1;if(what==='out'){__S.discs[0].ok=false;__S.discs[0].out=true}return 'ERR:made-up read error'}:r[k]});refresh()}"
    m = page(b, discs=[disc(), NONE[1]], go=False); m.E(READS, ['bad', 5e8]); m.wait(700); w = m.line(); check('the art of a disc that can\'t be read: the reason, in red, and once', w.startswith('DISC READY ') and w != 'DISC READY ' and m.E('ART.err') != '', (w, m.E('ART.err'))); n = m.E('__n'); m.E('refresh()'); m.wait(200); check("it isn't read again at each draw", m.E('__n') == n, (n, m.E('__n'))); m.close()
    m = page(b, discs=[disc('/d/game.pbp'), NONE[1]], go=False); m.E(READS, ['bad', 5e8]); m.wait(700); check("a .pbp: what needs another kind of file", m.line() == 'DISC READY THE MAP AND THE MENU ART NEED A .CHD OR A .BIN', m.line()); m.close()
    m = page(b, discs=on(False), go=False); m.E(READS, ['out', 5e8]); m.wait(900); check('its card goes out while the art is read: nothing is wrong with the disc', m.E('ART.err') == '' and m.line() == AWAY, (m.E('ART.err'), m.line())); n = m.E('__n'); m.E("__S.discs[0].ok=true;delete __S.discs[0].out;discsWake()"); m.wait(300); check('and it is read anew when the card is back', m.E('__n') > n, (n, m.E('__n'))); m.close()


def g_looks(b, own):
    """every new line at every screen shape, in the plain letters of the first start and in the game's own, held to the layout rules"""
    long_ = 'Castlevania - Symphony of the Night (USA) (Track 1) [Copy 2].'; J, I = json.dumps(long_ + 'cue'), json.dumps(long_ + 'iso')
    dir_ = "cut('Emulation/ROMs/PlayStation/Castlevania - Symphony of the Night (USA) (v1.0)/psx',70)"
    LINES = (('looked at', "pkSay('%s')" % READY), ('looked at, an .iso', "pkSay('%s'+lacks('a.iso'))" % READY), ('looking at', "pkSay('LOOKING AT '+nm(%s)+'...','y')" % J), ('blind', "pkSay('CHOSEN. THE APP CAN\\'T LOOK INTO THIS KIND OF FILE FIRST.'+lacks('a.pbp'))"), ('no disc', "pkSay(nm(%s)+' IS NOT A DISC IMAGE (.CHD, .CUE, .BIN, .ISO, .IMG OR .PBP). YOUR DISC IS AS IT WAS.','r')" % J),
             ("can't be read", "pkSay('NOT CHOSEN: '+why1('This file is not a disc image (.bin, .iso or .chd).')+' YOUR DISC IS AS IT WAS.','r')"), ('another game', "pkSay('%s YOUR DISC IS AS IT WAS.','r')" % wrong('SLES00524')),
             ('points', "pkSay(nm(%s)+' ONLY POINTS TO THE DISC. PICK THE .CHD OR THE .BIN. YOUR DISC IS AS IT WAS.','r')" % J), ('no room', "pkSay('NOT COPIED: NOT ENOUGH ROOM: 1000 MB NEEDED, 1000 MB FREE. YOUR DISC IS AS IT WAS.','r')"),
             ('nothing found', "pkSay('NO SYMPHONY OF THE NIGHT DISC IN 20,000 FOLDERS (NOT ALL OF THEM). PICK IT IN ANDROID\\'S FILE PICKER.','y')"), ('found on a card', "pkSay('FOUND YOUR DISC ON THE SD CARD, IN '+%s+'.')" % dir_), ('found on a card, an .iso', "pkSay('FOUND YOUR DISC ON THE SD CARD, IN '+%s+'.'+lacks('a.iso'))" % dir_),
             ('another country', "pkSay('FOUND SYMPHONY OF THE NIGHT, BUT NOT THE USA DISC: '+nm(%s)+' IS SLES00524.','y')" % J), ('looking', "pkSay('');fd.on=true;fd.dirs=12345"), ('copying', "fd.on=false;__S.copy={name:%s,at:1,of:1,done:4e8,total:7e8};__copy=JSON.stringify(__S.copy);load()" % J),
             ('the question', "delete __S.copy;__copy='';load();__S.storage=false;load();pk.far={name:%s,size:7e8}" % I), ('the question, a .pbp', "pk.far={name:%s.replace('.iso','.pbp'),size:7e8}" % I))
    MORE = (('looking', "fd.on=true;fd.dirs=12345"), ('copying', "fd.on=false;__S.copy={name:%s,at:1,of:1,done:4e8,total:7e8};__copy=JSON.stringify(__S.copy);load()" % J), ('nothing found', "delete __S.copy;__copy='';load();fd.col='y';fd.msg='NO SYMPHONY OF THE NIGHT DISC IN 20,000 FOLDERS (NOT ALL OF THEM). PICK IT IN ANDROID\\'S FILE PICKER.'"))
    for art_, letters in (((None, 'plain letters'),) if 'own' not in sys.argv else ()) + (((own, "the game's own letters"),) if own else ()):
        for size in [z for z in SIZES if z in sys.argv] or SIZES:
            bad = []
            def look(m, name):
                m.wait(40); z = m.E(AUDIT)
                if z: bad.append(name); print('     %s, %s: %s' % (size, name, z[:5]))
            def spot(m): return m.E("[...document.querySelectorAll('.screen.on .mb')].map(e=>{const r=e.getBoundingClientRect();return [Math.round(r.left),Math.round(r.top)]})")
            for discs, tag in ((NONE, 'none chosen'), ([disc(), NONE[1]], 'one chosen')):
                m = Menu(b, state(discs=discs), size, errs, art_); m.go('s-discs'); look(m, 'disc page, ' + tag); was = spot(m)
                for name, js in LINES:
                    m.E(js + ';render()'); look(m, 'disc page, %s: %s' % (tag, name))
                    if 'question' not in name and spot(m) != was: bad.append(name + ' moves the rows'); print('     %s, %s: the rows moved %s %s' % (size, name, was, spot(m)))
                m.E("pk.far=null;__S.storage=true;load();pkSay('');render()"); m.go()
                if discs is NONE:
                    was = spot(m)
                    for name, js in MORE:
                        m.E(js + ';render()'); look(m, 'launcher: ' + name)
                        if name != 'copying' and spot(m) != was: bad.append(name + ' moves the launcher'); print('     %s, launcher, %s: the rows moved %s %s' % (size, name, was, spot(m)))
                m.close()
            # a disc on a card that's out
            m = Menu(b, state(discs=on()), size, errs, art_); look(m, 'launcher, the disc on a card that is out'); m.go('s-discs'); was = spot(m); look(m, 'disc page, the same')
            for name, js in (('looking', "fd.on=true;fd.dirs=12345"), ('no other', "fd.on=false;pkSay('NO OTHER SYMPHONY OF THE NIGHT DISC IN 20,000 FOLDERS (NOT ALL OF THEM). PUT THE SD CARD BACK, OR PICK IT IN ANDROID\\'S FILE PICKER.','y')"), ('there again', "__S.discs[0].ok=true;delete __S.discs[0].out;load();pkSay(ALL_THERE)")):
                m.E(js + ';render()'); look(m, 'disc page, a card that is out: ' + name)
                if spot(m) != was: bad.append(name + ' moves the rows'); print('     %s, %s: the rows moved %s %s' % (size, name, was, spot(m)))
            m.close()
            for kept in (True, False): m = Menu(b, state(discs=on(), resume={'t': 1766500000000, 'img': '', 'disc': 0}, cut={'kept': kept}, crash='' if kept else 'CRASH REPORT IN ANDROID/DATA/COM.JACK.SOTNDUAL/FILES/REPORTS'), size, errs, art_); look(m, 'launcher, the game closed for its card' + ('' if kept else ', and a crash report before it')); m.close()
            for name, js in MORE:     # every line up at once
                m = Menu(b, state(discs=[disc('/x/moved.chd', ok=False), NONE[1]], resume={'t': 1766500000000, 'img': '', 'disc': 0}, crash='CRASH REPORT IN ANDROID/DATA/COM.JACK.SOTNDUAL/FILES/REPORTS'), size, errs, art_); m.E(js + ';render()'); look(m, 'launcher, a place kept, a crash report, ' + name); m.close()
            m = Menu(b, state(discs=NONE, storage=False), size, errs, art_); look(m, 'launcher, first start'); m.go('s-discs'); look(m, 'disc page, first start')
            m.E("""__dirs['']={path:'',parent:'',entries:[{name:'THIS DEVICE',path:'/a',dir:true},{name:'SD CARD 1A2B-3C4D',path:'/b',dir:true}]};__dirs['/b']={path:'/storage/1A2B-3C4D/A long folder name for a screen this narrow',parent:'/x',entries:[...Array(14)].map((q,i)=>({name:(i<3?'Folder ':'A disc image with a very long name indeed ')+i+(i<3?'':'.chd'),path:'/f'+i,dir:i<3,disc:i>2,size:6e8}))};pickOwn('disc')"""); m.wait(80); look(m, 'the list: storages'); m.press('f1', 80); look(m, 'the list: a folder'); m.close()
            check('%s, %s: every new line fits, every row in reach, nothing moves' % (letters, size), not bad, bad)


if __name__ == '__main__':
    GROUPS = {'picker': g_picker, 'guard': g_guard, 'list': g_list, 'copy': g_copy, 'search': g_search, 'said': g_said, 'card': g_card, 'start': g_start, 'looks': None}
    with sync_playwright() as p:
        want = [g for g in sys.argv[1:] if g in GROUPS] or list(GROUPS); own = art(p) if 'looks' in want and 'plain' not in sys.argv else None
        b = p.chromium.launch(args=['--disable-gpu'])
        for g in want:
            if g == 'looks': g_looks(b, own)
            else: GROUPS[g](b)
        b.close()
    sys.exit(check.end(errs))
