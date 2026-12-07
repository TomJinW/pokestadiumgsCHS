#!/usr/bin/env python3
"""Fill the TSV `zh` column of every row whose whole original text is a Japanese Pokemon name (data/pokemon_names.tsv) or a common term (data/common_terms.tsv).
Only empty zh cells are filled; rows with markup are skipped. Run from chs/: ../../ai_misc/venv/bin/python tools/fill_species.py"""
import csv, glob, os
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
names = {}
for line in open(os.path.join(HERE, "data", "pokemon_names.tsv"), encoding="utf-8").read().splitlines()[1:]:
    c = line.split("\t")
    if 1 <= int(c[0]) <= 251: names[c[2]] = c[1]
for line in open(os.path.join(HERE, "data", "common_terms.tsv"), encoding="utf-8").read().splitlines()[1:]:
    a, b = line.split("\t"); names[a] = b
tot = 0
for p in sorted(glob.glob(os.path.join(HERE, "text", "*.tsv"))):
    with open(p, encoding="utf-8", newline="") as f: rows = list(csv.reader(f, delimiter="\t"))
    hdr = rows[0]; io, iz = hdr.index("orig"), hdr.index("zh"); n = 0
    for r in rows[1:]:
        if not r[iz].strip() and r[io] in names: r[iz] = names[r[io]]; n += 1
    if n:
        with open(p, "w", encoding="utf-8", newline="") as f: csv.writer(f, delimiter="\t", lineterminator="\n").writerows(rows)
    print(os.path.basename(p), n); tot += n
print("filled", tot)
