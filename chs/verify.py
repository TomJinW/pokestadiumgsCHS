#!/usr/bin/env python3
"""Boot the built ROM in ares (hidden, muted), walk to a few screens, save screenshots to build_chs/shots/.
Requires ares-ai (../../ares-ai) and a GB test cartridge; prints where the shots are."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); PM = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(PM, "ares-ai", "python"))
from ares64 import Ares64  # noqa: E402
rom = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "build_chs", "pokestadiumgs-jp-chs.z64")
gb = os.path.join(PM, "ai_misc", "test", "gb", "dbg.gbc")
out = os.path.join(ROOT, "build_chs", "shots"); os.makedirs(out, exist_ok=True)
STEPS = [("title", None, 900), ("cartcheck", "Start", 500), ("menu", "A", 400), ("map", "A", 400), ("cups", "A", 400), ("entry", "A", 400)]
with Ares64(rom, gb_rom=gb if os.path.exists(gb) else None, hidden=True) as e:
    for name, btn, wait in STEPS:
        if btn: e.button(btn, 4)
        e.tick(wait); e.screenshot(os.path.join(out, name + ".png"))
print("screenshots in", out)
