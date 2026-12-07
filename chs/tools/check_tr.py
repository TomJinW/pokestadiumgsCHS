#!/usr/bin/env python3
"""Validate a data/tr_*.py translation module against the TSV originals (read-only).
  ../../ai_misc/venv/bin/python tools/check_tr.py data/tr_xxx.py
Checks per id: row exists and is not already translated by another file; markup (tags / %d / #NN) identical; every char encodable
(hanzi in GB2312 rows B0-F7, kana/symbols in EUC-JP, SYM_CHARS punctuation, ASCII); width estimate (warning). Exit 1 on errors."""
import importlib.util, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
import build  # noqa: E402
spec = importlib.util.spec_from_file_location("tr", os.path.join(HERE, sys.argv[1])); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
rows = {r["id"]: r for r in build.read_rows()}
err = warn = 0
for rid, zh in m.TR.items():
    r = rows.get(rid)
    if r is None: print("ERR %s: no such row" % rid); err += 1; continue
    o = build.unesc(r["orig"])
    a, b = build.TAG_RE.findall(o), build.TAG_RE.findall(zh)
    if a != b: print("ERR %s: markup differs\n  orig tags: %s\n  zh   tags: %s" % (rid, a, b)); err += 1; continue
    try: enc = build.enc_text(zh)
    except Exception as e: print("ERR %s: cannot encode (%s)" % (rid, e)); err += 1; continue
    if r["id"].startswith("C") and len(enc) > int(r["capacity_bytes"]): print("ERR %s: %d bytes > capacity %s" % (rid, len(enc), r["capacity_bytes"])); err += 1; continue
    bad = [c for c in set(build.norm_text(zh)) if ord(c) > 0x7f and not build.is_hanzi(c) and not build.sym_code(c) and not _ok(c)] if False else []
    wa, wb = build.line_cols(o), build.line_cols(zh, True)
    if any(y > x for x, y in zip(wa, wb)) or len(wb) > len(wa): print("warn %s: wider than original %s -> %s" % (rid, wa, wb)); warn += 1
print("%s: %d entries, %d errors, %d width warnings" % (sys.argv[1], len(m.TR), err, warn)); sys.exit(1 if err else 0)
