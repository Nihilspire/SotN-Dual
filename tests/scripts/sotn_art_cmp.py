#!/usr/bin/env python3
# Compares sotnart.js's pictures (js_*.rgba) with the same pictures drawn from the title state's real VRAM (vram.bin)
# and the font from the extracted F_GAME.BIN. Prints mismatch counts only.
import os, sys
L = os.path.expanduser('~/sotn-work/look/')
vr = open(L + 'vram.bin', 'rb').read()
def hw(x, y): o = y * 2048 + x * 2; return vr[o] | vr[o + 1] << 8
def tex8(tx, u, v): w = hw(tx + u // 2, v); return (w >> 8) if u & 1 else (w & 255)
def c15(v, t): return [int(((v & 31) << 3) * t[0]), int((((v >> 5) & 31) << 3) * t[1]), int((((v >> 10) & 31) << 3) * t[2])]
back = open(L + 'js_back.rgba', 'rb').read()
bad = 0
for y in range(240):
    for x in range(512):
        e = c15(hw(512 + tex8(512 + (x // 128) * 64, x % 128, y), 241), (0.75, 0.875, 0.75)); o = (y * 512 + x) * 4
        if list(back[o:o + 3]) != e: bad += 1
print('back mismatches', bad, 'of', 512 * 240)
logo = open(L + 'js_logo.rgba', 'rb').read(); ink = sum(1 for i in range(3, len(logo), 4) if logo[i])
ref = 0
for y in range(0x88):
    for x in range(512):
        i = tex8(768 + (x // 128) * 64, x % 128, y)
        if i and hw(512 + i, 240): ref += 1
print('logo drawn pixels js', ink, 'vram', ref, 'js bytes', len(logo))
fg = open(L + 'F_GAME.BIN', 'rb').read()[0x30000:0x32000]; font = open(L + 'js_font.rgba', 'rb').read(); bad = 0
for y in range(128):
    for x in range(128):
        v = fg[y * 64 + x // 2]; p = (v >> 4) if x & 1 else (v & 15)
        if bool(p) != bool(font[(y * 128 + x) * 4 + 3]): bad += 1
print('font mismatches', bad)
# a text dump of the first rows of glyphs, to see which characters the sheet has
for r in range(6):
    for y in range(8):
        print(''.join('#' if font[((r * 8 + y) * 128 + x) * 4 + 3] else '.' for x in range(128)))
