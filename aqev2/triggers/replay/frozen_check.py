"""Before and after the frozen candles (PM, 24 Dec 2026), on one finished session: walk the day check by check, 30 seconds after each 5-minute candle
ends, with the old rule and the new one, and list each one's GOs. Read-only; prices from FMP (one call per list name, one quote per gap level).

  python aqev2/triggers/replay/frozen_check.py <session> <execution_list.json> [bars.json]   (bars.json = a cache, written when absent)

--draft TICKER=CLOSE@HH:MM plays the feed's first copy of the candle that began at HH:MM (read once, then its value now); --live live_status.json adds
every first copy that night's own signals recorded.
--rewrite TICKER=OPEN@HH:MM plays a feed that showed OPEN as the first candle's open until HH:MM New York, then its value now (ZS, 23 Dec)."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import monitor as M  # noqa: E402
import tactics as TC  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("list")
    ap.add_argument("cache", nargs="?")
    ap.add_argument("--rewrite", action="append", default=[])
    ap.add_argument("--draft", action="append", default=[])
    ap.add_argument("--live")
    ap.add_argument("--end", default="16:00", help="the close, New York")
    a = ap.parse_args()
    el = json.loads(Path(a.list).read_text(encoding="utf-8"))
    names = [n for n in el["names"] if not n.get("no_level") and not n.get("held")]
    if a.cache and Path(a.cache).exists():
        rows = json.loads(Path(a.cache).read_text(encoding="utf-8"))
    else:
        rows = M._get_many({n["ticker"]: f"historical-chart/5min?symbol={n['ticker']}&from={a.session}&to={a.session}" for n in names})
        if a.cache:
            Path(a.cache).write_text(json.dumps(rows), encoding="utf-8")
    lost = [n["ticker"] for n in names if not rows.get(n["ticker"])]
    print(f"{a.session}: {len(names)} names" + (f"; NO BARS for {', '.join(lost)}" if lost else ""))
    rw = {}
    for x in a.rewrite:
        tk, rest = x.split("=")
        px, hm = rest.split("@")
        rw[tk] = (float(px), hm)
    drafts = {}
    if a.live:
        for s in json.loads(Path(a.live).read_text(encoding="utf-8"))["signals"]["items"]:
            lag = (datetime.fromisoformat(s["at"]) - datetime.fromisoformat(s["bar_end_iso"])).total_seconds()
            if s["session"] == a.session and 0 <= lag < 240:
                drafts[(s["ticker"], s["bar"])] = s["price_bar"]
    for x in a.draft:
        tk, rest = x.split("=")
        px, hm = rest.split("@")
        drafts[(tk, hm)] = float(px)
    t0 = datetime.fromisoformat(f"{a.session}T09:35:30").replace(tzinfo=TC.NY)
    end = datetime.fromisoformat(f"{a.session}T{a.end}:59").replace(tzinfo=TC.NY)
    old, new, review = {}, {}, {}
    for n in names:
        tk, full, st = n["ticker"], rows.get(n["ticker"]) or [], {}
        seen_o, seen_n, given, now, open_px = set(), set(), {}, t0, None
        while now <= end:
            bars = TC.bars_regular(full, a.session, now.timestamp())
            if tk in rw and bars and now.strftime("%H:%M") < rw[tk][1]:
                bars = [{**bars[0], "o": rw[tk][0]}] + bars[1:]
            if bars and (now - bars[-1]["t"]).total_seconds() < 600 and (tk, bars[-1]["t"].strftime("%H:%M")) in drafts:
                c = drafts[(tk, bars[-1]["t"].strftime("%H:%M"))]
                bars = bars[:-1] + [{**bars[-1], "c": c, "h": max(c, bars[-1]["o"]), "l": min(c, bars[-1]["o"], max(bars[-1]["l"], c))}]
            open_px = open_px or (bars[0]["o"] if bars else None)
            for s in TC.read(n, bars, a.session, seen_o):
                seen_o.add(s["id"])
                if s["go"]:
                    old[s["id"]] = (now, s)
            fz = TC.freeze(st, tk, bars, now)
            draft = {b["t"].strftime("%H:%M") for b in fz} - set(st["by"][tk])
            for s in TC.read(n, fz, a.session, seen_n, open_px=open_px, given=given, now_t=now):
                if not s["go"] and s["bar"] in draft:
                    continue
                seen_n.add(s["id"])
                if s["go"]:
                    given[s["id"]] = TC.sgt_hm(datetime.fromisoformat(s["bar_end_iso"]))
                    new[s["id"]] = (now, s)
                elif s.get("review"):
                    review[s["id"]] = (now, s)
            now += timedelta(minutes=5)
    for i in sorted(set(old) | set(new), key=lambda k: (old.get(k) or new[k])[0]):
        at, s = old.get(i) or new[i]
        print(f"  {'both' if i in old and i in new else 'OLD ONLY' if i in old else 'NEW ONLY':9} {i:48} candle {s['bar_end_iso'][11:16]} seen {at:%H:%M} at {s['price']} stop {s['stop']}")
    print(f"  GOs: before {len(old)}, after {len(new)}; for review {len(review)} {sorted(review)}")


if __name__ == "__main__":
    main()
