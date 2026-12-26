"""ep_events.py NAME[,NAME...] [scene ...] - what the stills and walks don't show: every boss, the opening fight (ep_open.py first), every spell, subweapon and form, Richter's crashes, the shield rod with every shield, the weapons and
things that light up, the other familiars, the storm at the entrance, going from room to room, from area to area and into a boss's arena, what opens over the game (the menu, the map, saving, a warp, his death), REWIND and fast forward. The game's own frames in a row through each copy, how much each adds and what flashes; e_NAME.json, and for each scene its brightest-changed moment, game | each copy: s_events_<scene>.png in the work folder (game art: local only).
LOOKS=1: through the LCD and both CRTs as well, no pictures (e_NAME_looks.json)."""
import multiprocessing as mp, time
from ep_lib import *
from ep_film import film, Eye, OPTS, LOOKS
import ep_open, ep_var
from PIL import Image, ImageDraw
BOSS_IN = {0x1E: (0, 400, 132), 0x1D: (0, 400, 132), 0x1C: (0, 120, 132), 0x1B: (1, 120, 132), 0x1A: (0, 120, 132), 0x19: (0, 120, 132), 0x18: (0, 240, 179), 0x16: (0, 120, 132), 0x17: (0, 120, 132), 0x3E: (0, 400, 132), 0x3D: (0, 900, 388), 0x3C: (0, 120, 132),
           0x3B: (0, 120, 132), 0x3A: (0, 120, 132), 0x39: (0, 120, 132), 0x38: (2, 128, 77), 0x37: (0, 400, 132), 0x36: (0, 400, 132)}
SPELL = ['Dark Metamorphosis', 'Summon Spirit', 'Hellfire', 'Tetra Spirit', 'Wolf Charge', 'Soul Steal', 'Wing Smash', 'Sword Brothers']; SUB = {1: 'dagger', 2: 'axe', 3: 'cross', 4: 'holy water', 6: 'bible', 7: 'rebound stone', 8: 'vibhuti', 9: 'agunea'}
FULL = 'write 80097BA0 0F270000'; MP = 'write 80097BB0 E7030000'                                    # HP kept up: 9999 of whatever it is
ROD = {5: 'Leather Shield', 6: 'Knight Shield', 7: 'Iron Shield', 8: 'AxeLord Shield', 9: 'Herald Shield', 0xA: 'Dark Shield', 0xB: 'Goddess Shield', 0xC: 'Shaman Shield', 0xD: 'Medusa Shield', 0xE: 'Skull Shield', 0xF: 'Fire Shield', 0x10: 'Alucard Shield'}
ARM = {0x11: 'Sword of Dawn', 0x53: 'Tyrfing', 0x69: 'Luminus', 0x6E: 'Mormegil', 0x6F: 'Firebrand', 0x70: 'Thunderbrand', 0x71: 'Icebrand', 0x73: 'Holy Sword', 0x74: 'Terminus Est', 0x75: 'Marsil', 0x76: 'Dark Blade', 0x77: 'Heaven Sword',
       0x78: 'Fist of Tulkas', 0x79: 'Gurthang', 0x7A: 'Mourneblade', 0x7B: 'Alucard Sword', 0x7D: 'Badelaire', 0x82: 'Holy Rod', 0x83: 'Star Flail', 0x84: 'Moon Rod', 0x85: 'Chakram', 0x8B: 'Osafune Katana', 0x8C: 'Masamune', 0x8D: 'Muramasa', 0x8F: 'Runesword', 0xA3: 'Vorpal Blade', 0xA4: 'Crissaegrim', 0xA5: 'Yasutsuna'}
USE = {0x18: 'Karma Coin', 0x19: 'Magic Missile', 0x47: 'Neutron Bomb', 0x48: 'Power of Sire', 0x49: 'Pentagram', 0x4A: 'Bat Pentagram', 0x4C: 'Cross Shuriken', 0x4D: 'Buffalo Star', 0x4E: 'Flame Star', 0x4F: 'TNT', 0x86: 'Fire Boomerang', 0x8A: 'Dynamite', 0x8E: 'Heart Refresh', 0xA1: 'Elixir', 0xA2: 'Manna Prism', 0x9A: 'Resist Thunder'}
KINDS = ('opening', 'boss', 'crash', 'spell', 'rod', 'weapon', 'item', 'subweapon', 'form', 'familiar', 'storm', 'door', 'area', 'over', 'rewind', 'fast'); FAMILIAR = ['bat', 'ghost', 'faerie', 'demon', 'sword']
def wear(d, l, r, card=0):
    """Alucard's hands filled, then the game's own menu opened and shut, which loads what they hold from the disc (g_GameEngineStep: 1 play, 2 menu). card: a familiar's (1 the bat ... 5 the sword) lit meanwhile"""
    if not card: d.w32(0x80097C00, l); d.w32(0x80097C04, r); [d.c('write %x 63' % (0x8009798A + i)) for i in (l, r) if i]
    for want in (2, 1):
        d.c('run %d' % (120 if want == 1 else 1))
        if card and want == 1: d.w32(0x8006CBC4, card); [d.c('write %x %02x' % (0x80097975 + i, 3 if i == card else 1)) for i in range(1, 6)]                      # g_Servant, g_Status.relics
        d.c('btn 8'); d.c('run 4'); d.c('btn 0')
        for _ in range(250):
            if d.u32(0x8003C9A4) == want: break
            d.c('run 4')
        else: return False
    d.c('run 30'); return not card or d.u32(0x80073064) == card                                    # g_ServantLoaded
def press(*a): return [['btn %x' % b] for b, n in a for _ in range(n)]
def quiet(J):
    """wide lit rooms to try things in: three of them, one bright, one plain, one dark"""
    return [(0x00, max((r for r in J[0x00].items() if r[1][3] == 1), key=lambda r: r[1][2])[0]), (0x07, max((r for r in J[0x07].items() if r[1][3] == 1), key=lambda r: r[1][2])[0]), (0x03, max((r for r in J[0x03].items() if r[1][3] == 1), key=lambda r: r[1][2])[0])]
def scenes(J):
    late = lambda s: [[]] * (230 if s == 3 else 0)                                                 # the Catacombs' skeleton hits him at once, out of any move or form: his turn comes when it is gone
    S = []; fight = lambda n: [['btn %x' % (0x82 if t % 40 < 3 else 0x81 if t % 90 > 82 else 0x80 if t % 160 < 80 else 0x40 if t % 40 > 2 else 0x42)] + ([FULL] if t % 6 == 0 else []) for t in range(n)]
    for s, (r, x, y) in BOSS_IN.items(): S.append(('boss ' + name(s), s, r, x, y, 150, fight(780), True))
    for s, r in quiet(J):
        p = next(q for q in J[s][r][4][len(J[s][r][4]) // 2:] + J[s][r][4] if q[2])
        turn = {4: press((0x2000, 4), (0, 50), (0x80, 8), (0, 20)), 6: press((0x800, 4), (0, 50), (1, 1), (0, 6))}                                                                        # Wolf Charge as the wolf, Wing Smash as the bat
        for i, n in enumerate(SPELL): S.append(('spell %s, %s' % (n, name(s)), s, r, p[0], p[1], 20, [['btn 0', MP, FULL]] + [[]] * 9 + late(s) + turn.get(i, []) + [[MP, 'spell %d' % i]] + [[]] * 220, False))
        for i, n in SUB.items(): S.append(('subweapon %s, %s' % (n, name(s)), s, r, p[0], p[1], 20, [['btn 0', 'write 80097BFC %02x000000' % i, 'write 80097BA8 63000000']] + [[]] * 5 + late(s) + [['btn 12']] * 3 + [['btn 0']] * 150, False))
        for n, b, m in (('bat', 0x800, press((0x90, 40), (0x40, 40), (2, 3), (0, 45), (0x200, 3), (0, 60))), ('wolf', 0x2000, press((0x80, 50), (0x40, 40), (2, 3), (0, 30), (0x81, 6), (0x80, 40))), ('mist', 0x400, press((0x90, 50), (0x40, 60), (0, 40)))):
            S.append(('form %s, %s' % (n, name(s)), s, r, p[0], p[1], 20, [['btn 0', MP, FULL]] + late(s) + press((b, 4), (0, 50)) + [m_ + [MP] for m_ in m] + press((b, 4), (0, 50)), False))
    q = quiet(J); at = lambda i: (*q[i % 3], next(o for o in J[q[i % 3][0]][q[i % 3][1]][4][len(J[q[i % 3][0]][q[i % 3][1]][4]) // 2:] + J[q[i % 3][0]][q[i % 3][1]][4] if o[2]))
    for kind, T in (('rod', ROD), ('weapon', ARM), ('item', USE)):                                 # both buttons at once, twice: the rod's spell; a weapon: two swings, then its move (a quarter circle and the button) and a jump with a swing
        for i, (k, n) in enumerate(T.items()):
            s, r, p = at(i); m = press((0x102, 4), (0, 116), (0x102, 4), (0, 200)) if kind == 'rod' else press((2, 3), (0, 180), (2, 3), (0, 60)) if kind == 'item' else press((2, 3), (0, 25), (2, 3), (0, 30), (0x20, 3), (0xA0, 3), (0x80, 3), (0x82, 3), (0, 90), (1, 12), (2, 3), (0, 40))
            S.append(('%s %s, %s' % (kind, n, name(s)), s, r, p[0], p[1], 20, [['btn 0', MP, FULL]] + late(s) + m, False, dict(wear=(4, k) if kind == 'rod' else (k, 0))))
    if os.path.exists(D + 'open_form2.state'):
        rich = lambda n: [['btn %x' % (0x42 if t % 80 < 3 else 0x82 if t % 40 < 3 else 0x200 if t % 220 > 214 else 0x40 if t % 160 < 80 else 0x80)] + ([FULL, 'write 80097BA8 63000000'] if t % 6 == 0 else []) for t in range(n)]
        for n, f, gone in (("Dracula", 'open_fight', None), ("Dracula changes", 'open_fight', 80), ("Dracula's second form", 'open_form2', None), ("his end", 'open_form2', 85)): S.append(('opening ' + n, 0x1F, 0, 0, 0, 0, rich(800), False, dict(state=D + f + '.state', gone=gone)))
        for i, n in {0: 'whip', **SUB, 5: 'stopwatch'}.items(): S.append(('crash %s, the opening' % n, 0x1F, 0, 632, 180, 20, [['btn 0', FULL, 'write 80097BFC %02x000000' % i, 'write 80097BA8 63000000']] + [[]] * 5 + press((0x200, 3), (0, 260)), False))
    fam = [['btn %x' % (0x80 if t % 200 < 100 else 0x40)] + ([FULL] if t % 6 == 0 else []) for t in range(500)]
    for i, n in enumerate(FAMILIAR, 1):                                                            # it fights by itself: beside Galamoth, who lasts, and in a wide room
        S.append(('familiar %s, Galamoth' % n, 0x36, *BOSS_IN[0x36], 60, fam, True, dict(wear=(0, 0, i)))); s, r, p = at(i); S.append(('familiar %s, %s' % (n, name(s)), s, r, p[0], p[1], 20, fam, False, dict(wear=(0, 0, i))))
    for i in range(3):
        s, r, p = at(i)
        for n, b, w in (('menu', 8, 150), ('map', 4, 90)): S.append(('over %s, %s' % (n, name(s)), s, r, p[0], p[1], 20, late(s) + press((0, 30), (b, 4), (0, w), (b, 4), (0, 120)), False))
    for s in (0x0E, 0x2E): S.append(('over warp, %s' % name(s), s, 0, 128, J[s][0][4][0][1], 20, press((0, 30), (0x10, 6), (0, 400)), False))
    S.append(('over save, Black Marble Gallery', 0x20, 31, 128, J[0x20][31][4][0][1], 20, press((0, 40), (0x10, 8), (0, 100), (1, 4), (0, 520)), False))                      # come in afresh: after a load the crystal isn't there
    s, r, p = at(2); S.append(('over his death, %s' % name(s), s, r, p[0], p[1], 20, [['btn 0', 'write 80097BA0 01000000']] + [[]] * 400, False))
    X = json.load(open(D + 'ways.json')) if os.path.exists(D + 'ways.json') else {}
    for s, o in X.items():                                                                         # out of each area, and every way into a boss's arena: the game stands still for about two seconds there
        for k, x, y, b, boss, t, to in o[:1] + [w for w in o[1:] if w[4]]:
            S.append(('area %s to %s' % (name(int(s, 16), k), name(to)), int(s, 16), k, x, y, 20, [['btn %x' % b] + ([FULL] if i % 6 == 0 else []) for i in range(t + 260)], False, dict(boss=bool(boss), at=t + 40)))
    walk = press((0, 10), (0x80, 24), (0x82, 3), (0x80, 24), (0, 10), (1, 6), (0x42, 3), (0x40, 40), (0x42, 3), (0, 20)); back = lambda n: [['btn 0', 'rwhold 1']] + [[]] * (n - 1) + [['rwhold 0']] + [[]] * 30 + [['rewind 0 2 64']]
    for i in range(3):                                                                             # REWIND held: what he just did, backwards and twice as fast; and three frames for each picture
        s, r, p = at(i); S.append(('rewind %s' % name(s, r), s, r, p[0], p[1], 20, late(s) + [['rewind 1 2 64']] + walk + back(68), False)); S.append(('fast forward %s' % name(s, r), s, r, p[0], p[1], 20, late(s) + [m + ['run 2'] for m in walk + walk], False))
    for s, o in list(X.items())[::7]:                                                              # and back out of the next area, over its loading
        k, x, y, b, boss, t, to = o[0]; S.append(('rewind %s to %s' % (name(int(s, 16), k), name(to)), int(s, 16), k, x, y, 20, [['rewind 1 2 64']] + [['btn %x' % b] + ([FULL] if i % 6 == 0 else []) for i in range(t + 240)] + back((t + 240) // 2 - 6), False, dict(boss=bool(boss))))
    for s, rs in ((0x41, None), (0x07, None), (0x27, None)):                                       # the storm: every wide room of the entrance, long enough for a strike
        for r in sorted(J.get(s, {}), key=lambda r: -J[s][r][2])[:5]:
            p = next((q for q in J[s][r][4] if q[2]), None)
            if p: S.append(('storm %s' % name(s, r), s, r, p[0], p[1], 20, [['btn 0']] + [[FULL] if t % 20 == 0 else [] for t in range(500)], False))
    n = 0
    for s, R in J.items():                                                                         # through a door: a room whose left neighbour starts level with it
        for r, q in R.items():
            p = q[4][0] if q[4] else None; other = [k for k, v in R.items() if k != r and v[0] + v[2] == q[0] and v[1] <= q[1] < v[1] + v[3]]
            if p and p[2] and p[1] < 256 and other and (r + s) % 5 == 0 and n < 40: n += 1; S.append(('door %s' % name(s, r), s, r, 28, p[1], 16, [['btn 40']] * 110, False)); break
    return S
def start(os_, tags):
    global DRS, FXS; FXS = [Fx(o) for o in os_]; DRS = []
    for i, t in enumerate(tags):
        sotn_warp.B = HOST[core(t)[0]]; d = Drive('ev%d_%d' % (os.getpid(), i)); DRS.append(d); [d.c(c) for c in ('framed 1', 'borders 1', 'fx 1', 'wide 294 1')]
def one(j):
    n, s, r, x, y, wait, moves, alive, more = (*j, {})[:9]; out = {}; best = None
    for v, fx in enumerate(FXS):
        DR = DRS[v]; DR.c('btn 0'); DR.c('loadstate ' + (more.get('state') or ('%sstage/%02x.state' % (D, s) if not alive else W + '/states/1782_f4760.state'))); DR.c('run 2')
        if 'state' not in more and not send(DR, s, r, x, y, alive, alive or more.get('boss')) or DR.u32(0x800974A0) != s: return n, None, None
        if 'wear' in more and not wear(DR, *more['wear']): return n, None, None
        if more.get('gone'): ep_open.dead(DR, more['gone'])
        DR.c('run %d' % wait); e = Eye(); at = []; keep = {}
        for t, (h, P) in enumerate(film(DR, fx, moves, OPTS, 12)):
            e.add(h, P); k = kinds(P[0]) < 6; d = np.abs(lum(P[1].astype(float)) - lum(P[0][..., :3].astype(float))) * k; c = cut(d).mean((1, 3)).max()
            if more.get('at'): c = float(t == more['at'])                                         # the picture kept: as it loads, not the brightest
            if best is None or v == 0 and c > best[0]: best = (c, t, [P[0][..., :3].copy()], h)
            if v == 0 and best[1] == t: keep = {0: P[1].copy()}
            if v > 0 and best[1] == t: keep = {0: P[1].copy()}
        best[2].append(keep.get(0, P[1].copy())); out[v] = e.told(OPTS); out[v]['cast'] = int(DR.c('spellstate')) & 0xFF if n.startswith('spell') else 1
    return n, out, (best[1], best[2])
if __name__ == '__main__':
    tags = sys.argv[1].split(','); J = {int(s, 16): {int(i): r for i, r in R.items()} for s, R in json.load(open(D + 'rooms.json')).items()}; S = [x for x in scenes(J) if not sys.argv[2:] or any(x[0].startswith(a + ' ') if a in KINDS else a in x[0] for a in sys.argv[2:])]; t0 = time.time()
    os_ = [build('ev_' + t, ep_var.V.get(t, []), ep_var.src(t)) for t in tags]; M = [{} for _ in tags]; P = {}
    with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 6)), start, (os_, tags)) as p:
        for n, out, pic in p.imap_unordered(one, S, 1):
            if out is None: print('not reached:', n, flush=True); continue
            for v, x in out.items(): M[v][n] = x
            P[n] = pic
    for v, t in enumerate(tags): json.dump(M[v], open(D + 'e_%s%s.json' % (t, '_looks' * LOOKS), 'w'), default=num)
    print('scenes', len(P), '%.0f s' % (time.time() - t0), '| spells not cast:', [n for n, x in M[0].items() if x['cast'] != 1] or 'none')
    for v, t in enumerate(tags):                                                                   # what each option comes to over all the scenes, against the game's own picture
        for o in OPTS[1:]:
            x = [(n, r['raw'], r[o]) for n, r in M[v].items()]; top = lambda f: '%.1f (%s)' % max((f(a, b), n) for n, a, b in x)
            print('%-5s %-6s over 60 brighter in %d scenes, most %s | darker at most %s | steps of its own over 3 blocks in %d, most %s | flashing area over the game\'s at most %s | whole-picture steps over the game\'s at most %s | change between frames x%.2f | a still wall goes up and down within half a second by over 30 in %d, most %s' % (
                t, o, sum(b['over'] > 0 for n, a, b in x), top(lambda a, b: b['up']), top(lambda a, b: -b['dn']), sum(b['own'] > 3 for n, a, b in x), top(lambda a, b: b['own']), top(lambda a, b: b['big'] - a['big']), top(lambda a, b: b['jump'] - a['jump']), sum(b['stir'] for n, a, b in x) / max(1e-9, sum(a['stir'] for n, a, b in x)), sum(b['pulse'] > 30 for n, a, b in x), top(lambda a, b: b['pulse'])))
        K = [(r['raw']['stale'], n) for n, r in M[v].items() if r['raw']['kept']]
        if K: print('%-5s the last lit picture kept while the game loads: in %d scenes, the game\'s own moved by at most %.1f in a block under it (%s)' % (t, len(K), *max(K)))
    if LOOKS: sys.exit()
    for n in sorted(P): print('%-44s' % n[:44], '| game: jump %3.0f flash %2.0f%% |' % (M[0][n]['raw']['jump'], M[0][n]['raw']['big']), ' | '.join('%s: up %3.0f (over 60: %3d frames) down %4.0f own steps %2d jump %3.0f flash %2.0f%% stir x%.2f' % (t, x['up'], x['over'], x['dn'], x['own'], x['jump'], x['big'], x['stir'] / max(1e-9, M[0][n]['raw']['stir'])) for t, x in ((t, M[v][n]['all|0']) for v, t in enumerate(tags))))
    for kind in KINDS:
        ns = [n for n in sorted(P) if n.startswith(kind)]
        if not ns: continue
        k = 1 + len(tags); cols = 2 if k == 3 else 3; cw = 294 * k + 8; I = Image.new('RGB', (cols * cw, (len(ns) + cols - 1) // cols * 222), (18, 18, 22)); g = ImageDraw.Draw(I)
        for q, n in enumerate(ns):
            x, y = q % cols * cw, q // cols * 222; g.text((x + 2, y + 1), '%s (frame %d)' % (n, P[n][0]), fill=(235, 235, 225)); [I.paste(Image.fromarray(a), (x + v * 294, y + 13)) for v, a in enumerate(P[n][1])]
        I.save(D + 's_events_%s.png' % kind)
