#!/usr/bin/env python3
"""Library "search by name" (资料室 / 按名字查找): pinyin index instead of the Japanese kana rows.

The library data archive (ROM 0x490130, 14 tables {0,0,total,count} + {off,size,0,0}) holds the name-sorted lists, one u16 id per
entry (id = text row + 1) and 0xFFFF after every row:
  table 0  Pokemon (B000, 8 rows; also used by the egg-group search)    labels B059-0018..0025
  table 1  moves   (B006, 8 rows)                                       labels B059-0093..0100
  table 6  items of Gold/Silver/Crystal (B008, 9 rows)                  labels B059-0199..0207 (shared by both item tables)
  table 12 items of Red/Green/Blue/Yellow (B010, 9 rows)
The Chinese build keeps the number of rows (and so every table size). Rows are contiguous ranges of pinyin initials, written as
the row labels in the TSV ("A～D"); the last item row ("わ" in Japanese = the TMs) holds TMs and HMs and is labelled 招式 (user).

  ../../ai_misc/venv/bin/python tools/library_index.py --gen     # pinyin of every name -> data/name_pinyin.tsv (macOS transform)
  ../../ai_misc/venv/bin/python tools/library_index.py --labels  # balanced row ranges -> data/tr_library_index.py (then apply_tr --force)
build.py calls tables() to rewrite the four tables from the TSV names and labels."""
import csv, glob, os, re, struct, subprocess, sys, unicodedata
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVE = 0x490130
LISTS = [  # (name, table, name block, label ids)
    ("species", 0, "B000", ["B059-%04d" % i for i in range(18, 26)]),
    ("moves", 1, "B006", ["B059-%04d" % i for i in range(93, 101)]),
    ("items_gs", 6, "B008", ["B059-%04d" % i for i in range(199, 208)]),
    ("items_rby", 12, "B010", ["B059-%04d" % i for i in range(199, 208)]),
]
MACHINE_LABEL = "招式"
PINYIN_TSV = os.path.join(HERE, "data", "name_pinyin.tsv")
# readings the macOS transform gets wrong at the start of a name (polyphones); checked by hand, see --gen output
FIRST = {"地": "dì", "长": "cháng", "薄": "bò"}     # first-character readings


def rows_by_id():
    out = {}
    for p in glob.glob(os.path.join(HERE, "text", "*.tsv")):
        for r in csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"): out[r["id"]] = r
    return out


def read_table(rom, t):
    off, sz = struct.unpack(">II", rom[ARCHIVE + 16 + 16 * t:ARCHIVE + 24 + 16 * t])
    vals = struct.unpack(">%dH" % (sz // 2), rom[ARCHIVE + off:ARCHIVE + off + sz]); g = [[]]
    for v in vals:
        if v == 0xFFFF: g.append([])
        else: g[-1].append(v)
    return ARCHIVE + off, sz, [x for x in g if x]


def clean(zh):
    return re.sub(r"<[^>]*>", "", zh).strip()


def plain(p):          # toneless lowercase
    return "".join(c for c in unicodedata.normalize("NFD", p) if not unicodedata.combining(c)).lower()


def load_pinyin():
    if not os.path.exists(PINYIN_TSV): sys.exit("missing %s: run tools/library_index.py --gen" % PINYIN_TSV)
    return {r[0]: r[1] for r in csv.reader(open(PINYIN_TSV, encoding="utf-8"), delimiter="\t")}


def is_machine(zh): return bool(re.match(r"^(TM|HM)\d", zh))


def key(zh, py):
    if is_machine(zh): return (zh[:2] == "HM", int(re.sub(r"\D", "", zh) or 0))
    return (plain(py), py, zh)


def letter(zh, py):
    c = plain(py)[:1].upper()
    return c if "A" <= c <= "Z" else "#"


def entries(rom, rows, name):
    """[(id, zh, pinyin)] of one list (the ids of the original table)."""
    pys = load_pinyin(); lst = [l for l in LISTS if l[0] == name][0]
    _, _, groups = read_table(rom, lst[1]); out = []
    for g in groups:
        for v in g:
            zh = clean(rows["%s-%04d" % (lst[2], v - 1)]["zh"])
            if zh not in pys: sys.exit("no pinyin for %r (%s): run tools/library_index.py --gen" % (zh, name))
            out.append((v, zh, pys[zh]))
    return out


def parse_label(s):
    s = clean(s)
    if s == MACHINE_LABEL: return None
    m = re.fullmatch(r"([A-Z])(?:～([A-Z]))?", s)
    if not m: sys.exit("library label %r: expected 'A～D', 'A' or %s" % (s, MACHINE_LABEL))
    return (m.group(1), m.group(2) or m.group(1))


def tables(rom0, rows):
    """{rom offset: bytes} for the four tables, built from the TSV names and labels (row ranges)."""
    out = {}
    for name, t, blk, labels in LISTS:
        at, sz, groups = read_table(rom0, t)
        ranges = [parse_label(rows[i]["zh"]) for i in labels][:len(groups)]
        es = entries(rom0, rows, name); new = [[] for _ in groups]
        for v, zh, py in es:
            if is_machine(zh) and ranges[-1] is None: new[-1].append((key(zh, py), v)); continue
            L = letter(zh, py)
            hit = [k for k, r in enumerate(ranges) if r and r[0] <= L <= r[1]]
            if not hit: sys.exit("library %s: %s (%s) fits no row label %s" % (name, zh, L, ranges))
            new[hit[0]].append((key(zh, py), v))
        if any(not g for g in new): sys.exit("library %s: empty row (labels %s)" % (name, ranges))
        vals = []
        for g in new: vals += [v for _, v in sorted(g)] + [0xFFFF]
        assert len(vals) <= sz // 2, (name, len(vals), sz)
        vals += [0xFFFF] * (sz // 2 - len(vals))
        out[at] = struct.pack(">%dH" % len(vals), *vals)
        print("library %s: rows %s" % (name, " ".join("%s:%d" % ("%s-%s" % r if r else MACHINE_LABEL, len(g)) for r, g in zip(ranges, new))))
    return out


DEX_ORDER = 0xA1C60   # ROM: the Pokedex's "アイウエオじゅん" order (rank -> species, u8); func_80074C90 reads rank n<0x6A at
                      # n-1 and n>=0x6A at n (byte 0x69 is a hole, 0xFD).  The Chinese build writes the pinyin order instead.


def dex_order(rom0, rows):
    """{rom offset: bytes}: the Pokedex name order by the pinyin of the Chinese species names (B000)."""
    pys = load_pinyin()
    sp = []
    for s in range(1, 252):
        zh = clean(rows["B000-%04d" % (s - 1)]["zh"])
        if zh not in pys: sys.exit("no pinyin for %r: run tools/library_index.py --gen" % zh)
        sp.append((key(zh, pys[zh]), s))
    order = [s for _, s in sorted(sp)]
    old = bytearray(rom0[DEX_ORDER:DEX_ORDER + 252])
    assert old[0x69] == 0xFD and sorted(old[:0x69] + old[0x6A:]) == list(range(1, 252)), "Pokedex order table changed"
    new = bytearray(old)
    for n, s in enumerate(order, 1):
        new[n - 1 if n < 0x6A else n] = s
    print("Pokedex name order: pinyin (%s ... %s)" % (rows["B000-%04d" % (order[0] - 1)]["zh"], rows["B000-%04d" % (order[-1] - 1)]["zh"]))
    return {DEX_ORDER: bytes(new)}


def split(counts, k):
    """contiguous split of the letter counts into k groups, minimising the largest group (then the spread)."""
    letters = [l for l in sorted(counts) if counts[l]]
    n = len(letters); best = {}
    def go(i, k):
        if (i, k) in best: return best[(i, k)]
        if k == 1: r = (sum(counts[l] for l in letters[i:]), [letters[i:]]); best[(i, k)] = r; return r
        res = None
        for j in range(i + 1, n - k + 2):
            here = sum(counts[l] for l in letters[i:j]); m, rest = go(j, k - 1)
            cand = (max(here, m), [letters[i:j]] + rest)
            if res is None or cand[0] < res[0]: res = cand
        best[(i, k)] = res; return res
    return go(0, k)[1]


def main():
    sys.path.insert(0, HERE)
    rom0 = open(os.path.join(HERE, "..", "baseroms", "jp", "baserom.z64"), "rb").read()
    rows = rows_by_id()
    if "--gen" in sys.argv:
        names = set()
        for name, t, blk, labels in LISTS:
            for g in read_table(rom0, t)[2]:
                for v in g: names.add(clean(rows["%s-%04d" % (blk, v - 1)]["zh"]))
        names = sorted(n for n in names if n)
        import tempfile
        tmp = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8"); tmp.write("\n".join(names)); tmp.close()
        js = ('ObjC.import("Foundation"); var s=$.NSString.stringWithContentsOfFileEncodingError("%s", $.NSUTF8StringEncoding, null);'
              's.stringByApplyingTransformReverse($.NSStringTransformMandarinToLatin, false).js') % tmp.name
        res = subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, check=True).stdout.rstrip("\n").split("\n")
        os.unlink(tmp.name)
        assert len(res) == len(names), (len(res), len(names))
        with open(PINYIN_TSV, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n")
            for n, p in zip(names, res): w.writerow([n, (FIRST[n[0]] + " " + p.split(" ", 1)[1]) if n[0] in FIRST and " " in p else p])
        print("wrote %s: %d names" % (PINYIN_TSV, len(names)))
    if "--labels" in sys.argv:
        tr = {}
        for group in (["species"], ["moves"], ["items_gs", "items_rby"]):
            counts = {}; lst = [l for l in LISTS if l[0] == group[0]][0]; nrows = len(read_table(rom0, lst[1])[2])
            for name in group:
                for v, zh, py in entries(rom0, rows, name):
                    if is_machine(zh) and name.startswith("items"): continue
                    counts[letter(zh, py)] = counts.get(letter(zh, py), 0) + 1
            k = nrows - (1 if group[0].startswith("items") else 0)
            parts = split(counts, k)
            ALPHA = [c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if c not in "IUV"]   # no pinyin syllable starts with i/u/v
            for n, (lid, p) in enumerate(zip(lst[3], parts)):                      # labels cover A..Z without gaps
                a = "A" if n == 0 else ALPHA[ALPHA.index(parts[n - 1][-1]) + 1]
                b = "Z" if n == len(parts) - 1 else p[-1]
                tr[lid] = a if a == b else "%s～%s" % (a, b)
            if group[0].startswith("items"): tr[lst[3][-1]] = MACHINE_LABEL
            print(group, [("".join(p), sum(counts[l] for l in p)) for p in parts])
        with open(os.path.join(HERE, "data", "tr_library_index.py"), "w", encoding="utf-8") as f:
            f.write("# Library name-search row labels (pinyin initials), generated by tools/library_index.py --labels\nTR = {\n")
            for k in sorted(tr): f.write("%r: %r,\n" % (k, tr[k]))
            f.write("}\n")
        print("wrote data/tr_library_index.py")


if __name__ == "__main__":
    main()
