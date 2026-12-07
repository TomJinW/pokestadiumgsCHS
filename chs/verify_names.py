#!/usr/bin/env python3
"""Check the Stadium-side name tokens in ares: at the GB-name converter's entry (hook stub 0x80081118) the source buffer is replaced
through the CPU (cache-coherent vwrite) by a token, and the converted string is read back.
  species token  $78 + nibble bytes + 2 reserved + '@'  -> Chinese species name
  preset token   $77 + JP name (this game's GB charset) + '@' -> Chinese preset name (natural save data also shows 'ぇゴールド' -> 阿金)
"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); PM = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(PM, "ares-ai", "python"))
from ares64 import Ares64  # noqa: E402

rom_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "build_chs", "pokestadiumgs-jp-chs.z64")
gb = os.path.join(PM, "ai_misc", "test", "gb", "dbg.gbc")
rom = open(os.path.join(ROOT, "baseroms", "jp", "baserom.z64"), "rb").read()
ent = [struct.unpack(">H", rom[0x99860 + 2 * i:0x99860 + 2 * i + 2])[0] for i in range(256)]
inv = {}
for i, v in enumerate(ent): inv.setdefault(v, i)
names = {}
for line in open(os.path.join(HERE, "data", "pokemon_names.tsv"), encoding="utf-8").read().splitlines()[1:]:
    c = line.split("\t"); names[int(c[0])] = c[1]
def species(n): return bytes([0x78, 0x80 | (n >> 4), 0x80 | (n & 15), 0x80, 0x80, 0x50])
def preset(jp): return b"\x77" + bytes(inv[int.from_bytes(("り" if ch == "リ" else ch).encode("euc-jp"), "big")] for ch in jp) + b"\x50"
CASES = [("species 001", species(1), names[1]), ("species 025", species(25), names[25]), ("species 151", species(151), names[151]),
         ("preset シルバー", preset("シルバー"), "小银"), ("preset ぇクリス", preset("クリス"), "克里斯"),
         ("unknown preset (falls back to kana)", b"\x77" + bytes([0x80, 0x81, 0x82, 0x83]) + b"\x50", None)]
bad = 0
for label, token, expect in CASES:
    with Ares64(rom_path, gb_rom=gb, hidden=True, interpreter=True) as e:
        e.breakpoint(0x80081118, 4); e.cont(400)
        if not e.halted: print("FAIL %s: converter never called" % label); bad += 1; continue
        r = e.registers; src, dest = r["a1"] & 0xFFFFFFFF, r["a0"] & 0xFFFFFFFF
        e.events(); e.vwrite(src, token); e.tick(2)
        out = e.vread(dest, 14).split(b"\x00")[0]
    got = out.decode("gb2312", "replace") if expect else out.hex(" ")
    ok = (got == expect) if expect else (len(out) > 0 and out[0] >= 0x80)
    print("%s %-36s -> %s" % ("ok  " if ok else "FAIL", label, got)); bad += (not ok)
sys.exit(1 if bad else 0)
