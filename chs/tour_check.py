#!/usr/bin/env python3
"""Deterministic (JIT) random-walk tour of the built ROM: at every sample DrawText is trapped and the RDP stream says which font drew the line.
Reports (a) glyph coverage: hanzi drawn in a font whose charset (build_chs/fontsets.json) lacks it, (b) text -> fonts observations
(merged into build_chs/tour_obs.json; `python classify.py --from-obs` writes them into the TSV font column).
  ai_misc/venv/bin/python chs/tour_check.py [--seed 1] [--steps 200] [--rom X]"""
import argparse, collections, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); PM = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(PM, "ares-ai", "python")); sys.path.insert(0, os.path.join(HERE, "tools"))
from ares64 import Ares64  # noqa: E402
from textcodec import decode_game  # noqa: E402
u32 = lambda b, o=0: int.from_bytes(b[o:o + 4], "big")
s32 = lambda v: v - (1 << 32) if v >= (1 << 31) else v


def sample(e, obs, fs):
    e.events(); e.rdp_trace_start(); e.tick(3); e.rdp_trace_stop()
    draws = e.events(); rdp = e.rdp_commands()
    ctx = u32(e.read_bytes(0x128650, 4)) & 0x1FFFFFFF
    if not (0 < ctx < 0x7FFF00): return 0
    c = e.read_bytes(ctx, 0x90); slots = []
    for n in range(6):
        w = int.from_bytes(c[n*12:n*12+2], "big"); h = int.from_bytes(c[n*12+2:n*12+4], "big"); g = u32(c, n*12+8)
        if w and h and 0x80000000 <= g < 0x80800000: slots.append(("ABCDEF"[n], g & 0x1FFFFFFF, w * h * 300))
    timg = None; rects = []
    for op, w in rdp:
        if op == 0x3D: timg = ((w[0] >> 21) & 7, w[1] & 0x1FFFFFF)
        elif op == 0x24 and timg and timg[0] == 3:
            xh, yh = ((w[1] >> 12) & 0xFFF) / 4, (w[1] & 0xFFF) / 4
            let = next((l for l, b, sz in slots if b <= timg[1] < b + sz), None)
            if let: rects.append((xh, yh, let))
    n = 0
    for ev in draws:
        a3 = ev.registers["a3"] & 0x1FFFFFFF
        if not (0 < a3 < 0x7FFF00): continue
        raw = e.read_bytes(a3, 160).split(b"\x00")[0]
        text = decode_game(raw)
        if len(text) < 2 or any(ord(c) < 0x20 and c != "\n" for c in text): continue      # not text (binary buffer)
        x, y, align = s32(ev.registers["a0"] & 0xFFFFFFFF), s32(ev.registers["a1"] & 0xFFFFFFFF), ev.registers["a2"] & 3
        nl = text.count("\n") + 1; span = 26 * max(len(l) for l in text.split("\n"))
        lo, hi = (x - 2, x + span) if align == 0 else ((x - span, x + span) if align == 1 else (x - span, x + 2))
        found = {l for rx, ry, l in rects if y - 1 <= ry <= y + 34 * nl and lo <= rx <= hi}
        if found: obs[text].update(found); n += 1
    return n


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--steps", type=int, default=200)
    ap.add_argument("--rom", default=os.path.join(ROOT, "build_chs", "pokestadiumgs-jp-chs.z64"))
    ap.add_argument("--shots", help="directory: save one screenshot the first time each font is seen"); ap.add_argument("--cbias", type=int, default=1, help="weight of the C buttons in the random walk (battle moves)"); ap.add_argument("--prefix", default="Start:200,A:300,A:400,A:400", help="deterministic opening button script")
    a = ap.parse_args(); rnd = random.Random(a.seed)
    fs = json.load(open(os.path.join(ROOT, "build_chs", "fontsets.json")))
    obs = collections.defaultdict(set); shot = set()
    if a.shots: os.makedirs(a.shots, exist_ok=True)
    gb = os.path.join(PM, "ai_misc", "test", "gb", "dbg.gbc")
    if os.path.abspath(a.rom) == os.path.abspath(os.path.join(ROOT, "build_chs", "pokestadiumgs-jp-chs.z64")):
        # never run on the ROM the user plays (the game writes its save next to the ROM): use a throwaway copy with an empty save
        import shutil; os.makedirs("/tmp/acc", exist_ok=True); shutil.copy(a.rom, "/tmp/acc/tour.z64"); a.rom = "/tmp/acc/tour.z64"
    for f in __import__("glob").glob(os.path.splitext(a.rom)[0] + ".*"):
        if a.rom.startswith("/tmp/acc/") and not f.endswith(".z64"): os.remove(f)
    if a.rom.startswith("/tmp/acc/"):      # pristine GB cart save too
        import shutil
        for f in __import__("glob").glob("/tmp/acc/tgb.*"): os.remove(f)
        shutil.copy(os.path.join(PM, "ai_misc", "test", "gb_pristine", "dbg.gbc"), "/tmp/acc/tgb.gbc")
        shutil.copy(os.path.join(PM, "ai_misc", "test", "gb_pristine", "dbg.ram"), "/tmp/acc/tgb.ram"); gb = "/tmp/acc/tgb.gbc"
    with Ares64(a.rom, gb_rom=gb if os.path.exists(gb) else None, hidden=True, deterministic=True) as e:
        e.stop_on_hit(False); e.breakpoint(0x80049454, 4); e.tick(900)
        for t in a.prefix.split(","):
            name, _, w = t.partition(":"); e.button(name, 4); e.tick(int(w or 200))
        for step in range(a.steps):
            b = "A" if rnd.random() < 0.4 else rnd.choice(["Down", "Right", "Left", "Up", "B", "Down", "A", "Start"] + ["C-Left", "C-Up", "C-Down", "C-Right"] * a.cbias)
            e.button(b, rnd.choice([3, 3, 3, 60]) if b.startswith("C-") else 3)       # a held C button shows the move list in battle
            for _ in range(rnd.randint(2, 6)): sample(e, obs, fs)
            e.tick(rnd.randint(20, 120)); sample(e, obs, fs)
            if a.shots:
                for f in "ABCDEF":
                    if f not in shot and any(f in v for v in obs.values()): shot.add(f); e.screenshot(os.path.join(a.shots, "font_%s.png" % f)); print("screenshot for font", f, flush=True)
            if step % 20 == 0: print("step", step, "frame", e.frame, "texts", len(obs), flush=True)
    path = os.path.join(ROOT, "build_chs", "tour_obs.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    for k, v in old.items(): obs[k] |= set(v)
    json.dump({k: sorted(v) for k, v in obs.items()}, open(path, "w"), ensure_ascii=False)
    miss = collections.defaultdict(collections.Counter)
    for text, fonts in obs.items():
        for f in fonts:
            for ch in text:
                if 0x4E00 <= ord(ch) <= 0x9FFF and ch not in fs.get(f, ""): miss[f][ch] += 1
    print("observed %d distinct texts; fonts: %s" % (len(obs), dict(collections.Counter(f for v in obs.values() for f in v))))
    for f in sorted(miss): print("MISSING glyphs in font %s (%d): %s" % (f, len(miss[f]), "".join(miss[f])))
    if not miss: print("no missing glyphs among the observed texts")


if __name__ == "__main__":
    main()
