#!/usr/bin/env python3
"""Check the fixed font-content rules of ai_misc/goal.md against build_chs/fontsets.json (run after build.py)."""
import json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
import build
fs = json.load(open(os.path.join(HERE, "..", "build_chs", "fontsets.json"), encoding="utf-8"))
RULES = [("B006", "BCDE", "move names"), ("B001", "C", "dex category"), ("B043", "A", "map"), ("B004", "DE", "dex text (gold)"),
         ("B005", "DE", "dex text (silver)"), ("B040", "DE", "dex UI"), ("B016", "BD", "battle messages"), ("B007", "A", "move descriptions (battle detail panel)")]
rows = build.read_rows(); bad = 0
for blk, fonts, what in RULES:
    need = {c for r in rows if r["id"].startswith(blk + "-") for c in build.norm_text(build.unesc(r["zh"])) if build.is_hanzi(c) or build.sym_code(c)}
    for f in fonts:
        miss = sorted(need - set(fs.get(f, "")))
        print("%-4s %-18s font %s: %4d chars needed, %s" % (blk, what, f, len(need), "OK" if not miss else "MISSING %d: %s" % (len(miss), "".join(miss[:40]))))
        bad += bool(miss)
sys.exit(1 if bad else 0)
