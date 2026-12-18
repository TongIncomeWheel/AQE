"""FINDINGS ONLY: what the archive set-up graders (daily_scan/setups.py) read for BB, PANW and NTSK on 15-17 Dec 2026, and
what three loosenings would change. Nothing here edits setups.py; each loosening is applied to a copy in memory.

    python aqev2/daily_scan/research/grader_loosening_2026-12-18.py [--panel P] [--out pack/grader_loosening_2026-12-18.json]

Run on 18 Dec BEFORE warn_parabolic was rewritten to his four conditions (v1 proposal line 98). The saved pack keeps
that run. Rerun today, L3 changes nothing: the four-condition warning no longer fires for BB on 16-17 Dec at all.

Loosenings (asked by the conductor, 18 Dec):
  L1  the VCP's 10-session minimum base (setups.py IMPL_VCP_MIN_BASE_BARS) cut to 5
  L2  the base counter (setups.py count_bases: every 10% swing since the 1-year low that was later exceeded) read as a
      young trend (base 1), so the young-trend / first-or-second-flag checks pass
  L3  the parabolic warning only when BOTH the up-day streak and the stretch above the 50-day pass (today either one)
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve()
AQ = HERE.parents[2]
ROOT = HERE.parents[3]
sys.path.insert(0, str(AQ / "daily_scan"))
NAMES, DAYS = ("BB", "PANW", "NTSK"), ("2026-12-15", "2026-12-16", "2026-12-17")


def grade(SU, df, spy):
    g = SU.grade_ticker(df, rs_rank=90.0, in_theme=True, earnings_dates=set(), spy_close=spy)
    return [{"setup": x["setup"], "status": x["status"], "fails": x.get("fails") or []} for x in g]


def fresh(l1=False, l2=False, l3=False):
    import setups  # noqa: PLC0415
    SU = importlib.reload(setups)
    if l1:
        SU.IMPL_VCP_MIN_BASE_BARS = 5
    if l2:
        SU.count_bases = lambda *a, **k: 1
    if l3:
        orig = SU.warn_parabolic

        def both(b):
            w = orig(b)
            if not w:
                return None
            ok = [c["result"] == SU.PASS for c in w["checks"][1:3]]
            return w if all(ok) or w["status"] == SU.CRACKED else None
        SU.warn_parabolic = both
    return SU


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", default=str(ROOT / "aqev2/data/panel_daily.parquet"))
    ap.add_argument("--out", default=str(AQ / "daily_scan/pack/grader_loosening_2026-12-18.json"))
    a = ap.parse_args()
    p = pd.read_parquet(a.panel)
    p["date"] = pd.to_datetime(p["date"])
    spy = p[p["ticker"] == "SPY"].set_index("date")["close"]
    variants = {"as built": {}, "L1 VCP base 5 sessions": {"l1": True}, "L2 base count read as 1": {"l2": True},
                "L3 parabolic needs both": {"l3": True}, "L1+L2+L3": {"l1": True, "l2": True, "l3": True}}
    out = {}
    for name, kw in variants.items():
        SU = fresh(**kw)
        for tk in NAMES:
            for d in DAYS:
                df = p[(p["ticker"] == tk) & (p["date"] <= d)].sort_values("date").tail(400)
                row = {"grades": grade(SU, df, spy)}
                if name == "as built":
                    import setups as S0  # noqa: PLC0415
                    row["base_count"] = S0.count_bases(df["high"].to_numpy(float), df["low"].to_numpy(float), 10.0)
                out.setdefault(tk, {}).setdefault(d, {})[name] = row
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    for tk in NAMES:
        for d in DAYS:
            for name in variants:
                g = out[tk][d][name]["grades"]
                print(tk, d, name, "|", "; ".join(f"{x['setup'][:34]} {x['status']}" for x in g) or "nothing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
