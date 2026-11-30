"""Rebuild past sessions' daily snapshots from price history (Market Brief archive).

    python aqev2/backfill.py 2026-11-13 2026-11-27     (every session in the range, inclusive)

AQE's context files (Crown, Stage Weather, scenarios) and the trend-and-themes daily are not archived for past days,
so backfilled snapshots leave them out and say so. A live snapshot is never replaced by a backfill.
Run python aqev2/build.py afterwards to bundle the weeks into data.json.
"""
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from aqev2 import brief as BR  # noqa: E402
from aqev2 import week as WK  # noqa: E402


def main(a, b):
    panel = pd.read_parquet(os.path.join(ROOT, "aqev2", "data", "panel_daily.parquet"))
    panel["date"] = pd.to_datetime(panel["date"])
    sessions = sorted(d for d in panel.loc[panel["ticker"] == "SPY", "date"].unique()
                      if pd.Timestamp(a) <= d <= pd.Timestamp(b))
    for d in sessions:
        day = str(pd.Timestamp(d).date())
        br = BR.build(panel, os.path.join(ROOT, "aqev2", ".inputs"), as_of=day)
        f = WK.save(br, None)
        print(day, br.get("status"), "errors:", len(br.get("errors") or []), "->", f.name if f else "not saved")


if __name__ == "__main__":
    main(*sys.argv[1:3])
