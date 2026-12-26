# Symphony of the Night Dual 0.6, framed rooms; 0.26: he stands where he does on a PS1.
# In place of dra's camera clamp, func_800F0CD8 (sotn-decomp dra/5087C.c, from "block_25" to the scrollY part), at
# 0x800F105C..0x800F11EC (101 words); falls through to 0x800F11F0 as the game's does. Our own code, written from the
# decomp's C. Three steps:
#   1. his place on the game's own screen: PLAYER.posX + d, d = how far our camera stood right of the game's a frame ago
#   2. the game's clamp as it is, with that: where its camera stands now (v), and his place on its screen
#   3. ours: s = v, but no nearer than MM to either end of the room; he moves as far the other way, and d = s - v is kept
# So everything comes out as on the PS1 but the picture: his place in the room is posX + scrollX, which step 3 leaves alone.
# Ours is the game's (s = v) in a room narrower than LIM = 256 + 2*MM (one screen, a boss's arena: the wide view gets borders),
# and while a bound (g_Tilemap.x, width) is no multiple of half a screen: then a script is moving them (a lock camera in Castle
# Keep, 2 a frame), or a red door at the back of the Outer Wall stands open, whose script goes by his place on the screen the
# game's own camera gives. MM 0 is the game's clamp exactly. sotn_ws.c patches MM and LIM.
#
# d lives in the low byte of scrollX's fraction (0x8007308C), which the game never sets and only two enemies' effects add in (as
# up to 255/65536 of a pixel). It counts only where it can be ours:
#   - not when the camera stands at a multiple of half a screen: ours can't, d not 0; the game has just put it there (on the way
#     into a room or an area it sets whole screens)
#   - not when the game has just put him at an edge with no room beyond it (PlayerX x and posX 0, or width - 1 and 255)
#   - -128: a state of 0.6 to 0.25, whose camera stood MM off and nothing said so (sotn_ws.c): he goes where g_PlayerX says
# Until 0.26 only the camera was moved in, so he came into a wide room MM too far in, and hopped back after arriving in an area.
# A first cure put him where g_PlayerX says each frame: wrong wherever a script moves the room under him (the red doors, the
# chapel's towers, the way to Richter), and at the castle's gate, where the game's own record is 9 behind.
# R3000: a loaded register is not ready for the next instruction; a branch's next instruction always runs.
# Build: tests/scripts/sotn_cam_asm.sh (mipsel-linux-gnu-as) -> the words in sotn_ws.c.
        .set noreorder
        .set noat
        .text
start:  lui     $at, 0x8007
        lui     $a3, 0x8009
        lw      $t2, 0x30c0($at)        # g_Tilemap.x
        lw      $t3, 0x30c8($at)        # width
        lw      $v1, 0x740c($a3)        # g_unkGraphicsStruct.unk14: where on the screen the camera keeps him
        lw      $a0, 0x73f0($a3)        # g_PlayerX
        lh      $t6, 0x308e($at)        # g_Tilemap.scrollX.i.hi
        lb      $t7, 0x308c($at)        # d
        lhu     $v0, 0x33da($at)        # PLAYER.posX.i.hi
        # 1: is d ours?
        andi    $t0, $t6, 0x7f
        beqz    $t0, none
        xor     $t0, $a0, $t2           # (delay slot)
        or      $t0, $t0, $v0
        beqz    $t0, none               # PlayerX = x, posX = 0
        subu    $t0, $t3, $a0           # (delay slot)
        xori    $t0, $t0, 1
        xori    $t1, $v0, 255
        or      $t0, $t0, $t1
        bnez    $t0, 1f                 # not PlayerX = width - 1, posX = 255
        nop
none:   or      $t7, $zero, $zero
1:      addu    $v0, $v0, $t7           # his place on the game's own screen
        # 2: the game's clamp
        addu    $t0, $t2, $v1           # x + unk14
        slt     $t1, $a0, $t0
        bnez    $t1, edge
        or      $t4, $t2, $zero         # v = x (delay slot)
        addiu   $t4, $t3, -0x100        # v = width - 256
        addu    $t0, $t4, $v1
        slt     $t1, $t0, $a0
        bnez    $t1, edge
        nop
        subu    $t4, $a0, $v1           # between: the camera follows him
        b       ours
        or      $v0, $v1, $zero         # posX = unk14 (delay slot)
edge:   beqz    $s2, ours               # arg0 0: on the way in
        lw      $t1, 0x30a4($at)        # hSize (delay slot)
        ori     $t5, $zero, 1
        beq     $t1, $t5, ours
        lui     $a1, 0x8013             # (delay slot)
        lw      $a1, 0x75a4($a1)        # D_801375A4: how far he went this frame, to the left
        subu    $t5, $a0, $t0           # where he is from the line at which the camera stops
        addu    $t1, $t5, $a1           # and where he was
        xor     $t5, $t5, $t1
        bgez    $t5, ours               # the same side
        nop
        addu    $v0, $v0, $t1
        # 3: ours
ours:   addiu   $t0, $zero, -128
        bne     $t7, $t0, 2f
        subu    $t0, $t3, $t2           # (delay slot)
        subu    $v0, $a0, $t4           # -128: on the record
2:
lim:    slti    $t0, $t0, 342           # LIM
mm:     ori     $t7, $zero, 43          # MM
        or      $t1, $t2, $t3
        andi    $t1, $t1, 0x7f          # bounds on the move
        or      $t0, $t0, $t1
        bnez    $t0, store
        or      $t5, $t4, $zero         # s = v (delay slot)
        addu    $t5, $t2, $t7           # s = x + MM
        slt     $t0, $t4, $t5
        bnez    $t0, store
        addiu   $t1, $t3, -0x100        # (delay slot)
        subu    $t1, $t1, $t7
        slt     $t0, $t1, $t4
        bnez    $t0, store
        or      $t5, $t1, $zero         # s = width - 256 - MM (delay slot)
        or      $t5, $t4, $zero         # s = v
store:  subu    $t0, $t5, $t4           # d
        sh      $t5, 0x308e($at)
        sb      $t0, 0x308c($at)
        subu    $v0, $v0, $t0
        b       done
        sh      $v0, 0x33da($at)
        .org    0x194
done:
