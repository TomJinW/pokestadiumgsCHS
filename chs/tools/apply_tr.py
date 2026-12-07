#!/usr/bin/env python3
"""Write translations from a data/tr_*.py module (TR = {id: zh}) into the TSV `zh` column (any file under text/). Existing zh is kept unless --force.
Usage (from chs/): ../../ai_misc/venv/bin/python tools/apply_tr.py data/tr_b050.py [--force]"""
import csv, glob, importlib.util, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("tr", os.path.join(HERE, sys.argv[1])); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
force = "--force" in sys.argv; left = dict(m.TR); n = 0
esc = lambda s: s.replace("\\", "\\\\").replace("\t", "\\t")      # real line breaks are kept (quoted TSV field)
for p in sorted(glob.glob(os.path.join(HERE, "text", "*.tsv"))):
    rows = list(csv.reader(open(p, encoding="utf-8", newline=""), delimiter="\t")); iz = rows[0].index("zh"); ch = 0
    for r in rows[1:]:
        if r[0] in left and (force or not r[iz].strip()): r[iz] = esc(left[r[0]]); ch += 1
        left.pop(r[0], None) if r[0] in left and not (force or not r[iz].strip()) else None
    if ch:
        csv.writer(open(p, "w", encoding="utf-8", newline=""), delimiter="\t", lineterminator="\n").writerows(rows); n += ch
print("applied", n, "rows")
