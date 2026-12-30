#!/usr/bin/env python3
"""The game's own saving and loading on the memory card, with the real disc: without a BIOS file (the core's built-in BIOS runs then, as
on most devices), and with a PlayStation's.

  sotn_save_test.py CARD.srm [BIOS.bin]          under a minute for each kind of BIOS; ONLY=builtin or ONLY=file does one of the two
  ARM=1 sotn_save_test.py ...                    the same on the phone's kind of core, under qemu: some minutes
CARD.srm holds one save, made in the Entrance's save room (map 17, 37), whose way out is the step up on its right. It is only read.
1. A cold start loads that save from the title's list. After a load the save point is spent, so Alucard steps out of the room and in
   again. The game saves to a new file, and after another step out and in, over that same file.
2. A fresh start loads the new file, under each kind of BIOS there is.
3. The same place with an empty card, and no file in use yet, as after NEW GAME: the game makes its first file.
4. The same with a card that has another game's saves, one of them two blocks long: they stay as they were, and a fresh start loads the game's own.
The older save has to stay as it was to the byte, and every line of the card's directory has to add up. No picture is kept: the save
point's own words in memory say how it went (sotn-decomp, src/dra/62DEC.c).
"""
import os, shutil, struct, subprocess, sys, tempfile
CARD = sys.argv[1]; BIOS = sys.argv[2] if len(sys.argv) > 2 else None
ARM = os.environ.get('ARM') == '1'; W = os.path.expanduser('~/sotn-work'); B = W + ('/b/work/arm' if ARM else '/b/work/host')
CROSS, START, UP, LEFT, RIGHT, TRIANGLE = 1, 8, 0x10, 0x40, 0x80, 0x200
STATE, STEP, ENGINE = 0x8003C734, 0x80073060, 0x8003C9A4                    # g_GameState, g_GameStep, g_GameEngineStep: 2, 3, 1 in play
POINT, CARDSTEP, PORT, BLOCK = 0x801379BC, 0x80137E4C, 0x80097924, 0x8006C378
#   POINT: 0 waits for him; 80 asks whether to save over the file in use, 81 to a new one, 100 to which slot; 2 to 9 saving; A spent
#   CARDSTEP: 6 "Data saved.", 7 no card, 8 defective, 9 not formatted, A no room or no file, B couldn't format
CURSOR = 0x801D6B04                                                         # the title's list of files: the one marked
KINDS = {'builtin': 'no BIOS file', 'file': 'with a BIOS file'}
OK, T = [], tempfile.mkdtemp(prefix='sotn-save-')
rd = lambda p: open(p, 'rb').read()
def check(n, c, x=''): OK.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n, '' if c else x, flush=True)
def files(b):
    """{block: name} of a card's saves"""
    return {i: b[128 * i + 10:128 * i + 30].split(b'\0')[0].decode('latin1') for i in range(1, 16) if b[128 * i] == 0x51}
def sums(b):
    """whether each of the directory's 16 lines adds up"""
    x = [0] * 16
    for i in range(16):
        for v in b[128 * i:128 * i + 128]: x[i] ^= v
    return not any(x)
def shared(path):
    """a card with another game's saves (names no game has): one in places 1 and 2, one in 3"""
    def line(b): x = 0; [x := x ^ v for v in b]; return b + bytes([x])
    def entry(state, size=0, then=0xFFFF, name=b''): return line(bytes([state, 0, 0, 0]) + size.to_bytes(4, 'little') + then.to_bytes(2, 'little') + name.ljust(117, b'\0'))
    lines = [line(b'MC' + bytes(125)), entry(0x51, 16384, 1, b'BASLUS-99998OTHER-A'), entry(0x53), entry(0x51, 8192, 0xFFFF, b'BASLUS-99999OTHER-B')] + [entry(0xA0)] * 12
    lines += [line(b'\xff\xff\xff\xff\0\0\0\0\xff\xff' + bytes(117))] * 20 + [bytes(128)] * 27 + [line(b'MC' + bytes(125))]
    b = b''.join(lines) + b''.join((b'SC\x11' + bytes([n]) if n else bytes(4)) + bytes([mark]) * 8188 for n, mark in ((2, 0x31), (0, 0x32), (1, 0x41))) + bytes(8192 * 12); assert len(b) == 131072 and sums(b); open(path, 'wb').write(b)


class Game:
    def __init__(s, kind, card=None):
        s.d = tempfile.mkdtemp(dir=T); s.srm = s.d + '/card.srm'; os.makedirs(s.d + '/sys')
        if kind == 'file': shutil.copy(BIOS, s.d + '/sys/scph5501.bin')
        if card: shutil.copy(card, s.srm)
        s.p = subprocess.Popen(['qemu-aarch64', '-L', '/usr/aarch64-linux-gnu', './drive'] if ARM else ['./drive'], cwd=B, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        s.c('init %s/sys %s' % (s.d, s.d))
        for k, v in [('bios', 'auto'), ('frameskip_type', 'disabled'), ('memcard1', 'libretro'), ('memcard2', 'disabled'), ('show_bios_bootlogo', 'disabled')]: s.c('var pcsx_rearmed_%s %s' % (k, v))
        s.c('load %s/disc/sotn.cue %s 0' % (W, s.srm))
    def c(s, cmd): s.p.stdin.write(cmd + '\n'); s.p.stdin.flush(); return s.p.stdout.readline().strip()
    def run(s, n): s.c('run %d' % n)
    def u32(s, a): return struct.unpack('<I', bytes.fromhex(s.c('read %x 4' % a)))[0]
    def tap(s, b, after=30): s.c('btn %x' % b); s.run(4); s.c('btn 0'); s.run(after)
    def until(s, cond, most, b=0, step=2):
        """runs, with those buttons held, until it is so; False when it never was"""
        s.c('btn %x' % b); n = 0
        while n < most and not cond(): s.run(step); n += step
        s.c('btn 0'); return bool(cond())
    def quit(s):
        """the game closed, as the app closes it: the card as it was written"""
        s.c('quit'); s.p.wait(10); b = rd(s.srm); shutil.copy(s.srm, s.d + '.srm'); shutil.rmtree(s.d, True); return b

    # ---- where the game is
    def bios(s):
        """which BIOS runs: the first 64 KB of memory are its own, and a PlayStation's uses several times as many of them as the built-in one"""
        return 'file' if sum(1 for a in range(0x80000000, 0x80010000, 0x1000) for v in bytes.fromhex(s.c('read %x 4096' % a)) if v) > 10000 else 'builtin'
    def play(s): return (s.u32(STATE), s.u32(STEP), s.u32(ENGINE)) == (2, 3, 1)
    def clock(s): return s.u32(0x80097C30) * 3600 + s.u32(0x80097C34) * 60 + s.u32(0x80097C38)
    def x(s): return s.u32(0x800733D8) >> 16
    def y(s): return s.u32(0x800733DC) >> 16
    def room(s): return s.u32(0x800730B0), s.u32(0x800730B4)
    def at(s): return 'room %s, x %d, y %d, point %x, card %x, slot %d, file %d' % (s.room(), s.x(), s.y(), s.u32(POINT), s.u32(CARDSTEP), s.u32(PORT), s.u32(BLOCK))

    # ---- hands
    def loads(s, n):
        """from power-on into the n-th file of the title's list"""
        s.until(lambda: s.u32(STATE) == 1 and s.u32(STEP) == 6, 3000, step=20); s.run(400); s.tap(START, 200)
        for _ in range(12):                                                 # the main menu, then its list of files
            if s.u32(ENGINE) == 0x33: break
            s.tap(CROSS, 50)
        else: return False
        for _ in range(n - 1): s.tap(RIGHT, 30)
        if s.u32(CURSOR) != n - 1: return False
        s.tap(CROSS, 60); return s.until(s.play, 1500, step=20)
    def again(s):
        """out of the save room and in again, to the middle"""
        s.until(lambda: s.u32(POINT) == 0xA, 900, step=10); s.until(lambda: s.x() >= 200, 200, RIGHT); s.until(lambda: s.room() == (18, 36), 18, RIGHT | CROSS); s.until(lambda: s.room() == (18, 36), 120, RIGHT)
        s.run(20); s.until(lambda: s.room() == (17, 37), 120, LEFT); s.run(20); s.until(lambda: s.x() < 140, 200, LEFT); s.run(20); return s.room() == (17, 37) and s.u32(POINT) == 0
    def saves(s, *answers):
        """Up at the save point, each question answered as it comes, on to the end of it: whether the game says that it saved"""
        if not s.until(lambda: s.u32(POINT) != 0, 60, UP): return False
        for q, b in answers:
            if not s.until(lambda: s.u32(POINT) == q, 300): return False
            s.run(60); s.tap(b, 10)
        return s.until(lambda: s.u32(POINT) in (4, 5, 6) and s.u32(CARDSTEP) >= 6, 900) and s.u32(CARDSTEP) == 6 and s.until(lambda: s.u32(POINT) == 0xA, 900) and s.u32(CARDSTEP) == 6


def one(kind, kinds):
    n = KINDS[kind] + ': '; old = rd(CARD); g = Game(kind, CARD); ok = g.loads(1); t0 = g.clock()
    check(n + 'a cold start loads the save from the card', ok and g.bios() == kind and g.room() == (17, 37) and g.u32(BLOCK) == 0, (g.bios(), g.at())); g.c('save %s/%s.state' % (T, kind))
    ok = g.again(); check(n + 'out of the save room and in again', ok, g.at())
    ok = g.saves((0x80, TRIANGLE), (0x81, CROSS), (0x100, CROSS)); t1 = g.clock(); check(n + 'the game saves to a new file, and says so', ok and g.u32(BLOCK) == 1, g.at())
    g.again(); ok = g.saves((0x80, CROSS)); t2 = g.clock(); check(n + 'and over that file', ok and g.u32(BLOCK) == 1, g.at()); srm = g.d + '.srm'; new = g.quit()
    check(n + 'the card has the two files, and its directory adds up', files(new) == {1: 'BASLUS-00067DRAX00', 2: 'BASLUS-00067DRAX01'} and sums(new), files(new))
    check(n + 'the older save is as it was, to the byte', new[128:256] == old[128:256] and new[8192:16384] == old[8192:16384] and new[8192 * 3:] == old[8192 * 3:])
    for k in kinds:
        g = Game(k, srm); ok = g.loads(2); t = g.clock(); check(n + 'a fresh start %s loads the new file' % {'builtin': 'without a file', 'file': 'with a file'}[k], ok and g.bios() == k and g.u32(BLOCK) == 1 and g.room() == (17, 37) and t1 - 5 < t <= t2, (g.bios(), t0, t1, t2, t, g.at())); g.quit()
    def first(card=None):
        g = Game(kind, card); g.run(300); g.c('loadstate %s/%s.state' % (T, kind)); g.run(20); g.c('write %x ffffffff' % PORT); g.c('write %x ffffffff' % BLOCK)
        ok = g.again() and g.saves((0x100, CROSS)); at = g.at(); same = g.bios(); return ok and same == kind, (same, at), g.quit(), g.d + '.srm'
    ok, at, new, _ = first(); check(n + "an empty card: the game's first file", ok and files(new) == {1: 'BASLUS-00067DRAX00'} and sums(new) and new[8192:8194] == b'SC', (at, files(new)))
    shared(T + '/shared.srm'); a = rd(T + '/shared.srm'); ok, at, new, srm = first(T + '/shared.srm'); check(n + "a card with another game's saves: its first file goes into a free place", ok and files(new) == {**files(a), 4: 'BASLUS-00067DRAX00'} and sums(new), (at, files(new)))
    check(n + 'and those are as they were, to the byte', new[128:512] == a[128:512] and new[8192:8192 * 4] == a[8192:8192 * 4] and new[8192 * 5:] == a[8192 * 5:]); g = Game(kind, srm); ok = g.loads(1); check(n + "a fresh start loads the game's own from it", ok and g.room() == (17, 37), g.at()); g.quit()


try:
    ALL = ['builtin'] + (['file'] if BIOS else []); do = [k for k in ALL if os.environ.get('ONLY', k) == k]
    for kind in do: one(kind, ALL)
finally: shutil.rmtree(T, True)
print('ALL PASS (%d checks)' % len(OK) if OK and all(OK) else '%d of %d FAILED' % (OK.count(False), len(OK))); sys.exit(not OK or not all(OK))
