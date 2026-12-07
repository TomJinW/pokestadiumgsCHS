"""Minimal BDF reader: unicode -> (width, height, xoff, yoff, bitmap rows as list of ints) + font ascent/descent."""
import re
def load_bdf(path):
    glyphs = {}; cur = None; bitmap = False
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line.startswith("FONT_DESCENT"): glyphs["descent"] = int(line.split()[1])
        elif line.startswith("STARTCHAR"): cur = {"rows": []}; bitmap = False
        elif cur is not None and line.startswith("ENCODING"): cur["enc"] = int(line.split()[1])
        elif cur is not None and line.startswith("BBX"): _, w, h, xo, yo = line.split(); cur["w"], cur["h"], cur["xo"], cur["yo"] = int(w), int(h), int(xo), int(yo)
        elif line == "BITMAP": bitmap = True
        elif line == "ENDCHAR":
            if cur is not None and cur.get("enc", -1) >= 0: glyphs[cur["enc"]] = cur
            cur = None; bitmap = False
        elif bitmap and cur is not None: cur["rows"].append(int(line, 16) << (8 * ((len(line) + 1) // 2) - 4 * len(line)) if False else int(line, 16))
    return glyphs
def bitmap_of(g):
    """list of rows, each a list of 0/1 of width g['w']."""
    out = []
    for r in g["rows"]:
        nbytes = max(1, (g["w"] + 7) // 8)
        bits = bin(r)[2:].zfill(nbytes * 8)
        out.append([int(c) for c in bits[:g["w"]]])
    return out
