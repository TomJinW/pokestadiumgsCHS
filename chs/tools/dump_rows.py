#!/usr/bin/env python3
"""Print untranslated rows as 'id<TAB>orig' (newline shown as \\n) for the given block prefixes or id ranges.
  tools/dump_rows.py B057            all untranslated rows of block 57
  tools/dump_rows.py B076-B099       blocks 76..99
  tools/dump_rows.py B055 0000-0305  block 55 rows 0..305
  tools/dump_rows.py C               code strings (ROM text outside the archive)"""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
import build
a = sys.argv[1:]; lo, hi = (a[0].split("-") + [a[0]])[:2]
rng = None
if len(a) > 1: rng = tuple(int(x) for x in a[1].split("-"))
for r in build.read_rows():
    if r["zh"].strip() or not r["orig"].strip(): continue
    rid = r["id"]
    if lo == "C":
        if rid[0] != "C": continue
    else:
        if rid[0] != "B": continue
        b = int(rid[1:4])
        if not (int(lo[1:]) <= b <= int(hi[1:])): continue
        if rng and not (rng[0] <= int(rid[5:9]) <= rng[1]): continue
    print(rid + "\t" + r["orig"].replace("\n", "\\n") + ("\t[font " + r["font"] + "]" if r["font"] else ""))
