#!/usr/bin/env python3
"""The letters that the game takes from the BIOS (0.38): as wide as a PlayStation's, and every text whole in its place (game data: local only).

  sotn_letters_test.py CARD.srm STATE [OUTDIR] [PART ...]        CARD and STATE: in play at a save point, a state from before 0.38 (1782.srm 1782_f4760.state)

Without a BIOS file the core's own BIOS runs. Its letters were wider than a PlayStation's, and the game cuts every text to the length
that it has with those: the save point's "Yes" lost its right side, and the end of "Magically sealed." ran over into the start of its own strip and wiped the M out.
core/ws/bios_letters.h has letters of the right width. The parts, side by side, half a minute together:
  widths  every letter in the running core's BIOS, taken the game's own way: the columns it fills in a text are a PlayStation's
  texts   every text on the disc that is written with them: each of its signs is one of those letters; the ones with a fixed room fit in it
  states  the letters are in the BIOS from power on, after a state that was made with the old ones, and after REWIND; nothing else in there is changed. With a BIOS file its letters stay
  save    the save question, in 4:3 and wide: each letter of its words is in the picture, whole
  doors   the same for three magically sealed doors
OUTDIR gets a picture of each scene. Env: HOST=folder in ~/sotn-work (another core), WIDE."""
import concurrent.futures as cf, multiprocessing, os, re, shutil, struct, subprocess, sys, zlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [HERE, os.path.dirname(HERE) + '/effects_pass']; sys.dont_write_bytecode = True
W = os.path.expanduser('~/sotn-work'); B = W + '/' + os.environ.get('HOST', 'b/work/host'); WIDE = int(os.environ.get('WIDE', '294')); CARD = PLAY = OUT = None
UP, LEFT, RIGHT = 0x10, 0x40, 0x80; POINT = 0x801379BC; JEWEL = 0x80097974; FONT = 0x66000; SPACE = 0x8140
# the columns that each letter takes in a text on a PlayStation, its gap to the next one included
WIDTHS = ('A12 B10 C12 D10 E8 F8 G12 H8 I4 J8 K8 L8 M12 N8 O12 P8 Q12 R10 S10 T12 U8 V12 W12 X10 Y8 Z8 a8 b8 c8 d8 e8 f8 g8 h8 i4 j6 k8 l4 m12 n8 o8 p8 q8 r6 s8 t8 u8 v8 w12 x8 y8 z8 '
          '０8 １6 ２8 ３10 ４10 ５8 ６8 ７8 ８10 ９8 ，4 ．4 ：4 ；4 ？8 ！4 ／12 …12 ‘4 ’4 “6 ”6 （6 ）6 ［6 ］6 ＋12 −12 ＝12 ％12 ＆12')
WIDTHS = {re.match(r'(.)(\d+)', x).group(1): int(x[1:]) for x in WIDTHS.split()}


# ---------------------------------------------------------------- the game's way from the BIOS to a text (sotn-decomp: dra/66590.c func_80106A28, dra/menu.c func_800F99B8, st/blit_char.h)
FROM = [(0x8140, 0x0000), (0x8180, 0x0762), (0x81AD, 0x0CC6), (0x81B8, 0x0CA8), (0x81C0, 0x0F00), (0x81C8, 0x0D98), (0x81CF, 0x10C2), (0x81DA, 0x0E6A), (0x81E9, 0x13CE), (0x81F0, 0x102C), (0x81F8, 0x1590), (0x81FC, 0x111C),
        (0x81FD, 0x1626), (0x824F, 0x113A), (0x8259, 0x20EE), (0x8260, 0x1266), (0x827A, 0x24CC), (0x8281, 0x1572), (0x829B, 0x28AA)]
def at(c): f, o = [e for e in FROM if e[0] <= c][-1]; return o + 30 * (c - f)          # where the BIOS call finds a letter, from FONT on
def code(ch): return ord(ch) + 0x821F if 'A' <= ch <= 'Z' else ord(ch) + 0x8220 if 'a' <= ch <= 'z' else SPACE if ch == ' ' else int.from_bytes(ch.encode('shift_jis'), 'big')
def cell(font, c, kind):
    """16 x 15 dots made 12 x 16 of 0 to 8: four of a row become three. kind 1 (message boxes, names, the shop) also makes two rows less of it; 0 is the START menu and the card's questions, 3 the file menu"""
    b = np.unpackbits(np.frombuffer(font, np.uint8, 30, at(c))).reshape(15, 4, 4).astype(int); q = np.stack([b[..., 0] * 3 + b[..., 1], b[..., 1] * 2 + b[..., 2] * 2, b[..., 2] + b[..., 3] * 3], -1).reshape(15, 12); o = np.zeros((16, 12), int)
    if kind != 1: o[:15] = q * 4
    else:
        q = np.vstack([q, np.zeros((1, 12), int)])
        for i in range(2):
            for k in range(7, 0, -1): o[i * 7 + 7 - k] = (q[i * 8 + 7 - k] * k + q[i * 8 + 8 - k] * (8 - k)) // 2
    return (o + 1) // 2
def lay(font, text, kind=0, stride=288):
    """a text in its strip as the game lays it out: [(its letter, its own dots in the strip)], the strip, and how far its dots would reach. A letter past the strip's end goes on at the start of the next row"""
    strip = np.zeros(stride * 40, int); x = far = 0; parts = []
    for ch in text:
        c = code(ch); g = cell(font, c, kind)
        if c == SPACE: x += 6; continue
        while g.any() and not g[:, :2].any(): g = np.hstack([g[:, 2:], np.zeros((16, 2), int)])           # two columns at a time
        n = int(np.nonzero(g.any(0))[0].max(initial=0)); far = max(far, x + n + 1); own = [x + r * stride + i for r in range(16) for i in range(12) if g[r, i] >= 5]
        for r in range(16): strip[x + r * stride:x + r * stride + 12] = g[r]
        parts.append((ch, own)); x += min(n // 2 + n % 2 + 1, 6) * 2
    return parts, strip, far, x


def sheet():
    """core/ws/bios_letters.h: {a letter's code: its 30 bytes}"""
    t = open(ROOT + '/core/ws/bios_letters.h').read(); codes = [int(x, 16) for x in re.search(r'letter_code\[LETTERS\] = \{(.*?)\};', t, re.S).group(1).replace(',', ' ').split()]; rows = re.findall(r'^    "([.# ]+)"', t, re.M)
    return {c: b''.join(int(rows[i // 6 * 15 + r].split(' ')[i % 6].replace('#', '1').replace('.', '0'), 2).to_bytes(2, 'big') for r in range(15)) for i, c in enumerate(codes)}


class Disc:
    """the files of the disc's first track"""
    def __init__(s):
        d = W + '/disc/'; s.f = open([d + n for n in sorted(os.listdir(d)) if 'Track 1' in n and n.endswith('.bin')][0], 'rb'); s.files = {}; r = s.get(16, 2048)[156:]; s.walk(*struct.unpack('<I4xI', r[2:14]), '')
    def get(s, lba, n):
        o = b''
        for i in range((n + 2047) // 2048): s.f.seek((lba + i) * 2352 + 24); o += s.f.read(2048)
        return o[:n]
    def walk(s, lba, n, path):
        d = s.get(lba, n); p = 0
        while p < len(d):
            if not d[p]: p = (p // 2048 + 1) * 2048; continue
            e = d[p:p + d[p]]; p += d[p]; l, z = struct.unpack('<I4xI', e[2:14]); name = e[33:33 + e[32]].decode('latin-1').split(';')[0]
            if name in '\0\1': continue
            s.walk(l, z, path + name + '/') if e[25] & 2 else s.files.__setitem__(path + name, (l, z))


class Game:
    """a core in the test player"""
    def __init__(s, tag, card=None, state=None, bios=None):
        s.dir = '%s/run/letters_%s_%d' % (W, tag, os.getpid()); os.makedirs(s.dir + '/sys', exist_ok=True)
        if bios: open(s.dir + '/sys/scph5501.bin', 'wb').write(bios)
        s.p = subprocess.Popen(['./drive'], cwd=B, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1); s.c('init %s/sys %s' % (s.dir, s.dir))
        for k, v in [('bios', 'auto'), ('frameskip_type', 'disabled'), ('memcard1', 'libretro'), ('memcard2', 'disabled'), ('show_bios_bootlogo', 'disabled'), ('gpu_thread_rendering', 'disabled')]: s.c('var pcsx_rearmed_%s %s' % (k, v))
        if card: shutil.copy(card, s.dir + '/card.srm')                              # a copy: play may save
        s.c('load %s/disc/sotn.cue %s/card.srm 0' % (W, s.dir))
        if state: assert s.c('loadstate ' + state) == '1', state
    def c(s, q): s.p.stdin.write(q + '\n'); s.p.stdin.flush(); return s.p.stdout.readline().strip()
    def rd(s, a, n): return bytes.fromhex(s.c('read %x %d' % (a, n)))
    def u32(s, a): return struct.unpack('<I', s.rd(a, 4))[0]
    def w32(s, a, v): s.c('write %x %s' % (a, struct.pack('<I', v & 0xFFFFFFFF).hex()))
    def go(s, n=1, btn=0): s.c('btn %x' % btn); s.c('run %d' % n)
    def rom(s): f = s.dir + '/now.state'; s.c('statebytes ' + f); return held(open(f, 'rb').read())[1]
    def light(s):
        """the picture, how bright each dot is"""
        f = s.dir + '/now.ppm'; s.c('shot ' + f); b = open(f, 'rb').read(); i = b.index(b'\n'); w, h = map(int, b[2:i].split()[:2]); s.pic = np.frombuffer(b, np.uint8, w * h * 3, i + 1).reshape(h, w, 3); return s.pic.astype(float).sum(-1)
    def end(s): s.c('quit'); s.p.wait(20); shutil.rmtree(s.dir, True)
def held(state): m = 32 + 4 + 1 + 128 * 96 * 3; assert state[:9] == b'STv4 PCSX'; return state[m:m + 0x200000], state[m + 0x200000:m + 0x280000]          # its memory, its BIOS


class Part:
    def __init__(s, name): s.name, s.bad, s.said = name, [], []
    def ok(s, good, what):
        if not good and len(s.bad) < 40: s.bad.append(what)
        return good
    def keep(s, name, g):
        if OUT: from PIL import Image; Image.fromarray(g.pic).save('%s/%s_%s.png' % (OUT, s.name, name))


# ---------------------------------------------------------------- the parts
def fonts(tag):
    g = Game(tag); g.go(2); f = g.rom()[FONT:]; g.end(); return f


def widths(t):
    f = fonts('widths'); n = 0
    for ch, want in WIDTHS.items():
        for kind in (0, 1, 3): x = lay(f, ch, kind)[3]; n += t.ok(x == want, '%s takes %d columns, not %d (kind %d)' % (ch, x, want, kind))
    t.said.append('%d letters' % (n // 3))


def texts(t):
    f = fonts('texts'); d = Disc(); drawn = {code(ch) for ch in WIDTHS} | {SPACE}; n = 0; boxes = set()
    # what the game's texts look like: letters and spaces as they are, everything else two bytes, 0 at the end. Code and pictures look like that by chance here and there: a text has a word of three letters, and no sign of a kind that no text has
    word = re.compile(rb'(?:[A-Za-z ]|[\x81\x82][\x40-\xFC]){4,}\0'); box = re.compile(rb'([\x40-\xF0])([\x0E\x10\x1C\x1E\x20\x24])((?:[A-Za-z ]|\x81[\x43-\x7C]|\x82[\x4F-\x58]|\x01){8,})\0')
    for name, (lba, size) in d.files.items():
        if size >= 2 << 20 or name.endswith(('.STR', '.XA')) or '/F_' in name: continue
        b = d.get(lba, size)
        for m in word.finditer(b):
            s = m.group()[:-1]; two = {int.from_bytes(x, 'big') for x in re.findall(rb'[\x81\x82].', s, re.S)}
            if two and re.search(rb'[a-z]{3}', s) and name.split('/')[-1] in ('DRA.BIN', 'LIB.BIN', 'SEL.BIN', 'ARE.BIN', 'DAI.BIN', 'NZ0.BIN', 'NO0.BIN', 'NO2.BIN', 'NO4.BIN'):
                n += 1; t.ok(two <= drawn, '%s: %s has signs that are not drawn: %s' % (name, s.decode('shift_jis', 'replace'), ' '.join('%04X' % x for x in two - drawn)))
        if name.startswith('ST/') and 'LIB' not in name and 'SEL' not in name:                                                      # a message box: its two sizes, then its one or two lines
            for m in box.finditer(b):
                if b' ' in m.group(3) and m.group(3).endswith(b'\x81\x44'): boxes.add((m.group(1)[0], m.group(3)))
    fixed = [(l.decode('shift_jis'), room, 1) for room, s in sorted(boxes) for l in s.split(b'\1')]
    t.ok(len(boxes) >= 4, 'message boxes found: %d' % len(boxes))
    fixed += [(s, room, 0) for s, room in (('Yes ', 24), ('  No  ', 36), ('   Wish to save？', 144), (' Overwrite data？', 144), ('  Select the slot．', 144), (' Slot １', 64), (' Slot ２', 64), ('is Defective．', 96), ('overwrite file．', 112))]      # dra/62DEC.c
    fixed += [(s, 288, 0) for s in ('Select front／back of reversible cloak', 'Assign the function to each button．')] + [('Nose−devil Card', 120, 0)]          # the longest of the START menu's lines and of its relics
    for s, room, kind in fixed:
        x = lay(f, s, kind)[2]; t.ok(x <= room, '"%s" is %d dots long, its place %d' % (s.strip(), x, room))
        if kind == 1:                                                                                        # the strip of a message box is no wider than its text's room: a letter's empty columns wipe out what they come to lie on
            parts, strip = lay(f, s, 1, room)[:2]; gone = [ch for ch, own in parts if not (strip[own] >= 5).all()]; t.ok(not gone, '"%s" loses dots of %s in its own strip' % (s.strip(), ' '.join(gone)))
    t.said.append('%d texts with signs, %d in a fixed room' % (n, len(fixed)))


def states(t):
    want = sheet(); src = open(W + '/third_party/pcsx_rearmed/libpcsxcore/sjisfont.h', encoding='latin-1').read(); old = bytearray(0x80000 - FONT)
    for name, o in (('font_8140', 0), ('font_889f', 0x3D68)): z = zlib.decompress(bytes(int(x, 16) for x in re.findall(r'0x([0-9a-fA-F]{2})', re.search(name + r'\[\]\s*=\s*\{(.*?)\};', src, re.S).group(1)))); old[o:o + len(z)] = z
    new = bytearray(old)
    for c, b in want.items(): new[at(c):at(c) + 30] = b
    def right(rom, when):
        f = rom[FONT:FONT + 0x19000]; n = sum(f[at(c):at(c) + 30] == b for c, b in want.items()); t.ok(n == len(want), '%s: %d of %d letters' % (when, n, len(want))); d = np.flatnonzero(np.frombuffer(f, np.uint8) != np.frombuffer(bytes(new[:0x19000]), np.uint8))
        t.ok(n < len(want) or not len(d), '%s: %d other bytes of the BIOS letters are changed, the first at %x' % (when, len(d), FONT + (d[0] if len(d) else 0)))
    g = Game('states', CARD); g.go(2); right(g.rom(), 'power on')
    m, r = held(open(PLAY, 'rb').read()); t.ok(r[FONT + at(code('Y')):][:30] == bytes(old[at(code('Y')):][:30]), 'the state is not from before 0.38'); g.c('loadstate ' + PLAY); f = g.dir + '/now.state'; g.c('statebytes ' + f); m2, r2 = held(open(f, 'rb').read()); right(r2, 'an old state')
    d = np.flatnonzero(np.frombuffer(m, np.uint8) != np.frombuffer(m2, np.uint8)); t.ok(len(d) <= 64, 'the state\'s memory came back with %d other bytes' % len(d)); d = np.flatnonzero(np.frombuffer(r, np.uint8) != np.frombuffer(r2, np.uint8)); own = {FONT + at(c) + i for c in want for i in range(30)}; t.ok(own.issuperset(d.tolist()), 'an old state: its BIOS has changed outside the letters')
    g.c('rewind 1 2 64'); g.go(80, RIGHT); g.go(1); g.c('rwhold 1'); g.c('run 30'); g.c('rwhold 0'); g.go(1); right(g.rom(), 'REWIND'); g.end()
    fake = bytearray(np.random.default_rng(38).integers(0, 256, 0x80000, np.uint8).tobytes()); fake[:8] = struct.pack('<2I', 0x0BF00000, 0); fake[0x12C:0x139] = b'PS compatible'          # a BIOS file that isn't one: it turns on the spot
    g = Game('file', bios=bytes(fake)); g.go(30); r = g.rom(); t.ok(r == bytes(fake), 'a BIOS file: %d of its bytes are changed' % sum(a != b for a, b in zip(r, fake))); f = g.dir + '/a.state'; g.c('save ' + f); g.go(5); g.c('loadstate ' + f); t.ok(g.rom() == bytes(fake), 'a BIOS file: changed after a state'); g.end()
    t.said.append('%d letters, power on, an old state, REWIND, a BIOS file' % len(want))


def whole(t, where, g, font, text, kind, stride=288, rows=16):
    """each letter of the text in the picture, all of its strong dots"""
    L = g.light(); parts, strip, far, x = lay(font, text, kind); m = strip.reshape(-1, 288)[:rows, :far]; on, off = m >= 5, m == 0
    s = np.einsum('yxij,ij->yx', np.lib.stride_tricks.sliding_window_view(L, m.shape), on / on.sum() - off / off.sum()); y, x = np.unravel_index(s.argmax(), s.shape)
    if not t.ok(s[y, x] > 120, '%s: "%s" is not in the picture (%.0f)' % (where, text.strip(), s[y, x])): return
    v = L[y:y + m.shape[0], x:x + m.shape[1]]; lo, hi = np.median(v[off]), np.median(v[m == 8]); seen = v > lo + .35 * (hi - lo)
    for i, (ch, own) in enumerate(parts):
        k = [(p // 288, p % 288) for p in own if p // 288 < rows]; n = sum(bool(seen[a, b]) for a, b in k); t.ok(n >= .95 * len(k), '%s: "%s", letter %d (%s): %d of its %d dots' % (where, text.strip(), i + 1, ch, n, len(k)))
    t.said.append('%s "%s" at %d, %d' % (where, text.strip(), x, y))


def save(t):
    for wide in (0, WIDE):
        g = Game('save%d' % wide, CARD, PLAY); g.c('wide %d 1' % wide); font = g.rom()[FONT:]
        for i in range(100):
            if g.u32(0x800733D8) >> 16 >= 128: break
            g.go(1, RIGHT)
        g.go(20); g.w32(POINT, 0)
        for i in range(60):
            g.go(2, UP)
            if g.u32(POINT): break
        g.go(60); w = wide or '4:3'; ask = [q for q in ('Wish to save？', 'Overwrite data？') if not (lambda p: (whole(p, w, g, font, q, 0), p.bad)[1])(Part('x'))]
        t.ok(len(ask) == 1, '%s: the question is not there whole' % w); [whole(t, w, g, font, s, 0) for s in ask[:1] + ['Yes', 'No']]; t.keep(str(wide or 256), g); g.end()


def doors(t):
    import ep_lib as L
    def one(k):
        wide, places = k
        g = Game('doors%d_%d' % (wide, places[0][0]), CARD, PLAY); font = g.rom()[FONT:]; g.c('wide %d 1' % wide)
        for sid, room, x, y, side, name in places:
            w = '%s %s' % (name, wide or '4:3')
            if not t.ok(L.send(g, sid, room, x + side, y - 8), w + ': no way there'): continue
            g.c('write %x 00' % JEWEL); g.go(30); up = 0
            for i in range(200):
                g.go(1, LEFT if side > 0 else RIGHT); q = np.frombuffer(b''.join(g.rd(0x800733D8 + i * 0xBC, 0xBC) for i in range(224, 256)), '<u2').reshape(32, 94); b = np.flatnonzero(q[:, 0x13] == 0x0E); up += len(b) > 0 and q[b[0], 0x16] == 4      # the message box and its step: 4, it stands
                if up == 4: break
            if t.ok(up, w + ': no message'): whole(t, w, g, font, 'Magically sealed．', 1, rows=14); t.keep('%s_%d' % (name.lower(), wide or 256), g)
        g.end()
    P = [(0x0C, 2, 248, 97, 56, 'Laboratory')], [(0, 12, 256, 129, 56, 'Gallery')], [(6, 1, 112, 97, -56, 'Chapel')]          # stage, room, where the door stands, the side he comes from
    with cf.ThreadPoolExecutor(3) as x: list(x.map(one, [(w, p) for w in (0, WIDE) for p in P]))


PARTS = [widths, texts, states, save, doors]
def play(name):
    t = Part(name)
    try: dict((p.__name__, p) for p in PARTS)[name](t)
    except Exception as e: import traceback; t.bad.append('%s: %s' % (type(e).__name__, traceback.format_exc()[-600:]))
    return t
if __name__ == '__main__':
    a = sys.argv[1:]; names = [p.__name__ for p in PARTS]
    if len(a) < 2: sys.exit(__doc__)
    CARD, PLAY = [f if f.startswith('/') else '%s/%s/%s' % (W, d, f) for f, d in zip(a, ('saves', 'states'))]; more = a[2:]; OUT = next((x for x in more if x not in names), None); todo = [x for x in more if x in names] or names
    if OUT: os.makedirs(OUT, exist_ok=True)
    with cf.ProcessPoolExecutor(5, multiprocessing.get_context('fork')) as x: done = list(x.map(play, todo))
    for t in done: print('%-7s %s  %s' % (t.name, 'FAIL' if t.bad else 'ok', '; '.join(t.said))); [print('          ' + b) for b in t.bad]
    print('ALL OK' if not any(t.bad for t in done) else 'FAILED'); sys.exit(any(t.bad for t in done))
