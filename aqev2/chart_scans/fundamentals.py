"""AQEv2 Chart scans -- fundamentals from FMP, cached on this PC (aqev2/data/fund_cache/, gitignored).

Per stock: the last 20 quarterly income statements (revenue, net income, diluted shares, filing date) and the
annual analyst EPS estimates. Quarterly ratios are not on our FMP plan, so the P/E history is computed by the
engine: daily close / trailing-four-quarter EPS, stepped on each filing date (point in time).

Refresh rule (keeps the weekly run short): a stock is pulled again if it has no cache, if it reported since its
last pull (FMP earnings calendar, one call), or if its cache is older than 45 days. First run pulls everything
(~2 calls a stock, ~20 minutes at the shared rate limit). LOUD: failures are counted and named in the status.
"""
from __future__ import annotations

import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

import requests

AQ = Path(__file__).resolve().parent.parent
CACHE = AQ / "data" / "fund_cache"
BASE = "https://financialmodelingprep.com/stable"
MAX_AGE_DAYS = 45
RATE = 4.0  # calls a second (FMP plan: 300 a minute, shared)


def _headers():
    return {"apikey": os.environ.get("FMP_API_KEY") or "proxy-injected", "User-Agent": "aqev2-desk/1.0"}


class _Rate:
    def __init__(self, per_s):
        self.gap, self.lock, self.next = 1.0 / per_s, threading.Lock(), 0.0

    def wait(self):
        with self.lock:
            now = time.time()
            t = max(now, self.next)
            self.next = t + self.gap
        time.sleep(max(0.0, t - now))


def _get(sess, rate, path, params):
    for attempt in range(4):
        rate.wait()
        try:
            r = sess.get(BASE + path, params=params, headers=_headers(), timeout=30)
            if r.status_code == 429:
                time.sleep(5 * (attempt + 1))
                continue
            if r.status_code != 200:
                return None, f"{path} HTTP {r.status_code}"
            return r.json(), None
        except Exception as e:  # noqa: BLE001
            err = f"{path} {type(e).__name__}"
            time.sleep(2 * (attempt + 1))
    return None, err


def _reported_since(sess, rate, since: date) -> set | None:
    if since >= date.today():
        return set()
    js, err = _get(sess, rate, "/earnings-calendar", {"from": since.isoformat(), "to": date.today().isoformat()})
    if err or not isinstance(js, list):
        return None
    return {x.get("symbol") for x in js if x.get("symbol")}


def _pull(sess, rate, t):
    inc, e1 = _get(sess, rate, "/income-statement", {"symbol": t, "period": "quarter", "limit": 20})
    if e1 or not isinstance(inc, list):
        return None, e1 or "income statement: not a list"
    est, e2 = _get(sess, rate, "/analyst-estimates", {"symbol": t, "period": "annual", "limit": 10})
    rec = {"ticker": t, "fetched": date.today().isoformat(),
           "income": [{"date": q.get("date"), "filingDate": q.get("filingDate"), "period": q.get("period"),
                       "revenue": q.get("revenue"), "netIncome": q.get("netIncome"),
                       "shares": q.get("weightedAverageShsOutDil") or q.get("weightedAverageShsOut"),
                       "eps": q.get("epsDiluted")} for q in inc],
           "estimates": [{"date": x.get("date"), "eps": x.get("epsAvg"), "revenue": x.get("revenueAvg"),
                          "analysts": x.get("numAnalystsEps")} for x in (est or []) if isinstance(x, dict)],
           "estimate_error": e2}
    return rec, None


def eps_next_fy(rec) -> float | None:
    """The analysts' EPS for the first fiscal year that ends after the latest reported quarter."""
    inc = [q for q in rec.get("income") or [] if q.get("date")]
    est = [x for x in rec.get("estimates") or [] if x.get("date") and x.get("eps") is not None]
    if not inc or not est:
        return None
    last_q = max(q["date"] for q in inc)
    nxt = sorted((x for x in est if x["date"] > last_q), key=lambda x: x["date"])
    return float(nxt[0]["eps"]) if nxt else None


def load(tickers, refresh=True, log=print) -> tuple[dict, dict]:
    """Returns ({ticker: record}, status). Pulls what is due when refresh is True."""
    CACHE.mkdir(parents=True, exist_ok=True)
    have = {}
    for t in tickers:
        f = CACHE / f"{t}.json"
        if f.exists():
            try:
                have[t] = json.loads(f.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                pass
    failed = {}
    due = []
    if refresh:
        sess, rate = requests.Session(), _Rate(RATE)
        oldest = min((date.fromisoformat(r["fetched"]) for r in have.values()), default=date.today())
        reported = _reported_since(sess, rate, oldest - timedelta(days=1)) if have else set()
        for t in tickers:
            r = have.get(t)
            if r is None:
                due.append(t)
                continue
            age = (date.today() - date.fromisoformat(r["fetched"])).days
            if age > MAX_AGE_DAYS or reported is None and age > 7 or (reported and t in reported and age > 0):
                due.append(t)
        if due:
            log(f"  fundamentals: pulling {len(due)} of {len(tickers)} stocks from FMP (the rest are up to date)")
            done = [0]

            def job(t):
                rec, err = _pull(sess, rate, t)
                if rec is None:
                    failed[t] = err
                else:
                    (CACHE / f"{t}.json").write_text(json.dumps(rec), encoding="utf-8")
                    have[t] = rec
                done[0] += 1
                if done[0] % 250 == 0:
                    log(f"  fundamentals: {done[0]} of {len(due)} pulled ({len(failed)} failed)")
            with ThreadPoolExecutor(6) as ex:
                list(ex.map(job, due))
    for r in have.values():
        r["eps_next_fy"] = eps_next_fy(r)
    covered = sum(1 for t in tickers if t in have)
    st = {"status": "OK" if covered >= 0.9 * len(tickers) else ("PARTIAL" if covered else "UNAVAILABLE"),
          "covered": covered, "of": len(tickers), "pulled_now": len(due) - len(failed), "failed": len(failed),
          "failed_names": dict(list(failed.items())[:40]),
          "as_of": datetime.now().strftime("%Y-%m-%d %H:%M")}
    if st["status"] != "OK":
        st["reason"] = (f"fundamentals cover {covered} of {len(tickers)} stocks"
                        + (f"; {len(failed)} pulls failed (e.g. {', '.join(list(failed)[:5])})" if failed else ""))
    return have, st
