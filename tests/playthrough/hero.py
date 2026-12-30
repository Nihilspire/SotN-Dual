"""hero.py - plays the game on the test core, a frame at a time, and writes down every button and every byte it puts into RAM, so that the same can be played again to the frame (replay.py, in the app).

He is moved by the pad only: on foot, or as a bat along a way planned over the walls (world.py). What RAM is written for: his health, magic and hearts kept up, relics he would have by then, and where a step says so."""
import collections, heapq, math, os, struct, sys, time
import numpy as np
from world import *
X, SQ, SEL, START, UP, DOWN, LEFT, RIGHT, O, TRI, L1, R1, L2, R2 = 1, 2, 4, 8, 0x10, 0x20, 0x40, 0x80, 0x100, 0x200, 0x400, 0x800, 0x1000, 0x2000     # as the core's pad has them: X Cross, SQ Square, O Circle
s16 = lambda b, o: struct.unpack_from('<h', b, o)[0]
u32 = lambda b, o: struct.unpack_from('<I', b, o)[0]
FLAGS, RELICS, TIMES = 0x8003BDEC, 0x80097964, 0x8003CA28
class Stuck(Exception): pass


class See:
    """what the game says of itself in one frame"""
    def __init__(s, d):
        a = d.rd(0x8003C730, 0x278); b = d.rd(0x80072F00, 0x594); c = d.rd(0x800973F0, 0xB8); s.a, s.b, s.c = a, b, c
        s.state, s.clock, s.engine, s.may = u32(a, 4), u32(a, 0x268), u32(a, 0x274), struct.unpack_from('<i', a, 0x188)[0]
        s.status = u32(b, 0x2C); s.step = u32(b, 0x160); s.pstep, s.pstep2 = struct.unpack_from('<HH', b, 0x504); s.left = bool(b[0x4EC])
        s.sx, s.sy = s16(b, 0x18E), s16(b, 0x192); s.l, s.t, s.r, s.b_, s.x0, s.y0, s.x1, s.y1 = struct.unpack_from('<8i', b, 0x1B0)
        s.px, s.py = s16(b, 0x4DA), s16(b, 0x4DE); s.vx, s.vy = struct.unpack_from('<ii', b, 0x4E0); s.stage, s.open = u32(c, 0xB0), u32(c, 0xB4)
        s.x, s.y = s.px + s.sx, s.py + s.sy                                                        # in the room
        s.wx, s.wy = s.l * 256 + s.x, s.t * 256 + s.y                                              # in the castle
        s.hold = False                                                                             # someone talks (Hero.see)
    @property
    def bat(s): return bool(s.status & 1)
    @property
    def free(s): return s.state == 2 and s.step == 3 and s.engine == 1 and not s.open and not s.hold
    def __str__(s): return 'state %d step %d engine %d stage %02x room (%d, %d)-(%d, %d) at (%d, %d) castle (%d, %d) status %08x step %d.%d' % (s.state, s.step, s.engine, s.stage, s.l, s.t, s.r, s.b_, s.x, s.y, s.wx, s.wy, s.status, s.pstep, s.pstep2)


class Hero:
    def __init__(s, d, worlds=None, log=print):
        s.d, s.log = d, log; s.rec = []; s.put = []; s.n = 0; s.each = []; s.care = True; s.hurt = False; s.worlds = worlds or load(); s.S = pickle.load(open(P + 'world.pkl', 'rb')); s.quiet = s.vain = s.held = 0; s.busy = False; s.end = time.time() + 900; s.live = {}; s.R = {}; s.been = set(); s.open_ = set(); s.locked = set(); s.eased = set(); s.rooms = set(); s.see()
    # ---- a frame
    def poke(s, addr, data):
        """bytes into RAM before the next frame"""
        s.put.append((addr & 0x1FFFFF, bytes(data)))
    def p32(s, addr, v): s.poke(addr, struct.pack('<I', v & 0xFFFFFFFF))
    def see(s):
        v = s.v = See(s.d); s.quiet = s.quiet + 1 if v.free and v.may <= 0 else 0; v.hold = 0 < s.quiet < 6000
        if v.state == 2 and v.step == 3:
            c = (v.wx >> 8, v.wy >> 8)
            if v.l <= c[0] <= v.r and v.t <= c[1] <= v.b_: s.been.add((v.stage, *c)); s.rooms.add((v.stage, v.l, v.t))
        return v
    def step(s, btn=0, n=1):
        for _ in range(n):
            if s.care and s.v.state == 2 and s.n % 8 == 0: s.keep()
            if s.n % 8 == 0: s.held = s.held + 1 if s.v.free and s.v.may > 0 and (s.v.status & 0x80 or s.d.u32(0x80072EFC)) else 0        # turned to stone, or an imp has got hold of him and works his sword: free again once the directions have changed 32 times
            b = btn if s.held < 6 else LEFT if s.n & 1 else RIGHT
            if s.quiet > 300 and s.quiet % 90 < 4 and s.d.u32(0x801379BC) in (0x80, 0x81, 0x100): b = X    # the save point has asked something and still waits
            for a, q in s.put: s.d.c('write %x %s' % (0x80000000 | a, q.hex()))
            s.d.c('btn %x' % b); s.d.c('run 1'); s.rec.append((b, s.put)); s.put = []; s.n += 1; s.see()
            if s.n % 512 == 0 and time.time() > s.end: raise Stuck('out of time: %s' % s.v)
            for f in s.each: f(s)
        return s.v
    def keep(s):
        """health, magic and hearts full; nothing can touch him while hurt is off"""
        q = s.d.rd(0x80097BA0, 24); hp, top, h, htop, mp, mtop = struct.unpack('<6i', q)
        if hp < top: s.p32(0x80097BA0, top)
        if mp < mtop: s.p32(0x80097BB0, mtop)
        if not s.hurt and s.v.free: s.poke(0x80072F1A, b'\x10\x00\x10\x00')                        # g_Player's two timers of being out of reach, a few frames at a time
    def tap(s, b, n=4, after=12): s.step(b, n); return s.step(0, after)
    def wait(s, f, most=1200, btn=0, what=''):
        for i in range(most):
            if f(s.v): return True
            s.step(btn(i) if callable(btn) else btn)
        s.log('   waited in vain: %s; %s' % (what, s.v)); return False
    def calm(s, most=1500): return s.wait(lambda v: v.free and v.may > 0, most, what='play')
    def won(s, e): return s.d.u32(TIMES + 4 * e) != 0
    def flag(s, i, v=None):
        if v is not None: s.poke(FLAGS + i, bytes([v]))
        return s.d.rd(FLAGS + i, 1)[0]
    def relic(s, *ids):
        for i in ids: s.poke(RELICS + i, b'\x03')
    def relics(s, i): return bool(s.d.rd(RELICS + i, 1)[0] & 2)
    # ---- the way
    def world(s): return s.worlds[bool(s.v.stage & 0x20)]
    def grid(s, st=None):
        """the stage's own rooms on the castle's map, the room he is in as it is now in RAM"""
        st = s.v.stage if st is None else st
        if st not in s.live:
            s.live.clear(); s.R = rooms_of(s.d) if st == s.v.stage else s.S[st]; k = np.full((1024, 1024), SOLID, np.uint8)
            own = s.owner = np.full(k.shape, -1, np.int16)
            for i, (l, t, w, h, out, lay, q) in sorted(s.R.items(), key=lambda r: -r[1][2] * r[1][3]):      # two rooms can share a screen, and a script swaps them there (towers, the way to Karasuman): it is the smaller one's
                a, b = l * 16, (l + w) * 16
                if q is not None and st in s.eased and s.S[st][i][6] is not None: q = np.where(np.isin(s.S[st][i][6], (AIR, WATER)), s.S[st][i][6], q)      # shut when he last saw it, open since
                if q is not None and h == 1 and w > 1 and st in (0x06, 0x26):                       # the chapels' halls end half a screen inside a tower
                    for l2, t2, w2, h2, o2, y2, q2 in s.R.values():
                        if h2 > 3 and t2 <= t < t2 + h2: a, b = a + 8 * (l2 < l < l2 + w2), b - 8 * (l2 < l + w < l2 + w2)
                if q is not None: k[t * 16:(t + h) * 16, a:b] = q[:, a - l * 16:b - l * 16]; own[t * 16:(t + h) * 16, a:b] = i
                elif out:                                                                           # the way out of the area: a passage at the height of its door
                    k[t * 16 + 6:t * 16 + 10, l * 16:(l + w) * 16] = AIR
            s.live[st] = doors(k)
        return s.live[st]
    def shut(s, k):
        """ways out and bosses' squares are walls to the planner until they are asked for (open_)"""
        at = [(l + i, t + j) for l, t, w, h, out, lay, q in s.R.values() if out for i in range(w) for j in range(h)] + ([] if s.beaten(s.v.stage) else s.ring(s.v.stage)); o = np.zeros(k.shape, bool); me = (s.v.wx >> 8, s.v.wy >> 8)
        for x, y in at:
            if (x, y) not in s.open_ and (x, y) != me: o[y * 16:y * 16 + 16, x * 16:x * 16 + 16] = True
        return o
    def ease(s):
        """a switch has opened something elsewhere in the area: where the disc has a way, there may be one now"""
        s.eased.add(s.v.stage); s.live.clear(); s.locked.clear()
    def switch(s, x, y, flag):
        """a plate in the floor at (x, y) that opens a way: he stands on it until the flag is set"""
        if not s.go(x, y - 30, 24, True, 9000, 'the switch'): raise Stuck('no way to the switch: %s' % s.v)
        s.human(); s.walk(x); s.wait(lambda v: s.flag(flag), 600, what='the switch'); s.step(0, 120); s.log('   the switch at (%d, %d): %d' % (x, y, s.flag(flag))); s.ease()
    def ring(s, st):
        """the squares of the area's boss's arena: the whole of each room that holds one of them"""
        if st in s.RING: return list(s.RING[st])
        A = BOSS_AT.get(st, []); return [(l + i, t + j) for l, t, w, h, out, lay, q in s.R.values() if not out and any(l <= x < l + w and t <= y < t + h for x, y in A) for i in range(w) for j in range(h)] or list(A)
    WALLS = {0x02: {(x, 331) for x in range(784, 789)}}                                             # what looks open and isn't: from below one can't get in to the Librarian, and on the way down past him he starts his shop again
    RING = {0x0B: [(31, 8), (32, 8), (33, 8)]}                                                      # where the arena is only a part of a big room: the corridor behind the keep's tower, Richter's way in
    EVENT = {0x00: 26, 0x04: 1, 0x01: 2, 0x03: 3, 0x0A: 4, 0x09: 5, 0x06: 7, 0x0B: 14, 0x05: 13, 0x2A: 11, 0x2C: 8, 0x25: 12, 0x26: 15, 0x21: 16, 0x29: 18, 0x24: 19, 0x23: 21}
    def beaten(s, st): return st in s.EVENT and s.d.u32(TIMES + 4 * s.EVENT[st]) != 0
    def look(s):
        """the room he is in, read from RAM now: walls that have been broken and doors that have opened"""
        v = s.v; t = struct.unpack('<2I', s.d.rd(0x80073084, 8)); w, h = v.r - v.l + 1, v.b_ - v.t + 1
        if not (ok(t[0]) and ok(t[1])) or not 0 < w * h <= 200: return None
        n = w * h * 256; b = b''.join(s.d.rd(t[0] + o, min(4096, n * 2 - o)) for o in range(0, n * 2, 4096)); k = kinds_of(s.d, t[1])[np.frombuffer(b, '<u2') & 4095].reshape(h * 16, w * 16)
        g = s.grid(); c = slice(v.t * 16, (v.b_ + 1) * 16), slice(v.l * 16, (v.r + 1) * 16); me = next((i for i, r in s.R.items() if r[:4] == (v.l, v.t, w, h) and r[6] is not None), None)
        g[c] = k if me is None else np.where(s.owner[c] == me, k, g[c])
        a, b = max(0, v.t * 16 - 2), max(0, v.l * 16 - 2); c = slice(a, (v.b_ + 1) * 16 + 2), slice(b, (v.r + 1) * 16 + 2); g[c] = doors(g[c]); return k
    def plan(s, tx, ty, st=None, near=1, avoid=()):
        """tiles from him to (tx, ty), castle pixels: the bat's way, clear of walls where it can be. None: there is none"""
        k = s.grid(st); free = np.isin(k, (AIR, WATER, STEP, DOOR)); a = (s.v.wx >> 4, s.v.wy >> 4); z = (tx >> 4, ty >> 4)
        for x, y in (*avoid, *s.locked, *s.WALLS.get(s.v.stage, ())): free[y, x] = False
        free &= ~s.shut(k)
        return route(free, k == STEP, a, z, near, k == DOOR, k == WATER)
    def door(s, way, at, most=700):
        """on foot through the door at at (castle pixels): it opens for someone who walks up to it (a red one takes the pad away for a moment). False: it stays shut, or he has come by it"""
        st = s.v.stage; n = still = 0; through = False
        if not s.human(way): return False
        while n < most:
            v = s.v; through = through or -8 <= v.wx - at[0] <= 24 and abs(v.wy - at[1]) < 44      # he has been in it: behind some there is only air, and he falls
            if v.free and still > 30 and n % 20 < 3: s.step(way | SQ); n += 1; continue             # some give way only when struck
            if v.free:
                if v.stage != st or (v.wx > at[0] + 16 if way == RIGHT else v.wx < at[0]): return v.stage != st or through or abs(v.wy - at[1]) < 90
                if v.wy > at[1] + 90 and not through: return False
                s.step(way); still = still + 1 if s.v.wx == v.wx else 0
                if still > 300: return False
            else: s.step(0 if v.engine != 1 else way)
            n += 1
        return False
    def wet(s):
        """he stands or swims in water, where he can't turn into the bat"""
        g = s.grid(); x = s.v.wx >> 4; return bool(s.v.status & 0x20000) or any(g[min(1023, max(0, s.v.wy + o >> 4)), x] == WATER for o in (0, 12, 22))
    # ---- as a bat
    def bat(s, on=True):
        for t in range(6):
            if s.v.bat == on: s.step(0, 6); return True
            if not s.wait(lambda v: v.free, 300, what='play, to turn'): return False
            s.step(R1, 4)
            for i in range(50):
                s.step(0)
                if s.v.bat == on and i > 24: break
        return s.v.bat == on
    OWN = {0x0C: (6, 'Slogra and Gaibon'), 0x0D: (10, 'Karasuman'), 0x02: (17, 'Lesser Demon'), 0x12: (9, 'Succubus'), 0x2D: (20, 'Darkwing Bat')}
    def meet(s, least=100):
        """the area's own boss, if it is here and not beaten yet: a fight. True: there was one"""
        e = s.OWN.get(s.v.stage)
        if not e or s.busy or s.n < s.vain or s.won(e[0]) or not s.v.free: return False
        B = [t for t in s.bosses(least) if t[5] in s.BIG and abs(t[2] - s.v.wx) < 400 and abs(t[3] - s.v.wy) < 260]
        if not B: return False
        s.busy = True; s.log('   %s: %s' % (e[1], B[:3])); r = s.fight(s.LONG, lambda: s.won(e[0]), least); s.busy = False
        if not r: s.vain = s.n + 3000; return True
        s.step(0, 240); s.calm(4000); s.pick(); return True
    def fly(s, tx, ty, near=20, most=None, until=None, why=''):
        """as a bat to (tx, ty) in the castle's pixels; through doors between rooms on its way. True: there"""
        st = s.v.stage; n = idle = 0; turns = collections.Counter(); here = None; last = collections.deque(maxlen=90); again = stale = 0; best = 1 << 30; path = None; avoid = []
        if not s.wet() and not s.bat(): return False
        while True:
            v = s.v
            if until and until(v): return True
            if v.stage != st: return True
            if not v.free:
                s.step(0); idle += 1; path = None
                if idle > 9000: raise Stuck('no play on the way to (%d, %d): %s' % (tx, ty, v))
                continue
            idle = 0
            if s.n % 16 == 0 and s.meet(): path = None; continue
            if not v.bat and not s.wet() and not s.bat() and not s.wet(): return False
            v = s.v
            if (v.l, v.t) != here:
                here = (v.l, v.t); turns[here] += 1
                if turns[here] > 4: s.log('   round in circles on the way to (%d, %d) %s: %s' % (tx, ty, why, v)); return False
            if abs(v.wx - tx) <= near and abs(v.wy - ty) <= near: return True
            if path is None:
                s.look(); path = s.plan(tx, ty, avoid=avoid); room = (v.l, v.t); at = stale = 0; best = 1 << 30
                if path is None: s.log('   no way from (%d, %d) to (%d, %d) %s' % (v.wx, v.wy, tx, ty, why)); return False
            if (v.l, v.t) != room:
                path = None; continue
            c = (v.wx / 16 - .5, v.wy / 16 - .5)
            while at < len(path) - 1 and math.hypot(path[at][0] - c[0], path[at][1] - c[1]) < 1.6: at += 1
            g = s.grid(); j = next((j for j in range(at, min(at + 3, len(path))) if g[path[j][1], path[j][0]] == DOOR), None)
            if j is not None and abs(path[j][0] * 16 + 8 - v.wx) < 26:                              # no floor may be left between him and the door
                n += 200
                if not s.door(RIGHT if path[j][0] * 16 > v.wx else LEFT, (path[j][0] * 16, path[j][1] * 16 + 8)):
                    s.locked |= {(path[j][0], y) for y in range(path[j][1] - 4, path[j][1] + 5) if g[y, path[j][0]] == DOOR}; s.log('   a door that stays shut at (%d, %d) %s' % (path[j][0] * 16, path[j][1] * 16, s.v))
                path = None; continue
            q = path[min(at, len(path) - 1)]; dx, dy = q[0] * 16 + 8 - v.wx, q[1] * 16 + 8 - v.wy
            if len(path) - at < best: best = len(path) - at; stale = 0
            else: stale += 1
            if stale > (240 if v.bat else 700):                                                     # something that isn't in the tiles is in his way and moves with him: a lift
                again += 1; path = None; avoid += [(q[0] + i, q[1] + j) for i in (-1, 0, 1) for j in range(-5, 6)]
                if again > 4: s.log('   held up at %s on the way to (%d, %d) %s' % (v, tx, ty, why)); return False
                [s.step(b, 12) for b in ((LEFT, RIGHT) if again % 2 else (RIGHT, LEFT))[:1]]; continue
            b = (RIGHT if dx > 3 else LEFT if dx < -3 else 0) | (DOWN if dy > 3 else UP if dy < -3 else 0)
            if not v.bat:                                                                           # in water: on his feet, in jumps where the way goes up, striking at what stands there
                q = path[min(at + 2, len(path) - 1)]; dx = q[0] * 16 + 8 - v.wx; b = RIGHT if dx > 4 else LEFT if dx < -4 else 0
                if q[1] * 16 + 8 < v.wy - 12 or g[q[1], q[0]] != WATER: b |= X if n % 44 < 36 else 0      # above the surface he turns into the bat
                if n % 24 < 3 and s.foes(70, 50): b |= SQ
            s.step(b); n += 1; last.append((s.v.wx, s.v.wy))
            if most and n > most: return False
            if len(last) == 90 and max(p[0] for p in last) - min(p[0] for p in last) < 8 and max(p[1] for p in last) - min(p[1] for p in last) < 8:
                again += 1; last.clear(); path = None; avoid += [q]
                if not s.v.bat and s.relics(12): [s.step(b, 3) for b in (DOWN, UP, UP | X)]; s.step(UP | X, 40)      # the great jump
                for i in range(20): s.step([UP, LEFT, DOWN, RIGHT][again % 4])
                if again > 4: s.log('   stuck at %s on the way to (%d, %d) %s' % (s.v, tx, ty, why)); return False
    # ---- on foot
    def human(s, way=0):
        """himself again, whatever he has turned into (way: held meanwhile)"""
        for b, bit in ((R1, 1), (L1, 2), (R2, 4)):
            for t in range(6):
                if not s.v.status & bit: break
                s.wait(lambda v: v.free, 300, what='play, to turn back'); s.step(b | way, 4); s.step(way, 40)
        return not s.v.status & 7
    def floors(s, path):
        """for each step of a way: the row of the floor under it, where one can stand there upright, else None"""
        k = s.grid(); o = []
        for x, y in path:
            f = next((j for j in range(y, min(1023, y + 9)) if k[j, x] in (SOLID, STEP, SLOPE)), None)
            o.append(f if f is not None and f - y < 8 and all(k[f - j, x] in (AIR, WATER) for j in (1, 2, 3)) else None)
        return o
    def stretch(s, path, least=14):
        """the first part of a way that he can walk: level enough, one direction, long enough: (first, last) steps, or None"""
        fl = s.floors(path); i = 0
        while i < len(path) - least:
            if fl[i] is None: i += 1; continue
            way = 0; j = i
            while j + 1 < len(path) and fl[j + 1] is not None:
                dx = path[j + 1][0] - path[j][0]; up = fl[j] - fl[j + 1]
                if dx and way and dx != way or up > 3 or up < -7: break
                way = way or dx; j += 1
            if way and abs(path[j][0] - path[i][0]) >= least: return i, j
            i = j + 1
        return None
    def walk(s, tx, most=1500, swing=True):
        """on foot to x = tx in the castle, over steps and at whatever stands in the way. False: he can't get on"""
        st = s.v.stage; n = still = 0; x = s.v.wx; back = s.v.wy; air = 0
        if s.v.status & 7 and not s.human(): return False
        while abs(s.v.wx - tx) > 6:
            v = s.v
            if v.stage != st: return True
            if not v.free: s.step(0); n += 1; still = 0
            elif s.n % 16 == 0 and s.meet(): return False
            else:
                b = RIGHT if tx > v.wx else LEFT; n += 1
                if swing and n % 26 < 3 and s.foes(70, 40, b): b |= SQ
                if still > 6: b |= X                                                                # something he has to jump over; pressed again in the air: the second jump
                s.step(b)
                if still > 6 and still % 30 == 24: s.step(b & ~X)
            if abs(s.v.wx - x) < 1: still += 1
            else: still = 0 if abs(s.v.wx - x) > 1 or still < 3 else still - 1
            x = s.v.wx
            if still > 150 or n > most or s.v.wy > back + 176: return False
        return True
    def go(s, tx, ty, near=24, foot=True, most=6000, why=''):
        """to (tx, ty): on foot where there is a floor to walk on, else as a bat"""
        st = s.v.stage; n0 = s.n; tried = set()
        while True:
            v = s.v
            if v.stage != st or abs(v.wx - tx) <= near and abs(v.wy - ty) <= near: return True
            if s.n - n0 > most: s.log('   too long on the way to (%d, %d) %s: %s' % (tx, ty, why, v)); return False
            if not v.free: s.step(0); continue
            s.look(); path = s.plan(tx, ty)
            if path is None: s.log('   no way from (%d, %d) to (%d, %d) %s' % (v.wx, v.wy, tx, ty, why)); return False
            w = s.stretch(path) if foot else None
            if w and (path[w[0]], path[w[1]][0]) in tried: w = None
            if not w: return s.fly(tx, ty, near, most, why=why)
            a, b = path[w[0]], path[w[1]]; tried.add((a, b[0]))
            if w[0] > 3 and not s.fly(a[0] * 16 + 8, a[1] * 16 + 8, 14, most, why=why + ', to the floor'): return False
            if s.v.stage == st: s.walk(b[0] * 16 + 8)
    # ---- an area
    def places(s):
        """a place on every screen of the area's rooms: {(screen x, y): (x, y in the castle's pixels)}: where one can stand, near the screen's middle, else free air"""
        s.grid(); o = {}
        for i, (l, t, w, h, out, lay, k) in s.R.items():
            if k is None: continue
            air = np.isin(k, (AIR, WATER)) & (s.owner[t * 16:(t + h) * 16, l * 16:(l + w) * 16] == i); good = air.copy(); good[:, 1:-1] &= air[:, :-2] & air[:, 2:]; good[1:-1] &= air[:-2] & air[2:]; good[0] = good[-1] = False; good[:, 0] = good[:, -1] = False; stand = np.zeros_like(good); stand[1:-3] = good[1:-3] & np.isin(k[3:-1], (SOLID, STEP, SLOPE)); stand[1:-2] |= good[1:-2] & np.isin(k[3:], (SOLID, STEP, SLOPE))
            for sy in range(h):
                for sx in range(w):
                    c = slice(sy * 16, sy * 16 + 16), slice(sx * 16, sx * 16 + 16); m = stand[c] if stand[c].any() else good[c]
                    if not m.any() or m.sum() < 9 and (l + sx, t + sy) in o: continue
                    ys, xs = np.nonzero(m); j = int(np.argmin(np.abs(xs - 7.5) + .7 * np.abs(ys - 9))); o[l + sx, t + sy] = ((l + sx) * 256 + int(xs[j]) * 16 + 8, (t + sy) * 256 + int(ys[j]) * 16 + 8)
        return o
    def reach(s):
        """how far every tile is from him (steps), by the planner's rules: 0 where he can't get to"""
        s.look(); k = s.grid(); free = np.isin(k, (AIR, WATER, STEP, DOOR)) & ~s.shut(k)
        for x, y in (*s.locked, *s.WALLS.get(s.v.stage, ())): free[y, x] = False
        D_ = np.zeros(k.shape, np.int32); a = (s.v.wy >> 4, s.v.wx >> 4)
        c = [(abs(y - a[0]) + abs(x - a[1]), y, x) for y in range(a[0] - 4, a[0] + 5) for x in range(a[1] - 4, a[1] + 5) if 0 <= y < 1024 and 0 <= x < 1024 and free[y, x]]
        if not c: return D_
        q = collections.deque([min(c)[1:]]); D_[q[0]] = 1; step = k == STEP
        while q:
            y, x = q.popleft(); d = D_[y, x] + 1
            for j, i in ((y, x + 1), (y, x - 1), (y - 1, x), (y + 1, x)):
                if 0 <= j < 1024 and 0 <= i < 1024 and free[j, i] and not D_[j, i] and not (j > y and step[j, i] and not step[y, x]): D_[j, i] = d; q.append((j, i))
        return D_
    def pry(s):
        """into the nearest room he hasn't been in and can get a foot in: what the disc shows shut there, its scripts may open as it loads. False: there is none"""
        st = s.v.stage; D_ = s.reach(); C = []
        for i, r in s.R.items():
            l, t, w, h = r[:4]; c = slice(t * 16, (t + h) * 16), slice(l * 16, (l + w) * 16)
            if r[6] is None or (st, l, t) in s.rooms: continue
            m = np.where((s.owner[c] == i) & (D_[c] > 0), D_[c], 1 << 30); a = int(m.min())
            if a == 1 << 30: continue
            if ((m >= a + 3) & (m < 1 << 30)).any(): m = np.where(m >= a + 3, m, 1 << 30)           # a few steps inside
            j, k = np.unravel_index(int(np.argmin(m)), m.shape); C.append((a, l, t, (l * 16 + int(k)) * 16 + 8, (t * 16 + int(j)) * 16 + 8))
        if not C: return False
        a, l, t, x, y = min(C); s.fly(x, y, 6, 5000, why='the room at (%d, %d)' % (l, t)); s.rooms.add((st, l, t)); s.step(0, 20); return True
    def tour(s, foot=True, only=None, do=None, most=10**9):
        """every screen of the area, the nearest first; what lies there is picked up. do(h): asked in each new room. Returns the screens he could not get to"""
        st = s.v.stage; P_ = s.places(); left = {c for c in P_ if not only or only(*c)}; miss = set(); room = None; n0 = s.n
        while left and s.v.stage == st and s.n - n0 < most:
            left -= {c[1:] for c in s.been if c[0] == st}
            if not left: break
            if not s.v.free: s.step(0); continue
            if (s.v.l, s.v.t) != room:
                room = (s.v.l, s.v.t)
                if do: do(s)
                s.pick()
                if s.v.stage != st: break
            D_ = s.reach(); C = [(D_[P_[c][1] >> 4, P_[c][0] >> 4], c) for c in left]; C = [q for q in C if q[0]]
            if not C:
                if not only and s.pry(): continue
                miss |= left; break
            n, c = min(C)
            s.go(*P_[c], 40, foot, 5000, 'screen (%d, %d)' % c)
            if (st, *c) not in s.been and s.v.stage == st: s.fly(*P_[c], 12, 1200, why='screen (%d, %d) itself' % c)
            if (st, *c) not in s.been and s.v.stage == st: left.discard(c); miss.add(c)
        if miss: s.log('   %s: not reached %s' % (name(st), sorted(miss)))
        return miss
    def exits(s):
        """{the area behind each way out: its square}"""
        st = s.v.stage; s.grid(); o = {}
        for l, t, w, h, out, lay, q in s.R.values():
            if out:
                for s2, R2 in s.S.items():
                    if s2 not in (st, 0x41, 0x1F, 0x12) and (s2 & 0x20) == (st & 0x20) and any(not r[4] and r[0] <= l < r[0] + r[2] and r[1] <= t < r[1] + r[3] for r in R2.values()): o[s2] = (l, t)
        return o
    def leave(s, to, foot=True):
        """out of the area by the door that leads to the area to, and on until he can move there"""
        c = s.exits().get(to); st = s.v.stage
        if not c: raise Stuck('%s has no way to %s' % (name(st), name(to)))
        side = 1 if any(not r[4] and r[0] == c[0] + 1 and r[1] <= c[1] < r[1] + r[3] and r[2] * r[3] == 1 for r in s.R.values()) else -1; b = LEFT if side == 1 else RIGHT; x, y = (c[0] + side) * 256 + 128, c[1] * 256 + 132
        while not s.go(x, y, 60, foot, 9000, 'the way to ' + name(to)):
            if s.v.stage != st or not s.pry(): raise Stuck('no way to the door to %s: %s' % (name(to), s.v))
        s.human(); s.open_.add(c); n = 0
        while s.v.stage == st:
            s.step(b if s.v.free or s.v.step == 3 else 0); n += 1
            if n > 1200: raise Stuck('the door to %s stays shut: %s' % (name(to), s.v))
        s.open_.discard(c); s.wait(lambda v: v.free, 1500, what='the next area'); s.step(b, 30); s.calm(); return s.v.stage
    def arena(s, frames=None, spells=(5, 2, 3, 7), sub=None):
        """into the arena of the area's boss (a stage of its own): the talk, the fight, what he leaves behind, and out again by a door back into the area. False: he can't get to it"""
        st = s.v.stage; e = s.EVENT.get(st); s.grid(); A = s.ring(st)
        if not A or s.won(e): return False
        s.open_ |= set(A); C = []
        while not C:
            D_ = s.reach()
            for x, y in A:
                q = D_[y * 16:y * 16 + 16, x * 16:x * 16 + 16]
                if q.any(): m = np.where(q > 0, q, 1 << 30); j, i = np.unravel_index(int(np.argmin(m)), m.shape); C.append((int(m[j, i]), x, y))
            if not C and not s.pry(): break
        if not C: s.log('   no way into the arena %s' % A); s.open_ -= set(A); return False
        n, x, y = min(C); D2 = s.places().get((x, y), (x * 256 + 128, y * 256 + 128)); s.go(*D2, 24, True, 9000, 'the arena')
        if not s.wait(lambda v: v.stage != st, 600, LEFT if s.v.wx > D2[0] else RIGHT, 'the arena'): s.open_ -= set(A); return False
        r = s.battle(st, frames, spells, sub); s.open_ -= set(A); return r
    def battle(s, st, frames=None, spells=(5, 2, 3, 7), sub=None):
        """in the arena of area st's boss: the talk, the fight, and back into the area"""
        e = s.EVENT.get(st); s.wait(lambda v: v.free, 9000, what='the boss'); b = s.v.stage; s.log('   %s: %s' % (name(b), s.bosses()[:3])); s.busy = True; r = s.fight(frames or s.LONG, lambda: s.won(e), spells=spells, sub=sub); s.busy = False
        s.log('   beaten' if r else '   NOT beaten'); s.step(0, 300); s.wait(lambda v: v.free, 9000, what='the end of it')
        if s.v.stage == b: s.back(st)
        return r
    def back(s, st):
        """out of an arena into the area around it, by the nearest door that leads there"""
        b = s.v.stage; s.grid(); X_ = [r[:2] for r in s.R.values() if r[4]]; s.open_ |= set(X_)
        for i in range(30):                                                                         # the doors open a while after he has fallen
            D_ = s.reach()
            if any(D_[t * 16:t * 16 + 16, l * 16:l * 16 + 16].any() for l, t in X_): break
            s.step(0, 60)
        s.open_ -= set(X_); s.pick(); X_ = sorted((abs(l * 256 + 128 - s.v.wx) + abs(t * 256 + 128 - s.v.wy), l, t) for l, t in X_)
        for n, l, t in X_:
            s.open_.add((l, t)); s.go(l * 256 + (24 if l * 256 > s.v.wx else 232), t * 256 + 132, 20, True, 3000, 'out of the arena'); s.human() if s.v.stage == b else None; w = RIGHT if l * 256 + 128 > s.v.wx else LEFT; i = 0
            while s.v.stage == b and i < 500: s.step(w if s.v.free or s.v.step == 3 else 0); i += 1
            s.open_.discard((l, t))
            if s.v.stage != b: break
        else: raise Stuck('no way out of the arena: %s %s' % (s.v, X_))
        s.wait(lambda v: v.free, 1500, what='the area again'); s.step(w, 20); s.calm()
    # ---- what is in the room
    def things(s, first=64, last=192):
        """the living things of the room: (index, id, x, y in the castle, hit points, enemy number, step, params, flags)"""
        b = s.d.rd(PL + first * 0xBC, (last - first) * 0xBC); o = []
        for i in range(last - first):
            e = b[i * 0xBC:(i + 1) * 0xBC]; n = struct.unpack_from('<H', e, 0x26)[0]
            if n and u32(e, 0x28): o.append((first + i, n, s.v.l * 256 + s16(e, 2) + s.v.sx, s.v.t * 256 + s16(e, 6) + s.v.sy, s16(e, 0x3E), struct.unpack_from('<H', e, 0x3A)[0], struct.unpack_from('<H', e, 0x2C)[0], struct.unpack_from('<H', e, 0x30)[0], u32(e, 0x34), struct.unpack_from('<H', e, 0x3C)[0]))
        return o
    def foes(s, dx, dy, way=0):
        return [t for t in s.things() if t[5] and t[4] > 0 and t[9] & 2 and abs(t[2] - s.v.wx) < dx and abs(t[3] - s.v.wy) < dy and (not way or (t[2] > s.v.wx) == (way == RIGHT))]
    def pick(s, kinds=(0x0B, 0x0A, 0x0C), most=700):
        """whatever lies in the room that one can take, within reach"""
        got = 0; bad = set()
        for _ in range(8):
            T = [t for t in s.things() if t[1] in kinds and t[0] not in bad and t[9] and s.v.l * 256 <= t[2] <= s.v.r * 256 + 255 and s.v.t * 256 <= t[3] <= s.v.b_ * 256 + 255]
            if not T or not s.v.free: break
            t = min(T, key=lambda t: abs(t[2] - s.v.wx) + abs(t[3] - s.v.wy)); s.look(); p = s.plan(t[2], t[3])
            if p is None or abs(p[-1][0] * 16 + 8 - t[2]) > 24 or abs(p[-1][1] * 16 + 8 - t[3]) > 40 or len(p) > 90: bad.add(t[0]); continue
            r = (s.v.l, s.v.t); s.fly(t[2], t[3], 6, most, until=lambda v: not any(q[0] == t[0] and q[1] == t[1] for q in s.things()) if s.n % 5 == 0 else False, why='item'); s.step(0, 10); s.calm()
            if any(q[0] == t[0] and q[1] == t[1] for q in s.things()): bad.add(t[0])
            else: got += 1
            if (s.v.l, s.v.t) != r: break
        return got
    # ---- a spell, by its own motion (as jni/psxlink.c's sp_moves has them)
    def spell(s, i):
        f, k = (LEFT, RIGHT) if s.v.left else (RIGHT, LEFT); U, D_ = UP, DOWN
        M = {0: [(k, 3), (k | U, 3), (U, 3), (U | f, 3), (f, 3), (f | SQ, 2)], 1: [(k, 3), (f, 3), (U, 3), (D_, 3), (D_ | SQ, 2), (D_, 2)], 2: [(U, 3), (D_, 3), (D_ | f, 3), (f, 3), (f | SQ, 2)],
             3: [(U, 36), (U | f, 3), (f, 3), (D_ | f, 3), (D_, 3), (D_ | SQ, 2), (D_, 2)], 4: [(D_, 4), (D_ | f, 4), (f, 4), (f | SQ, 2)],
             5: [(k, 3), (f, 3), (D_ | f, 3), (D_, 3), (D_ | k, 3), (k, 3), (f, 3), (f | SQ, 2)], 6: [(X, 2), (X | U, 3), (X | U | k, 3), (X | k, 3), (X | D_ | k, 3), (X | D_, 3), (X | D_ | f, 3), (X | f, 3), (f, 3)],
             7: [(D_, 3), (D_ | f, 3), (f, 3), (U | f, 3), (U, 68), (D_, 3), (D_ | SQ, 2), (D_, 2)]}[i]
        for b, n in M: s.step(b, n)
        s.step(0, 4)
    # ---- a fight
    LONG = 1500                                                                                     # frames a boss gets before its strength is taken away
    BIG = set(range(1, 400))                                                                        # enemy numbers that count as bosses
    def bosses(s, least=100): return [t for t in s.things() if t[5] and least <= t[4] < 30000]                   # 32767: what can't be beaten, candles too; Galamoth has 12,000
    def fight(s, frames, beat, least=100, spells=(5, 2, 3, 7), sub=None, end=2400):
        """beat(): True once it is over. Each kind of thing that can be struck is fought for so many frames, he at it with the sword, now and then a spell; then what is left of its strength is taken away and the next blow ends it. So a boss's second form gets its own time"""
        s.human(); n0 = s.n; k = 0; s.hurt = True; since = {}
        if sub: s.poke(0x80097BFC, struct.pack('<I', sub)); s.poke(0x80097BA8, struct.pack('<I', 99))
        while not beat():
            v = s.v; n = s.n - n0
            if n > max(since.values(), default=0) + frames + end: s.hurt = False; s.log('   the fight has no end: %s %s' % (v, [t for t in s.bosses(1) if t[9]][:6])); return False
            if not v.free: s.step(0); continue
            B = [t for t in s.bosses(1) if t[4] >= least or t[1] in since]
            for t in B:
                if t[9] & 2: since.setdefault(t[1], n)
            if not B:                                                                               # nobody there yet: some come only when he is in the middle; so up and down the room
                w = (v.r - v.l + 1) * 256; aim = w // 2 if n % 1200 < 600 else w // 4 if n % 1200 < 900 else w * 3 // 4
                s.step((RIGHT if v.x < aim else LEFT) | (X if n % 50 < 12 and n % 200 > 150 else 0) if abs(v.x - aim) > 6 else 0); continue
            t = min(B, key=lambda t: (0 if t[9] & 2 else 400) + abs(t[2] - v.wx) + abs(t[3] - v.wy)); dx, dy = t[2] - v.wx, t[3] - v.wy; way = RIGHT if dx > 0 else LEFT
            for b in B:
                if b[9] & 2 and n - since[b[1]] > frames:                                           # only what can be struck now: a form still asleep never wakes once it counts as dead
                    s.poke(PL + b[0] * 0xBC + 0x3E, b'\x01\x00')
                    if n - since[b[1]] > frames + 420: s.poke(PL + b[0] * 0xBC + 0x34, struct.pack('<I', b[8] | 0x100))
            k += 1
            if k % 9 == 8 and v.may: s.spell(spells[(k // 9) % len(spells)]); s.step(0, 30)
            elif sub and k % 9 == 4: s.step(UP | SQ, 3); s.step(0, 20)
            elif abs(dx) > 60:
                for i in range(16): s.step(way | (X if dy < -50 and i > 6 or i == 15 and k % 4 == 0 else 0))
            else:
                if dy < -40: s.step(X, 14); s.step(way | X, 2)
                s.step(way, 2); s.step(way | SQ, 3); s.step(0, 16)
                if k % 5 == 0: s.step(LEFT if way == RIGHT else RIGHT, 20)
        s.hurt = False; return True


def route(free, step, a, z, near=1, door=None, water=None):
    H, W_ = free.shape; f = free.astype(np.uint8); pad = np.pad(f, 1)
    tight = sum(pad[1 + j:H + 1 + j, 1 + i:W_ + 1 + i] == 0 for i in (-1, 0, 1) for j in (-1, 0, 1)); cost = 1 + np.minimum(tight, 4) * 1.5
    if door is not None: cost = cost + door * 12.
    if water is not None: cost = cost + water * 8.                                                  # a bat can't live in it
    if not free[a[1], a[0]]:                                                                        # beside a wall his middle can be in it
        for r in range(1, 5):
            c = [(x, y) for x in range(a[0] - r, a[0] + r + 1) for y in range(a[1] - r, a[1] + r + 1) if 0 <= x < W_ and 0 <= y < H and free[y, x]]
            if c: a = min(c, key=lambda p: (p[0] - a[0]) ** 2 + (p[1] - a[1]) ** 2); break
        else: return None
    if not free[z[1], z[0]]:
        for r in range(1, 6):
            c = [(x, y) for x in range(z[0] - r, z[0] + r + 1) for y in range(z[1] - r, z[1] + r + 1) if 0 <= x < W_ and 0 <= y < H and free[y, x]]
            if c: z = min(c, key=lambda p: (p[0] - z[0]) ** 2 + (p[1] - z[1]) ** 2); break
        else: return None
    G = {a: 0.}; B = {}; Q = [(0., a)]; done = set()
    while Q:
        g, p = heapq.heappop(Q)
        if p in done: continue
        done.add(p)
        if p == z:
            o = [p]
            while p in B: p = B[p]; o.append(p)
            return o[::-1]
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            x, y = p[0] + dx, p[1] + dy
            if not (0 <= x < W_ and 0 <= y < H) or not free[y, x]: continue
            if dx and dy and not (free[p[1], x] and free[y, p[0]]): continue
            if dy > 0 and step[y, x] and not step[p[1], p[0]]: continue                             # a floor one can only come up through
            c = G[p] + cost[y, x] * (1.41 if dx and dy else 1)
            if c < G.get((x, y), 1e9): G[x, y] = c; B[x, y] = p; heapq.heappush(Q, (c + .9 * math.hypot(x - z[0], y - z[1]), (x, y)))
    return None
