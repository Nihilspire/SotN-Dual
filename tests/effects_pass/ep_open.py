"""ep_open.py - the opening (Richter against Dracula, the Final Stage), which Alucard's save can't get into: a new game from the title, and three states for the others here: stage/1f.state (Richter at the stairs:
ep_cap.py 1f), open_fight.state (Dracula's first form, the talk skipped) and open_form2.state (his second, the vortex behind it). Needs ep_rooms.py's rooms.json and states/title_f1500.state (sotn_boot.py)."""
from ep_lib import *
TWO = 80                                                                                           # Dracula's place among the things in the room (sotn-decomp st/st0/2C564.c); his second form's is 85
def dead(d, i): a = PL + i * 0xBC + 0x34; d.w32(a, d.u32(a) | 0x100)                               # as his last hit does
def main():
    d = Drive('open%d' % os.getpid()); d.c('loadstate %s/states/title_f1500.state' % W); d.c('run 10')
    for b, n in ((8, 90), (8, 120), (1, 90), (1, 90), (0x20, 30), (0x20, 30), (1, 90), (1, 40), (1, 40), (8, 60)) + ((1, 120), (8, 120), (1, 200)) * 4:      # past the title, an empty place on the card, a name, the story
        d.c('btn %x' % b); d.c('run 4'); d.c('btn 0'); d.c('run %d' % n)
        if d.u32(0x8003C734) == 2 and d.u32(0x800974A0) == 0x1F: break
    else: sys.exit('the opening never came: state %d stage %02x' % (d.u32(0x8003C734), d.u32(0x800974A0)))
    [d.c(c) for c in ('framed 1', 'borders 1', 'run 260')]; R = rooms(d); J = json.load(open(D + 'rooms.json')); J['1f'] = R; json.dump(J, open(D + 'rooms.json', 'w'))
    assert send(d, 0x1F, 0, 1100, 392, False), 'the stairs'; d.c('run 30'); d.c('save %sstage/1f.state' % D)
    assert send(d, 0x1F, 0, 250, 180, False), 'the throne room'; d.c('btn 40'); d.c('run 200'); d.c('btn 8'); d.c('run 4'); d.c('btn 0'); d.c('run 740')                               # up to him, START over the talk, until he comes down
    b = d.rd(PL + TWO * 0xBC, 0xBC); assert b[0x26] == 0x1A and struct.unpack('<h', b[0x3E:0x40])[0] > 0, 'Dracula'; d.c('save %sopen_fight.state' % D)
    dead(d, TWO)
    for n in range(46): heal(d); d.c('btn %x' % (0x42 if n % 4 == 0 else 0x40 if n % 16 < 8 else 0x80)); d.c('run 3'); d.c('btn 0'); d.c('run 17')
    b = d.rd(PL + (TWO + 5) * 0xBC, 0xBC); assert b[0x26] == 0x20 and struct.unpack('<h', b[0x3E:0x40])[0] > 0, 'his second form'; d.c('save %sopen_form2.state' % D); print('rooms', len(R), '| stage/1f.state, open_fight.state, open_form2.state')
if __name__ == '__main__': main()
