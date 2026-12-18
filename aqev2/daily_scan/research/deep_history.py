"""Research only: pull older daily bars (default from 2020-01-01 up to the panel's first day) for every ticker in the
AQEv2 price file, so a set-up can be measured on about five years instead of the panel's three.

Writes a SEPARATE file, `aqev2/data/panel_deep.parquet` (gitignored, like the panel). The shared price file
(`panel_daily.parquet`, owned by feed.py) is never touched. Same FMP endpoint and fields as feed.py
(`historical-price-eod/full`, split-adjusted), so the two files join without a seam.

    python aqev2/daily_scan/research/deep_history.py [--panel PATH] [--out PATH] [--from 2020-01-01]

Known limit, said plainly: the ticker list is TODAY's (stocks over $2B that still trade). Names that fell out
or were taken over are missing, which flatters any measured odds by about a point (same limit as the scan's ladder).
"""
from __future__ import annotations

import argparse
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[3]
FMP = "https://financialmodelingprep.com/stable"
RATE_PER_SEC = 3.5           # under the shared 4.5 a second


class _Rate:
    def __init__(self, per_sec):
        self.gap, self.next, self.lock = 1.0 / per_sec, 0.0, threading.Lock()

    def wait(self):
        with self.lock:
            now = time.monotonic()
            t = max(now, self.next)
            self.next = t + self.gap
        time.sleep(max(0.0, t - now))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", default=str(ROOT / "aqev2/data/panel_daily.parquet"))
    ap.add_argument("--out", default=str(ROOT / "aqev2/data/panel_deep.parquet"))
    ap.add_argument("--from", dest="since", default="2020-01-01")
    a = ap.parse_args()
    p = pd.read_parquet(a.panel, columns=["ticker", "date"])
    p["date"] = pd.to_datetime(p["date"])
    first = p.groupby("ticker")["date"].min()
    to = (p["date"].min() + pd.Timedelta(days=10)).date().isoformat()
    tickers = sorted(first.index)
    rate, s = _Rate(RATE_PER_SEC), requests.Session()
    s.headers.update({"apikey": os.environ.get("FMP_API_KEY") or "proxy-injected", "User-Agent": "aqev2-research"})

    def pull(sym):
        for i in range(4):
            rate.wait()
            try:
                r = s.get(f"{FMP}/historical-price-eod/full", params={"symbol": sym, "from": a.since, "to": to}, timeout=30)
                if r.status_code == 429 or r.status_code >= 500:
                    time.sleep(2 ** i)
                    continue
                r.raise_for_status()
                got = r.json()
                return [{"date": g["date"], "ticker": sym, "open": g.get("open"), "high": g.get("high"), "low": g.get("low"),
                         "close": g.get("close"), "volume": g.get("volume")} for g in got or [] if g.get("date")]
            except requests.RequestException:
                time.sleep(2 ** i)
        raise RuntimeError("FMP did not answer")

    rows, failed = [], {}
    with ThreadPoolExecutor(4) as pool:
        futs = {pool.submit(pull, t): t for t in tickers}
        for n, f in enumerate(as_completed(futs), 1):
            try:
                rows += f.result()
            except Exception as exc:  # noqa: BLE001
                failed[futs[f]] = str(exc)[:80]
            if n % 250 == 0:
                print(f"  {n} of {len(tickers)} read ({len(failed)} failed)", flush=True)
    df = pd.DataFrame(rows, columns=["date", "ticker", "open", "high", "low", "close", "volume"])
    df["date"] = pd.to_datetime(df["date"])
    for c in ("open", "high", "low", "close", "volume"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["date"].dt.dayofweek < 5].dropna(subset=["close"]).drop_duplicates(["ticker", "date"])
    df.sort_values(["ticker", "date"]).reset_index(drop=True).to_parquet(a.out, index=False)
    print(f"wrote {a.out}: {len(df):,} bars, {df['ticker'].nunique()} tickers, {df['date'].min().date()} to "
          f"{df['date'].max().date()}; {len(failed)} failed" + (f" (e.g. {list(failed)[:5]})" if failed else ""))
    return 0 if len(df) else 1


if __name__ == "__main__":
    sys.exit(main())
