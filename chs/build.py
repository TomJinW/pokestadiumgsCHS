#!/usr/bin/env python3
"""Build the Chinese Pokemon Stadium GS (JP) ROM from the TSVs in chs/text.

  python build.py [--out build_chs/pokestadiumgs-jp-chs.z64] [--font-base 0x15337E0]

Pipeline: TSV (zh column) -> encode (kana/ascii: EUC-JP, hanzi: GB2312) -> rebuild text archive in place
          -> per-font glyph sets -> extended font files (+dense code->glyph map) -> PERS-SZP archive (relocated if larger)
          -> hook code in dead libultra space + two patched calls -> ROM header CRC.
Run with a Python that has Pillow + numpy + ipl3checksum (chs/requirements.txt); ipl3checksum may also come from ../.venv.
"""
import argparse, csv, glob, os, re, struct, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))
from common import *  # noqa: E402,F401,F403
from text_archive import ARCH, parse_archive, build_archive  # noqa: E402

BASEROM = os.path.join(ROOT, "baseroms", "jp", "baserom.z64")
FONT_ARCH = 0x4365F0                     # font package (6 PERS-SZP files); loader immediates at ROM 0x47FF4..0x48000
FONT_ARCH_END = 0x45B640
HOOK_ROM, HOOK_VRAM = 0x81C00, 0x80081000   # dead libultra code (rmonmem): never executed (checked over 4448 frames)
CALL_DRAW, CALL_WIDTH = 0x493AC, 0x47CD0    # jal 0x80046F9C sites -> chs_map_draw / chs_map_width
SYM_ROM = 0x82100                       # vram 0x80081500 (dead rmonmem)
# On-demand hanzi glyph cache (4 MB and 8 MB alike): chs_cache.s in dead rmon code (rmonmain..rmonbrk, ROM 0x82520..0x84100)
CACHE_ROM, CACHE_VRAM, CACHE_INFO, INFO_STRIDE = 0x82520, 0x80081920, 0x600, 0x30
GLYPH_BUF = 0x240                        # chs_cache.s DMA buffer size (a raw 24x24 original glyph)
# Cache slots per font. The font files hold no glyphs, only the width table + 1 blank glyph + N slots, so even large caches use
# less RAM than the Japanese files (E: 256 x 576 B = 147 KB vs 148 KB of original glyphs). N must exceed the distinct glyphs of
# one font drawn per frame: a lecture page draws the whole lecture (trainer-class lectures: up to 145 E glyphs, measured), the
# library lists up to ~150 C glyphs (+ the original kana/ASCII glyphs, which now use slots too).
CACHE_N = {"A": 128, "B": 128, "C": 256, "D": 192, "E": 256, "F": 128}
for _kv in filter(None, os.environ.get("CHS_CACHE_N", "").split(",")): CACHE_N[_kv.split("=")[0]] = int(_kv.split("=")[1])   # experiments
NAMES_ROM, PRESET_ROM, SPECIES_ROM = 0x81D00, 0x81E00, 0x84100     # vram 0x80081100 / 0x80081200 / 0x80083500 (dead rmonmem / rmonregs)
NAME_ENTRY_A, NAME_ENTRY_B = 0x61F10, 0x61FA8                       # entries of the GB-name->EUC converters 0x80061310 / 0x800613A8
GB_TABLE_ROM = 0x99860                                              # GB charset -> EUC u16 table (vram 0x80098C60)
STUB_A, STUB_B = 0x80081100, 0x8008110C
FONT_DIR = os.path.join(HERE, "fonts")    # chs/fonts: every font file the build uses (licenses + README there)
SHS_BOLD = os.path.join(FONT_DIR, "SourceHanSansCN-Bold.otf")

# font letter -> (cell w, cell h, hanzi body px, outline px)   (glyph cell sizes come from the original fonts)
FONT_SPECS = {"A": (16, 10, 10.0, 0.0), "B": (16, 12, 10.5, 0.9), "C": (16, 16, 14.0, 1.0),
              "D": (24, 20, 17.0, 1.2), "E": (24, 24, 20.0, 1.4), "F": (16, 16, 13.0, 0.0)}      # F: the Japanese F glyphs have (almost) no outline
LETTERS = "ABCDEF"
FONT_SPLIT_DEFAULT = "A=0x3FEDFD0"      # e.g. "F=0x3FEDFD0" (72 KB free at the ROM tail); same syntax in $CHS_SPLIT
# typeface: Source Han Sans CN Bold for now except D/E (C/F final typeface chosen at the end; Sarasa Mono was tried)
FONT_FILES = {l: SHS_BOLD for l in "ABCDEF"}
FONT_FILES["E"] = os.path.join(FONT_DIR, "ChillReunion_Round.otf")   # E's own glyphs, only with CHS_E_OWN=1 (E uses D's)
FONT_FILES["D"] = os.path.join(FONT_DIR, "ChillReunion_Sans.otf")    # D = ChillReunion Sans v2.7 (user's choice, final)
# TEMPORARY identification fonts (CHS_PROD_FONTS=1 switches back to Source Han Sans Bold): C = Source Han Sans Heavy,
# F = Source Han Sans Heavy without outline. D/E stay ChillReunion in both modes.
if not os.environ.get("CHS_PROD_FONTS"):
    _HEAVY = os.path.join(FONT_DIR, "SourceHanSansCN-Heavy.otf")
    FONT_FILES.update({"C": _HEAVY, "F": _HEAVY})
# Font B (battle text, 16x12 cell): Fusion Pixel 12px (SIL OFL), pixel-exact base + 1 px outline, bottom-flush like the Japanese glyphs
FUSION10_ZH = os.path.join(FONT_DIR, "fusion-pixel-10px-monospaced-zh_hans.bdf")
# A and B both use the 10px face (12px touches its neighbours at B's advance of 12); B gets a 1 px outline: ink x 1..10, outline 0..11
HAN_ADV = {"A": 11}      # hanzi advance per font (default: the original full-width advance); A: 9 px ink + 2 px gap
BSTYLE = os.environ.get("CHS_BSTYLE", "cross")     # bold (2 px strokes, no outline) | cross | shadow | none (outline of font B)
BDF_FONTS = {"B": (FUSION10_ZH, 2, 0 if BSTYLE in ("none", "bold") else 1, 1), "A": (FUSION10_ZH, 1, 0, 0)}      # (bdf, ink x offset, outline px, empty rows below the ink)
HANZI_ENTRIES = 72 * 94                  # GB2312 rows 0xB0..0xF7
MAP_ENTRIES = HANZI_ENTRIES + 3 * 94     # + symbol rows 0xA1..0xA3 (full-width digits / punctuation, see chs_sym.s)


def unesc(s): return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t", "\\": "\\"}.get(m.group(1), m.group(0)), s, flags=re.S)
def is_hanzi(ch):
    try: b = ch.encode("gb2312")
    except Exception: return False
    return len(b) == 2 and 0xB0 <= b[0] <= 0xF7


# Full-width digits / Chinese punctuation get codes in the unused EUC rows 0xA9..0xAB (JIS X 0208 has nothing there), so the game's own
# narrow proportional "!" / digit glyphs (which the original mapper would pick for rows 0xA1/0xA3) are never used for translations.
SYM_CHARS = "０１２３４５６７８９，。、！？：；（）～…—·“”‘’《》【】「」『』％＋－＝×÷＆＊／＃"
def sym_code(ch):
    k = SYM_CHARS.find(ch)
    return bytes([0xA9 + k // 94, 0xA1 + k % 94]) if k >= 0 else None


def fullwidth_digits(part): return "".join(chr(0xFF10 + ord(c) - 48) if "0" <= c <= "9" else c for c in part)


def norm_text(text):
    """Digits outside markup become full-width digits (rendered from the monospace font, fixed advance)."""
    out = []; pos = 0
    for m in TAG_RE.finditer(text):
        out.append(fullwidth_digits(text[pos:m.start()])); out.append(m.group(0)); pos = m.end()
    out.append(fullwidth_digits(text[pos:])); return "".join(out)


def enc_text(text):
    out = bytearray()
    for part in re.split(r"(<[^<>\x00]*>)", norm_text(text)):
        if part.startswith("<") and part.endswith(">"):
            try: out += part.encode("ascii")
            except UnicodeEncodeError: out += part.encode("euc-jp")      # a few original tags carry full-width digits (<LINE,７>)
            continue
        for ch in part:
            if ord(ch) < 0x80: out += ch.encode()
            elif is_hanzi(ch): out += ch.encode("gb2312")
            elif sym_code(ch): out += sym_code(ch)
            else:
                try: out += ch.encode("euc-jp")
                except UnicodeEncodeError: out += ch.encode("gb2312")      # e.g. middle dot, ellipsis: GB2312 symbol rows
    return bytes(out)


TAG_RE = re.compile(r"<[^<>\x00]*>|%[-+ 0#]*\d*[dsxXcu]|#\d+")


def check_tags(rid, orig, zh):
    """Embedded markup (<FACE,..> <COL1,..> <LINE,..> ... , %d-style formatters, #NN placeholders) must be identical."""
    a, b = TAG_RE.findall(orig), TAG_RE.findall(zh)
    if a != b: sys.exit("%s: markup differs\n   orig: %s\n   zh  : %s" % (rid, a, b))


def line_cols(text, zh=False):
    """Display width in half-width columns per line: full-width chars (kana/hanzi) = 2, ASCII = 1; markup is ignored.
    Hanzi cells have the same advance as the kana of the same font, so this ratio does not depend on scale (0.9-1.45x per site)."""
    if zh: text = norm_text(text)
    text = re.sub(r"<LINE[^<>]*>", "\n", text)
    text = TAG_RE.sub(lambda m: "00" if m.group(0).startswith("%") else "", text)
    return [sum(1 if ord(c) < 0x80 else 2 for c in l) for l in text.split("\n")]


def check_width(rid, orig, zh, strict):
    a, b = line_cols(orig), line_cols(zh, True)
    over = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if y > x]
    if len(b) > len(a): over.append(("lines", len(a), len(b)))
    if over:
        msg = "%s: wider than original %s" % (rid, over)
        if strict: sys.exit(msg)
        print("WARN width " + msg)
    return len(over)


_BF = None
SHORT_E = int(os.environ.get("CHS_SHORT_E", "12"))     # strings up to this many chars (titles, labels) also get the big title font E
def block_fonts(rid, orig=""):
    """Fonts that get the hanzi of an unclassified row: data/block_fonts.tsv (first/last block, fonts); default = C and D for short strings, D for long text."""
    global _BF
    if _BF is None:
        _BF = []
        for line in open(os.path.join(HERE, "data", "block_fonts.tsv"), encoding="utf-8").read().splitlines()[1:]:
            a, b, f = line.split("\t")[:3]; _BF.append((int(a[1:]), int(b[1:]), f.split(",")))
    if rid[0] == "B":
        k = int(rid[1:4])
        for a, b, f in _BF:
            if a <= k <= b: return f
    return (["C", "D", "E"] if len(orig) <= SHORT_E else ["C", "D"]) if len(orig) <= 12 else ["D"]       # short list/menu strings: C and D; long running text: D (dialogue font)


def build_name_tables(rom0):
    """Species names (token $78) and preset names (token $77, keys in this game's GB charset). Returns (species bytes, preset bytes, hanzi set)."""
    inv = {}
    for i in range(256):
        v = struct.unpack(">H", rom0[GB_TABLE_ROM + 2 * i:GB_TABLE_ROM + 2 * i + 2])[0]
        inv.setdefault(v, i)
    hanzi = set()
    species = bytearray(252 * 11)
    with open(os.path.join(HERE, "data", "pokemon_names.tsv"), encoding="utf-8") as f:
        for line in list(f)[1:]:
            c = line.rstrip("\n").split("\t")
            n = int(c[0]); name = c[1]
            if not 1 <= n <= 251: continue
            b = name.encode("gb2312")
            if len(b) > 10: sys.exit("species %d name too long: %s" % (n, name))
            species[n * 11:n * 11 + len(b)] = b; hanzi |= {ch for ch in name if is_hanzi(ch)}
    SHORT = dict(l.split("\t") for l in open(os.path.join(HERE, "data", "preset_short.tsv"), encoding="utf-8").read().splitlines()[1:])
    preset = bytearray(); skipped = []
    with open(os.path.join(HERE, "data", "jp_name_tokens.tsv"), encoding="utf-8") as f:
        for line in list(f)[1:]:
            jp, zh = line.rstrip("\n").split("\t")
            alias = {"リ": "り"}                          # the GB JP charset has no katakana RI; the hacks use hiragana RI
            try: key = bytes(inv[int.from_bytes(alias.get(ch, ch).encode("euc-jp"), "big")] for ch in jp) + b"\x50"
            except KeyError: skipped.append(jp); continue
            val = enc_text(zh)
            if len(val) > 10 and jp in SHORT: zh = SHORT[jp]; val = enc_text(zh)      # Stadium's name field holds 10 bytes: use the shortened name
            if len(val) > 10 or len(key) > 5: skipped.append(jp); continue
            preset += key.ljust(5, b"\x00") + val.ljust(11, b"\x00"); hanzi |= {ch for ch in zh if is_hanzi(ch)}
    preset += b"\x00" * 16
    assert len(preset) <= 0x290, "preset table too large for rmonmem"
    if skipped: print("preset name tokens not placed (too long / unmapped): %s" % ", ".join(skipped))
    return bytes(species), bytes(preset), hanzi


def read_rows(text_dir=None):
    rows = []
    for p in sorted(glob.glob(os.path.join(text_dir or os.path.join(HERE, "text"), "*.tsv"))):
        with open(p, encoding="utf-8", newline="") as f:
            rows += list(csv.DictReader(f, delimiter="\t"))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "build_chs", "pokestadiumgs-jp-chs.z64"))
    ap.add_argument("--font-base", type=lambda x: int(x, 0), default=0x15337E0,
                    help="ROM offset for a relocated font package (default: a 1MB 0xFF gap never read in 72,844 DMAs of random play)")
    ap.add_argument("--font-file", default=SHS_BOLD)
    ap.add_argument("--text-dir", default=os.path.join(HERE, "text"), help="directory with the TSVs (default chs/text)")
    ap.add_argument("--strict-width", action="store_true", help="treat width-estimate violations as errors (default: warn)")
    ap.add_argument("--debug", action="store_true",
                    help="also enable the game's debug features (debug display, title debug, battle select, debug menu on L+Up at the title), "
                         "written to <out>-debug.z64 (chs_debug.s)")
    ap.add_argument("--identity", action="store_true",
                    help="stage-2 check: ignore translations, apply no hook, and require the output to equal the base ROM")
    args = ap.parse_args()

    rom0 = open(BASEROM, "rb").read(); rom = bytearray(rom0)
    arch = parse_archive(rom0)
    rows = read_rows(args.text_dir)
    todo = [] if args.identity else [r for r in rows if r["zh"].strip()]
    # Shadow copies: the game draws many texts twice, the second time wrapped in <COL1,PUSH,0,0,0,100> ... [<COL1,POP>].
    # An untranslated row that is such a wrapped copy of a translated row gets the same translation (same wrapper).
    SHADOW_RE = re.compile(r"<COL1,PUSH,0,0,0,\d+>")
    by_orig = {unesc(r["orig"]): r for r in todo}
    TEXRUN = re.compile(r"(?:<TEX,\d+>)+")
    tex_index = {}          # orig with every <TEX,n> run replaced by \x00 -> row (the shadow draws icons black: different runs, same text)
    for oo, tt in by_orig.items():
        if TEXRUN.search(oo): tex_index.setdefault(TEXRUN.sub("\x00", oo), tt)
    def plain(s):           # text without any markup, digits folded to ASCII
        s = re.sub(r"<[^<>]*>", "", s)
        return "".join(chr(ord(c) - 0xFEE0) if "０" <= c <= "９" else c for c in s)
    plain_index = {}
    for oo, tt in by_orig.items(): plain_index.setdefault(plain(oo), tt)
    derived = 0; shadow_miss = []
    for r in rows:
        if args.identity or r["zh"].strip(): continue
        o = unesc(r["orig"])
        sm = SHADOW_RE.match(o)
        if not sm: continue
        SHADOW = sm.group(0)
        body, suffix = o[len(SHADOW):], ""
        if body.endswith("<COL1,POP>"): body, suffix = body[:-10], "<COL1,POP>"
        t = by_orig.get(body)
        zh_body = t["zh"] if t else None
        if not t:       # same text but different <TEX,n> runs: copy the translation and swap its runs, in order, for the shadow's runs
            runs = TEXRUN.findall(body); tt = tex_index.get(TEXRUN.sub("\x00", body)) if runs else None
            if tt and len(TEXRUN.findall(tt["zh"])) == len(runs):
                it = iter(runs); zh_body = TEXRUN.sub(lambda _m: next(it), tt["zh"]); t = tt
        if not t:       # shadow drops the colour tags and may use other digits / icon runs: match on bare text, rebuild its tags
            tt = plain_index.get(plain(body))
            if tt:
                z = re.sub(r"<COL[12],[^<>]*>", "", unesc(tt["zh"]))
                runs = TEXRUN.findall(body)
                if len(TEXRUN.findall(z)) == len(runs):
                    it = iter(runs); z = TEXRUN.sub(lambda _m: next(it), z)
                    if TAG_RE.findall(z) == TAG_RE.findall(body): zh_body = z; t = tt
        if t:
            d = dict(r); d["zh"] = SHADOW + zh_body + suffix; todo.append(d); derived += 1
        elif plain(body) in plain_index: shadow_miss.append(r["id"])
    if derived: print("shadow copies derived from translated rows: %d" % derived)
    if shadow_miss: print("WARN shadow copies whose markup could not be rebuilt (translate them in the TSV): %s" % ", ".join(shadow_miss))
    print("TSV rows: %d, translated: %d" % (len(rows), len(todo)))

    # ---- 1. text: replace strings, collect hanzi per font --------------------------------------------------
    chars = {l: set() for l in LETTERS}
    n_arch = n_code = 0
    for r in todo:
        zh = unesc(r["zh"]); check_tags(r["id"], unesc(r["orig"]), zh); check_width(r["id"], unesc(r["orig"]), zh, args.strict_width); new = enc_text(zh)
        fonts = sorted(set(c for c in re.split(r"[,\s]+", r["font"].strip().upper()) if c in LETTERS) | set(block_fonts(r["id"], unesc(r["orig"]))))   # the row's fonts + its block's
        for ch in set(norm_text(zh)):
            if is_hanzi(ch) or sym_code(ch):
                for l in fonts: chars[l].add(ch)
        rid = r["id"]
        if rid.startswith("B"):
            k, i = int(rid[1:4]), int(rid[5:9])
            cur = arch["blocks"][k]["strings"][i].decode("euc-jp")
            if cur != unesc(r["orig"]): sys.exit("TSV out of sync with ROM at %s: %r != %r" % (rid, cur, unesc(r["orig"])))
            arch["blocks"][k]["strings"][i] = new; n_arch += 1
        elif rid.startswith("C"):
            off = int(r["rom_offset"], 16); cap = int(r["capacity_bytes"])
            if len(new) > cap: sys.exit("%s: translation needs %d bytes, capacity %d" % (rid, len(new), cap))
            rom[off:off + cap + 1] = new + b"\x00" * (cap + 1 - len(new)); n_code += 1
    if os.environ.get("CHS_TEST_FONT"):      # test build: one font gets every hanzi, the others only the name hanzi (so the package fits the gap)
        tf = os.environ["CHS_TEST_FONT"]; allc = set().union(*chars.values())
        for l in LETTERS: chars[l] = set() if l != tf else allc
    if os.environ.get("CHS_PAD"):      # memory experiment: pad every font with N extra common hanzi
        pad = [bytes([0xB0 + i // 94, 0xA1 + i % 94]).decode("gb2312") for i in range(int(os.environ["CHS_PAD"]))]
        for l in LETTERS: chars[l] |= set(pad)
    orig_total = u32(rom0, ARCH + 8)
    built = build_archive(arch)
    REGION_TABLE_TEXT = 0x436478              # table of data-region start addresses; entry 2 = text package (0x1DD8000)
    REGION_NEXT = u32(rom0, 0x43647C)         # start of the next region (0x1EA8000): the package may grow downward into the padding before it
    PREV_END = 0x1D61D10                      # end of the previous region's data (the FF padding in front of the text package is free)
    assert u32(rom0, REGION_TABLE_TEXT) == ARCH
    if len(built) <= orig_total:
        t_start = ARCH
    else:
        t_start = (REGION_NEXT - len(built)) & ~0xFFF
        if t_start < ((PREV_END + 0xFFF) & ~0xFFF): sys.exit("text package (%d bytes) does not fit before 0x%X" % (len(built), REGION_NEXT))
        assert rom0[t_start:ARCH] == b"\xff" * (ARCH - t_start), "growth area in front of the text package is not all 0xFF"
        rom[ARCH:ARCH + orig_total] = b"\xff" * orig_total
        rom[REGION_TABLE_TEXT:REGION_TABLE_TEXT + 4] = p32(t_start)
    new_arch = bytearray(built)
    new_arch[8:12] = p32(max(len(built), orig_total) if t_start == ARCH else len(built))
    if t_start == ARCH: new_arch += b"\x00" * (orig_total - len(new_arch))
    rom[t_start:t_start + len(new_arch)] = new_arch
    print("text: %d archive strings, %d code strings replaced; package %d -> %d bytes%s" % (
        n_arch, n_code, orig_total, len(built), "" if t_start == ARCH else ", moved to ROM 0x%X (region table 0x%X updated)" % (t_start, REGION_TABLE_TEXT)))

    species_tab = preset_tab = b""
    if not args.identity:
        species_tab, preset_tab, name_chars = build_name_tables(rom0)
        for l in LETTERS: chars[l] |= name_chars
        print("name tokens: 251 species + %d preset names, %d distinct hanzi added to every font" % (preset_tab.count(b"\x50"), len(name_chars)))

    # ---- 2. fonts ------------------------------------------------------------------------------------------
    fontsets = {}; cache = {}
    E_FROM_D = not os.environ.get("CHS_E_OWN")          # default (user, 2026-12-06): font E draws everything with font D's glyphs (hanzi, symbols
                                                        # and the game's own kana/ASCII, 24x20 centred in its 24x24 cell) and D's widths; saves
                                                        # ~0.58 MB ROM.  CHS_E_OWN=1 builds E's own 24x24 glyphs (FONT_FILES["E"]) instead.
    if E_FROM_D: chars["D"] |= chars["E"]
    cnt = u32(rom0, FONT_ARCH + 12)
    ents = [(u32(rom0, FONT_ARCH + 0x10 + 16 * i), u32(rom0, FONT_ARCH + 0x14 + 16 * i)) for i in range(cnt)]
    blobs = [rom0[FONT_ARCH + o:FONT_ARCH + o + s] for o, s in ents]
    for li, l in enumerate(LETTERS):
        cs = sorted(chars[l], key=lambda c: (is_hanzi(c), c.encode("gb2312") if is_hanzi(c) else sym_code(c)))
        if not cs: continue
        w, h, body, outline = FONT_SPECS[l]
        size = w * h
        orig = pers_unpack(blobs[li])
        wt, glyphs = bytearray(orig[:0x100]), orig[0x100:0x100 + 257 * size]
        wt[255] = HAN_ADV.get(l, wt[80])                       # advance of every hanzi (the hook returns index 255 for them); VU's own width is irrelevant
        glyphs += b"\x00" * (257 * size - len(glyphs))
        # The font file in RAM = the original width table + 257 original glyphs + N empty cache slots; hanzi / symbol glyphs stay
        # in ROM (palette-packed IA8, lossless) and chs_cache.s copies them into a slot when drawn (chs/README.md, "glyph cache").
        if E_FROM_D and l == "E":
            fontsets[l] = "".join(cs); d = cache[LETTERS.index("D")]; dw, dh = FONT_SPECS["D"][:2]
            assert dw == w and dh <= h
            pad = (h - dh) // 2 * w; dsz = dw * dh                # D's original glyphs (same 257 indices as E's), padded to E's cell
            eorig = b"".join(b"\x00" * pad + d["orig"][i * dsz:(i + 1) * dsz] + b"\x00" * (size - pad - dsz) for i in range(257))
            wt = bytearray(d["wt"])                                  # D's advances, hanzi included
            cache[li] = dict(d, glyphs=b"", map=b"", share=LETTERS.index("D"), orig=eorig, n=CACHE_N[l], count=len(cs), pad=pad, srcpix=dsz)
            data = bytes(wt) + b"\x00" * ((CACHE_N[l] + 1) * size + 16); blob = pers_pack(data)
            print("font E: %d hanzi + the original glyphs drawn from font D's (%dx%d in a %dx%d cell, D's widths), file %d -> %d bytes" % (len(cs), dw, dh, w, h, len(orig), len(data)))
            blobs[li] = blob; continue
        gmap = bytearray(MAP_ENTRIES * 2); pix = []
        for i, ch in enumerate(cs):
            if is_hanzi(ch): b = ch.encode("gb2312"); idx = (b[0] - 0xB0) * 94 + (b[1] - 0xA1)
            else: b = sym_code(ch); idx = HANZI_ENTRIES + (b[0] - 0xA9) * 94 + (b[1] - 0xA1)
            gmap[idx * 2:idx * 2 + 2] = struct.pack(">H", i + 1)
            if l in BDF_FONTS and os.path.exists(BDF_FONTS[l][0]): I, A = glyph_ia_bdf(ch, BDF_FONTS[l][0], cell=(w, h), x0=BDF_FONTS[l][1], outline=BDF_FONTS[l][2], bottom_pad=BDF_FONTS[l][3], style=BSTYLE if l == "B" else "cross")
            else: I, A = glyph_ia(ch, FONT_FILES[l], cell=(w, h), body_px=body, outline_px=outline, em=not is_hanzi(ch))
            pix.append(bytes(((int(a) << 4) | int(c)) for a, c in zip(I.flatten(), A.flatten())))
        pal = sorted(set(b"".join(pix)))
        assert len(pal) <= 16, "font %s uses %d IA8 values; the glyph cache palette holds 16" % (l, len(pal))
        bpp = 1 if len(pal) <= 2 else 2 if len(pal) <= 4 else 4
        bpg = ((size * bpp + 7) // 8 + 1) & ~1                  # packed bytes per glyph (even, for PI DMA)
        assert bpg <= GLYPH_BUF, "font %s: %d bytes per packed glyph > DMA buffer" % (l, bpg)
        pos_of = {v: k for k, v in enumerate(pal)}; packed = bytearray()
        for g in pix:
            v = 0
            for px in g: v = (v << bpp) | pos_of[px]
            packed += (v << (bpg * 8 - size * bpp)).to_bytes(bpg, "big")
        fontsets[l] = "".join(cs)
        data = bytes(wt) + b"\x00" * ((CACHE_N[l] + 1) * size + 16)     # glyph 0 = blank, slots 1..N; + 16: the marker of chs_cache.s
        assert size <= GLYPH_BUF and size % 4 == 0
        cache[li] = dict(wt=bytes(wt), map=bytes(gmap), glyphs=bytes(packed), orig=bytes(glyphs[:257 * size]), bpg=bpg, bpp=bpp, n=CACHE_N[l], pal=bytes(pal), count=len(cs))
        blob = pers_pack(data)
        print("font %s: %d hanzi (%d-bit palette, %d B in ROM), file %d -> %d bytes (%+d B RAM: %d cache slots, no resident glyphs), packed %d -> %d bytes" % (
            l, len(cs), bpp, len(packed), len(orig), len(data), len(data) - len(orig), CACHE_N[l], len(blobs[li]), len(blob)))
        blobs[li] = blob
    # package: header {0,0,total,count} + entries {off,size,0,0} + blobs
    cnt_out = cnt
    pos = 0x10 + 16 * cnt_out; head_ents = []; body = bytearray()
    SPLIT = {}      # font letter -> ROM address of its own file (fonts are read one by one by offset, so a file can live in any free ROM area)
    for item in ([] if args.identity else filter(None, os.environ.get("CHS_SPLIT", FONT_SPLIT_DEFAULT).split(","))):
        k, v = item.split("="); SPLIT[k.strip()] = int(v, 0)
    for li, b in enumerate(blobs):
        if LETTERS[li] in SPLIT: head_ents.append((0, len(b))); continue          # offset patched below once the package start is known
        head_ents.append((pos, len(b))); body += b; pos += len(b)
    total = pos
    pkg = p32(0) + p32(0) + p32(total) + p32(cnt_out) + b"".join(p32(o) + p32(s) + p32(0) + p32(0) for o, s in head_ents) + bytes(body)
    orig_span = FONT_ARCH_END - FONT_ARCH
    if len(pkg) <= orig_span:
        rom[FONT_ARCH:FONT_ARCH + orig_span] = pkg + b"\x00" * (orig_span - len(pkg)); start = FONT_ARCH
        print("font package: %d bytes fits the original %d-byte slot (in place)" % (len(pkg), orig_span))
    else:
        start = args.font_base
        assert rom0[start:start + len(pkg)] == b"\xff" * len(pkg), "relocation target is not an all-0xFF gap"
        rom[start:start + len(pkg)] = pkg
        end = (start + len(pkg) + 15) & ~15
        # loader call: 0x8000482C(start, end, 1, 1): lui a0/a1 + addiu a1/a0 at ROM 0x47FF4..0x48000
        lui_addiu_patch(rom, 0x47FF4, 0x48000, start)
        lui_addiu_patch(rom, 0x47FF8, 0x47FFC, end)
        print("font package: %d bytes > %d, relocated to ROM 0x%X..0x%X (gap not read in 72,844 PI DMAs of random play; see README)" % (len(pkg), orig_span, start, end))

    for li, b in enumerate(blobs):                  # fonts placed outside the package: entry offset = address - package start
        l = LETTERS[li]
        if l not in SPLIT: continue
        addr = SPLIT[l]
        assert rom0[addr:addr + len(b)] == b"\xff" * len(b), "split target for font %s is not an all-0xFF gap" % l
        rom[addr:addr + len(b)] = b
        rom[start + 0x10 + 16 * li:start + 0x14 + 16 * li] = p32(addr - start)
        print("font %s: %d bytes placed separately at ROM 0x%X (entry offset 0x%X)" % (l, len(b), addr, addr - start))

    # ---- 2b. glyph cache data: per-font map (u16 glyph number + 1 per EUC code) and packed glyphs in free ROM areas -----
    if not args.identity:
        areas = [[args.font_base, 0x1638000, 0xFF], [0x1D61D10, t_start, 0xFF], [0x2573DE0, 0x258D000, 0xFF],
                 [0x16FB090, 0x1708000, 0xFF], [0x188A8CC, 0x1898000, 0xFF], [0x228A900, 0x2298000, 0xFF]]
        if start == FONT_ARCH: pass                                   # package in place: the old relocation gap is free
        else: areas[0][0] = start + len(pkg)
        if SPLIT: areas.append([max(SPLIT[k] + len(blobs[LETTERS.index(k)]) for k in SPLIT), 0x4000000, 0xFF])
        if t_start == ARCH: areas.append([(ARCH + len(built) + 0xF) & ~0xF, ARCH + orig_total, 0x00])     # zero padding of the text package
        def put(p, data, a):
            assert rom[p:p + len(data)] == bytes([a[2]]) * len(data), "free area at 0x%X is not free" % p
            rom[p:p + len(data)] = data; a[0] = p + len(data)
        def alloc(data, what):
            for a in sorted(areas, key=lambda a: a[1] - a[0]):        # smallest area that fits
                p = (a[0] + 0xF) & ~0xF
                if p + len(data) <= a[1]: put(p, data, a); return p
            sys.exit("glyph cache: no free ROM area for %s (%d bytes)" % (what, len(data)))
        def alloc_glyphs(data, bpg, what):                            # at most two pieces, split at a glyph boundary
            try: return alloc(data, what), len(data) // bpg, 0
            except SystemExit: pass
            a = max(areas, key=lambda a: a[1] - a[0]); p = (a[0] + 0xF) & ~0xF
            n1 = (a[1] - p) // bpg; put(p, data[:n1 * bpg], a)
            return p, n1, alloc(data[n1 * bpg:], what + " (part 2)")
        assert all(1 <= n <= 256 for n in CACHE_N.values()), "chs_cache.s keeps at most 256 slots per font"
        info = bytearray(6 * INFO_STRIDE); used = 0
        for li in sorted(cache, key=lambda li: -len(cache[li]["glyphs"])):
            d = cache[li]
            if "share" in d: m, g1, n1, g2 = cache[d["share"]]["at"]
            else:
                g1, n1, g2 = alloc_glyphs(d["glyphs"], d["bpg"], "glyphs %s" % LETTERS[li])
                m = alloc(d["map"], "map %s" % LETTERS[li]); d["at"] = (m, g1, n1, g2)
            o = alloc(d["orig"], "original glyphs %s" % LETTERS[li])
            info[INFO_STRIDE * li:INFO_STRIDE * (li + 1)] = (p32(m) + p32(g1) + p32(g2) + struct.pack(">HHHHBxxx", min(n1, 0xFFFF), d["bpg"], d["n"], 0, d["bpp"])
                                                             + p32(o) + struct.pack(">HH", d.get("pad", 0), d.get("srcpix", 0)) + d["pal"].ljust(16, b"\x00"))
            used += len(d["map"]) + len(d["glyphs"]) + len(d["orig"])
        print("glyph cache data: %d bytes in free ROM areas; left: %s" % (used, ", ".join("0x%X..0x%X" % (a[0], a[1]) for a in areas if a[1] > a[0])))

    # ---- 3. code hook ----------------------------------------------------------------------------------------
    if args.identity:
        assert bytes(rom) == bytes(rom0), "identity rebuild differs from the base ROM (%d bytes)" % sum(1 for a, b in zip(rom0, rom) if a != b)
        print("IDENTITY OK: rebuilt text archive and font package are byte-identical to the base ROM (%d bytes)" % len(rom)); return
    hook = open(os.path.join(HERE, "chs_patch.bin"), "rb").read()
    assert rom0[HOOK_ROM:HOOK_ROM + len(hook)] == b"\x00" * len(hook) or rom0[HOOK_ROM:HOOK_ROM + 4] != b"\x00\x00\x00\x00"
    assert len(hook) <= NAMES_ROM - HOOK_ROM, "chs_patch.bin runs into chs_names"
    rom[HOOK_ROM:HOOK_ROM + len(hook)] = hook
    jal_target(rom, CALL_DRAW, HOOK_VRAM)
    jal_target(rom, CALL_WIDTH, HOOK_VRAM + 8)
    shook = open(os.path.join(HERE, "chs_sym.bin"), "rb").read()
    assert 0x81C00 <= SYM_ROM and SYM_ROM + len(shook) <= 0x82520, "symbol hook leaves the dead rmonmem area"
    rom[SYM_ROM:SYM_ROM + len(shook)] = shook
    chook = bytearray(open(os.path.join(HERE, "chs_cache.bin"), "rb").read())
    assert CACHE_ROM + len(chook) <= 0x84100 and rom0[CACHE_ROM:CACHE_ROM + 8] != b"\x00" * 8, "glyph cache code leaves the dead rmon area"
    chook[CACHE_INFO:CACHE_INFO + len(info)] = info
    rom[CACHE_ROM:CACHE_ROM + len(chook)] = chook
    # Chinese names back to the GB cart: the EUC -> GB converter 0x80061508 enters chs_name_rev (chs_cache.s +0x480), which
    # turns our Chinese species / preset names back into $78 / $77 tokens (the original converter wrote them as empty names).
    REV_ENTRY = 0x80061508 - 0x7FFFF400
    assert u32(rom0, REV_ENTRY) == 0x27BDFFF0 and u32(rom0, REV_ENTRY + 4) == 0xAFB2000C, "EUC->GB converter entry changed"
    rom[REV_ENTRY:REV_ENTRY + 8] = p32(0x08000000 | (((CACHE_VRAM + 0x480) >> 2) & 0x03FFFFFF)) + p32(0)
    # GB-screen text (GB Tower menu): the fragment at ROM 0x14B5130 calls the mapper 0x80046F9C itself at +0x20F0 / +0x2118
    # (not in its relocation table) -> chs_map_gb (chs_cache.s +0x800): every glyph of that renderer through the cache.
    for site in (0x14B5130 + 0x20F0, 0x14B5130 + 0x2118):
        assert u32(rom0, site) == 0x0C011BE7, "GB text call site changed"
        rom[site:site + 4] = p32(0x0C000000 | (((CACHE_VRAM + 0x800) >> 2) & 0x03FFFFFF))
    import library_index                       # library name search: pinyin rows instead of kana rows (tools/library_index.py)
    for at, data in library_index.tables(rom0, library_index.rows_by_id()).items(): rom[at:at + len(data)] = data
    for at, data in library_index.dex_order(rom0, library_index.rows_by_id()).items(): rom[at:at + len(data)] = data
    nhook = open(os.path.join(HERE, "chs_names.bin"), "rb").read()
    rom[NAMES_ROM:NAMES_ROM + len(nhook)] = nhook
    rom[PRESET_ROM:PRESET_ROM + len(preset_tab)] = preset_tab
    rom[SPECIES_ROM:SPECIES_ROM + len(species_tab)] = species_tab
    for entry, stub in ((NAME_ENTRY_A, STUB_A), (NAME_ENTRY_B, STUB_B)):
        assert u32(rom0, entry) == 0x90A20000 and u32(rom0, entry + 4) == 0x24070050, "converter entry %X changed" % entry
        rom[entry:entry + 4] = p32(0x08000000 | ((stub >> 2) & 0x03FFFFFF)); rom[entry + 4:entry + 8] = p32(0)

    # ---- 4. header CRC and output ------------------------------------------------------------------------------
    import glob as g, json
    try:
        import ipl3checksum                     # pip install ipl3checksum
    except ImportError:                         # or the decomp's own .venv (lib/python3.x on macOS/Linux, Lib on Windows)
        sys.path += g.glob(os.path.join(ROOT, ".venv", "lib", "python*", "site-packages")) + g.glob(os.path.join(ROOT, ".venv", "Lib", "site-packages"))
        import ipl3checksum

    built = []                                   # (rom path, patch path, rom bytes, patch bytes) for build_chs/README.md

    def write(rom, out):
        crc1, crc2 = ipl3checksum.calculateChecksum(bytes(rom), ipl3checksum.detectCIC(bytes(rom)))
        rom[0x10:0x18] = p32(crc1) + p32(crc2)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "wb").write(rom)
        diff = sum(1 for a, b in zip(rom0, rom) if a != b)
        print("wrote %s (%d bytes, %d bytes differ from the base ROM, CRC %08X %08X)" % (out, len(rom), diff, crc1, crc2))
        import make_bps                          # release patch next to the ROM (BPS: IPS cannot address past 16 MB)
        patch = make_bps.make(bytes(rom0), bytes(rom))
        assert make_bps.apply(bytes(rom0), patch) == bytes(rom), "BPS patch does not reproduce the ROM"
        bps = os.path.splitext(out)[0] + ".bps"
        open(bps, "wb").write(patch)
        built.append((out, bps, bytes(rom), patch))
        print("wrote %s (%d bytes, checked)" % (bps, len(patch)))

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    json.dump(fontsets, open(os.path.join(os.path.dirname(args.out), "fontsets.json"), "w", encoding="utf-8"), ensure_ascii=False)
    write(rom, args.out)                         # the normal Chinese build

    # ---- 5. --debug: a second ROM with the game's debug features on (chs_debug.s) -------------------------------
    # A per-frame stub does what the Japanese GameShark codes of the debug features do; the normal ROM is not affected.
    if args.debug:
        DEBUG_ROM, DEBUG_VRAM, DEBUG_SITE = 0x82200, 0x80081600, 0x8B24      # stub in dead rmonmem; call site = main loop 0x80007F24
        dbg = open(os.path.join(HERE, "chs_debug.bin"), "rb").read()
        assert DEBUG_ROM + len(dbg) <= 0x82520, "debug stub leaves the dead rmonmem area"
        assert u32(rom0, DEBUG_SITE) == 0x3C0C8009 and u32(rom0, DEBUG_SITE + 4) == 0x8D8C8B10, "debug hook site changed"
        drom = bytearray(rom)
        drom[DEBUG_ROM:DEBUG_ROM + len(dbg)] = dbg
        jal = lambda a: p32(0x0C000000 | ((a >> 2) & 0x03FFFFFF))
        drom[DEBUG_SITE:DEBUG_SITE + 8] = jal(DEBUG_VRAM) + p32(0)
        # title debug list: TITL fragment (ROM 0x10E7C0) +0x165C "andi t7,t6,2; bnez t7,+4; move a2,0" ->
        # "jal chs_title_dbg; move a2,0; bnez t7,+3" (none of the three words is in TITL's relocation table)
        TITL_SITE = 0x10E7C0 + 0x165C
        assert rom0[0x10E7C8:0x10E7D0] == b"FRAGMENT" and [u32(rom0, TITL_SITE + 4 * i) for i in range(3)] == \
            [0x31CF0002, 0x15E00004, 0x00003025], "TITL hook site changed"
        drom[TITL_SITE:TITL_SITE + 12] = jal(DEBUG_VRAM + 0x40) + p32(0x00003025) + p32(0x15E00003)
        # scene 0x0C (func_800673D0 = "jr ra; nop" in retail) -> j chs_dbg_scene: the tool menu and the tools
        SCENE_C = 0x800673D0 - 0x7FFFF400
        assert u32(rom0, SCENE_C) == 0x03E00008 and u32(rom0, SCENE_C + 4) == 0, "scene 0x0C stub changed"
        drom[SCENE_C:SCENE_C + 8] = p32(0x08000000 | (((DEBUG_VRAM + 0x80) >> 2) & 0x03FFFFFF)) + p32(0)
        # the debug display shows nothing: chs_debug.s clears D_80088B14 (memory line), and the main loop's calls of the bottom part become nops,
        # func_8000B010 (MAXA / CPU / RCP numbers, 0x80007F34) and func_8000AEA0 (meter bars, 0x80007F60) (user, 2026-12-06)
        for site, op in ((0x80007F34, 0x0C002C04), (0x80007F60, 0x0C002BA8)):
            assert u32(rom0, site - 0x7FFFF400) == op, "meter call site changed"
            drom[site - 0x7FFFF400:site - 0x7FFFF400 + 4] = p32(0)
        print("debug build: debug stubs at ROM 0x%X (%d bytes): per-frame, title L+Up debug list, tool scene 0x0C"
              % (DEBUG_ROM, len(dbg)))
        write(drom, os.path.splitext(args.out)[0] + "-debug.z64")
    import patch_readme                          # Chinese notes for the patches, with the checksums of this build
    patch_readme.write(os.path.dirname(os.path.abspath(args.out)), bytes(rom0), built, ROOT)

if __name__ == "__main__":
    main()
