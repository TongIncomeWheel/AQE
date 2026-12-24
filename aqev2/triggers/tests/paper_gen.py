"""Cases for the paper book browser check (ui_paper.js): what the PYTHON marking (paper.py, as the monitor and the book run it) answers for each,
so the page's ppMark / ppEntrySes / ppSummary must give the same.

  python3 paper_gen.py <out_dir>

    cases.json    [{name, t, q, ctx, priors, expect}]   one trade, one quote, one check; expect = paper.mark_trade
    sessions.json [[iso, session]]                       entry_session
    summary.json  {trades, marks, expect}                summarise
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import paper as P  # noqa: E402

SEED = json.loads(P.SEED.read_text(encoding="utf-8"))
TR = {t["ticker"]: t for t in SEED["trades"]}
OPEN = {"phase": "open", "at": "Tue 08 Dec 23:40 SGT", "at_iso": "2026-12-08T23:40:00+08:00"}
LATER = {"phase": "open", "at": "Wed 09 Dec 00:10 SGT", "at_iso": "2026-12-09T00:10:00+08:00"}
CLOSED = {"phase": "closed", "at": "Wed 09 Dec 05:20 SGT", "at_iso": "2026-12-09T05:20:00+08:00"}
PRE = {"phase": "premarket", "at": "Wed 09 Dec 21:40 SGT", "at_iso": "2026-12-09T21:40:00+08:00"}


def q(price, low=None, high=None, date="2026-12-08", prev_close=None, bars=None):
    return {"price": price, "low": low if low is not None else price, "high": high if high is not None else price, "date": date, "prev_close": prev_close, **({"bars": bars} if bars else {})}


def main(out_dir: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cases = []

    def add(name, t, qq, ctx, priors=None):
        cases.append({"name": name, "t": t, "q": {**qq, "m5": [{**b, "t": b["t"].isoformat()} for b in qq["m5"]]} if (qq or {}).get("m5") else qq, "ctx": ctx, "priors": priors or [], "expect": P.mark_trade(t, qq, ctx, priors or [], 620.0)})
        return cases[-1]["expect"]

    for tk in TR:
        for px in (TR[tk]["entry"] * 0.97, TR[tk]["entry"], TR[tk]["entry"] * 1.021, TR[tk]["entry"] * 1.13):
            add(f"{tk} live at {px:.2f}", TR[tk], q(round(px, 2)), OPEN)
    add("MORN confirm from the previous close", TR["MORN"], q(243.0, prev_close=241.05), OPEN)
    add("MORN confirm yes from the previous close", TR["MORN"], q(243.0, prev_close=241.5), OPEN)
    h = add("MGNI trade under the stop", TR["MGNI"], q(28.9, low=28.55), OPEN)
    c5 = lambda *r: {"m5": [{"t": datetime(2026, 12, 8, a, b, tzinfo=P.NY), "h": x, "l": y} for a, b, x, y in r]}   # noqa: E731
    h = add("MGNI trade under the stop after the entry", TR["MGNI"], {**q(28.9, low=28.55), **c5((9, 35, 30, 28.4), (10, 20, 29.5, 28.55))}, OPEN)
    add("MGNI target after the entry", TR["MGNI"], {**q(34.5, high=34.95), **c5((9, 40, 34.95, 30), (10, 20, 34.85, 34.2))}, OPEN)
    add("stop raised today: only prices after the raise", {**TR["MGNI"], "initial_stop": 28.61, "stop": 30.0, "stop_set_at_iso": "2026-12-08T23:10:00+08:00"}, {**q(31.0, low=29.5), **c5((9, 50, 31, 29.5), (10, 15, 31, 30.4))}, OPEN)
    add("MGNI hit carried", TR["MGNI"], q(29.4, low=29.3), LATER, [h])
    add("MGNI hit not carried on a raised stop", {**TR["MGNI"], "stop": 28.0}, q(29.4, low=29.3), LATER, [h])
    u = add("DIS under the close stop intraday", TR["DIS"], q(114.8, low=114.5), OPEN)
    add("DIS traded under, closed over", TR["DIS"], q(116.0, low=114.5), CLOSED, [u])
    hc = add("DIS closed under", TR["DIS"], q(114.9, low=114.5), CLOSED, [u])
    add("DIS hit on the close carried", TR["DIS"], q(118.0, date="2026-12-09"), LATER, [hc])
    add("DIS previous close under", TR["DIS"], q(117.0, date="2026-12-09", prev_close=114.9), OPEN)
    add("DIS premarket on a close under", TR["DIS"], q(114.0, date="2026-12-08"), PRE)
    add("MGNI confirm yes on the close", TR["MGNI"], q(30.9), CLOSED)
    add("DIS confirm no on the close", TR["DIS"], q(133.0), CLOSED)
    add("DIS before the entry", TR["DIS"], q(132.94, date="2026-12-07"), CLOSED)
    # a raised stop (PM, 18 Dec): never 'hit' by bars from before the raise; the 21-day average from a held name's history (hist)
    alks = {**TR["MGNI"], "id": "R1", "ticker": "RSD", "entry": 53.5, "stop": 53.55, "initial_stop": 50.06, "entered_at_iso": "2026-12-01T23:18:00+08:00",
            "levels_from": "stop raised from 50.06 to 53.55 (breakeven with fees, the trail rule) on the PM's word, Mon 07 Dec 22:38 SGT"}
    rb = [{"d": "2026-12-01", "h": 54.0, "l": 52.6, "c": 53.6}, {"d": "2026-12-02", "h": 54.2, "l": 52.9, "c": 53.9}, {"d": "2026-12-03", "h": 58.0, "l": 53.0, "c": 57.8},
          {"d": "2026-12-04", "h": 61.0, "l": 57.0, "c": 60.9}, {"d": "2026-12-07", "h": 61.5, "l": 59.0, "c": 61.2}]
    hb = add("raised stop not hit by bars before the raise", alks, q(61.4, low=60.8, date="2026-12-08", bars=rb), CLOSED)
    add("raised stop: a pre-raise hit is not carried", alks, q(61.4, low=60.8, date="2026-12-08"), LATER, [{**hb, "stop_state": "HIT", "stop_hit": {"on": "2026-12-01", "price": 52.6, "at": "x"}}])
    add("raised stop with no date: only this session", {**alks, "levels_from": "raised by hand"}, q(61.4, low=60.8, date="2026-12-08", bars=rb), CLOSED)
    add("raised stop hit after the raise", alks, q(53.4, low=53.2, date="2026-12-08", bars=rb), CLOSED)
    hist = [{"d": f"2026-11-{d:02d}", "h": 51.0, "l": 49.0, "c": 50.0 + d / 10} for d in range(2, 31) if date(2026, 11, d).weekday() < 5]
    add("held name: 21-day average and best close from its history", alks, {**q(61.4, low=60.8, date="2026-12-08"), "hist": hist + rb}, CLOSED)
    p0 = add("MGNI first mark", TR["MGNI"], q(31.0), OPEN)
    add("MGNI no price, last mark kept", TR["MGNI"], {"price": None}, LATER, [p0])
    add("MGNI no price, nothing before", TR["MGNI"], None, LATER)
    add("MGNI target reached on the high", TR["MGNI"], q(34.5, high=34.85), OPEN)
    tg = add("MGNI target reached at the price", TR["MGNI"], q(35.1), OPEN)
    add("MGNI target carried", TR["MGNI"], q(34.0), LATER, [tg])
    add("MORN through the first overhead", TR["MORN"], q(252.0, prev_close=241.05), OPEN)
    bars = [{"d": "2026-12-07", "h": 31, "l": 28.0, "c": 30.25}, {"d": "2026-12-08", "h": 31.2, "l": 28.5, "c": 31.0}, {"d": "2026-12-09", "h": 34.9, "l": 30.6, "c": 31.8}]
    add("MGNI bars since the entry", TR["MGNI"], q(31.8, low=30.6, high=34.9, date="2026-12-09", prev_close=31.0, bars=bars), CLOSED)
    dbars = [{"d": "2026-12-08", "h": 134, "l": 114, "c": 114.5}, {"d": "2026-12-09", "h": 120, "l": 116, "c": 119}]
    add("DIS bars with a close under", TR["DIS"], q(119, low=116, high=120, date="2026-12-09", prev_close=114.5, bars=dbars), CLOSED)
    add("MGNI closed", {**TR["MGNI"], "status": "closed", "exit": 32.10, "exit_at": "Thu 10 Dec 01:15 SGT", "exit_reason": "My call"}, q(33.0), OPEN)
    add("MORN closed at a loss", {**TR["MORN"], "status": "closed", "exit": 231.5, "exit_at": "Thu 10 Dec 01:15 SGT", "exit_reason": "Stop hit"}, None, OPEN)
    add("a 1R trade", {**TR["MGNI"], "shares": 277}, q(31.0), OPEN)
    add("a 0.3R trade with no buy point", {**TR["MGNI"], "shares": 83, "buy_point": None}, q(31.0), OPEN)
    add("a half-cent price", TR["MGNI"], q(31.125, low=31.005), OPEN)
    # the trail rule (PM, 11 Dec): MGNI entry 30.85, first stop 28.61 (2.24 a share): +1R = a close at 33.09, +2R = 35.33
    hist = [{"d": f"2026-11-{d:02d}", "h": 30.5, "l": 29.5, "c": 30.0} for d in range(2, 28)]
    be_bars = hist + [{"d": "2026-12-08", "h": 31.2, "l": 30.5, "c": 31.0}, {"d": "2026-12-09", "h": 33.5, "l": 31.0, "c": 33.2}]
    b1 = add("MGNI trail: breakeven on a close at +1R", TR["MGNI"], q(33.2, low=31.0, high=33.5, date="2026-12-09", prev_close=31.0, bars=be_bars), CLOSED)
    add("MGNI trail: carried at the open with no bars", TR["MGNI"], q(32.5, date="2026-12-10", prev_close=33.2), OPEN, [b1])
    add("MGNI trail: the stop already at breakeven", {**TR["MGNI"], "stop": 30.90, "initial_stop": 28.61}, q(33.2, low=31.0, high=33.5, date="2026-12-09", prev_close=31.0, bars=be_bars), CLOSED)
    ma_bars = [{"d": f"2026-11-{d:02d}", "h": 34, "l": 32, "c": 33.0 + d / 20} for d in range(2, 28)] + [{"d": "2026-12-08", "h": 34.5, "l": 33, "c": 34.0}, {"d": "2026-12-09", "h": 36.0, "l": 34, "c": 35.6}]
    add("MGNI trail: under the 21-day average from +2R", TR["MGNI"], q(35.6, low=34, high=36, date="2026-12-09", prev_close=34.0, bars=ma_bars), CLOSED)
    add("MGNI trail: +2R with the average under breakeven", TR["MGNI"], q(35.6, low=34, high=36, date="2026-12-09", prev_close=34.0, bars=hist + ma_bars[-2:]), CLOSED)
    add("MGNI trail: a close at +1R today, no bars", TR["MGNI"], q(33.3, date="2026-12-09"), CLOSED)
    add("MGNI trail: under +1R, nothing", TR["MGNI"], q(32.0, low=31.0, high=33.5, date="2026-12-09", prev_close=31.0, bars=be_bars[:-1] + [{"d": "2026-12-09", "h": 33.5, "l": 31, "c": 32.0}]), CLOSED)
    (out / "cases.json").write_text(json.dumps(cases), encoding="utf-8")
    isos = ["2026-12-08T03:07:00+08:00", "2026-12-08T22:49:00+08:00", "2026-12-09T05:30:00+08:00", "2026-12-12T23:00:00+08:00", "2026-12-25T23:00:00+08:00",
            "2027-07-02T22:00:00+08:00", "2027-07-03T04:05:00+08:00", "2027-07-06T03:59:00+08:00", "2027-07-06T04:01:00+08:00", "2026-12-08T09:30:00Z"]
    (out / "sessions.json").write_text(json.dumps([[i, P.entry_session(i)] for i in isos]), encoding="utf-8")
    tr = json.loads(json.dumps(SEED["trades"])) + [{**TR["MGNI"], "id": "MGNI-closed", "status": "closed", "exit": 32.1}]
    marks = {t["id"]: P.mark_trade(t, q(round(t["entry"] * 1.01, 2), low=(28.0 if t["ticker"] == "MGNI" else None)), OPEN, [], 620.0) for t in tr}
    marks[TR["MORN"]["id"]] = P.mark_trade(TR["MORN"], q(255.0, date="2026-12-09"), CLOSED, [], 620.0)   # a close past +1R: the trail line in the summary
    (out / "summary.json").write_text(json.dumps({"trades": tr, "marks": marks, "expect": P.summarise(tr, marks)}), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
