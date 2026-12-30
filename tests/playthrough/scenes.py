"""scenes.py - what is done only once or only here and there on the way through the game (route.py): the menus, a save, the shop, the ferry, the dream, the lift under the clock, Richter, Shaft, and the things he can do besides walking and flying.

Places are pixels of the castle's map (256 a square), as in hero.py. The numbers of flags and items are the game's own (sotn-decomp, include/castle_flags.h and items.h)."""
import struct
from hero import *
POINT, CARDSTEP, PAGE = 0x801379BC, 0x80137E4C, 0x800978F8                                         # the save dialog's step, the card's, the menu's page
SWORDS = (19, 96, 111, 164, 110, 113, 123, 112, 109)                                                # one-handed: Short, Bastard, Firebrand, Crissaegrim, Mormegil, Icebrand, Alucard's, Thunderbrand, Jewel
GREAT = (103, 98, 140)                                                                              # two-handed: Zwei hander, Claymore, Masamune


# ---------------------------------------------------------------- menus
def hold(h, *what):
    """(place, number): place 0 left hand, 1 right hand, 2 head, 3 body, 4 cape, 5 and 6 the rest. The menu that follows loads it from the disc"""
    for i, n in what: h.p32(0x80097C00 + 4 * i, n); h.poke((0x8009798A if i < 2 else 0x80097A33) + n, b'\x01')


def start(h):
    """START, until the menu is open: right after a door the first press can go by"""
    for _ in range(4):
        h.tap(START, 4, 0)
        if h.wait(lambda v: v.engine == 2, 120, what='the menu'): h.step(0, 120); return
        h.calm()
    raise Stuck('no menu: %s' % h.v)


def menus(h, *what):
    """the game's own menu, page by page, and what he takes in hand and puts on with it"""
    h.human(); h.calm(); h.step(0, 30); hold(h, *what); start(h); home = h.d.u32(PAGE)
    for keys in ((X, DOWN, UP, TRI, DOWN, DOWN, X, DOWN, DOWN, TRI, DOWN), (DOWN, DOWN, UP), (DOWN, X, X, DOWN, RIGHT, DOWN, LEFT, UP), (X, DOWN, DOWN, UP, UP, TRI, DOWN, X, DOWN, DOWN, UP, TRI, DOWN, X, DOWN, TRI, DOWN, X, TRI), (DOWN, UP)):
        h.tap(X, 4, 60)                                                                             # each entry opened, looked through and left as it was
        if h.d.u32(PAGE) != home:
            for b in keys: h.tap(b, 4, 24)
            for _ in range(5):
                if h.d.u32(PAGE) == home or h.v.engine != 2: break
                h.tap(TRI, 4, 40)
        if h.v.engine != 2: break
        h.tap(DOWN, 4, 20)
    for _ in range(4):
        if h.v.engine == 2: h.tap(START, 4, 120)
    h.calm(900); h.step(0, 30)


def gear(h, *what, card=0):
    """the menu opened and shut again, which loads what he holds. card: the familiar that comes with him (1 bat, 2 ghost, 3 faerie, 4 demon, 5 sword)"""
    h.calm(); h.step(0, 20); hold(h, *what); start(h)
    if card: h.p32(0x8006CBC4, card); [h.poke(0x80097975 + i, b'\x03' if i == card else b'\x01') for i in range(1, 6)]
    for _ in range(4):
        if h.v.engine == 2: h.tap(START, 4, 120)
    h.calm(900); h.step(0, 40)
    if card: h.log('   familiar %d: %s' % (card, 'here' if h.d.u32(0x80073064) == card else 'NOT here'))


def castle_map(h):
    """the game's own map: opened, moved about, shut"""
    h.calm(600); h.tap(SEL, 4, 90)
    for b in (LEFT, UP, RIGHT, DOWN): h.step(b, 40); h.step(0, 20)
    h.tap(SEL, 4, 0); h.calm(600); h.step(0, 30)


def saving(h, x, y):
    """in the save room at (x, y) on the castle's map: Up in its middle, and yes to whatever it asks"""
    if not h.go(x * 256 + 128, y * 256 + 130, 30, True, 9000, 'the save room'): raise Stuck('not in the save room: %s' % h.v)
    h.human(); h.walk(x * 256 + 128); h.step(0, 30); h.step(UP, 6)
    for i in range(1800):
        q = h.d.u32(POINT)
        if q in (0x80, 0x81, 0x100): h.step(0, 60); h.tap(X, 4, 20)
        elif q == 0xA: break
        else: h.step(0)
    ok_ = h.d.u32(CARDSTEP) == 6; h.log('   saved: %s' % ok_); h.step(0, 60); h.calm(900); return ok_


# ---------------------------------------------------------------- what he can do, now and then
class Tricks:
    """asked in every new room (Hero.tour, do): in one of so many he does something else he can do, one thing after the other, and then goes on"""
    def __init__(s, every=3, at=0): s.every, s.rooms, s.k = every, 0, at
    def __call__(s, h):
        s.rooms += 1
        if s.rooms < s.every or h.busy or h.wet() or not h.v.free or h.v.may <= 0 or (h.v.l == h.v.r and h.v.t == h.v.b_): return      # not in a room of one screen: Up there may be a save, a warp, a chair
        s.rooms = 0
        i, n = s.k % len(s.ALL), s.k // len(s.ALL); s.k += 1; s.ALL[i](h, n); h.calm(600)
    def sword(h, n):
        h.human(); h.step(0, 20)
        for b in (0, 0, DOWN, RIGHT, LEFT): h.step(b | SQ, 3); h.step(b, 26)
        h.step(X, 10); h.step(SQ, 3); h.step(0, 40)
    def spell(h, n):
        """the eight spells in turn; two of them as the wolf and as the bat"""
        i = (0, 1, 2, 3, 5, 4, 6, 7)[n % 8]
        if i == 6: h.bat()
        else: h.human()
        h.step(0, 30)
        if i == 4: h.step(R2, 4); h.step(0, 50); h.step(RIGHT, 8); h.step(0, 20)
        h.p32(0x80097BB0, h.d.u32(0x80097BB4)); h.spell(i); h.step(0, 150)
        if i == 4: h.human()
    def mist(h, n):
        if not h.relics(7): return Tricks.sword(h, n)
        h.human(); h.step(0, 10); h.step(L1, 4); h.step(0, 30)
        for b in (UP, RIGHT, LEFT): h.step(b, 30)
        if h.v.status & 2: h.step(L1, 4)
        h.step(0, 50)
    def throw(h, n):
        """the subweapons in turn: dagger, axe, holy water, cross, bible, stopwatch, rebound stone, vibhuti, agunea"""
        h.human(); h.step(0, 20); h.p32(0x80097BFC, n % 9 + 1); h.p32(0x80097BA8, 99)
        for k in range(2): h.step(UP | SQ, 3); h.step(0, 80)
    def wolf(h, n):
        if not h.relics(4): return Tricks.sword(h, n)
        h.human(); h.step(0, 10); h.step(R2, 4); h.step(0, 50)
        for b, k in ((RIGHT, 40), (RIGHT | SQ, 4), (RIGHT, 20), (LEFT, 50), (LEFT | X, 6), (LEFT, 30)): h.step(b, k)
        if h.v.status & 4: h.step(R2, 4)
        h.step(0, 50)
    def map(h, n): castle_map(h)
    def fire(h, n):
        """the bat's fireball and its cry"""
        if h.relics(1) and h.bat(): h.step(SQ, 3); h.step(0, 40); h.step(TRI, 3); h.step(0, 60)
    ALL = (sword, spell, throw, mist, spell, wolf, throw, map, spell, fire)


def shield(h):
    """the Shield rod and a shield: both buttons at once, the shield's own spell"""
    gear(h, (0, 4), (1, 6)); h.human(); h.step(0, 20)
    for k in range(2): h.step(SQ | O, 4); h.step(0, 200)


# ---------------------------------------------------------------- small helps
def of(h, update, more=0x2C):
    """a number of the thing run by the code at update, its step if nothing else is asked (-1: no such thing here)"""
    b = h.d.rd(PL, 0xBC * 256)
    for i in range(256):
        if u32(b, i * 0xBC + 0x28) == update: return struct.unpack_from('<H', b, i * 0xBC + more)[0]
    return -1


def exact(h, x, by=2, most=240):
    """on foot to x (castle pixels) within by dots, a little at a time"""
    h.walk(x)
    for k in range(most):
        if abs(h.v.wx - x) <= by: break
        h.step(RIGHT if h.v.wx < x else LEFT); h.step(0, 3)
    h.step(0, 8); return abs(h.v.wx - x) <= by


def strike(h, x, y, flag, down=False, why='what gives way'):
    """a wall (he at (x, y) before it) or a floor (down: he on it) that breaks when struck, until its flag is set"""
    if h.flag(flag): return
    if not h.go(x, y, 20, True, 9000, why): h.log('   no way to %s' % why); return
    h.human(); h.walk(x)
    for i in range(60):
        if h.flag(flag): break
        if down: h.step(X, 14); h.step(0, 4); h.step(X, 8); h.step(0, 3); h.step(DOWN | X, 4); h.step(DOWN, 40); h.step(0, 4)      # from the second jump a kick downward
        else: h.step(SQ, 4); h.step(0, 30)
    h.step(0, 90); h.calm(); h.look(); h.locked.clear(); h.log('   %s: %d, %s' % (why, h.flag(flag), h.v))


# ---------------------------------------------------------------- the first castle
def librarian(h):
    """to the Librarian: what he has to say, then his shop: the castle's map bought, his replay of a boss's fight, each entry looked at, and out"""
    n0 = h.n; at = lambda: of(h, 0x801B15C0); mark = lambda: of(h, 0x801B15C0, 0x80)
    h.fly(50 * 256 + 20, 20 * 256 + 120, 14, 9000, why='the Librarian')
    if not h.wait(lambda v: v.may <= 0, 900, LEFT, 'the Librarian to speak'): raise Stuck('no Librarian: %s' % h.v)
    if not h.wait(lambda v: at() == 4, 4000, what='his shop'): raise Stuck('no shop: %s' % h.v)
    h.step(0, 40); h.p32(0x80097BF0, 5000)                                                          # gold for the map and the replay
    for i in (0, 1, 3, 2, 4):
        for k in range(8):
            if mark() == i: break
            h.tap(DOWN if mark() < i else UP, 4, 20)
        h.tap(X, 4, 110)
        if i == 4: break
        if at() == 4: continue
        if i == 0:
            b = h.d.rd(0x801D4364, 512); L = [struct.unpack_from('<HHI', b, 8 * k) for k in range(64)]; n = next(k for k in range(64) if not L[k][2]); m = next(k for k in range(n) if L[k][:2] == (6, 0))
            for k in range(6): h.tap(R1, 4, 20)
            for k in range(n - 1 - m): h.tap(UP, 4, 20)
            h.tap(X, 4, 200)
        else:
            for b in (DOWN, DOWN, UP, UP): h.tap(b, 4, 24)
        if i == 3: h.tap(X, 4, 150); h.tap(TRI, 4, 100)
        if i == 2:
            h.tap(X, 4, 0)
            if h.wait(lambda v: v.stage != 0x02 and v.step == 3 and v.engine == 1, 2500, what='the replay'):
                a = h.v.stage; h.step(0, 3000); h.tap(START, 4, 0); h.wait(lambda v: v.stage == 0x02 and at() == 4, 4000, what='the shop again'); h.log('   the replay of stage %02x' % a)
        for k in range(8):
            if h.wait(lambda v: at() == 4, 100): break
            h.tap(TRI, 4, 30)
        h.step(0, 20)
    h.wait(lambda v: v.may > 0, 1500, what='the way out of the shop'); h.calm(900); h.fly(50 * 256 + 90, 20 * 256 + 120, 14, 3000, why='away from him'); h.log('   the Librarian: met %d, map bought %d, %d frames, %s' % (h.flag(0x72), h.flag(0x73), h.n - n0, h.v))


def confess(h):
    """the confessional in the Royal Chapel: he sits down on the one chair, then on the other, and someone comes"""
    for x, y in ((4198, 5547), (4236, 5545)):
        if not h.go(x, y - 8, 30, True, 9000, 'the confessional'): h.log('   no confessional'); return
        h.human(); h.step(0, 30); exact(h, x, 1); h.step(0, 10); h.step(UP, 3); h.step(0, 900); h.log('   the chair at %d: he at (%d, %d), step %d.%d' % (x, h.v.wx, h.v.wy, h.v.pstep, h.v.pstep2)); h.step(DOWN, 6); h.step(0, 40); h.calm(1500)


def nightmare(h):
    """the save room in the caverns that is none: the dream, the Succubus, and awake again"""
    if h.won(9): return
    if not h.go(45 * 256 + 128, 33 * 256 + 130, 30, True, 9000, 'the false save room'): raise Stuck('not in the false save room: %s' % h.v)
    h.human(); h.walk(45 * 256 + 128); h.step(0, 30); h.step(UP, 6)
    for i in range(3000):
        q = h.d.u32(POINT)
        if h.v.stage == 0x12: break
        if q in (0x80, 0x81, 0x100): h.step(0, 60); h.tap(X, 4, 20)
        else: h.step(0)
    if h.v.stage != 0x12: raise Stuck('no dream: %s' % h.v)
    h.wait(lambda v: v.free, 6000, what='the dream'); h.log('   the dream: %s' % h.v); n0 = h.n
    while h.v.stage == 0x12 and h.n - n0 < 20000:
        if not h.v.free or h.v.may <= 0: h.step(0); continue
        if h.meet(): continue
        h.step(LEFT if h.v.x > 40 else RIGHT, 30)
    h.wait(lambda v: v.free and v.may > 0, 6000, what='awake'); h.log('   the Succubus: beaten %s, %s' % (h.won(9), h.v))


def scylla(h):
    """the creature in the first room of her arena, then round through the rooms behind it, which fill with water, to Scylla herself, and out again"""
    if h.won(5): return
    st = h.v.stage; h.grid(); G = h.ring(st); h.open_ |= set(G)
    if not h.go(40 * 256 + 60, 39 * 256 + 140, 24, True, 9000, 'the arena') and h.v.stage == st: h.open_ -= set(G); raise Stuck('no way to Scylla: %s' % h.v)
    h.human(); h.wait(lambda v: v.stage != st, 600, RIGHT, 'the arena'); h.wait(lambda v: v.free and v.may > 0, 3000, what='the first room'); h.open_ -= set(G)
    h.busy = True; r = h.flag(0xC5) or h.fight(h.LONG, lambda: h.flag(0xC5)); h.log('   the creature before Scylla: beaten %s' % r); h.step(0, 200); h.calm(3000)
    if not h.go(41 * 256 + 60, 38 * 256 + 120, 30, True, 9000, 'Scylla'): h.busy = False; raise Stuck('no way round to Scylla: %s' % h.v)
    h.wait(lambda v: v.free and v.may > 0, 3000, what='Scylla'); h.log('   Scylla: %s' % h.bosses()[:3])
    h.fight(h.LONG, lambda: h.won(5)); h.busy = False; h.log('   Scylla: beaten %s' % h.won(5)); h.step(0, 300); h.calm(9000); h.back(st)


def boat(h, x, y):
    """into the ferryman's boat at (x, y) and with it to where it goes; the first time he talks. Down all the way: stone hangs low over the water and would push him off"""
    if not h.go(x, y - 60, 20, False, 9000, 'the boat'): h.log('   no way to the boat at (%d, %d): %s' % (x, y, h.v)); return 0
    r = (h.v.l, h.v.t); n0 = h.n; h.human(); still = 0; a = h.v.wx
    while h.n - n0 < 9000 and still < 700:
        b = h.v.wx; h.step(DOWN if abs(h.v.wx - a) > 24 else 0); still = still + 1 if h.v.free and h.v.may > 0 and h.v.wx == b else 0
        if (h.v.l, h.v.t) != r or h.wet(): break
    h.step(0, 10); h.calm(900); h.log('   the boat: from x %d to %d, %d frames, the gate %d, met %d %d, %s' % (a, h.v.wx, h.n - n0, h.flag(0xC2), h.flag(0xC8), h.flag(0xC9), h.v)); return abs(h.v.wx - a)


def bridge(h):
    """the plate in the wall that wakes the ape, whose barrel breaks the wooden bridge over the way to the mine: he leads it there"""
    if h.flag(0xC7) < 2:
        if not h.go(22 * 256 + 100, 37 * 256 + 134, 24, True, 9000, 'the plate in the wall'): raise Stuck('no way to the plate: %s' % h.v)
        h.human(); h.wait(lambda v: h.flag(0xC7), 1200, LEFT, 'the plate'); h.step(0, 40); h.walk(22 * 256 + 150); h.step(0, 260)
        if not h.fly(29 * 256 + 230, 37 * 256 + 110, 14, 9000, why='past the ape'): raise Stuck('no way past the ape: %s' % h.v)
        h.human(); h.step(0, 60); n0 = h.n; mid = 29 * 256 + 144; seen = False                      # it walks the way it looked when he first came near: to the bridge, if he comes from there
        while h.flag(0xC7) < 3 and h.n - n0 < 6000:
            a = [t for t in h.things() if t[1] == 0x56]; seen = seen or bool(a); aim = 28 * 256 + 150 if not seen else mid if not a or a[0][2] > mid - 110 else min(mid, a[0][2] + 125); dx = aim - h.v.wx
            h.step(0 if not h.v.free or abs(dx) < 6 else RIGHT if dx > 0 else LEFT)
        h.step(0, 200)
    h.look(); h.log('   the bridge: %d, %s' % (h.flag(0xC7), h.v))


def warp(h, x, y):
    """in a warp room: Up on its stone, from room to room until he is in the one at (x, y) on the castle's map"""
    h.flag(0xD1 if h.v.stage & 0x20 else 0xD0, 0x1F); h.step(0, 2)
    for i in range(8):
        if (h.v.l, h.v.t) == (x, y): return
        r = (h.v.l, h.v.t); m = h.v.l * 256 + 128
        if not (h.fly(m, h.v.t * 256 + 116, 5, 4000, why='above the stone') if h.v.stage & 0x20 else h.go(m, h.v.t * 256 + 130, 30, True, 4000, 'the stone')): raise Stuck('not on the stone: %s' % h.v)
        h.human(); h.calm(900); h.step(0, 40); exact(h, m); h.step(UP, 6)                          # in the inverted castle from above: coming on foot he can stand inside it
        if not h.wait(lambda v: (v.l, v.t) != r, 1200, what='the warp'): raise Stuck('no warp: %s' % h.v)
        h.wait(lambda v: v.free, 1500, what='the other room'); h.calm(1500)
    raise Stuck('never came to (%d, %d): %s' % (x, y, h.v))


def clock(h):
    """the clock room with both rings on: its floor opens; down into the Castle Center by the lift below it"""
    if not h.go(32 * 256 + 60, 26 * 256 + 130, 40, True, 9000, 'the clock room'): raise Stuck('not in the clock room: %s' % h.v)
    menus(h, (5, 72), (6, 73)); h.log('   the clock room: rings on, %s' % h.v)
    h.wait(lambda v: h.flag(0), 2500, lambda i: 0 if i < 60 else RIGHT if h.v.x < 90 else LEFT if h.v.x > 170 else 0, 'the floor'); h.calm(2500); h.log('   the floor: %d, %s' % (h.flag(0), h.v))
    h.wait(lambda v: v.t == 27 and v.free, 3000, lambda i: RIGHT if h.v.x < 124 else LEFT if h.v.x > 132 else 0, 'the way down'); h.step(0, 60)
    h.wait(lambda v: v.x < 92, 300, LEFT, 'off the cage'); h.step(0, 60)                            # he has come down on top of it
    if not exact(h, 32 * 256 + 128): raise Stuck('not in the lift: %s' % h.v)
    if not h.wait(lambda v: v.stage == 0x08, 2500, DOWN, 'the lift'): raise Stuck('the lift stays: %s' % h.v)
    h.wait(lambda v: v.free and v.may > 0, 3000, what='the Castle Center'); h.log('   below: %s' % h.v)


def ascend(h):
    """from the Castle Center up again by the lift, through the clock room's open floor"""
    if not h.fly(32 * 256 + 128, 28 * 256 + 118, 10, 9000, why='the lift'): raise Stuck('no way to the lift: %s' % h.v)
    h.human(); h.step(0, 40)
    if not exact(h, 32 * 256 + 128): raise Stuck('not in the lift: %s' % h.v)
    if not h.wait(lambda v: v.stage == 0x00, 2500, UP, 'the lift'): raise Stuck('the lift stays: %s' % h.v)
    h.wait(lambda v: v.free and v.may > 0, 3000, what='the lift at the top'); h.step(0, 30); h.wait(lambda v: v.x < 84, 300, LEFT, 'out of the cage'); h.bat()
    if not h.wait(lambda v: v.t == 26, 900, lambda i: (UP if h.v.y > 96 or 112 < h.v.x < 144 else 0) | (RIGHT if h.v.x < 120 else LEFT if h.v.x > 136 else 0), 'the clock room'): raise Stuck('not in the clock room: %s' % h.v)
    h.wait(lambda v: v.y < 150, 300, UP); h.calm(900); h.fly(32 * 256 + 50, 26 * 256 + 120, 10, 900); h.human(); even(h); h.log('   the clock room again: %s' % h.v)


def even(h):
    """in the clock room: until an even minute begins, when the statue over the way to the left stands aside"""
    t = lambda: (h.d.u32(0x80097C34), h.d.u32(0x80097C38))
    h.wait(lambda v: t()[0] % 2 == 0 and t()[1] < 45, 7300, what='an even minute'); h.step(0, 200); h.look()


def brother(h):
    """Richter, at the back of the keep, with the holy glasses on: only the orb that hangs over him is struck; Maria, and the light that lifts him into the other castle"""
    menus(h, (0, 0), (1, 96), (2, 34)); st = h.v.stage; G = h.ring(st); h.open_ |= set(G)
    if not h.go(34 * 256 + 60, 8 * 256 + 130, 24, True, 9000, 'the corridor'): raise Stuck('no way to Richter: %s' % h.v)
    h.human(); h.wait(lambda v: v.stage != st, 900, LEFT, 'Richter'); h.open_ -= set(G); h.wait(lambda v: v.free and v.may > 0, 9000, what='the talk'); h.log('   Richter: %s' % h.v)
    def orb():
        """(place in the list, x, y in the castle, can be struck) of the orb, or None"""
        b = h.d.rd(PL + 96 * 0xBC, 64 * 0xBC)
        for i in range(64):
            e = b[i * 0xBC:(i + 1) * 0xBC]
            if struct.unpack_from('<H', e, 0x3A)[0] == 327: return 96 + i, h.v.l * 256 + s16(e, 2) + h.v.sx, h.v.t * 256 + s16(e, 6) + h.v.sy, struct.unpack_from('<H', e, 0x3C)[0] & 2
    n0 = h.n; h.hurt = True; full = h.d.rd(PL + 64 * 0xBC + 0x3E, 2); seen = False
    while h.v.state == 2 and h.v.stage == 0x18:
        t = orb(); n = h.n - n0; seen = seen or bool(t)
        if not t and seen or n > 9000: break
        if h.n % 4 == 0: h.poke(PL + 64 * 0xBC + 0x3E, full)                                        # he must not fall
        if t and n < 1500 and h.n % 4 == 0: h.poke(PL + t[0] * 0xBC + 0x3E, b'\x0A\x00')
        if t and n > 3600 and t[3]: h.poke(PL + t[0] * 0xBC + 0x34, struct.pack('<I', h.d.u32(PL + t[0] * 0xBC + 0x34) | 0x100))
        if not t or not h.v.free: h.step(0); continue
        dx, dy = t[1] - h.v.wx, t[2] - h.v.wy; way = RIGHT if dx > 0 else LEFT
        if abs(dx) > 34: h.step(way, 6)
        elif dy < -30: h.step(X, 12); h.step(X | way, 3); h.step(way | SQ, 3); h.step(0, 26)
        else: h.step(way, 2); h.step(SQ, 3); h.step(0, 20)
    h.hurt = False; h.log('   the orb: %s, %d frames, %s' % (orb(), h.n - n0, h.v))
    if not h.wait(lambda v: v.stage == 0x2B, 20000, what='the other castle'): raise Stuck('not in the other castle: %s' % h.v)
    h.wait(lambda v: v.free and v.may > 0, 3000, what='the Reverse Keep'); h.log('   the other castle: %s' % h.v)


# ---------------------------------------------------------------- the other castle's end
def overhead(h):
    """the inverted clock room with Vlad's five relics: its ceiling opens; up by the lift behind it into the Reverse Castle Center"""
    if not h.fly(31 * 256 + 132, 37 * 256 + 116, 8, 9000, why='the inverted clock room'): raise Stuck('not in the clock room: %s' % h.v)      # the middle: at 217 is the hole he may have come up through
    h.relic(25, 26, 27, 28, 29); h.human()
    h.wait(lambda v: h.flag(0xE4), 2500, lambda i: 0 if i < 60 else RIGHT if h.v.x < 104 else LEFT if h.v.x > 152 else 0, 'the ceiling'); h.calm(2500); h.log('   the ceiling: %d, %s' % (h.flag(0xE4), h.v))
    h.bat(); h.wait(lambda v: v.t == 36, 900, lambda i: (RIGHT if h.v.x < 124 else LEFT if h.v.x > 132 else 0) | (UP if 116 < h.v.x < 140 else 0), 'the way up'); h.wait(lambda v: v.y < 210, 300, UP); h.calm(900)
    for x, y in ((90, 170), (60, 134), (60, 100), (128, 100)): h.wait(lambda v: abs(v.x - x) < 4 and abs(v.y - y) < 5, 200, lambda i: (RIGHT if h.v.x < x - 2 else LEFT if h.v.x > x + 2 else 0) | (DOWN if h.v.y < y - 3 else UP if h.v.y > y + 3 else 0))      # round the cage and into it from its side: from below one falls through
    h.human(); h.step(0, 40); exact(h, 31 * 256 + 128); h.log('   in the lift: %s' % h.v)
    if not h.wait(lambda v: v.stage == 0x28, 2500, UP, 'the lift'): raise Stuck('the lift stays: %s' % h.v)
    h.wait(lambda v: v.free and v.may > 0, 3000, what='the Reverse Castle Center'); h.log('   above: %s' % h.v)
