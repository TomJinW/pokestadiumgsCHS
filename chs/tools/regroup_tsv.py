#!/usr/bin/env python3
"""Write every row back into text/<group>.tsv (tools/categories.py), sorted by id; removes the old files. Content is unchanged."""
import csv, glob, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(HERE, "tools"))
from categories import group_of


def write_groups(hdr, rows, text_dir=os.path.join(HERE, "text")):
    groups = {}
    for r in rows: groups.setdefault(group_of(r[0]), []).append(r)
    for p in glob.glob(os.path.join(text_dir, "*.tsv")): os.remove(p)
    for name, rs in sorted(groups.items()):
        rs.sort(key=lambda r: r[0])
        with open(os.path.join(text_dir, name + ".tsv"), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n"); w.writerow(hdr); w.writerows(rs)
    return {k: len(v) for k, v in sorted(groups.items())}


if __name__ == "__main__":
    hdr = None; rows = []
    for p in sorted(glob.glob(os.path.join(HERE, "text", "*.tsv"))):
        rd = csv.reader(open(p, encoding="utf-8", newline=""), delimiter="\t"); h = next(rd); hdr = hdr or h; rows += list(rd)
    print(write_groups(hdr, rows))
