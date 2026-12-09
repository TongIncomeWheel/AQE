"""AQEv2 -- the data feed: the stock list and daily prices, straight from FMP.

    python aqev2/feed.py            (repo root; no arguments)

1. Stock list: every NYSE / Nasdaq stock with market cap >= $2B (ETFs and funds excluded), with its
   sector and the SPDR sector fund it maps to -> aqev2/data/universe.json.
   FMP's "actively trading" flag is NOT used: it marks live names wrongly (BNY Mellon, $97B, read
   "not trading" on 30 Nov 2026). Instead a name with no price bar in the last 5 sessions is dropped
   from the list, and named in the status file.
2. Prices: daily OHLCV for the stock list + the index / sector / cross-asset funds the desk reads +
   the theme baskets' members and group funds -> aqev2/data/panel_daily.parquet.
   First run pulls ~3 years; later runs pull only the last few sessions per name and merge.
3. Status: aqev2/data/feed_status.json (counts, failures by name, the newest session). LOUD: if more
   than 5% of names fail, the run exits non-zero and says so; the price file is never replaced with
   a smaller one.

The FMP key goes in the `apikey` header, read from FMP_API_KEY (the laptop's .env via server.py). In a
cloud session the network proxy supplies it.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

try:  # the price file is parquet: fail before a 10-minute pull, not after it
    import pyarrow  # noqa: F401
except ImportError:
    sys.exit("feed: pyarrow is not installed (pip install pyarrow); nothing pulled")

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
PANEL = DATA / "panel_daily.parquet"
UNIVERSE = DATA / "universe.json"
STATUS = DATA / "feed_status.json"
BASKETS = DATA / "theme_baskets.json"
FMP = "https://financialmodelingprep.com/stable"
SGT = ZoneInfo("Asia/Singapore")

MCAP_MIN = 2_000_000_000
EXCHANGES = ("NYSE", "NASDAQ")
HISTORY_DAYS = 3 * 366          # first pull
OVERLAP_DAYS = 7                # later pulls re-read the last week (late corrections, splits)
STALE_SESSIONS = 5              # no bar in the last 5 sessions -> dropped from the stock list
FAIL_LIMIT = 0.05
RATE_PER_SEC = 4.5              # FMP Starter allows 300 calls a minute; stay under it
WORKERS = 8

# FMP sector -> (SPDR sector fund, sector name shown on the desk)
SECTOR_FUND = {
    "Technology": ("XLK", "Technology"), "Financial Services": ("XLF", "Financials"),
    "Industrials": ("XLI", "Industrials"), "Healthcare": ("XLV", "Healthcare"),
    "Consumer Cyclical": ("XLY", "Consumer Discretionary"), "Real Estate": ("XLRE", "Real Estate"),
    "Energy": ("XLE", "Energy"), "Basic Materials": ("XLB", "Materials"),
    "Consumer Defensive": ("XLP", "Consumer Staples"), "Utilities": ("XLU", "Utilities"),
    "Communication Services": ("XLC", "Communication Services"),
}
# Funds the desk reads by name: indexes, the 11 sectors, cross-asset and pairs.
FUNDS = ["SPY", "QQQ", "IWM", "DIA", "RSP", "QQQE", "ARKK", "SMH",
         "XLK", "XLV", "XLF", "XLE", "XLI", "XLY", "XLP", "XLU", "XLRE", "XLC", "XLB",
         "USO", "UUP", "TLT", "HYG", "LQD", "GLD", "CPER", "IEF", "SHY"]


class _Rate:
    def __init__(self, per_sec):
        self.gap, self.next, self.lock = 1.0 / per_sec, 0.0, threading.Lock()

    def wait(self):
        with self.lock:
            now = time.monotonic()
            t = max(now, self.next)
            self.next = t + self.gap
        time.sleep(max(0.0, t - now))


RATE = _Rate(RATE_PER_SEC)
S = requests.Session()
S.headers.update({"apikey": os.environ.get("FMP_API_KEY") or "proxy-injected", "User-Agent": "aqev2-feed"})


def _get(path, params, tries=4):
    for i in range(tries):
        RATE.wait()
        try:
            r = S.get(f"{FMP}/{path}", params=params, timeout=30)
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(2 ** i)
                continue
            if r.status_code in (401, 403):
                raise RuntimeError(f"FMP refused the key ({r.status_code}): check FMP_API_KEY")
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if i == tries - 1:
                raise
            time.sleep(2 ** i)
    raise RuntimeError(f"{path}: FMP kept answering 429/5xx")


# ---------------------------------------------------------------- 1. stock list
def stock_list() -> dict:
    rows = []
    for ex in EXCHANGES:
        got = _get("company-screener", {"marketCapMoreThan": MCAP_MIN, "isEtf": "false", "isFund": "false",
                                        "exchange": ex, "limit": 10000})
        if not isinstance(got, list) or not got:
            raise RuntimeError(f"screener returned nothing for {ex}: refusing to build an empty stock list")
        rows += got
    out = {}
    for x in rows:
        sym = str(x.get("symbol") or "").strip().upper()
        if not sym or x.get("isEtf") or x.get("isFund"):
            continue
        fund, name = SECTOR_FUND.get(x.get("sector") or "", (None, x.get("sector")))
        out[sym] = {"name": x.get("companyName"), "exchange": x.get("exchangeShortName"), "country": x.get("country"),
                    "sector": x.get("sector"), "industry": x.get("industry"), "gics_etf": fund,
                    "gics_sector_name": name, "market_cap": x.get("marketCap")}
    return out


def context_tickers() -> list[str]:
    extra = set(FUNDS)
    try:
        doc = json.loads(BASKETS.read_text(encoding="utf-8"))
        for b in (doc.get("baskets") or {}).values():
            extra |= {str(t).strip().upper() for t in b.get("constituents") or [] if t}
        extra |= {str(g.get("ticker")).strip().upper() for g in doc.get("groups") or [] if g.get("ticker")}
    except Exception as exc:  # noqa: BLE001
        print(f"[WARN] theme baskets unreadable ({exc}): their members and group funds are not pulled")
    return sorted(extra)


# ---------------------------------------------------------------- 2. prices
def _pull(sym, since):
    got = _get("historical-price-eod/full", {"symbol": sym, "from": since})
    if not isinstance(got, list):
        raise RuntimeError(f"unexpected answer: {str(got)[:80]}")
    return [{"date": g["date"], "ticker": sym, "open": g.get("open"), "high": g.get("high"), "low": g.get("low"),
             "close": g.get("close"), "volume": g.get("volume")} for g in got if g.get("date")]


def pull_prices(tickers, old: pd.DataFrame | None):
    last = old.groupby("ticker")["date"].max() if old is not None and len(old) else pd.Series(dtype="datetime64[ns]")
    first = (date.today() - timedelta(days=HISTORY_DAYS)).isoformat()
    rows, failed = [], {}

    def since(t):
        d = last.get(t)
        return (pd.Timestamp(d) - timedelta(days=OVERLAP_DAYS)).date().isoformat() if d is not None and not pd.isna(d) else first

    with ThreadPoolExecutor(WORKERS) as pool:
        futs = {pool.submit(_pull, t, since(t)): t for t in tickers}
        for n, f in enumerate(as_completed(futs), 1):
            t = futs[f]
            try:
                rows += f.result()
            except Exception as exc:  # noqa: BLE001
                failed[t] = f"{type(exc).__name__}: {exc}"[:160]
            if n % 250 == 0:
                print(f"  prices: {n} of {len(tickers)} names read ({len(failed)} failed)")
    new = pd.DataFrame(rows, columns=["date", "ticker", "open", "high", "low", "close", "volume"])
    new["date"] = pd.to_datetime(new["date"])
    for c in ("open", "high", "low", "close", "volume"):
        new[c] = pd.to_numeric(new[c], errors="coerce")
    panel = new if old is None or not len(old) else pd.concat([old, new])
    panel = (panel.dropna(subset=["close"]).drop_duplicates(["ticker", "date"], keep="last")
             .sort_values(["ticker", "date"]).reset_index(drop=True))
    # Never keep a weekend bar. FMP sent Sunday 6 Dec 2026 bars for 12 names; one such row leaves a gap in
    # every stock's moving averages, and breadth read 0.3% above the 50-day instead of 46%.
    panel = panel[pd.to_datetime(panel["date"]).dt.dayofweek < 5].reset_index(drop=True)
    return panel, failed


# ---------------------------------------------------------------- run
def main() -> int:
    DATA.mkdir(parents=True, exist_ok=True)
    started = datetime.now(SGT)
    print("1 · stock list from FMP")
    stocks = stock_list()
    print(f"  {len(stocks)} NYSE/Nasdaq stocks over $2B")
    tickers = sorted(set(stocks) | set(context_tickers()))
    old = pd.read_parquet(PANEL) if PANEL.exists() else None
    if old is not None:
        old["date"] = pd.to_datetime(old["date"])
    print(f"2 · prices for {len(tickers)} names ({'top-up' if old is not None else 'first pull, ~3 years'})")
    panel, failed = pull_prices(tickers, old)
    # Never store a part-day bar: a pull during New York hours stops at the last completed session (sessions.py).
    from sessions import last_closed_session
    panel = panel[pd.to_datetime(panel["date"]) <= pd.Timestamp(last_closed_session())]
    newest = panel["date"].max()
    sessions = sorted(panel.loc[panel["ticker"] == "SPY", "date"].unique())
    cutoff = pd.Timestamp(sessions[-STALE_SESSIONS]) if len(sessions) >= STALE_SESSIONS else newest
    last_bar = panel.groupby("ticker")["date"].max()
    stale = sorted(t for t in stocks if t not in last_bar or last_bar[t] < cutoff)
    live = {t: v for t, v in stocks.items() if t not in stale}
    fail_share = len(failed) / max(1, len(tickers))
    status = {"run_at": started.strftime("%Y-%m-%d %H:%M SGT"), "newest_session": str(pd.Timestamp(newest).date()),
              "rule": f"NYSE/Nasdaq stocks, market cap >= ${MCAP_MIN // 10**9}B, ETFs and funds excluded; "
                      f"dropped if no price bar in the last {STALE_SESSIONS} sessions",
              "stocks_screened": len(stocks), "stocks_kept": len(live), "stocks_dropped_stale": stale,
              "names_pulled": len(tickers), "failed": failed, "fail_share_pct": round(fail_share * 100, 2),
              "panel_rows": int(len(panel)), "status": "OK" if fail_share <= FAIL_LIMIT else "FAILED"}
    if status["status"] == "OK":
        if old is not None and len(panel) < len(old):
            status["status"] = "FAILED"
            status["reason"] = "new price file would be smaller than the old one: kept the old file"
        else:
            panel.to_parquet(PANEL, index=False)
            UNIVERSE.write_text(json.dumps({"as_of": status["newest_session"], "rule": status["rule"], "n": len(live),
                                            "tickers": live}, indent=1), encoding="utf-8")
    else:
        status["reason"] = f"{len(failed)} of {len(tickers)} names failed (limit {FAIL_LIMIT:.0%}): files not replaced"
    STATUS.write_text(json.dumps(status, indent=1), encoding="utf-8")
    print(f"3 · {status['status']}: prices to {status['newest_session']}, {len(live)} stocks kept, "
          f"{len(stale)} dropped as stale, {len(failed)} failed{' · ' + status['reason'] if status.get('reason') else ''}")
    return 0 if status["status"] == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
