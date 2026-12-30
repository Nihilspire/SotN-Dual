"""A core that checks core/ws/sotn_back.c by itself. ep_backs.py reads the console's RAM once a frame is over, and that isn't quite what a list was made from: it can lie in the middle of the next frame, and some
numbers change later in the tick. So this puts a check into a COPY of sotn_back.c: as each list is drawn, all that is worked out from the game's numbers (the clouds, the caverns' wall, water, line and falls, the
nave's windows, the pines) is worked out for the game's own picture too and laid beside the pieces in that very list. ep_backs.py's rooms and scenes, its walk and its jolts are then played on that core,
and so are the recordings of the playthrough where something is worked out (../playthrough; the only way into Scylla's rooms, which are there as long as she lives).
  python3 -B ep_backs_check.py             after ../sotn_build_host.sh; three minutes
  python3 -B ep_backs_check.py arm         on the phone's recompiler, after ../build_arm.sh too, with ~/sotn-work/host_arm in place (README); about eight minutes
  BACK=file: another sotn_back.c (a fault has to show); a word more (rooms, scenes, walk, shake, play): that part alone; after play the names of recordings: only those. JOBS=n
Found by it (0.28): the caverns' water stood a step of the camera off while he ran, up to 8 columns of the strip twice as blue or not at all; every look at rest had been clean."""
import collections, glob, os, re, shutil, subprocess, sys, time
import ep_backs
HOME = os.path.expanduser('~/sotn-work'); COPY = HOME + '/bchk'; HERE = os.path.dirname(os.path.abspath(__file__)); NOTES = '/tmp/backchk_%s.txt'
KIND = ['the far wall', 'the line on the water', 'the water', 'the falls', "the nave's windows", 'the pines', 'the clouds', 'the line, by its table of the tick before']
CHECK = r'''
/* ---- the check (tests/effects_pass/ep_backs_check.py) ---- */
#include <stdio.h>
#include <unistd.h>
''' + ep_backs.SRC[ep_backs.SRC.index('/* the clouds of a layer'):] + r'''
#define CHK 512
static uint32_t chk_g[CHK][12], chk_w[CHK * 12];
static int chk_x(uint32_t v) { return (int16_t)v; }
static int chk_y(uint32_t v) { return (int16_t)(v >> 16); }
/* the game also sends pieces of no width or no height, and clouds above or below the picture, and it leaves out a window's piece that lies below it; near the room's left end its far wall begins with columns of another picture */
static int chk_some(const uint32_t *w, int words, int kind)
{
  int a, b;
  if (words == 3) return (w[2] & 0x3FF) && w[2] >> 16;
  if (kind == 0 && rs16(A_TILEMAP + 0x0A) < 96 && chk_x(w[1]) <= -14) return 0;
  a = chk_y(w[1]); b = chk_y(w[7]);
  if (kind == 6 && ((a < b ? a : b) >= 240 || (a > b ? a : b) <= 0)) return 0;
  if (kind == 4 && (a < b ? a : b) >= 240) return 0;
  return chk_x(w[1]) != chk_x(w[4]) && chk_y(w[4]) != chk_y(w[7]);
}
static int chk_gone;       /* the rows of pines that don't stand where their list says, as he was set down in the middle of the forest: nothing is worked out for those */
static uint32_t chk_still(const uint32_t *w, int j, int words) { return words == 3 ? w[j] : j == 3 || j == 6 || j == 9 ? w[j] & 0xFFFFFF : j == 8 || j == 11 ? w[j] & 0xFFFF : w[j]; }
/* the game's own pieces of a kind in the list */
static int chk_list(uint32_t ot, int kind)
{
  static const struct { int slot, cmd, words; } K[] = { { 0x18, 0x3C, 12 }, { 0x9E, 0x3F, 12 }, { 0x9D, 0x62, 3 }, { 0xC0, 0x3F, 12 }, { 0x56, 0, 12 }, { 0, 0x3C, 12 }, { 0, 0, 12 } };
  uint32_t a = ot & 0x1FFFFF, base = a, next = 0; int seq, slot = -1, n = 0, k, water = stage == 0x1B ? 0x9B : 0x9D, at = kind == 1 ? water + 1 : kind == 2 ? water : K[kind].slot;
  for (seq = 0; seq < 20000; seq++, a = next & 0x1FFFFF) {
    uint32_t tag = r32(a), off = a - base; int cmd = r8(a + 7), page = r32(a + 24) >> 16; next = tag & 0xFFFFFF;
    if (off < OT_SIZE && !(off & 3)) slot = off >> 2;
    else if ((int)(tag >> 24) == K[kind].words && n < CHK &&
             (kind < 5 ? slot == at : kind == 5 ? slot >= 0x3A && slot <= 0x3F && (page == 0x0E || page == 0x0F) && !(chk_gone >> ((0x3F - slot) >> 1) & 1) : (slot == 0x18 || slot == 0x1C) && page != 0x16) &&
             (K[kind].cmd ? cmd == K[kind].cmd : (cmd & 0xFD) == 0x3C && (kind == 6 || page == 0x0F || page == 0x2F))) {
      for (k = 0; k < K[kind].words; k++) chk_g[n][k] = r32(a + 4 + 4 * k);
      n += chk_some(chk_g[n], K[kind].words, kind);
    }
    if (next & 0x800000) break;
  }
  return n;
}
/* one line a kind and list: kind, stage, the game's clock, the camera's step x y, the screen's shake x y, the game's pieces, ours, only the game's, only ours, rows of pines left out;
 * if one is off, the first such piece: G the game's or O ours, its first corner and its last, its picture's place, palette and page */
static void check(uint32_t ot)
{
  static FILE *f; static uint8_t was[3][400]; static int step; uint8_t is[400]; char used[CHK]; int kind, i, j, q, n, k, before = 0, cv = cave[0].stage == stage ? 0 : cave[1].stage == stage ? 1 : cave[2].stage == stage ? 2 : -1;
  i = step; step = abs(went(0)) > 32 || abs(went(1)) > 32;
  if (i || step) return;             /* the test has set him down somewhere: in play the camera never goes so far in a tick, and the things of the place before are still there */
  if (!f) { char nm[64]; sprintf(nm, "/tmp/backchk_%d.txt", (int)getpid()); f = fopen(nm, "a"); }
  for (kind = 0; kind < 7; kind++) {
    int words = kind == 2 ? 3 : 12, more = 0, less = 0, own = 0; const uint32_t *odd = NULL; k = -1;
    if (kind == 1 && cv >= 0) { memcpy(is, R(cave[cv].lines), 400); if (before) memcpy(R(cave[cv].lines), was[cv], 400); }
    if (kind == 5) {
      uint32_t e = 0;
      for (chk_gone = 0; stage == 0x41 && (e = next_thing(e, 0x801BCE08u)); )
        if (r16(e + 0x30) < 3 && pine(e, 0, 9999) && !pines(e, 0, 2, chk_w, CHK * 12)) chk_gone |= 1 << r16(e + 0x30);
    }
    if (kind < 6) k = t_worked(kind, chk_w, CHK * 12);
    else for (i = 0; i < 3 && (q = t_own(i, chk_w + (k < 0 ? 0 : k), CHK * 12 - (k < 0 ? 0 : k))) >= 0; i++) k = (k < 0 ? 0 : k) + q;
    if (k < 0) continue;
    n = chk_list(ot, kind); memset(used, 0, sizeof used);
    for (q = 0; q < k; q += words) {
      const uint32_t *w = chk_w + q; int hit = 0;
      if (!chk_some(w, words, kind)) continue;
      own++;
      for (i = 0; i < n && !hit; i++) {
        if (used[i]) continue;
        for (hit = 1, j = 0; j < words && hit; j++) {
          uint32_t u = chk_still(w, j, words), v = chk_still(chk_g[i], j, words); int xy = words == 12 && (j == 1 || j == 4 || j == 7 || j == 10);
          if (kind == 4 && xy) hit = chk_x(u) == chk_x(v) && abs(chk_y(u) - chk_y(v)) <= 1;            /* the cuts' heights: to within a row */
          else if (kind == 5 && xy) hit = chk_y(u) == chk_y(v) && abs(chk_x(u) - chk_x(v)) <= 1;       /* where in its step the camera was as a tree was made, nothing says */
          else hit = u == v;
        }
        used[i] = hit;
      }
      if (!hit && !less++) odd = w;
    }
    for (i = 0; i < n; i++) if (!used[i] && kind != 4 && !more++) odd = chk_g[i];                                            /* the farther windows aren't cut: the game has more of them */
    if (kind == 1 && cv >= 0) {                                                                       /* where a fall meets the water the game sets the line's table anew, later in the tick than the line is laid */
      if (before) memcpy(R(cave[cv].lines), is, 400);
      if ((more || less) && !before) { before = 1; kind--; continue; }
      memcpy(was[cv], is, 400);
    }
    if (n || own || (kind == 5 && chk_gone)) fprintf(f, "%d %x %d %d %d %d %d %d %d %d %d %d", kind == 1 && before && !more && !less ? 7 : kind, stage, (int)r32(0x8003C998u), went(0), went(1), (int)r32(A_SHAKE), (int)r32(A_SHAKE + 4), n, own, more, less, kind == 5 ? chk_gone : 0); else continue;
    if (odd) fprintf(f, " %c%d,%d..%d,%d:%x:%x", more ? 'G' : 'O', chk_x(odd[1]), chk_y(odd[1]), words == 12 ? chk_x(odd[10]) : (int)(odd[2] & 0xFFFF), words == 12 ? chk_y(odd[10]) : (int)(odd[2] >> 16), words == 12 ? odd[2] : 0, words == 12 ? odd[5] >> 16 : 0);
    fprintf(f, "\n");
  }
  fflush(f);
}
'''
PARTS = ('rooms', 'scenes', 'walk', 'shake', 'play'); WORKED = (6, 9, 0xB, 0x1F, 0x26, 0x29, 0x2B, 0x41)      # the stages with something worked out: the jolts are played there alone
PLAYED = ('scyllas', 'caverns', 'rcaverns', 'chapel', 'antichapel', 'keep', 'entrance', 'dracula'); PLAY = os.path.expanduser(os.environ.get('PLAY', '~/sotn-work/play')) + '/'
def build(arm):
    """the copy of ~/sotn-work/b with the check in it, and its core"""
    if not os.path.isdir(HOME + '/b/work/host/obj'): sys.exit('build first: bash ../sotn_build_host.sh')
    subprocess.run(['rsync', '-a', '--delete', '--exclude', 'work', HOME + '/b/', COPY + '/'], check=True); kind = 'arm' if arm else 'host'
    if not os.path.isdir('%s/work/%s/obj' % (COPY, kind)): os.makedirs('%s/work/%s' % (COPY, kind), exist_ok=True); shutil.copytree('%s/b/work/%s/obj' % (HOME, kind), '%s/work/%s/obj' % (COPY, kind))
    s = open(os.environ.get('BACK', ep_backs.ROOT + '/core/ws/sotn_back.c'), encoding='utf-8').read(); s, n = re.subn(r'  return nadds;\n}\s*$', '  check(ot);\n  return nadds;\n}\n', s); assert n == 1
    at = s.rindex('/*', 0, s.index('int sotn_back_list(uint32_t ot, int margin, const struct sotn_back **out)')); f = COPY + '/core/ws/sotn_back.c'
    open(f, 'w', encoding='utf-8').write(s[:at] + CHECK + s[at:]); os.utime(f)
    q = subprocess.run(['nice', 'bash', '%s/tests/build_%s.sh' % (COPY, kind)], env={**os.environ, 'ROOT': COPY}, capture_output=True, text=True)
    if q.returncode or 'BUILT' not in q.stdout: sys.exit((q.stdout + q.stderr)[-3000:])
    out = HOME + ('/host_chk_arm' if arm else '/host_chk'); os.makedirs(out, exist_ok=True); shutil.copy('%s/work/%s/libpcsx_rearmed.so' % (COPY, kind), out)
    for n in ('drive', 'drive.arm') if arm else [n for n in ('drive', 'watch') if os.path.exists(HOME + '/b/work/host/' + n)]: shutil.copy((HOME + '/host_arm/' if arm else HOME + '/b/work/host/') + n, out)
    return os.path.basename(out)
def summary(F):
    T = collections.defaultdict(collections.Counter); bad = collections.defaultdict(list)
    for f in F:
        for l in open(f):
            q = l.split()
            if len(q) < 12: continue
            k, s = int(q[0]), int(q[1], 16); clock, wx, wy, sx, sy, n, own, more, less, gone = map(int, q[2:12]); t = T[k, s]; t['lists'] += 1; t['pieces'] += own; t['with the camera moving'] += bool(wx or wy); t['shaken'] += bool(sx or sy)
            if gone: t['with a row of trees not where its list says, as he was set down among them: nothing worked out for that'] += 1
            if more or less: t['OFF'] += 1; bad[k, s].append((clock, wx, wy, sx, sy, n, own, more, less, *q[12:]))
    for (k, s), t in sorted(T.items()): print('  %-24s stage %02x: %s' % (KIND[k], s, ', '.join('%d %s' % (v, w) for w, v in t.items() if v)))
    for (k, s), v in sorted(bad.items()): print('  OFF: %s, stage %02x, %d lists; clock, camera\'s step x y, shake x y, pieces of the game\'s, ours, only the game\'s, only ours, the first such piece: %s' % (KIND[k], s, len(v), v[:4]))
    return sum(t['lists'] for t in T.values()), sum(map(len, bad.values()))
if __name__ == '__main__':
    A = sys.argv[1:]; arm = 'arm' in A; host = build(arm); t0 = time.time(); wrong = 0; [os.remove(f) for f in glob.glob(NOTES % '*')]
    for part in [p for p in PARTS if p in A] or PARTS:
        steps = [n for n in PLAYED if os.path.exists(PLAY + n + '.rec') and (n in A or not set(A) & set(PLAYED))] if part == 'play' and not arm else []
        if part == 'play' and not steps: print('play: no recordings' if not arm else 'play: not on the phone\'s recompiler'); continue
        at = sorted({'%x:%d' % f[:2] for f in ep_backs.flights() if f[0] in WORKED}) if part == 'shake' else []
        q = subprocess.run([sys.executable, '-B', HERE + '/../playthrough/watch.py', 'play', *steps] if steps else [sys.executable, '-B', HERE + '/ep_backs.py', part, *at], env={**os.environ, 'HOST': host}, capture_output=True, text=True); F = glob.glob(NOTES % '*')
        said = (q.stdout.strip() or q.stderr.strip() or 'nothing').split('\n'); print('%s (%.0f s): %s ... %s' % (part, time.time() - t0, said[-1][:100], said[-1].split(': ')[-1])); n, off = summary(F); wrong += off or not n or q.returncode != 0; [print(l) for l in said[:-1] if q.returncode]; print('%s: %d lists, %s' % (part, n, '%d OFF' % off if off else 'all exact' if n else 'NOTHING CHECKED')); [os.remove(f) for f in F]
    sys.exit(bool(wrong))
