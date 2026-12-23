"""After the price pull: which names can matter for list B.   python3 prep.py RAW   -> keep.json, prep_counts.json
Drops warrants, units, rights, preferreds and notes; the renamed twin of a live stock (same closes and volumes); names never a mover from 2021;
and names whose market value cannot have reached $2B (today's value scaled to their highest price, with half as much again for buybacks)."""
import json, sys
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from run_test import BADNAME, frame, START
import pandas as pd
R = Path(sys.argv[1]); L = json.loads((R / "list.json").read_text())
def one(t):
    try: j = json.loads((R / "prices" / f"{t.replace('/', '_')}.json").read_text())
    except FileNotFoundError: return t, "not pulled", None
    if BADNAME.search(L[t]["companyName"] or "") or "-WT" in t or "-WS" in t or "-UN" in t or "-P" in t: return t, "not common stock", None
    if not isinstance(j, list) or len(j) < 260: return t, "under 260 bars", None
    d = frame(j, t); c, h, l = (d[k].to_numpy(float) for k in ("close", "high", "low")); pc = np.r_[c[0], c[:-1]]
    atr = pd.Series(np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))).rolling(14).mean().to_numpy() / c * 100
    late = (d.date >= START).to_numpy(); mv = late & (atr >= 4) & (atr <= 15) & (c >= 5)
    key = [
        (str(x)[:10], round(a, 2), int(v)) for x, a, v in zip(d.date, c, d.volume.fillna(0)) if x.day == 15]
    if not mv.any(): return t, "never a mover", key
    cap, px = L[t]["marketCap"] or 0, L[t]["price"] or 0
    if cap and px and cap * c[late].max() / px * 1.5 < 2e9: return t, "never near $2B", key
    return t, "candidate", key
if __name__ == "__main__":
    with Pool(4) as p: res = p.map(one, sorted(L), chunksize=32)
    own = defaultdict(list); st = {t: s for t, s, _ in res}; nk = {}
    for t, s, k in res:
        nk[t] = len(k or [])
        for x in k or []: own[x].append(t)
    pair = Counter((a, b) for v in own.values() if 1 < len(v) < 6 for a in v for b in v if a != b)
    act = lambda t: (L[t]["active_flag"] == "true", nk[t], t)
    for (a, b), n in pair.items():
        if n >= 5 and n >= .8 * min(nk[a], nk[b]) and act(a) < act(b) and st[a] == "candidate": st[a] = "renamed twin"
    keep = sorted(t for t, s in st.items() if s == "candidate"); (R / "keep.json").write_text(json.dumps(keep))
    out = {"status": dict(Counter(st.values())), "kept_active": sum(L[t]["active_flag"] == "true" for t in keep), "kept_inactive": sum(L[t]["active_flag"] != "true" for t in keep)}
    (R / "prep_counts.json").write_text(json.dumps(out)); print(out)
