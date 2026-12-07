#!/usr/bin/env python3
"""Re-flow the Pokedex descriptions (B004/B005, GB translation) into the Stadium's 3 lines: join the text, then choose 2 break points that
balance the lines, prefer breaks right after punctuation, never leave a tiny last line, max W chars per line. Writes data/tr_dexflow.py."""
import os, sys, itertools
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
import build
W = 18; PUNCT = "，。、！？：；…）」』”"
def cuts_cost(t, cuts):
    n = len(t); edges = [0] + list(cuts) + [n]; ls = [edges[i + 1] - edges[i] for i in range(len(edges) - 1)]
    if max(ls) > W or min(ls) < 2: return None
    ideal = n / len(ls); cost = sum((x - ideal) ** 2 for x in ls) / len(ls) 
    for cut in cuts:
        if t[cut - 1] not in PUNCT: cost += 2.5                 # a break inside a word is the last resort
        if t[cut] in PUNCT: cost += 30.0                        # never start a line with punctuation
    if len(ls) > 1 and ls[-1] < 4: cost += 10
    return cost
def flow(t):
    n = len(t); best = None
    for k in ((3,) if n >= 14 else (2, 1)):                      # the Stadium's description box has 3 lines
        for cuts in itertools.combinations(range(1, n), k - 1):
            c = cuts_cost(t, cuts)
            if c is not None and (best is None or c < best[0]): best = (c, cuts)
    if best is None: return None
    edges = [0] + list(best[1]) + [n]; return "\n".join(t[edges[i]:edges[i + 1]] for i in range(len(edges) - 1))
out = {}; bad = []
for r in build.read_rows():
    if r["id"][:4] in ("B004", "B005") and r["zh"].strip():
        t = build.unesc(r["zh"]).replace("\n", "")
        f = flow(t)
        if f is None: bad.append(r["id"]); continue
        out[r["id"]] = f
open(os.path.join(HERE, "data", "tr_dexflow.py"), "w", encoding="utf-8").write("TR = " + repr(out).replace("', '", "',\n '") + "\n")
print(len(out), "re-flowed; could not fit:", bad)
