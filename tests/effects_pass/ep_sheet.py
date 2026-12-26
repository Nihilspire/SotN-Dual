"""ep_sheet.py OUT.png METRIC N COPY[,COPY...] [OPTIONS[,OPTIONS...]] - the N worst rooms for a measure of m_<first copy>.json (up dn wash white lost much glare dark; or 'every K', each Kth room; or @name+name, these pictures), one picture a room:
the game | each copy with each set of options (all|0; all|1 with the LCD grid; shadow|0 ...). SKIP=n STAGE=hex. Game art: local only."""
import multiprocessing as mp
from ep_lib import *
import ep_var
from PIL import Image, ImageDraw
FX = {}
def draw(j):
    n, tags, opts = j; out = []
    for t in tags:
        f = D + core(t)[1] + '/%s.fxz' % n
        if t not in FX: FX[t] = Fx(D + 'b_sheet_' + t)
        for h, P in FX[t].draw([f], ['raw'] + opts, 12):
            if not out: out.append(P[0][..., :3])
            out += P[1:]
    return out
def sheet(out, picks, tags, opts, cols=None, scale=1, jobs=6):
    for t in tags: build('sheet_' + t, ep_var.V.get(t, []), ep_var.src(t))
    with mp.get_context('fork').Pool(min(jobs, max(1, len(picks) // 2))) as p: R = p.map(draw, [(n, tags, opts) for n, _ in picks], 1)
    k = 1 + len(tags) * len(opts); cols = cols or max(1, 6 // k); w, h = 294 * scale, 207 * scale; cw = w * k + 8; I = Image.new('RGB', (cols * cw, (len(picks) + cols - 1) // cols * (h + 15)), (18, 18, 22)); g = ImageDraw.Draw(I)
    for i, ((n, txt), P) in enumerate(zip(picks, R)):
        x, y = i % cols * cw, i // cols * (h + 15); g.text((x + 2, y + 1), txt, fill=(235, 235, 225)); [I.paste(Image.fromarray(np.ascontiguousarray(a)).resize((w, h), 0), (x + q * w, y + 13)) for q, a in enumerate(P)]
    I.save(out)
def pick(M, metric, N, skip=0, o='all|0'):
    if metric.startswith('@'): return [(n, n + ' ' + name(int(n[:2], 16), int(n[3:6]))) for n in metric[1:].split('+')]
    if metric.startswith('every'):
        R = {}
        for n, x in M.items(): R.setdefault((x['stage'], x['room']), (n, name(x['stage'], x['room'])))
        return [R[k] for k in sorted(R)][skip::int(metric[5:] or 1)][:N]
    val = (lambda x: x[o]['lz'] / max(1, x[o]['la'])) if metric == 'dark' else (lambda x: x[o][metric]); s = -1 if metric in ('dn', 'dark') else 1; out = []; seen = set()
    for n, x in sorted((t for t in M.items() if t[1].get(o)), key=lambda t: -s * val(t[1])):
        k = (x['stage'], x['room']); sig = (x['stage'], round(x[o]['la']), round(x[o]['lz']))
        if k in seen or sig in seen: continue
        seen |= {k, sig}; out.append((n, '%s %s %.1f light x%.2f' % (name(*k), metric, val(x), x[o]['lz'] / max(1, x[o]['la']))))
    return out[skip:skip + N]
if __name__ == '__main__':
    out, metric, N, tags = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4].split(','); opts = sys.argv[5].split(',') if len(sys.argv) > 5 else ['all|0']; M = json.load(open(D + 'm_%s.json' % tags[0])); s = os.environ.get('STAGE')
    if s: M = {n: x for n, x in M.items() if x['stage'] == int(s, 16)}
    P = pick(M, metric, N, int(os.environ.get('SKIP', 0))); sheet(out if '/' in out else D + out, P, tags, opts, scale=int(os.environ.get('SCALE', 1))); print(len(P), 'rooms')
