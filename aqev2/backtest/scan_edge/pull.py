"""Pull prices (2019-06 on) for every NYSE/Nasdaq stock, active and inactive, then daily market value. Resumable; output outside git.
    python3 pull.py DIR prices|caps|raw [TICKERS.json]"""
import json, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests
D, what = Path(sys.argv[1]), sys.argv[2]
B = "https://financialmodelingprep.com/stable/"
lock, nxt = threading.Lock(), [0.0]
s = requests.Session(); s.headers.update({"apikey": "proxy-injected", "User-Agent": "aqev2-research"})
def get(path, **p):
    if 760 <= (lambda u: u.tm_hour * 60 + u.tm_min)(time.gmtime()) < 1275: raise SystemExit("FMP is reserved for the live alerts from 12:40 to 21:15 UTC: stopped, resume later")
    for i in range(7):
        with lock:
            t = max(time.monotonic(), nxt[0]); nxt[0] = t + 1 / 4.2
        time.sleep(max(0, t - time.monotonic()))
        try:
            r = s.get(B + path, params=p, timeout=40)
            if r.status_code == 200: return r.json()
            if r.status_code not in (429, 500, 502, 503, 504): return {"error": r.status_code}
        except (requests.RequestException, ValueError): pass
        time.sleep(3 * (i + 1))
    return None
(D / what).mkdir(parents=True, exist_ok=True)
lst = D / "list.json"
if not lst.exists():
    rows = {}
    for ex in ("NYSE", "NASDAQ"):
        for act in ("true", "false"):
            for x in get("company-screener", exchange=ex, isEtf="false", isFund="false", isActivelyTrading=act, limit=10000):
                rows.setdefault(x["symbol"], {k: x.get(k) for k in ("companyName", "industry", "sector", "marketCap", "price")} | {"active_flag": act, "ex": ex})
    lst.write_text(json.dumps(rows))
names = json.loads(Path(sys.argv[3]).read_text()) if len(sys.argv) > 3 else sorted(json.loads(lst.read_text()))
todo = [t for t in names if not (D / what / f"{t.replace('/', '_')}.json").exists()]
print(len(names), "names,", len(todo), "to pull", flush=True)
def one(t):
    if what == "prices":
        j = get("historical-price-eod/full", symbol=t, **{"from": "2019-06-01"})
        j = [[x["date"], x["open"], x["high"], x["low"], x["close"], x["volume"]] for x in j] if isinstance(j, list) else j
    elif what == "raw":
        j = get("historical-price-eod/non-split-adjusted", symbol=t, **{"from": "2020-08-01"})
        j = [[x["date"], x["adjClose"], x["volume"]] for x in j] if isinstance(j, list) else []
    else:
        j = []
        for a, b in (("2020-06-01", "2023-08-31"), ("2023-09-01", "2026-12-23")):
            k = get("historical-market-capitalization", symbol=t, limit=5000, **{"from": a, "to": b})
            j += [[x["date"], x["marketCap"]] for x in k] if isinstance(k, list) else []
    if j is not None: (D / what / f"{t.replace('/', '_')}.json").write_text(json.dumps(j))
with ThreadPoolExecutor(8) as ex: list(ex.map(one, todo))
print("done", len(list((D / what).glob("*.json"))))
