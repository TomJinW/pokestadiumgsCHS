#!/usr/bin/env python3
"""One-off: rewrite text/*.tsv so that orig/zh/note hold real line breaks (quoted TSV fields) instead of the escape \\n.
Backslash stays escaped as \\\\ and tab as \\t; build.unesc() reads both the old and the new form."""
import csv, glob, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
import build
def esc2(s): return s.replace("\\", "\\\\").replace("\t", "\\t")
for p in sorted(glob.glob(os.path.join(HERE, "text", "*.tsv"))):
    rows = list(csv.reader(open(p, encoding="utf-8", newline=""), delimiter="\t"))
    hdr = rows[0]; cols = [hdr.index(c) for c in ("orig", "zh", "note") if c in hdr]
    for r in rows[1:]:
        for c in cols: r[c] = esc2(build.unesc(r[c]))
    csv.writer(open(p, "w", encoding="utf-8", newline=""), delimiter="\t", lineterminator="\n").writerows(rows)
    print(os.path.basename(p), len(rows) - 1)
