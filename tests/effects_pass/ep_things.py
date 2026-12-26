"""ep_things.py ways|doors|rooms|start: does everything that comes alive in 4:3 come alive in the wide picture too?

He goes through a way out (or a door) and walks on into what is behind it, in 4:3, OPEN and FRAMED. The game makes a room's things (enemies, candles, items, what opens a wall) from the room's own list, as an edge 64 pixels outside the picture passes over them; 16:9 moves that edge out. Each thing of the list that was alive in 4:3 has to have been alive in the others, and each tile that changed in 4:3 (some things open a wall and are gone in the same tick) has to have changed there too. What comes sooner in the wide picture is no fault. Alive means for more than two looks: a thing that is made and taken away at once counts as missing if 4:3 keeps it (until 0.26 the Wargs of the first Castle Entrance at 16:9), and is left out if it does so in 4:3 too.
He is set down in each setting anew, so the room he comes from is made with its edges too. In the first frame behind the door all of the stage's edges have to be the setting's (0.27: until then the way into another area moved them too late).
rooms: every wide room from end to end and back, he held in the air. Made in a setting and flown through in it; and made in one, then changed: a room keeps the edges it was made with, so nothing may be missing there either. Things make things too (the trees in front of the first forest), and no list names those: so each kind is counted by how often one of it stands on the picture, and what hardly ever does where 4:3 has it is flown past three times more in both, or splashes and drops of blood would count.
start: a new game from the forest to past the first five Wargs, counted by kind as well. Until 0.26 the big trees and the Wargs were missing there at 16:9: HOST=host_026 has to find both.
PART=i/n a share, JOBS=n, HOST=name another core (as in ep_place.py)."""
import sys
import ep_place as E
from ep_place import *

def lists_at(d):
    """where the loaded stage keeps its rooms' lists of things: named in its header, or found (ep_place.lists)"""
    q = d.u32(0x8003C790)
    return q if ok(q) else lists(np.frombuffer(b''.join(d.rd(a, 4096) for a in range(*OV, 4096)), '<u4'))[0]
def room(d, lay):
    """the room he is in: ({slot: (index, id, x, y)}, how to read its tiles, the slots of things it lists at several places)"""
    l, t, r, b = struct.unpack('<4i', d.rd(0x800730B0, 16)); tab = d.u32(ROOMS); o = {}; n = collections.Counter()
    for i in range(128):
        q = d.rd(tab + i * 8, 8)
        if q[0] == 0x40: return {}, None, ()
        if tuple(q[:4]) == (l, t, r, b) and q[5] != 0xFF: break
    p = d.u32(lay + 4 * q[7])
    if ok(p):
        for x, y, e, slot, par in np.frombuffer(d.rd(p, 2000), '<u2').reshape(-1, 5).tolist():
            if x == 0xFFFF: break
            if x != 0xFFFE: o[64 + (slot & 0xFF)] = (slot, e, x, y); n[64 + (slot & 0xFF)] += 1
    f = d.u32(d.u32(LAYERS) + q[4] * 8); return o, (d.u32(f), (r - l + 1) * (b - t + 1) * 512) if ok(f) else None, [k for k in n if n[k] > 1 and 64 <= k < 256]
def layer(d, at): a, n = at; return b''.join(d.rd(a + o, min(4096, n - o)) for o in range(0, n, 4096))
def held(d):
    """the margin each pair of edges in the stage's code holds (sotn_ws.c, popin_set): {margin: how many}"""
    w = np.frombuffer(b''.join(d.rd(a, 4096) for a in range(0x80180000, 0x80200000, 4096)), '<u4'); op = w >> 26; v = (w & 0xFFFF).astype(np.int16).astype(int); rs = w >> 21 & 31; o = collections.Counter()
    for i in np.flatnonzero((op == 9) & (v <= -64) & (v >= -184)).tolist():
        m = -64 - int(v[i]); o[m] += any(op[k] == 9 and rs[k] == rs[i] and v[k] == 320 + m for k in range(max(0, i - 8), min(len(w), i + 9)) if k != i)
    return {m: n for m, n in o.items() if n}
def margin(tag): return max(0, MORE[tag][1] - 256) // 2
def alive(d, q=None):
    """what is alive now: (slot, id, its number in the room's list)"""
    q = q or b''.join(d.rd(ENT + a * 0xBC, 64 * 0xBC) for a in (64, 128, 192)); w = np.frombuffer(q, '<u2').reshape(192, 94)
    return [(64 + int(k), int(w[k, 0x13]), int(w[k, 0x19])) for k in np.flatnonzero(w[:, 0x13])]
def shown(q, m=0, sort=False, several=()):
    """{kind (sort: and variant): how many of it stand on the picture} in what was read of all things; m: the picture's margin. several: the slots of things the room lists on more than one of its screens (a sky, the view
    through a window: there wherever he comes in). Which of those places such a thing is made at goes by the edge, and it is drawn elsewhere, so it only has to be alive"""
    w = np.frombuffer(q, '<i2').reshape(192, 94); x, y, e = w[:, 1], w[:, 3], w[:, 0x13]; on = (x > -16 - m) & (x < 272 + m) & (y > 0) & (y < 240); on[[k - 64 for k in several]] = True; w = w[(e != 0) & on]; e = (w[:, 0x13] & 0x3FF).tolist(); return collections.Counter(zip(e, w[:, 0x18].astype(np.uint16).tolist()) if sort else e)
def after(d, b, s, was, limit, n):
    """from the first frame behind it, while the room still opens, to n frames of play: (how many frames each thing was alive, the list, the tiles, the first camera) or None"""
    seen = collections.Counter(); T = me = None; k = 0
    for i in range(limit + n + 400):
        v = frame(d, b, i); now = (v['st'], v['room'])
        if d.u32(STEP) != 3: T = None; continue                                       # an area loads: what was alive was the old one's
        if now == (s, was) or (T is not None and now != me):
            if k: break
            T = None
            if i > limit: return None
            continue
        if T is None: T, at, sev = room(d, lists_at(d)); first = layer(d, at) if at else None; me = now; sx = v['sx']; edge = held(d); seen.clear()
        seen.update(alive(d)); k += v['e'] == 1
        if k == n: break
    if not k: return None
    return dict(seen=collections.Counter({a: c for a, t in T.items() for c in [seen[a, t[1] & 0x3FF, t[0] >> 8]] if c}), T=T, sx=sx, me=me, edge=edge, first=first, tiles=layer(d, at) if at and k == n else None)
def go(j):
    s, r, x, y, b, boss, t, to, what = j; d = E.DR[0]; A = {}
    for near in (0, 24, 48) if what == 'ways' and b else (0,):
        for tag in SETS:
            A[tag] = None
            if placed(d, s, r, x + (near if b == 0x80 else -near), y, bool(boss), tag=tag):
                d.c('run %d' % (8 if b else 1)); was = look(d)['room']
                if to == 'up': u16(d, 0x800733DE, 0); d.w32(0x800973F4, 3)
                A[tag] = after(d, b, s, was, t + 1500 if what == 'ways' else 150, 220 if what == 'ways' else 150)
            if not A['4:3']: break
        if A['4:3']: return j, A
    return j, None
FLY = {'4:3': ('4:3',), 'OPEN 294': ('OPEN 294',), 'FRAMED 294': ('FRAMED 294',), 'FRAMED 342': ('FRAMED 342',),                         # the setting the room is made in, then the one at each turn: the start, the left end, the right end
       '4:3, then FRAMED 342': ('4:3', 'FRAMED 342'), '4:3, then OPEN 294': ('4:3', 'OPEN 294'), 'FRAMED 342, then 4:3': ('FRAMED 342', '4:3'), 'another at every turn': ('4:3', 'FRAMED 294', 'FRAMED 342', '4:3')}
def many(d, *L):
    """several commands of one answer each, sent together: their answers"""
    d.p.stdin.write(''.join(c + '\n' for c in L)); d.p.stdin.flush(); return [d.p.stdout.readline().strip() for c in L]
def hexed(f, *v): return struct.pack(f, *v).hex()
def fly(d, tags, wide, x, y):
    """from where he is to the left end, the right end and the left end again, 12 a tick, no walls and no floor (0x80097418) and no way out: ({thing: looks it was alive in}, the edges after it, the room's list, {kind: how many of it stood on the picture, over all looks}) or None"""
    K = collections.Counter(); wd = max(map(margin, tags)); seen = collections.Counter(); T, at, sev = room(d, lists_at(d)); me = look(d); way = [x, 8, wide - 8, 8]; t0 = t = me['t']; leg = 0; a = d.rd(0x8007308C, 8); setting(d, tags[min(1, len(tags) - 1)]); d.w32(0x80097418, 1); d.c('btn 0')
    for i in range(3000):
        w = way[leg] + (12 if way[leg + 1] > way[leg] else -12) * (t - t0)
        if (w - way[leg + 1]) * (way[leg + 1] - way[leg]) >= 0:
            leg += 1; t0 = t; w = way[leg]
            if leg == 3: break
            setting(d, tags[min(leg + 1, len(tags) - 1)])
        q = many(d, 'write 800973F0 ' + hexed('<ii', w, y), 'write 800733DA ' + hexed('<h', w - s16(a, 2)), 'write 800733DE ' + hexed('<h', y - s16(a, 6)), 'write 800733E0 ' + '00' * 8, *(SAFE if i % 6 == 0 else ()),
                 'run 1', 'read %x 4' % CLOCK, 'read 8007308C 60', *(['read %x 4' % STEP, 'read 800974A0 4'] + ['read %x %d' % (ENT + k * 0xBC, 64 * 0xBC) for k in (64, 128, 192)] if i % 3 == 0 else ()))[4 + 2 * (i % 6 == 0) + 1:]
        t = int.from_bytes(bytes.fromhex(q[0]), 'little'); a = bytes.fromhex(q[1])
        if i % 3 == 0:
            if (int.from_bytes(bytes.fromhex(q[3]), 'little'), struct.unpack_from('<4i', a, 0x24)) != (me['st'], me['room']) or q[2] != '03000000': return None
            q = b''.join(map(bytes.fromhex, q[4:])); seen.update(alive(d, q)); K.update(shown(q, wd, several=sev))
    else: return None
    return {a: c for a, th in T.items() for c in [seen[a, th[1] & 0x3FF, th[0] >> 8]] if c}, held(d), T, K
def flown(j):
    s, r, wide, x, y = j; d = E.DR[0]; A = {}; made = {}
    for tag, tags in FLY.items():
        if tags[0] not in made: f = placed(d, s, r, x, y, tag=tags[0]); made[tags[0]] = f and '/dev/shm/%s.state' % own('pb_' + tags[0][-3:].replace(':', '') + tags[0][0]); f and os.replace(f, made[tags[0]])
        if not made[tags[0]]: A[tag] = None; continue
        d.c('btn 0'); setting(d, tags[0]); d.c('loadstate ' + made[tags[0]]); d.c('run 2'); A[tag] = fly(d, tags, wide, x, y)
    return j, A
def again(j):
    """three more flights in 4:3 and in each setting where a kind hardly showed, each begun a little later: {setting: {kind: how many of it stood on the picture}}"""
    (s, r, wide, x, y), tags = j; d = E.DR[0]; S = {}
    for tag in ('4:3', *tags):
        S[tag] = collections.Counter()
        for late in (17, 40, 71):
            if placed(d, s, r, x, y, tag=FLY[tag][0]): d.c('run %d' % late); q = fly(d, FLY[tag], wide, x, y); S[tag].update(q[3] if q else {})
    return j[0], S
def flights():
    """every wide room that can be stood in, on its highest and its lowest screens"""
    for s, o in json.load(open(D + 'rooms.json')).items():
        for r, (l, t, w, h, P) in o.items():
            P = sorted((p for p in P if p[2]), key=lambda p: p[1])
            if w > 1 and P: yield from dict.fromkeys((int(s, 16), int(r), w * 256, *p[:2]) for p in (P[0], P[-1]))
def rooms_flown():
    J = shares(sorted(set(flights()))); R = [(j, A) for j, A in pool(flown, J)]; go_ = [(j, A) for j, A in R if A.get('4:3')]; bad = 0; print('rooms: %d of %d flown through in 4:3' % (len(go_), len(J)))
    few = {(j, tag): [k for k, c in A['4:3'][3].items() if c >= 12 and A[tag][3][k] < c / 4] for j, A in go_ for tag in list(FLY)[1:] if A[tag]}; few = {q: K for q, K in few.items() if K}; S = dict(pool(again, [(j, tuple(t for i, t in few if i == j)) for j in dict.fromkeys(i for i, t in few)]))
    for tag, tags in list(FLY.items())[1:]:
        L = []; other = []; n = no = 0
        for j, A in go_:
            if not A[tag]: no += 1; continue
            o, z = A['4:3'], A[tag]; stay = {k for k, c in o[0].items() if c > 2}; n += len(stay); miss = sorted(k for k in stay if z[0].get(k, 0) < 3)
            if z[1].keys() - {margin(tags[0])}: other.append((j, 'edges for %s, the room was made with %d' % (sorted(z[1]), margin(tags[0]))))
            if miss: L.append((j, 'missing: ' + ', '.join('%x at %d,%d (slot %d, %d looks, here %d)' % (o[2][k][1] & 0xFFF, *o[2][k][2:], k, o[0][k], z[0].get(k, 0)) for k in miss[:4])))
            K = [k for k in few.get((j, tag), ()) if S[j][tag][k] < S[j]['4:3'][k] / 3]
            if K and not miss: L.append((j, 'hardly ever on the picture: ' + ', '.join('kind %x (%d, here %d)' % (k, S[j]['4:3'][k], S[j][tag][k]) for k in K)))
        bad += len(L) + len(other); print('%-22s of %d things alive in 4:3 in %d of them, something is missing in %d (%d looked at again); other edges than it was made with in %d%s' % (tag, n, len(go_) - no, len(L), sum(t == tag for i, t in few), len(other), ' (%d not flown to the end)' % no if no else ''))
        for j, w in L[:12] + other[:2]: print('      %s from %d,%d: %s' % (name(*j[:2]), *j[3:], w))
    return bad
WARG = 0x4A
def begun(tag):
    """a new game: through the forest and the gate by himself, then on to the right on foot past the first five Wargs: (how many of each kind and variant stood on the picture on the way in, over all ticks; the Wargs after it; the rooms)"""
    d = E.DR[0]; setting(d, tag); d.c('loadstate %sstage/41.state' % D); d.c('run 4'); d.c('write 8003BE20 00'); assert send(d, 0x41, 18, 16, 132, False); C = collections.Counter(); n = 0; was = None; R = []; m = margin(tag)
    for i in range(3900):
        q = many(d, 'btn %x' % (0x80 * (i >= 1300)), *(SAFE if i % 6 == 0 else ()), 'run 1', 'read %x 4' % CLOCK, 'read 800730B0 16', *['read %x %d' % (ENT + k * 0xBC, 64 * 0xBC) for k in (64, 128, 192)])[2 + 2 * (i % 6 == 0):]
        if q[0] == was: continue
        was = q[0]; R += [q[1]] * (q[1] not in R); q = b''.join(map(bytes.fromhex, q[2:]))
        if i < 1300: C.update(shown(q, m, True))
        else: n += shown(q, m)[WARG]
    return tag, (C, n, len(R))
def started():
    R = dict(mp.get_context('fork').Pool(min(4, int(os.environ.get('JOBS', 6))), begin).imap(begun, SETS, 1)); o, wargs, rooms = R['4:3']; o = {k: c for k, c in o.items() if c >= 40}; bad = 0; print('start: %d rooms, in 4:3 %d kinds of things on the way in, then the Wargs for %d ticks' % (rooms, len(o), wargs))
    for tag in list(SETS)[1:]:
        C, n, r = R[tag]; L = ['kind %x/%x %d, here %d' % (*k, c, C[k]) for k, c in sorted(o.items()) if C[k] < c * .75] + ['the Wargs'] * (n < wargs * .6) + ['%d rooms' % r] * (r != rooms); bad += len(L); print('%-10s the Wargs for %d ticks%s' % (tag, n, ' | far fewer than in 4:3: ' + ', '.join(L) if L else ', and nothing fewer on the way in'))
    return bad
if __name__ == '__main__':
    what = sys.argv[1]; t0 = time.time()
    if what == 'start': bad = started(); print('start: %d wrong, %.0f s' % (bad, time.time() - t0)); sys.exit(bad > 0)
    if what == 'rooms': bad = rooms_flown(); print('rooms %s: %d wrong, %.0f s' % (os.environ.get('PART', ''), bad, time.time() - t0)); sys.exit(bad > 0)
    P = every()
    J = shares([(int(s, 16), *w, what) for s, o in json.load(open(D + 'ways.json')).items() for w in o if w[4]] + [(s, r, x, y, BTN[side], 0, 200, side, what) for s, r, side, x, y, to, at in P if to == 'exit'] if what == 'ways' else [(s, r, x, y, BTN[side], 0, 0, side, what) for s, r, side, x, y, to, at in P if to == 'room' and BTN[side]])
    R = [(j, A) for j, A in pool(go, J) if A]; bad = 0; print('%s: %d of %d walked' % (what, len(R), len(J)))
    for tag in list(SETS)[1:]:
        L = []; n = 0
        for j, A in R:
            o, z = A['4:3'], A[tag]
            if not z or z['me'] != o['me']: L.append((j, 'not the same room behind it')); continue
            if z['edge'].keys() - {margin(tag)} or o['edge'].keys() - {0}: L.append((j, 'the edges in the first frame: %s, 4:3 %s' % (z['edge'], o['edge']))); continue
            stay = {k for k, c in o['seen'].items() if c > 2}; n += len(stay); miss = sorted(k for k in stay if z['seen'][k] < 3)
            if miss: L.append((j, 'missing: ' + ', '.join('%x at %d,%d (slot %d, %d frames, here %d)' % (o['T'][k][1] & 0xFFF, *o['T'][k][2:], k, o['seen'][k], z['seen'][k]) for k in miss[:5]) + '; the camera first at %d, 4:3 %d' % (z['sx'], o['sx'])))
            elif o['tiles'] and z['tiles']:
                a, b, c = (np.frombuffer(v, '<u2') for v in (o['first'], o['tiles'], z['tiles'])); q = int(((a != b) & (c != b)).sum())
                if q: L.append((j, 'the same things, but %d tiles that changed in 4:3 did not' % q))
        bad += len(L); print('%-10s of %d things alive in 4:3 behind %d of them, something is missing or otherwise, or the edges are not its own, behind %d' % (tag, n, len(R), len(L)))
        for j, w in L[:14]: print('      %s, %s: %s' % (name(j[0], j[1]), 'boss' if j[5] else j[7], w))
    print('%s %s: %d wrong, %.0f s' % (what, os.environ.get('PART', ''), bad, time.time() - t0)); sys.exit(bad > 0)
