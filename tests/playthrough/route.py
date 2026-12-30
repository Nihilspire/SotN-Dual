"""route.py - the playthrough: a new game from power on to the end of the credits, in named steps.

  route.py STEP [STEP ...]     plays these steps on the test core, each from where the one before it left off, and keeps what it did
  route.py all [FROM [TO]]     all of them in a row
  route.py list                their names, and what each does
Each step leaves in ~/sotn-work/play/: NAME.rec (every button and every byte written, frame by frame: watch.py and the app play it again), NAME.from.state and NAME.from.srm (the state and the memory card it began with), NAME.state, .srm and .ram (where it ended).
LIMIT=seconds a step may take (900).
Game data: stays in the work folder."""
import os, pickle, shutil, struct, sys, time, traceback
from hero import *
from scenes import *
STEPS = []; ASIDE = {}


def step(f): STEPS.append(f); return f


def aside(before):
    """a step beside the way: it begins where the step before left off, and nothing goes on from its end"""
    def add(f): ASIDE[f.__name__] = (f, before); return f
    return add


class Rec:
    """what a step did. File: "SPLY", frames, then for each frame the pad (4 bytes), how many writes (2), and each of them: address (4), length (2), bytes"""
    @staticmethod
    def write(path, rec):
        o = [b'SPLY', struct.pack('<I', len(rec))]
        for btn, put in rec:
            o.append(struct.pack('<IH', btn, len(put)))
            for a, b in put: o.append(struct.pack('<IH', a, len(b)) + b)
        open(path, 'wb').write(b''.join(o))
    @staticmethod
    def read(path):
        b = open(path, 'rb').read(); n = struct.unpack_from('<I', b, 4)[0]; q = 8; rec = []; assert b[:4] == b'SPLY'
        for _ in range(n):
            btn, k = struct.unpack_from('<IH', b, q); q += 6; put = []
            for _ in range(k): a, m = struct.unpack_from('<IH', b, q); q += 6; put.append((a, b[q:q + m])); q += m
            rec.append((btn, put))
        return rec


class Cold(Drive):
    """the core just switched on, with an empty memory card or a copy of one"""
    BIN = './drive'
    def __init__(s, tag, card=None):
        run = '%s/run/%s' % (W, tag); os.makedirs(run, exist_ok=True); s.card = run + '/card.srm'
        if os.path.exists(s.card): os.remove(s.card)
        if card: shutil.copy(card, s.card)
        s.p = subprocess.Popen([s.BIN], cwd=sotn_warp.B, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1); s.c('init %s/sys %s' % (W, run))
        for k, v in [('pcsx_rearmed_bios', 'auto'), ('pcsx_rearmed_frameskip_type', 'disabled'), ('pcsx_rearmed_memcard1', 'libretro'), ('pcsx_rearmed_memcard2', 'disabled'), ('pcsx_rearmed_show_bios_bootlogo', 'disabled'), ('pcsx_rearmed_gpu_thread_rendering', 'disabled')]: s.c('var %s %s' % (k, v))
        [s.c(c) for c in ('framed 1', 'borders 1', 'fx 1')]; s.c('load %s/disc/sotn.cue %s 0' % (W, s.card)); s.c('wide 294 1')


def play(f, before, eyes=None):
    """one step; before: the step before it (None: from power on)"""
    t0 = time.time(); n = f.__name__; tag = 'play_' + n; card = P + before + '.srm' if before else None; d = Cold(tag, card)
    if before: d.c('loadstate ' + P + before + '.state')
    h = Hero(d, log=lambda *a: print(*a, flush=True)); h.end = t0 + float(os.environ.get('LIMIT', '900'))
    if eyes: h.each.append(eyes)
    if before: shutil.copy(P + before + '.state', P + n + '.from.state')
    if card: shutil.copy(card, P + n + '.from.srm')
    ok_ = False
    try: f(h); ok_ = True
    except Exception: traceback.print_exc()
    Rec.write(P + n + ('.rec' if ok_ else '.failed.rec'), h.rec); d.c('save %s%s%s.state' % (P, n, '' if ok_ else '.failed'))
    d.c('dumpram %s%s%s.ram' % (P, n, '' if ok_ else '.failed')); d.c('shot /dev/shm/%s.ppm' % tag); d.c('quit'); d.p.wait()
    if ok_ and os.path.exists(d.card): shutil.copy(d.card, P + n + '.srm')
    print('%-14s %s %6d frames (%d:%02d of play), %.0f s | %s' % (n, 'done  ' if ok_ else 'FAILED', h.n, h.n // 3600, h.n // 60 % 60, time.time() - t0, h.v), flush=True); return ok_


# ---------------------------------------------------------------- the prologue
@step
def boot(h):
    """power on, the opening movie to its end, the title, a new game with a name of its own, the story's text"""
    h.care = False
    h.step(0, 1500)
    for b, n in ((START, 90), (START, 120), (X, 90), (X, 90), (DOWN, 30), (DOWN, 30), (X, 90), (X, 40), (X, 40), (START, 60)) + ((X, 120), (START, 120), (X, 200)) * 4:
        h.tap(b, 4, n)
        if h.v.state == 2 and h.v.stage == 0x1F: break
    else: raise Stuck('the opening never came: %s' % h.v)
    h.care = True; h.calm()


def duel(h, i, kind, frames, most=1500):
    """Richter against the thing in place i of the list (its id: kind): to it, whip, jump, now and then a subweapon or its crash; after so many frames the blow that ends it"""
    n0 = h.n; h.hurt = True
    while True:
        b = h.d.rd(PL + i * 0xBC, 0xBC); n = h.n - n0
        if struct.unpack_from('<H', b, 0x26)[0] != kind or s16(b, 0x3E) <= 0 and n > 60: h.hurt = False; return
        if n > frames + most: raise Stuck('it does not end: %s' % h.v)
        if n > frames and n % 60 < 4: h.poke(PL + i * 0xBC + 0x34, struct.pack('<I', u32(b, 0x34) | 0x100))
        way = LEFT if s16(b, 2) < h.v.px else RIGHT; far = abs(s16(b, 2) - h.v.px); t = n % 200
        if n % 6 == 0: h.poke(0x80097BA8, struct.pack('<I', 99))
        h.step(way | (X if t % 70 < 12 else 0) | (SQ if t % 70 in (14, 15, 16, 34, 35, 36, 60, 61) else 0) if far > 50 or t % 70 < 40 else (TRI if t > 194 else UP | SQ if 100 < t < 104 else SQ if t % 24 < 3 else RIGHT if way == LEFT and t % 70 > 60 else 0))


@step
def richter(h):
    """the Final Stage: up the stairs to Dracula, the whole talk with him, both his forms, the end of the prologue and the way to the castle"""
    h.step(0, 200); h.walk(250); h.wait(lambda v: v.may == 0, 400, LEFT, 'the talk'); h.step(0, 60)
    if not h.wait(lambda v: v.may > 0 and s16(h.d.rd(PL + 80 * 0xBC + 0x3E, 2), 0) > 0 and u32(h.d.rd(PL + 80 * 0xBC + 0x24, 4), 0) >> 16 == 0x1A, 9000, what='Dracula'): raise Stuck('no Dracula')
    h.poke(0x80097BFC, struct.pack('<I', 3)); duel(h, 80, 0x1A, 2400)
    h.wait(lambda v: u32(h.d.rd(PL + 85 * 0xBC + 0x24, 4), 0) >> 16 == 0x20 and s16(h.d.rd(PL + 85 * 0xBC + 0x3E, 2), 0) > 0, 1500, what='his second form'); duel(h, 85, 0x20, 2400)
    if not h.wait(lambda v: v.state == 2 and v.stage == 0x41 and v.step == 3, 12000, what='the castle'): raise Stuck('no castle')


@step
def gate(h):
    """the run through the forest, the castle's gate, the first hall"""
    h.calm(3000); h.step(0, 60)
    if not h.wait(lambda v: v.t < 44 and v.free and v.may > 0, 6000, lambda i: RIGHT | (SQ if i % 40 < 3 else 0) | (X if i % 160 > 150 else 0), 'the castle'): raise Stuck('not in the castle: %s' % h.v)
    h.step(0, 120)


# ---------------------------------------------------------------- the castle
def arms(h, sword, other=0, cape=0, card=0):
    """what he fights with in this step, in his Square and his Circle hand, a cape, and the familiar that is with him"""
    gear(h, (0, sword), (1, other), *([(4, cape)] if cape else []), card=card)


def around(h, st, **kw):
    """every screen of the area; if he slips out by a door (a leap, a charge as the wolf), back in and on"""
    for _ in range(4):
        h.tour(**kw)
        if h.v.stage == st or h.v.stage & 0x1F in range(0x16, 0x1F) and h.v.stage < 0x40: return
        h.log('   he has slipped out: %s' % h.v); h.calm(); h.leave(st)


def area(h, to, relics=(), boss=True, at=0, **kw):
    """an area: every screen he can get to, its boss, what the boss kept from him, and on to the next. at: which of his tricks (scenes.py) comes first"""
    h.locked.clear()
    if relics: h.relic(*relics); h.step(0, 4)
    st = h.v.stage; kw.setdefault('do', Tricks(3, at)); around(h, st, **kw)
    if h.v.stage != st: h.battle(st); around(h, st, **kw)                                           # he has walked into the arena
    elif boss and h.arena(): around(h, st, **kw)
    if to is not None: h.leave(to)


@step
def entrance(h):
    """the Castle Entrance on the first visit: every screen he can get to on foot or in the air, Death's scene on the way"""
    h.relic(0, 2, 13); h.step(0, 30)
    h.tour(do=Tricks(4))
    h.flag(0x35) or h.log('   Death did not come'); h.leave(0x0C)


@step
def laboratory(h):
    """the Alchemy Laboratory: the game's menus, every screen, Slogra and Gaibon, a save, the game's map"""
    menus(h, (0, 19), (1, 5)); area(h, None, at=3); h.log('   Slogra and Gaibon beaten: %s' % h.won(6)); saving(h, 15, 27); castle_map(h); h.leave(0x00)


@step
def gallery(h):
    """the Marble Gallery with the bat beside him: its long halls, the clock room, Maria"""
    arms(h, 96, 6, card=1); area(h, 0x01, (12,), at=6)


@step
def wall(h):
    """the Outer Wall with the ghost: the lift, the Doppleganger"""
    arms(h, 111, 16, card=2); area(h, 0x02, (4,), at=9)


@step
def library(h):
    """the Long Library with the faerie: the Librarian and his shop, the Lesser Demon. From here on the enemies' names show"""
    arms(h, 164, 5, card=3); librarian(h); castle_map(h); area(h, 0x01, (15,), at=2)


@step
def tower(h):
    """back over the Outer Wall and through the Clock Tower with the demon: Karasuman"""
    arms(h, 103, 0, card=4); h.leave(0x0D); area(h, 0x0B, (1, 16), at=5)


@step
def keep(h):
    """the Castle Keep with the sword, without going in to Richter"""
    arms(h, 110, 16, 56, card=5); area(h, 0x06, (), False, at=8)


@step
def chapel(h):
    """the Royal Chapel: Maria again, the Hippogryph, the confessional. (Its ways to Olrox's Quarters and the Colosseum open only from the other side.)"""
    arms(h, 98, 0, card=1); area(h, None, at=1); confess(h); h.leave(0x0C)


@step
def quarters(h):
    """through the laboratory and the Marble Gallery into Olrox's Quarters: Olrox"""
    arms(h, 113, 6, card=2); h.leave(0x00); h.leave(0x04); area(h, 0x0A, at=4)


@step
def colosseum(h):
    """the Colosseum: Minotaur and Werewolf, Richter's voice"""
    arms(h, 123, 16, card=3); area(h, 0x04, (7,), at=3)


@step
def caverns(h):
    """through Olrox's Quarters and the Marble Gallery down into the Underground Caverns; the dream and the Succubus in it"""
    h.leave(0x00); h.switch(11904, 6334, 1); arms(h, 112, 5, card=4); h.leave(0x09); h.locked.clear(); h.relic(14, 17); h.step(0, 4); nightmare(h); around(h, 0x09, do=Tricks(3, 7))


@step
def scyllas(h):
    """Scylla and the creature before her, the crystal floor below"""
    arms(h, 140, 0, card=5); scylla(h); strike(h, 10064, 10208 - 40, 0xC4, True, 'the crystal floor')


@step
def ferry(h):
    """the ferryman's lake on the right, what lies beyond it, and back; the bridge to the mine"""
    arms(h, 109, 16, card=1); boat(h, 10416, 10672); lake = lambda x, y: x > 38 and y > 39; h.tour(only=lake)
    if h.v.wx > 11800: boat(h, 13376, 10672); h.tour(only=lake)
    boat(h, 4256, 10928); bridge(h); h.leave(0x05)


@step
def mine(h):
    """the Abandoned Mine: Cerberus"""
    arms(h, 96, 5, card=2); area(h, 0x03, (8,), at=6)


@step
def catacombs(h):
    """the Catacombs: Granfaloon"""
    arms(h, 111, 6, card=3); area(h, 0x05, at=9)


@step
def center(h):
    """by the warp room to Olrox's Quarters, both rings on in the clock room, down into the Castle Center: Maria and the holy glasses; and up again"""
    h.leave(0x0E); warp(h, 37, 21); h.leave(0x04); h.leave(0x00); clock(h); h.tour(); h.log('   the holy glasses: %s' % h.won(24)); ascend(h)


@step
def brothers(h):
    """Olrox's Quarters, the warp room, the keep: Richter, saved from Shaft; the way into the other castle"""
    h.leave(0x04); h.leave(0x0E); warp(h, 40, 12); h.leave(0x0B); brother(h)


# ---------------------------------------------------------------- the castle upside down
@step
def rkeep(h):
    """the Reverse Keep"""
    arms(h, 164, 16, card=4); area(h, 0x2D, (), False, at=2)


@step
def rtower(h):
    """the Reverse Clock Tower: the Darkwing Bat"""
    arms(h, 103, 0, card=5); area(h, 0x21, at=5); h.log('   the Darkwing Bat beaten: %s' % h.won(20))


@step
def rwall(h):
    """the Reverse Outer Wall: the Creature"""
    arms(h, 110, 6, card=1); area(h, 0x22, at=8)


@step
def forbidden(h):
    """the Forbidden Library"""
    arms(h, 98, 0, card=2); area(h, 0x21, at=1)


@step
def rgallery(h):
    """over the Reverse Outer Wall into the Black Marble Gallery"""
    h.leave(0x20); arms(h, 113, 5, card=3); area(h, 0x2C, at=4)


@step
def necromancy(h):
    """the Necromancy Laboratory: Beelzebub"""
    arms(h, 123, 16, card=4); area(h, 0x27, at=7)


@step
def rentrance(h):
    """the Reverse Entrance, and by its warp room on to the cave"""
    arms(h, 112, 6, card=5); area(h, 0x2E, at=0); warp(h, 28, 19); h.leave(0x25)


@step
def cave(h):
    """the Cave: Death"""
    arms(h, 140, 0, card=1); area(h, 0x23, at=3)


@step
def floating(h):
    """the Floating Catacombs: Galamoth"""
    arms(h, 109, 16, card=2); area(h, 0x25, at=6)


@step
def rcaverns(h):
    """through the cave into the Reverse Caverns: Doppleganger 40"""
    h.leave(0x29); arms(h, 96, 5, card=3); area(h, 0x20, at=9)


@step
def deathwing(h):
    """the Black Marble Gallery, Death Wing's Lair: Akmodan II"""
    h.leave(0x24); arms(h, 111, 16, card=4); area(h, 0x2A, at=2)


@step
def rcolosseum(h):
    """the Reverse Colosseum: the false Trevor, Grant and Sypha"""
    arms(h, 164, 6, card=5); area(h, 0x26, at=5)


@step
def antichapel(h):
    """the Anti-Chapel: Medusa"""
    arms(h, 103, 0, card=1); area(h, 0x24, at=8)


@step
def shaft(h):
    """back to the clock room, up into the Reverse Castle Center: Shaft; Dracula's talk"""
    h.leave(0x20); overhead(h); arms(h, 164, 16); h.tour(most=6000); h.busy = True
    h.fight(h.LONG, lambda: h.v.stage != 0x28 or h.v.state != 2 or not h.bosses(1) and h.n > h.LONG); h.busy = False
    if not h.wait(lambda v: v.stage == 0x38, 9000, what='Dracula'): raise Stuck('no Dracula: %s' % h.v)
    h.wait(lambda v: v.free and v.may > 0, 9000, what='his talk'); h.log('   Dracula: %s' % h.bosses()[:3])


@step
def dracula(h):
    """Dracula, and the beginning of the best ending"""
    h.busy = True; r = h.fight(h.LONG, lambda: h.v.state == 9 or h.v.may <= 0 and h.n > 600); h.busy = False
    if not h.wait(lambda v: v.state == 9, 20000, what='the ending'): raise Stuck('no ending: %s' % h.v)
    h.log('   Dracula beaten: %s, ending %d, %d rooms' % (r, h.d.u32(0x800978B4), h.d.u32(0x8003C760)))


@step
def ending(h):
    """the ending to its end: the talk above the sea, the movie, all of the credits, the title again"""
    h.care = False
    if not h.wait(lambda v: v.state == 1, 60000, what='the title'): raise Stuck('no title: %s' % h.v)
    h.step(0, 600)


# ---------------------------------------------------------------- beside the way
@aside('laboratory')
def fall(h):
    """he dies, and goes on from his save on the memory card"""
    h.care = False; h.p32(0x80097BA0, 1); n0 = h.n
    while h.v.state == 2 and h.n - n0 < 9000:
        if h.n % 60 == 0 and h.d.u32(0x80097BA0) > 1: h.p32(0x80097BA0, 1)
        t = h.n - n0; h.step((RIGHT if t % 1200 < 600 else LEFT) | (X if t % 90 < 12 else 0))
    h.log('   fallen: %s' % h.v); h.step(0, 900)
    for b, n in ((START, 200), (START, 120), (X, 120), (X, 120), (X, 200), (X, 300)) * 3:
        if h.v.state == 2 and h.v.step == 3: break
        h.tap(b, 4, n)
    if not h.wait(lambda v: v.free and v.may > 0, 3000, what='his save'): raise Stuck('not back in play: %s' % h.v)
    h.log('   back from the memory card: %s' % h.v); h.step(0, 300)


def main(a):
    names = [f.__name__ for f in STEPS]
    if a and a[0] == 'list':
        for i, f in enumerate(STEPS): print('%2d %-12s %s' % (i + 1, f.__name__, f.__doc__))
        for n, (f, b) in ASIDE.items(): print('   %-12s (after %s) %s' % (n, b, f.__doc__))
        return 0
    todo = names[names.index(a[1]) if a[1:] else 0:names.index(a[2]) + 1 if a[2:] else None] if a and a[0] == 'all' else a or names
    for n in todo:
        if n in ASIDE: ok_ = play(*ASIDE[n])
        else: i = names.index(n); ok_ = play(STEPS[i], names[i - 1] if i else None)
        if not ok_: return 1
    return 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
