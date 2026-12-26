"""ep_report.py FOLDER [BEFORE AFTER] - the examination on paper (default now app): rooms.csv, a line a room, and sheets, each picture the game | before | after. Needs ep_run.py's all, parts and
looks and ep_film.py and ep_events.py of AFTER, ep_run.py's all of BEFORE. The sheets are game art: local only (the project's Renders folder)."""
import csv, shutil, subprocess
from ep_lib import *
import ep_var, ep_sheet
from PIL import Image, ImageDraw
def rd(f): p = D + f + '.json'; return json.load(open(p)) if os.path.exists(p) else {}
def table(out, was, now):
    A, B, P, L, F_ = rd('m_' + was), rd('m_' + now), rd('p_' + now), rd('l_' + now), rd('f_' + now); R = {}
    for n in B: R.setdefault(n[:6], []).append(n)
    films = {}
    for n, x in F_.items(): films.setdefault(n[:6], []).append(x)
    v = lambda M, ns, o, k, f: f([M[n][o][k] for n in ns if n in M and M[n].get(o)], default=float('nan')); say = lambda M, ns, o: ', '.join(WORD[k] for k, f in F.items() if any(M[n].get(o) and f(M[n][o]) for n in ns if n in M)); one = lambda x: '' if x != x else '%.1f' % x
    head = ['stage', 'room', 'area', 'pictures'] + ['%s %s' % (t, w) for t in ('before:', 'after:') for w in ('most brighter', 'most darker', 'near-white %', 'over a limit')] + ['after: light x'] + ['%s alone brighter' % e for e in ('light', 'water', 'air')] + ['shadow alone darker'] + ['after with %s: over a limit' % w for w in ('LCD', 'CRT curved', 'CRT flat')] + ['moving: blocks that jump by themselves', 'moving: flashes, % of the picture', 'the game itself, %']
    with open(out, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f); w.writerow(head)
        for r in sorted(R):
            ns = R[r]; s, q = int(r[:2], 16), int(r[3:]); m = films.get(r, []); row = ['%02X' % s, q, name(s), len(ns)]
            for M in (A, B): row += [one(v(M, ns, 'all|0', 'up', max)), one(v(M, ns, 'all|0', 'dn', min)), one(v(M, ns, 'all|0', 'white', max)), say(M, ns, 'all|0')]
            row += ['%.2f' % np.median([B[n]['all|0']['lz'] / max(1, B[n]['all|0']['la']) for n in ns if B[n].get('all|0')])] + [one(v(P, ns, o, 'up', max)) for o in ('light|0', 'water|0', 'air|0')] + [one(v(P, ns, 'shadow|0', 'dn', min))] + [say(L, ns, 'all|%d' % i) for i in (1, 2, 3)]
            row += [max(x['all|0']['own'] for x in m), '%.0f' % max(x['all|0']['big'] for x in m), '%.0f' % max(x['raw']['big'] for x in m)] if m else ['', '', '']; w.writerow(row)
    return len(R)
def looks(out, tag, names, W_=1920, H_=1080, cw=640, ch=360):
    """what the looks do on a 1080p screen, one to one: plain with the effects | LCD | CRT curved | CRT flat"""
    fxgl = os.path.expanduser('~/sotn-work/fxgl'); T_ = '/dev/shm/ep_look'; os.makedirs(T_, exist_ok=True); jobs = []
    for i, n in enumerate(names):
        open('%s/%d.fx' % (T_, i), 'wb').write(zlib.decompress(open(PIC + n + '.fxz', 'rb').read())); jobs += ['%s/%d.fx|%s/%d_%d.png|all|%d|settle=30' % (T_, i, T_, i, l, l) for l in range(4)]
    subprocess.run(['bash', fxgl + '/run.sh', str(W_), str(H_)] + jobs, check=True, stdout=subprocess.DEVNULL); I = Image.new('RGB', (4 * (cw + 4), len(names) * (ch + 15)), (18, 18, 22)); g = ImageDraw.Draw(I); x0, y0 = (W_ - cw) // 2, (H_ - ch) // 2 + 60
    for i, n in enumerate(names):
        for l in range(4): g.text((l * (cw + 4) + 2, i * (ch + 15) + 1), '%s, %s' % (name(int(n[:2], 16), int(n[3:6])), ('the effects, no look', 'LCD GRID', 'CRT CURVED', 'CRT FLAT')[l]), fill=(235, 235, 225)); I.paste(Image.open('%s/%d_%d.png' % (T_, i, l)).convert('RGB').crop((x0, y0, x0 + cw, y0 + ch)), (l * (cw + 4), i * (ch + 15) + 13))
    I.save(out); shutil.rmtree(T_)
if __name__ == '__main__':
    to = sys.argv[1]; was, now = sys.argv[2:4] if len(sys.argv) > 3 else ('now', 'app'); os.makedirs(to, exist_ok=True); print('rooms', table(to + '/rooms.csv', was, now)); M = rd('m_' + was)
    ep_sheet.sheet(to + '/1 worst rooms before, game - before - after.png', ep_sheet.pick(M, 'up', 24), [was, now], ['all|0'])
    E = {}
    for n, x in M.items():
        if n.endswith('_0') and x['stage'] in STAGES and x.get('all|0') and x['all|0']['la'] > 25: E.setdefault(x['stage'], []).append((x['all|0']['up'], n))
    ep_sheet.sheet(to + '/2 every area, game - before - after.png', [(n, name(s, int(n[3:6]))) for s in sorted(E) for u, n in [sorted(E[s])[len(E[s]) // 2]]], [was, now], ['all|0'])
    looks(to + '/3 screen looks, 1080p one to one.png', now, ['0a_008_001_0', '07_002_000_0', '02_012_001_0'])
    for i, (k, t) in enumerate(dict(boss='bosses', spell='spells', subweapon='subweapons', storm='the storm', door='from room to room', opening='the opening fight', crash="Richter's crashes", rod='the shield rod', weapon='weapons', item='items', form='wolf, bat and mist', familiar='familiars', area='while the next area loads', over='menu, map, warp, save, death', rewind='REWIND', fast='fast forward').items()):
        shutil.copy(D + 's_events_%s.png' % k, to + '/%d %s, game - after - before.png' % (i + 4, t))
