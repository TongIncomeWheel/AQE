"""Checks for the track record's verdict (daily_scan/track.py: luck_range, verdict). Run before changing either.

    python aqev2/daily_scan/research/track_verdict_check.py      (repo root; a few minutes: replays the set-ups over history)

1. Same input, same output (fixed seed).
2. Fewer than 10 finished windows: every verdict is "Too early to tell".
3. A made-up record that matches the ladder exactly reads "In line"; one far below reads "Worse".
4. On the backtest itself (research/track_ranges.py): the range built from one half of history; how often the other
   half's runs of 10 and 20 scan days fall inside it. Target about 90%; measured 74% (markets change between periods).
5. Every verdict on today's live file.
Prints the figures; nothing is written.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import track as T  # noqa: E402


def fake(n_days, per_day, up_rate, dn_rate, seed=1):
    rng = np.random.default_rng(seed)
    out = []
    for d in range(n_days):
        # a shared day effect so stocks on one day move together
        shock = rng.normal(0, 0.12)
        for _ in range(per_day):
            out.append({"date": f"D{d:03d}", "full_window": True,
                        "up_day": 1 if rng.random() < min(1, max(0, up_rate + shock)) else None,
                        "down_day": 1 if rng.random() < min(1, max(0, dn_rate - shock)) else None})
    return out


def main():
    # 1 determinism
    rec = fake(8, 5, 0.45, 0.50)
    a, b = T.verdict(rec, 45, 50, "Flush"), T.verdict(rec, 45, 50, "Flush")
    print("1 same input, same output:", a == b, a["word"], a.get("rise_range"), a.get("drop_range"))
    # 2 too early
    print("2 nine closed windows:", T.verdict(fake(3, 3, 0.45, 0.5), 45, 50, "Flush")["word"])
    # 3 synthetic
    exact = []
    for d in range(10):   # 50 cases: exactly 45% up and 50% down overall, spread over 10 days
        for i in range(5):
            j = d * 5 + i
            exact.append({"date": f"D{d}", "full_window": True, "up_day": 1 if j % 20 < 9 else None,
                          "down_day": 1 if j % 2 == 0 else None})
    print("3a matches the ladder:", T.verdict(exact, 45, 50, "Flush")["word"])
    mild = fake(10, 5, 0.10, 0.85, seed=3)
    v0 = T.verdict(mild, 45, 50, "Flush")
    print("3b' 10 days well below (14% vs 45%):", v0["word"], "- inside what 10-day stretches of Flush did in our own history")
    low = fake(20, 5, 0.0, 1.0, seed=3)
    v = T.verdict(low, 45, 50, "Flush")
    print("3b far below (20 days, nothing reaches +15%, nearly all fall 10%):", v["word"], "|", v["sentence"])
    # 4 split-history check of the range (built by research/track_ranges.py)
    r = json.loads((HERE / "pack" / "track_ranges.json").read_text(encoding="utf-8"))
    print(f"4 range from one half of history; the other half's 10- and 20-day runs fell inside it "
          f"{r['check']['inside_pct']}% of the time ({r['check']['runs']} runs). For comparison, resampling single scan "
          f"days instead of runs held only 29% (the first version of this check).")
    # 5 the live file: every verdict today
    t = json.loads((HERE.parent / "dist" / "track.json").read_text(encoding="utf-8"))
    print("5 today:", sorted({x["verdict"]["word"] for x in t["by_rank"]} | {t["verdict_all"]["word"], t["verdict_picks"]["word"]}))

if __name__ == "__main__":
    main()
