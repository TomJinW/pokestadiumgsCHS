#!/usr/bin/env python3
"""Observe which font (A-F) the game really uses for each string, then write the result into the TSVs.

For every sample the game is stopped at DrawText (0x80049454: a0=x a1=y a2=align a3=string) while the RDP command stream is traced.
A text line's glyph rectangles (TEXRECT, same top y) carry SETTIMG addresses; an address inside font slot N's glyph array
(text context record at ctx+12*N, slot order = archive order A..F) tells the font. Ground truth is the RDP stream, not the text context.

  ai_misc/venv/bin/python chs/classify.py [--steps 40] [--seed 1]   # explores and writes the observed fonts into the TSV font column
"""
import argparse, collections, csv, glob, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); PM = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(PM, "ares-ai", "python"))
from ares64 import Ares64  # noqa: E402

LETTERS = "ABCDEF"
def s32(v): return v - (1 << 32) if v >= (1 << 31) else v
u32 = lambda b, o=0: int.from_bytes(b[o:o + 4], "big")


def sample(e, obs):
    """Run 3 frames with DrawText trapped + RDP traced; add (text, letters) observations to obs."""
    e.events(); e.rdp_trace_start(); e.tick(3); e.rdp_trace_stop()
    draws = e.events(); rdp = e.rdp_commands()
    ctx = u32(e.read_bytes(0x128650, 4)) & 0x1FFFFFFF
    if not (0 < ctx < 0x7FFF00): return
    c = e.read_bytes(ctx, 0x90)
    slots = []                                              # (letter, glyph base, glyph bytes per slot, size)
    for n in range(6):
        w = int.from_bytes(c[n * 12:n * 12 + 2], "big"); h = int.from_bytes(c[n * 12 + 2:n * 12 + 4], "big"); g = u32(c, n * 12 + 8)
        if w and h and 0x80000000 <= g < 0x80800000: slots.append((LETTERS[n], g & 0x1FFFFFFF, w * h * 300))
    timg = None; rects = []
    for op, w in rdp:
        if op == 0x3D: timg = ((w[0] >> 21) & 7, w[1] & 0x1FFFFFF)
        elif op == 0x24 and timg and timg[0] == 3:           # IA texture rectangles = text glyphs
            xh, yh = ((w[1] >> 12) & 0xFFF) / 4, (w[1] & 0xFFF) / 4
            let = next((l for l, b, sz in slots if b <= timg[1] < b + sz), None)
            if let: rects.append((xh, yh, let))
    for ev in draws:
        a3 = ev.registers["a3"] & 0x1FFFFFFF
        if not (0 < a3 < 0x7FFF00): continue
        raw = e.read_bytes(a3, 96).split(b"\x00")[0]
        try: text = raw.decode("euc-jp")
        except Exception: continue
        if len(text) < 2: continue
        x, y, align = s32(ev.registers["a0"] & 0xFFFFFFFF), s32(ev.registers["a1"] & 0xFFFFFFFF), ev.registers["a2"] & 3
        nl = text.count("\n") + 1; span = 26 * max(len(l) for l in text.split("\n"))
        lo, hi = (x - 2, x + span) if align == 0 else ((x - span, x + span) if align == 1 else (x - span, x + 2))
        found = {l for rx, ry, l in rects if y - 1 <= ry <= y + 34 * nl and lo <= rx <= hi}
        if found: obs[text].update(found)


def update_tsvs(obs):
    paths = [p for p in sorted(glob.glob(os.path.join(HERE, "text", "*.tsv")))]
    allrows = []; hdr = None
    for p in paths:
        with open(p, encoding="utf-8", newline="") as f:
            rd = csv.reader(f, delimiter="\t"); h = next(rd)
            hdr = hdr or h
            allrows += list(rd)
    ix = {n: i for i, n in enumerate(hdr)}
    def unesc(s): return s.replace("\\n", "\n").replace("\\t", "\t").replace("\\\\", "\\")
    count_by_text = collections.Counter(unesc(r[ix["orig"]]) for r in allrows)
    hit = 0
    import re
    sys.path.insert(0, HERE); import build
    SH = re.compile(r"<COL1,PUSH,0,0,0,\d+>")
    obs = dict(obs)
    for k in list(obs):                              # a shadow copy (black wrapper) belongs to the same row as its body
        m = SH.match(k)
        if m:
            body = k[m.end():]
            body = body[:-10] if body.endswith("<COL1,POP>") else body
            obs.setdefault(body, set()); obs[body] = set(obs[body]) | set(obs[k])
    for r in allrows:
        t = unesc(r[ix["orig"]])
        if t not in obs and r[ix["zh"]].strip():
            t2 = build.norm_text(unesc(r[ix["zh"]]))        # observed in the translated ROM: match the translation
            if t2 in obs: t = t2
        if t in obs and obs[t]:
            old = [c for c in r[ix["font"]].replace(" ", "").split(",") if c in LETTERS] if r[ix["confidence"]] == "已观察" else []
            r[ix["font"]] = ",".join(sorted(set(old) | obs[t]))
            r[ix["confidence"]] = "已观察" if count_by_text[t] == 1 else "推测(同文)"
            hit += 1
    # write back grouped by kind of text (tools/categories.py); the font column carries the observations
    sys.path.insert(0, os.path.join(HERE, "tools")); from regroup_tsv import write_groups
    counts = write_groups(hdr, allrows)
    nf = sum(1 for r in allrows if any(c in LETTERS for c in r[ix["font"]]))
    print("updated %d rows; rows with an observed font: %d; files: %s" % (hit, nf, counts))


def main():
    if "--from-obs" in sys.argv:
        import json
        o = json.load(open(os.path.join(ROOT, "build_chs", "tour_obs.json")))
        update_tsvs({k: set(v) for k, v in o.items()}); return
    ap = argparse.ArgumentParser(); ap.add_argument("--steps", type=int, default=40); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--rom", default=os.path.join(PM, "Pocket Monsters Stadium GS (J) [!].z64"))
    a = ap.parse_args(); rnd = random.Random(a.seed)
    gb = os.path.join(PM, "ai_misc", "test", "gb", "dbg.gbc")
    obs = collections.defaultdict(set)
    with Ares64(a.rom, gb_rom=gb if os.path.exists(gb) else None, hidden=True, interpreter=True) as e:
        e.stop_on_hit(False); e.breakpoint(0x80049454, 4)
        e.tick(900); sample(e, obs)
        for step in range(a.steps):
            b = "A" if rnd.random() < 0.55 else rnd.choice(["Down", "Right", "Left", "Up", "B", "Start", "Down", "A"])
            e.button(b, 3); e.tick(rnd.randint(40, 140)); sample(e, obs)
            if step % 10 == 0: print("step", step, "frame", e.frame, "texts observed:", len(obs), flush=True)
    stats = collections.Counter(l for v in obs.values() for l in v)
    print("observed %d distinct strings; font usage:" % len(obs), dict(sorted(stats.items())))
    update_tsvs(obs)


if __name__ == "__main__":
    main()
