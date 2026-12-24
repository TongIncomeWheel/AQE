"""Second pass on completeness: names prep.py dropped by its market-value shortcut that still traded $23.8M+ a day at $5+ while moving 4%+.
python3 prep2.py RAW   (RAW/missed.json = those names)  -> adds the ones that are not a renamed twin of a kept name to keep.json; writes added.json"""
import json, sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
R = Path(sys.argv[1]); f = lambda t: R / "prices" / f"{t.replace('/', '_')}.json"
def key(t):
    j = json.loads(f(t).read_text()); return t, [(x[0], round(x[4], 2), int(x[5] or 0)) for x in j if x[0][8:] == "15"] if isinstance(j, list) else []
if __name__ == "__main__":
    keep, miss = json.loads((R / "rawnames.json").read_text()), json.loads((R / "missed.json").read_text())
    with Pool(4) as p: K = dict(p.map(key, keep + miss, chunksize=32))
    own = {}; [own.setdefault(k, t) for t in keep for k in K[t]]; add, twin = [], []
    for t in miss:
        n = Counter(own[k] for k in K[t] if k in own).most_common(1)
        if n and n[0][1] >= .8 * len(K[t]) and n[0][1] >= 5: twin.append((t, n[0][0]))
        else: add.append(t); [own.setdefault(k, t) for k in K[t]]
    (R / "added.json").write_text(json.dumps(add)); (R / "keep.json").write_text(json.dumps(sorted(set(json.loads((R / "keep.json").read_text())) | set(add))))
    (R / "rawnames.json").write_text(json.dumps(sorted(set(keep) | set(add)))); print("added", len(add), "| twins left out", len(twin), twin[:12])
