#!/bin/sh
# Assemble the hooks (needs mips-linux-gnu binutils). chs_patch.s @0x80081000, chs_sym.s @0x80081500, chs_names.s @0x80081100, chs_debug.s @0x80081600, chs_cache.s @0x80081920 (glyph cache)
set -e
cd "$(dirname "$0")"
A="mips-linux-gnu-as -march=vr4300 -mabi=32 -EB"
bin() { mips-linux-gnu-ld -Ttext=$2 -e 0 -o $1.elf $1.o && mips-linux-gnu-objcopy -O binary --only-section=.text --change-section-lma .text-$2 $1.elf $1.bin; }
$A -o chs_patch.o chs_patch.s; bin chs_patch 0x80081000
EPI=$(mips-linux-gnu-nm chs_patch.elf | awk '/chs_map_epilogue/{print "0x"$1}')
$A --defsym EPI=$EPI -o chs_sym.o chs_sym.s; bin chs_sym 0x80081500
$A -o chs_names.o chs_names.s; bin chs_names 0x80081100
$A -o chs_debug.o chs_debug.s; bin chs_debug 0x80081600
$A --defsym EPI=$EPI -o chs_cache.o chs_cache.s; bin chs_cache 0x80081920
ls -l *.bin
