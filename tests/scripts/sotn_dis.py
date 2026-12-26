#!/usr/bin/env python3
"""Disassembles RAM around addresses: sotn_dis.py RAM.bin ADDR[,ADDR...] [before] [after]  (instructions)"""
import sys, capstone
ram = open(sys.argv[1], 'rb').read()
B = int(sys.argv[3]) if len(sys.argv) > 3 else 12; A = int(sys.argv[4]) if len(sys.argv) > 4 else 12
md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN)
for s in sys.argv[2].split(','):
    a = int(s, 16) - 4 * B
    print('==', s)
    for i in md.disasm(ram[(a & 0x1FFFFF):(a & 0x1FFFFF) + 4 * (A + B + 1)], a):
        print('%08x  %-8s %s' % (i.address, i.mnemonic, i.op_str))
