"""5-minute bars for the signal session of each night's names.   python3 pull5.py FN list|compare [wait]   ("wait" keeps going while lists.py is still writing nights)"""
import json, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd, requests
FN, what = Path(sys.argv[1]), sys.argv[2]; CA = FN / "m5"; CA.mkdir(exist_ok=True)
p = pd.read_parquet(Path(__file__).resolve().parents[2] / "data/panel_daily.parquet", columns=["ticker", "date"]); q = pd.read_parquet(Path(__file__).resolve().parents[2] / "data/panel_deep.parquet", columns=["ticker", "date"])
cal = sorted({str(x)[:10] for z in (p, q) for x in z[z.ticker == "SPY"].date}); nxt = dict(zip(cal, cal[1:]))
s = requests.Session(); s.headers.update({"apikey": "proxy-injected", "User-Agent": "aqev2-research"}); lock, n = threading.Lock(), [0.0]; bad = []
def one(k):
    t, d = k; f = CA / f"{t.replace('/', '_')}_{d}.json"
    for i in range(7):
        if f.exists(): return
        u = time.gmtime()
        if 760 <= u.tm_hour * 60 + u.tm_min < 1275: return bad.append(k)   # reserved for the live alerts, 12:40 to 21:15 UTC
        with lock: w = max(time.monotonic(), n[0]); n[0] = w + 1 / 4.2
        time.sleep(max(0, w - time.monotonic()))
        try:
            r = s.get("https://financialmodelingprep.com/stable/historical-chart/5min", params={"symbol": t, "from": d, "to": d}, timeout=40)
            if r.status_code == 200: f.write_text(json.dumps(r.json())); return
        except (requests.RequestException, ValueError): pass
        time.sleep(3 * (i + 1))
    bad.append(k)
done = set()
while True:
    busy = len(sys.argv) > 3 and subprocess.run(["pgrep", "-f", "lists.py"], capture_output=True).returncode == 0
    new = [f for f in sorted((FN / "off").glob("*.json")) if f.name not in done]; todo = []
    for f in new:
        d = json.loads(f.read_text()); done.add(f.name); L = d["list"] if what == "list" else [x for v in d["compare"].values() for x in v]
        if d["night"] in nxt: todo += [(x["ticker"], nxt[d["night"]]) for x in L]
    with ThreadPoolExecutor(8) as ex: list(ex.map(one, dict.fromkeys(todo)))
    if bad and 760 <= time.gmtime().tm_hour * 60 + time.gmtime().tm_min < 1275: break
    if not busy and not new: break
    time.sleep(5)
print("nights", len(done), "files", len(list(CA.glob("*.json"))), "not pulled", len(bad), time.strftime("%H:%M", time.gmtime()), "UTC")
