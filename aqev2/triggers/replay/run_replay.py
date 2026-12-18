"""Replay the 5-minute monitor over one past session (end-to-end proof, 19 Dec 2026; not part of the daily run).

The monitor's own code (monitor.run) is called at each 5-minute step, exactly as the GitHub job calls it (*/5 cron). Only its data calls are
answered from files instead of FMP:
  quote?symbol=S                    the session's 5-minute bars COMPLETED by the check time (price = last close, day high/low/volume from 09:30)
  historical-price-eod/full|light   daily bars up to the day before the session (the AQEv2 price file, or FMP daily for funds and indexes)
  aftermarket-trade?symbol=S        the last premarket 5-minute bar's close (extended-hours bars)
  historical-chart/5min?symbol=S    the session's 5-minute bars (extended hours) finished by the check time (the Execution List premarket read)
  aftermarket-quote?symbol=S        NOT replayable (no historical bid/ask): answered None, so the premarket mid reads "no bid or ask" (LOUD)
  company-screener                  NOT replayable (2,400 live prices a check): answered None, so live breadth reads MISSING (LOUD)
  holidays-by-exchange              FMP's own answer, saved once
Nothing is invented: a call with no data behind it answers None, which the monitor treats as a missing price.

    python3 aqev2/triggers/replay/run_replay.py fetch WORK SESSION      # 5-minute bars (extended hours) + daily bars for every symbol asked
    python3 aqev2/triggers/replay/run_replay.py run WORK SESSION        # the settle of the day before, then every 5 minutes 08:00 ET -> last bar

WORK holds book.json (the trigger book at the day-before close), td/ (paper.json, armed.json, aic_live.json as at that close) and is where
bars/, daily/, steps/ and the final triggers_status.json go. The FMP key is read from the environment (or the proxy injects it); never printed.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRG = HERE.parent
ROOT = TRG.parent.parent
sys.path.insert(0, str(TRG))
import monitor as M  # noqa: E402
import flag as F  # noqa: E402
from common import NY  # noqa: E402

PANEL = ROOT / "aqev2" / "data" / "panel_daily.parquet"
BASE = "https://financialmodelingprep.com/stable"
NOW = [None]
ASKED: set = set()
_panel = {}


def _fmp(path: str):
    req = urllib.request.Request(f"{BASE}/{path}", headers={"apikey": os.environ.get("FMP_API_KEY") or "proxy-injected", "User-Agent": "aqev2-replay/1.0"})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except Exception:  # noqa: BLE001
            time.sleep(2 * (i + 1))
    return None


def _q(path):
    ep, _, qs = path.partition("?")
    return ep, {k: v[0] for k, v in urllib.parse.parse_qs(qs).items()}


class Data:
    def __init__(self, work: Path, session: str):
        self.work, self.session = work, session
        self.bars, self.daily = {}, {}
        prev = datetime.fromisoformat(session).date()
        self.prev_cut = (prev - timedelta(days=1)).isoformat()   # daily bars strictly before the session

    def load_panel(self):
        if not _panel:
            import pandas as pd
            p = pd.read_parquet(PANEL)
            p["date"] = p["date"].astype(str).str[:10]
            for tk, g in p.groupby("ticker"):
                _panel[tk] = g.sort_values("date")[["date", "open", "high", "low", "close", "volume"]].to_dict("records")
        return _panel

    def daily_of(self, s):
        if s in self.daily:
            return self.daily[s]
        f = self.work / "daily" / f"{s}.json"
        rows = None
        if f.exists():
            rows = json.loads(f.read_text())
        else:
            pn = self.load_panel()
            if s in pn:
                rows = pn[s]
        rows = [r for r in (rows or []) if r["date"] < self.session]
        self.daily[s] = rows
        return rows

    def bars_of(self, s):
        if s not in self.bars:
            f = self.work / "bars" / f"{s}.json"
            rows = json.loads(f.read_text()) if f.exists() else []
            for r in rows:
                r["t"] = datetime.strptime(r["date"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=NY)
            self.bars[s] = sorted(rows, key=lambda r: r["t"])
        return self.bars[s]

    def done(self, s, now, regular=True):
        out = []
        for r in self.bars_of(s):
            if r["t"] + timedelta(minutes=5) > now:
                break
            reg = r["t"].hour * 60 + r["t"].minute >= 570 and r["t"].hour < 16
            if r["t"].date().isoformat() == self.session and reg == regular:
                out.append(r)
        return out

    def get(self, path):
        now = NOW[0]
        ep, q = _q(path)
        s = q.get("symbol")
        ASKED.add((ep, s))
        nyd = now.astimezone(NY).date().isoformat()
        if ep == "quote":
            if nyd == self.session:
                b = self.done(s, now)
                d = self.daily_of(s)
                if not b:
                    return None
                return [{"symbol": s, "price": b[-1]["close"], "dayHigh": max(x["high"] for x in b), "dayLow": min(x["low"] for x in b),
                         "volume": sum(x["volume"] for x in b), "open": b[0]["open"], "previousClose": d[-1]["close"] if d else None,
                         "timestamp": int(now.timestamp())}]
            d = [r for r in self.daily_of(s) if r["date"] <= nyd] if nyd < self.session else []
            if not d:
                return None
            r, pc = d[-1], (d[-2]["close"] if len(d) > 1 else None)
            ts = int(datetime.fromisoformat(r["date"]).replace(hour=16, tzinfo=NY).timestamp())
            return [{"symbol": s, "price": r["close"], "dayHigh": r["high"], "dayLow": r["low"], "volume": r["volume"], "open": r["open"],
                     "previousClose": pc, "timestamp": ts}]
        if ep in ("historical-price-eod/full", "historical-price-eod/light"):
            rows = [r for r in self.daily_of(s) if q.get("from", "") <= r["date"] <= min(q.get("to", "9999"), nyd)]
            if nyd >= self.session:
                rows = [r for r in rows if r["date"] < self.session]
            rows = list(reversed(rows))
            if ep.endswith("light"):
                return [{"symbol": s, "date": r["date"], "price": r["close"], "volume": r["volume"]} for r in rows] or None
            return [{"symbol": s, **r} for r in rows] or None
        if ep == "aftermarket-trade":
            b = self.done(s, now, regular=False) if nyd == self.session else []
            if not b:
                return None
            return [{"symbol": s, "price": b[-1]["close"], "size": b[-1]["volume"], "timestamp": int((b[-1]["t"] + timedelta(minutes=5)).timestamp() * 1000)}]
        if ep == "historical-chart/5min":   # the session's 5-minute bars (extended hours included) FINISHED by the check time, newest first
            if q.get("from", "") > self.session or q.get("to", "9999") < self.session:
                return None
            rows = [r for r in self.bars_of(s) if r["t"] + timedelta(minutes=5) <= now and r["t"].date().isoformat() == self.session]
            return [{k: v for k, v in r.items() if k != "t"} for r in reversed(rows)] or None
        if ep == "aftermarket-quote":
            return None
        if ep == "company-screener":
            return None
        if ep == "holidays-by-exchange":
            f = self.work / "holidays.json"
            if not f.exists():
                f.write_text(json.dumps(_fmp(path)))
            return json.loads(f.read_text())
        return None


def install(data: Data):
    M._get = lambda path, tries=3: data.get(path)
    M._pace = lambda: None

    def closes(symbol="^GSPC", days_back=330, tries=2):
        nyd = NOW[0].astimezone(NY).date().isoformat()
        rows = [r for r in data.daily_of(symbol) if r["date"] <= nyd and r["date"] < data.session or (nyd < data.session and r["date"] <= nyd)]
        return [(r["date"], r["close"]) for r in rows] or None
    F.fmp_closes = closes
    import datetime as _dt
    real = _dt.datetime

    class FakeDT(real):   # flag.fmp_closes and others ask for "now": the replay's clock
        @classmethod
        def now(cls, tz=None):
            n = NOW[0]
            return n.astimezone(tz) if tz else n.replace(tzinfo=None)
    M.datetime = FakeDT


def fetch(work: Path, session: str, symbols: list):
    (work / "bars").mkdir(parents=True, exist_ok=True)
    (work / "daily").mkdir(parents=True, exist_ok=True)
    pn = Data(work, session).load_panel()
    frm = (datetime.fromisoformat(session) - timedelta(days=420)).date().isoformat()
    for i, s in enumerate(sorted(symbols)):
        f = work / "bars" / f"{s}.json"
        if not f.exists():
            r = _fmp(f"historical-chart/5min?symbol={urllib.parse.quote(s)}&from={session}&to={session}&extended=true")
            f.write_text(json.dumps(r if isinstance(r, list) else []))
            time.sleep(0.5)   # 2 calls a second: well inside the shared 300-a-minute limit while the live monitor runs
        g = work / "daily" / f"{s}.json"
        if s not in pn and not g.exists():
            r = _fmp(f"historical-price-eod/full?symbol={urllib.parse.quote(s)}&from={frm}&to={session}")
            rows = sorted([{k: x.get(k) for k in ("date", "open", "high", "low", "close", "volume")} for x in (r or []) if isinstance(x, dict)],
                          key=lambda x: x["date"])
            g.write_text(json.dumps(rows))
            time.sleep(0.5)
        if i % 50 == 0:
            print(f"  fetched {i}/{len(symbols)}", flush=True)


def steps(session: str, until: datetime):
    d = datetime.fromisoformat(session).date()
    prev = d - timedelta(days=1)
    while prev.weekday() >= 5:
        prev -= timedelta(days=1)
    yield datetime(prev.year, prev.month, prev.day, 16, 5, tzinfo=NY).astimezone(timezone.utc)   # the settle of the day before
    t = datetime(d.year, d.month, d.day, 8, 0, tzinfo=NY)
    while t <= until:
        if not (t.hour == 9 and t.minute == 30):   # 09:30 sharp: no 5-minute bar is complete yet; the first open check reads 09:30-09:35
            yield t.astimezone(timezone.utc)
        t += timedelta(minutes=5)


def run(work: Path, session: str, until: datetime | None = None):
    data = Data(work, session)
    install(data)
    td = work / "td"
    st = td / "triggers_status.json"
    if st.exists():
        st.unlink()
    out = work / "steps"
    out.mkdir(exist_ok=True)
    if until is None:   # the last completed 5-minute bar of the session across the symbols fetched
        last = max((r["t"] for f in (work / "bars").glob("*.json") for r in data.bars_of(f.stem)
                    if r["t"].date().isoformat() == session and r["t"].hour < 16), default=None)
        until = (last + timedelta(minutes=5)) if last else datetime.fromisoformat(session).replace(hour=8, tzinfo=NY)
    n = 0
    for now in steps(session, until):
        NOW[0] = now
        s = M.run(work / "book.json", st, st, force=False, now=now, armed_path=td / "armed.json", paper_path=td / "paper.json")
        if s is None:
            continue
        n += 1
        stamp = now.astimezone(NY).strftime("%Y%m%d-%H%M")
        (out / f"{stamp}.json").write_text(st.read_text())
        print(f"{now.astimezone(NY):%a %d %b %H:%M} ET · {s['phase']} · quotes {s['quotes_ok']}/{s['quotes_wanted']} · {s['summary']['headline'][:160]}", flush=True)
    return n, until


if __name__ == "__main__":
    cmd, work, session = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
    if cmd == "symbols":   # a dry pass that records every symbol the monitor asks for (no data yet: every price answers None)
        data = Data(work, session)
        install(data)
        for now in list(steps(session, datetime.fromisoformat(session).replace(hour=10, tzinfo=NY)))[:1] + \
                [datetime.fromisoformat(session).replace(hour=8, minute=5, tzinfo=NY).astimezone(timezone.utc),
                 datetime.fromisoformat(session).replace(hour=10, tzinfo=NY).astimezone(timezone.utc)]:
            NOW[0] = now
            tmp = work / "_dry.json"
            M.run(work / "book.json", tmp, tmp, force=False, now=now, armed_path=work / "td" / "armed.json", paper_path=work / "td" / "paper.json")
            tmp.unlink(missing_ok=True)
        syms = sorted({s for _, s in ASKED if s})
        (work / "symbols.json").write_text(json.dumps(syms))
        print(len(syms), "symbols;", sorted({e for e, _ in ASKED}))
    elif cmd == "fetch":
        fetch(work, session, json.loads((work / "symbols.json").read_text()))
    elif cmd == "run":
        n, until = run(work, session)
        print(f"{n} checks, through {until.astimezone(NY):%H:%M} ET")
