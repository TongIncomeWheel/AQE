"""Live weather, re-arm on reclaim and the sector check (PM, 17 Dec 2026).

On 17 Dec the monitor's weather was 13 of 16 signals frozen at the last close while SPY was +2.3%, QQQ +3.1%, SMH +5.9% and XLV +0.5%; every GO
was Health Care; CRWD, DDOG and RBRK were marked broken at the 16 Dec close and then ran, and a broken name was never watched again.
Run: python -m pytest aqev2/triggers/tests -q   (made-up prices, no network)."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check  # noqa: E402
import live_market as LM  # noqa: E402
import monitor  # noqa: E402
import review as RV  # noqa: E402
import tier as T  # noqa: E402

SES, PREV = "2026-12-17", "2026-12-16"


# ------------------------------------------------------------------ (a) live weather
def _ref(n=10):
    """A made-up reference: n stocks closed at 100 on 16 Dec, sums of 39 and 49 closes at 100, a year's highest close 110 and lowest 90."""
    st = {f"S{i}": [100.0, 3900.0, 4900.0, 110.0, 90.0, 112.0, 88.0] for i in range(n)}
    days = [{"date": f"d{i}", "up4": 10, "dn4": 20, "net": -5} for i in range(19)]
    return {"status": "OK", "session": PREV, "n": n, "stocks": st, "days": days,
            "funds": {"SPY": {"pc": 100.0, "c63": 100.0}, "RSP": {"pc": 50.0, "c63": 50.0}, "SMH": {"pc": 200.0, "c63": 180.0},
                      "HYG": {"pc": 80.0, "c63": 80.0}, "LQD": {"pc": 100.0, "c63": 100.0}}}


def _rows(prices):
    return [{"symbol": f"S{i}", "price": p} for i, p in enumerate(prices)]


def test_breadth_counts_from_live_prices():
    # 3 up 4%+, 2 down 4%+, 1 at a new 52-week closing high (111 >= 110), 1 at a low (89 <= 90); a 200 print is a split or bad data: left out
    b = LM.breadth(_ref(), _rows([104, 105, 111, 96, 89, 100.5, 99.5, 100, 101, 200]))
    assert b["status"] == "OK" and b["read"] == 9 and b["left_out"] == 1
    assert (b["up4"], b["dn4"], b["up"], b["down"]) == (3, 2, 5, 3)
    assert (b["highs"], b["lows"]) == (1, 1)
    assert b["ratio5"] == round((4 * 10 + 3) / (4 * 20 + 2), 2)          # the last 4 sessions plus today
    assert b["nh8"] == round((7 * -5 + 0) / 8, 1) and b["nh20"] == round((19 * -5 + 0) / 20, 1)
    # above the 50-day with today's price in it: (4900 + p) / 50 < p  <=>  p > 100
    assert b["a50"] == round(5 / 9 * 100, 1) and b["a40"] == round(5 / 9 * 100, 1)
    assert b["line"].startswith("3 stocks are up 4% or more today and 2 are down 4% or more")


def test_breadth_is_loud_when_it_cannot_read():
    assert LM.breadth(_ref(), [])["status"] == "MISSING"
    few = LM.breadth(_ref(), _rows([101, 102, 103]))
    assert few["status"] == "MISSING" and "only 3 of the 10" in few["reason"]
    part = LM.breadth(_ref(), _rows([101, 102, 103, 104, 105, 106, 107]))
    assert part["status"] == "PARTIAL" and "7 of the 10" in part["reason"]
    assert LM.breadth({"status": "MISSING", "reason": "no file"}, _rows([1]))["reason"] == "no file"


def _fq(**chg):
    """Fund quotes: each {price, previousClose, changePercentage, timestamp}."""
    out = {}
    for sym, c in chg.items():
        pc = {"SPY": 100.0, "RSP": 50.0, "SMH": 200.0, "HYG": 80.0, "LQD": 100.0}.get(sym, 100.0)
        out[sym] = {"symbol": sym, "price": round(pc * (1 + c / 100), 4), "previousClose": pc, "changePercentage": c, "timestamp": 1797522560}
    return out


SECT_17DEC = dict(XLK=3.9, XLC=3.0, XLY=2.6, XLI=2.0, XLF=1.8, XLB=1.2, XLE=1.0, XLRE=0.8, XLU=0.6, XLV=0.5, XLP=0.2)


def test_sector_rank_live_and_rsp_against_spy_today():
    q = _fq(SPY=2.3, RSP=1.2, SMH=5.9, HYG=0.3, LQD=0.1, **SECT_17DEC)
    s = LM.sectors(q)
    assert s["status"] == "OK" and [r["etf"] for r in s["rows"][:3]] == ["XLK", "XLC", "XLY"]
    xlv = next(r for r in s["rows"] if r["etf"] == "XLV")
    assert xlv["rank"] == 10 and xlv["of"] == 11 and xlv["vs_spy_pts"] == -1.8
    assert s["line"].startswith("Money today: Technology (+3.9%), Communication Services (+3.0%), Consumer Discretionary (+2.6%) lead")
    p = LM.pairs(_ref(), q)
    assert p["rsp_spy_today"]["gap"] == -1.1 and "behind by 1.10 points" in p["rsp_spy_today"]["text"]
    assert p["rsp"]["gap"] == round((1.012 - 1.023) * 100, 2)               # 3 months: today's price against the close 63 sessions back
    assert p["smh"]["gap"] == round((200 * 1.059 / 180 - 1.023) * 100, 2)
    few = LM.sectors(_fq(XLK=1.0, XLV=0.5))
    assert few["status"] == "MISSING" and "only 2 of the 11" in few["reason"]


def test_evaluate_stale_reference_is_loud_and_never_counts_against_the_wrong_close():
    q = _fq(SPY=2.3, RSP=1.2, SMH=5.9, HYG=0.3, LQD=0.1, **SECT_17DEC)
    rows = _rows([104] * 10)
    ok = LM.evaluate(_ref(), rows, q, "Thu 17 Dec 23:46 SGT", "x", SES, {}, phase="open")
    assert ok["status"] == "OK" and ok["breadth"]["up4"] == 10 and ok["calls"] == 17
    assert ok["line"].startswith("Market live at Thu 17 Dec 23:46 SGT: 10 stocks up 4% or more against 0 down 4% or more")
    old = {**_ref(), "session": "2026-12-15"}
    st = LM.evaluate(old, rows, q, "t", "x", SES, {}, phase="open")
    assert st["breadth"]["status"] == "STALE" and "not the last session (2026-12-16)" in st["breadth"]["reason"]
    assert st["status"] == "PARTIAL" and st["sectors"]["status"] == "OK" and "Breadth:" in st["reason"]   # the sector rank still works
    assert (st["pairs"]["rsp"] or {}).get("gap") is None                                                   # no 3-month gap on an old close
    none = LM.evaluate(None, rows, {}, "t", "x", SES, {}, phase="open")
    assert none["status"] == "MISSING" and none["breadth"]["status"] == "MISSING"
    assert LM.prev_session("2026-12-21", {}) == "2026-12-18" and LM.prev_session("2026-12-28", {"2026-12-25": {"closed": True}}) == "2026-12-24"


def test_weather_items_use_the_close_of_day_rules_and_say_live():
    lm = LM.evaluate(_ref(), _rows([104, 105, 111, 96, 89, 100.5, 99.5, 100, 101, 102]), _fq(SPY=2.3, RSP=1.2, SMH=5.9, HYG=0.3, LQD=0.1, **SECT_17DEC),
                     "Thu 17 Dec 23:46 SGT", "x", SES, {}, phase="open")
    up4 = LM.weather_item("up4", lm, "c")
    assert up4["state"] == "MET" and up4["label"] == "Met now (the close decides)" and up4["live"] and up4["note"] == "live: read at Thu 17 Dec 23:46 SGT"
    assert LM.weather_item("a50", lm, "c")["state"] == "MET"                  # 6 of 10 above (60%)
    assert LM.weather_item("rsp", lm, "c")["state"] == "NOT_MET"              # 3 months: RSP +1.2% against SPY +2.3% on flat bases = -1.1 points
    assert LM.weather_item("smh", lm, "c")["state"] == "MET"                  # SMH well ahead
    assert LM.weather_item("spread", lm, "c") is None and LM.weather_item("y2", lm, "c") is None   # day-late tables: not refreshed
    assert set(LM.NOT_LIVE) == {"qqq_weekly", "spread", "y2", "last5"} and len(LM.INTRADAY) == 9     # 3 + 9 = 12 of 16 read live


def test_weather_rsp_three_month_rule():
    lm = {"phase": "open", "at": "t", "breadth": {}, "pairs": {"rsp": {"gap": -0.2}, "rsp_spy_today": {"gap": -1.1}}}
    it = LM.weather_item("rsp", lm, "c")
    assert it["state"] == "NOT_MET" and "today −1.10 points" in it["value"]


def test_build_ref_from_a_price_file():
    days = pd.bdate_range("2025-10-01", "2026-12-16")
    rows = []
    for k, tk in enumerate(["AAA", "BBB", "SPY", "RSP"]):
        for i, d in enumerate(days):
            c = 100 + i * 0.1 * (1 if k != 1 else -1)
            rows.append({"date": d, "ticker": tk, "high": c + 1, "low": c - 1, "close": c})
    rows.append({"date": pd.Timestamp("2026-12-17"), "ticker": "AAA", "high": 1, "low": 1, "close": 1})   # after the session: never read
    ref = LM.build_ref(pd.DataFrame(rows), {"AAA": {}, "BBB": {}}, "2026-12-16")
    assert ref["status"] == "OK" and ref["session"] == "2026-12-16" and set(ref["stocks"]) == {"AAA", "BBB"}
    n = len(days)
    pc = 100 + (n - 1) * 0.1
    a = ref["stocks"]["AAA"]
    assert a[0] == round(pc, 4) and a[1] == round(sum(100 + i * 0.1 for i in range(n - 39, n)), 2) and a[3] == round(pc, 4)   # highest close = the last
    assert ref["funds"]["SPY"]["c63"] == round(100 + (n - 63) * 0.1, 4) and "XLK" in ref["funds_missing"]
    assert ref["days"] == []   # fewer than 500 stocks a day: no day counts (market_v2's own floor)


# ------------------------------------------------------------------ (b) re-arm on reclaim
def _tr(i, tk, kind, role, level, src="Desk standard levels (no set-up on the chart)"):
    return {"id": i, "ticker": tk, "scope": "stock", "role": role, "kind": kind, "level": level, "valid_until": "2026-12-31", "plain": "p", "sources": [src], "texts": [], "cand": True}


def _book(trigs, tks):
    return {"stocks": [{"ticker": t, "name": t, "sources": ["Desk standard levels"], "gate": {"group": True, "rs": True}} for t in tks], "triggers": trigs}


def _vol(px, pc, pace, phase="open"):
    return {"phase": phase, "price": px, "prev_close": pc, "pace": pace, "volume": 1, "avg30": 1}


def test_crwd_like_broken_yesterday_reclaims_with_strength_today():
    # 16 Dec close broke 240.95; the 17 Dec book's own levels are new (a 50-day under the price is not even met). Live: 241.31, +2.6%, volume 1.3x.
    book = _book([_tr("c1", "CRWD", "close_above", "acts", 278.37), _tr("c2", "CRWD", "close_below", "wrong", 240.07)], ["CRWD"])
    items = {"c1": {"state": "NOT_YET", "dist_pct": 15.4, "price": 241.31}, "c2": {"state": "NOT_YET", "price": 241.31}}
    prev = {"CRWD": {"tier": "waiting", "changes": [], "broke": {"level": 240.95, "kind": "close_below", "session_date": PREV, "at": "Thu 17 Dec 05:02 SGT"}}}
    n = T.compute_names(book, items, prev, "Thu 17 Dec 23:46 SGT", "iso", SES, vols={"CRWD": _vol(241.31, 235.13, 1.3)}, phase="open")["CRWD"]
    assert n["tier"] == "ready" and n["word"] == "Reclaimed"
    assert n["reason"].startswith("reclaimed 240.95, the wrong-if level it closed under on 16 Dec: now 241.31, +2.6% on the day, volume 1.3× its normal pace")
    assert n["changes"][-1]["from"] == "waiting" and n["changes"][-1]["to"] == "ready" and "reclaimed 240.95" in n["changes"][-1]["reason"]
    assert n["reclaim"]["active"] and n["reclaim"]["how"] == "live" and n["broke"]["level"] == 240.95   # the break is kept until a close above clears it
    # an hour later the volume pace has faded under 1.0: a reclaim holds for the session while the price stays above the level
    n2 = T.compute_names(book, items, {"CRWD": n}, "Fri 18 Dec 00:46 SGT", "iso2", SES, vols={"CRWD": _vol(242.0, 235.13, 0.8)}, phase="open")["CRWD"]
    assert n2["word"] == "Reclaimed" and n2["reclaim"]["since"] == "Thu 17 Dec 23:46 SGT"
    # back under the level: the reclaim is lost, said in words
    n3 = T.compute_names(book, {**items, "c1": {**items["c1"], "price": 239.0}}, {"CRWD": n2}, "Fri 18 Dec 01:16 SGT", "iso3", SES,
                         vols={"CRWD": _vol(239.0, 235.13, 1.2)}, phase="open")["CRWD"]
    assert n3["word"] != "Reclaimed" and not n3["reclaim"]["active"] and n3["reclaim"]["text"].startswith("lost the reclaim: back under 240.95")


def test_ddog_like_still_under_the_broken_level_is_not_reclaimed():
    book = _book([_tr("d1", "DDOG", "close_above", "acts", 198.80)], ["DDOG"])
    items = {"d1": {"state": "NOT_YET", "dist_pct": 1.8, "price": 195.19}}
    prev = {"DDOG": {"tier": "waiting", "changes": [], "broke": {"level": 213.54, "kind": "close_below", "session_date": PREV}}}
    n = T.compute_names(book, items, prev, "c", "i", SES, vols={"DDOG": _vol(195.19, 186.30, 2.0)}, phase="open")["DDOG"]
    assert n["word"] == "Not yet" and not n["reclaim"]["active"]
    assert n["reclaim"]["text"] == "still under 213.54, the wrong-if level it closed under on 16 Dec: now 195.19"


def test_rbrk_like_above_but_light_volume_waits_then_a_close_above_re_arms_it():
    book = _book([_tr("r1", "RBRK", "price_below", "acts", 110.17)], ["RBRK"])
    items = {"r1": {"state": "NOT_YET", "dist_pct": 4.9, "price": 115.94}}
    prev = {"RBRK": {"tier": "waiting", "changes": [], "broke": {"level": 115.02, "kind": "close_below", "session_date": PREV}}}
    n = T.compute_names(book, items, prev, "c", "i", SES, vols={"RBRK": _vol(115.94, 112.0, 0.7)}, phase="open")["RBRK"]
    assert n["word"] == "Not yet" and not n["reclaim"]["active"]
    assert "but not with strength yet: volume 0.70× its normal pace (it needs 1.0×); a close above it re-arms it" in n["reclaim"]["text"]
    down = T.compute_names(book, items, prev, "c", "i", SES, vols={"RBRK": _vol(115.94, 116.5, 1.5)}, phase="open")["RBRK"]
    assert "it is down on the day" in down["reclaim"]["text"]
    # the settling run: the 17 Dec close 116.20 is above 115.02 -> reclaimed by the close, no volume test, and the break is cleared for good
    s = T.compute_names(book, items, {"RBRK": n}, "Fri 18 Dec 05:02 SGT", "i", SES, vols={"RBRK": _vol(116.2, 112.0, 0.7, "closed")}, phase="settle")["RBRK"]
    assert s["word"] == "Reclaimed" and s["reclaim"]["how"] == "close" and "broke" not in s
    assert s["reason"] == "closed back above 115.02 (116.20), the wrong-if level it closed under on 16 Dec: back on watch"
    nxt = T.compute_names(book, items, {"RBRK": s}, "c", "i", "2026-12-18", vols={"RBRK": _vol(117.0, 116.2, 1.0)}, phase="open")["RBRK"]
    assert nxt["word"] == "Not yet" and "reclaim" not in nxt   # a new session: the name is simply watched on its own levels


def test_a_sticky_break_in_todays_book_is_lifted_by_a_reclaim_and_comes_back_if_lost():
    # the same wrong-if level is still in today's book and still MET from yesterday's close (a close is a fact): the reclaim lifts it
    book = _book([_tr("x1", "XYZ", "close_above", "acts", 120.0), _tr("x2", "XYZ", "close_below", "wrong", 100.0, src="AIC oneil (hold)")], ["XYZ"])
    met = {"state": "MET", "met_session": PREV, "first_met_at": "the close of 2026-12-16", "price": 102.5}
    items = {"x1": {"state": "NOT_YET", "dist_pct": 17.0, "price": 102.5}, "x2": met}
    first = T.compute_names(book, items, {}, "Thu 17 Dec 05:02 SGT", "i", PREV, vols={"XYZ": _vol(98.0, 99.0, 1.0, "closed")}, phase="settle")["XYZ"]
    assert first["tier"] == "broken" and first["broke"] == {"level": 100.0, "kind": "close_below", "session_date": PREV, "at": "Thu 17 Dec 05:02 SGT", "id": "x2"}
    n = T.compute_names(book, items, {"XYZ": first}, "Thu 17 Dec 23:00 SGT", "i", SES, vols={"XYZ": _vol(102.5, 98.0, 1.4)}, phase="open")["XYZ"]
    assert n["tier"] == "ready" and n["word"] == "Reclaimed" and n["changes"][-1]["from"] == "broken"
    lost = T.compute_names(book, {**items, "x2": {**met, "price": 99.5}}, {"XYZ": n}, "Thu 17 Dec 23:30 SGT", "i", SES, vols={"XYZ": _vol(99.5, 98.0, 1.4)}, phase="open")["XYZ"]
    assert lost["tier"] == "broken" and lost["broke"]["session_date"] == PREV   # the same level: the first break's session is kept, so it can reclaim again


def test_a_break_today_is_never_reclaimed_the_same_day():
    book = _book([_tr("y1", "YYY", "price_below", "wrong", 50.0)], ["YYY"])
    items = {"y1": {"state": "MET", "met_session": SES, "price": 51.0}}
    n = T.compute_names(book, items, {}, "c", "i", SES, vols={"YYY": _vol(51.0, 49.0, 2.0)}, phase="open")["YYY"]
    assert n["tier"] == "broken" and n["broke"]["session_date"] == SES and "reclaim" not in n


def test_a_later_close_above_clears_a_broken_close_level_in_the_checker():
    t = {"id": "w", "ticker": "X", "role": "wrong", "kind": "close_below", "level": 100.0, "valid_until": "2026-12-31", "sources": ["Daily Scan"], "scope": "stock"}
    prev = {"state": "MET", "met_session": PREV, "first_met_at": "the close of 2026-12-16"}
    q = {"price": 101.0, "high": 101.5, "low": 99.0, "volume": 1, "date": SES}
    closed = check.evaluate(t, q, {"phase": "closed", "session_date": SES, "frac": 1.0, "checked_at": "c"}, prev)
    assert closed["state"] != "MET" and closed["reclaimed_close"] == SES and closed["broke_session"] == PREV and "met_session" not in closed
    live = check.evaluate(t, q, {"phase": "open", "session_date": SES, "frac": 0.5, "checked_at": "c"}, prev)
    assert live["state"] == "MET"   # during the session the close has not happened: the reclaim is the tile's (tier.reclaim_read), not the checker's
    same = check.evaluate(t, {**q, "date": PREV}, {"phase": "closed", "session_date": PREV, "frac": 1.0, "checked_at": "c"}, prev)
    assert same["state"] == "MET"


def test_reclaim_text_on_a_go_name_and_old_breaks_are_forgotten():
    book = _book([_tr("g1", "GGG", "close_above", "acts", 50.0, src="Entry Scanner"), _tr("g2", "GGG", "close_below", "wrong", 48.0, src="Entry Scanner")], ["GGG"])
    items = {"g1": {"state": "AWAITING_CLOSE", "price": 50.5, "dist_pct": -1.0}, "g2": {"state": "NOT_YET", "price": 50.5}}
    prev = {"GGG": {"tier": "ready", "changes": [], "broke": {"level": 49.0, "kind": "close_below", "session_date": PREV}}}
    n = T.compute_names(book, items, prev, "c", "i", SES, vols={"GGG": _vol(50.5, 49.5, 1.2)}, phase="open")["GGG"]
    assert n["tier"] == "go" and "reclaimed 49.00" in n["changes"][-1]["reason"]
    old = {"GGG": {**prev["GGG"], "broke": {"level": 49.0, "kind": "close_below", "session_date": "2026-11-30"}}}
    assert "broke" not in T.compute_names(book, items, old, "c", "i", SES, vols={"GGG": _vol(50.5, 49.5, 1.2)}, phase="open")["GGG"]


# ------------------------------------------------------------------ (c) the sector check in the GO review
SECT = {"GKOS": {"sector": "Healthcare", "etf": "XLV", "rank": 1, "of": 11}, "NVDA": {"sector": "Technology", "etf": "XLK", "rank": 4, "of": 11}}
PAPER = {"trades": [], "marks": {}, "summary": {"open_risk_r": 0.0}, "headline": "No paper trade open"}
MK = ({"met": 10, "of": 16, "live": 12}, {"call": "NEUTRAL", "word": "Neutral"})
LIVE = {"reads": {t: {"verdict": "ADVANCE", "counts": {"ADVANCE": 5}, "voters": 7, "session_date": SES} for t in ("GKOS", "NVDA")}}


def _rb():
    return {"stocks": [{"ticker": "GKOS", "sources": ["Entry Scanner"]}, {"ticker": "NVDA", "sources": ["Entry Scanner"]}], "holidays": []}


def _lm():
    return LM.evaluate(None, None, _fq(SPY=2.3, RSP=1.2, **SECT_17DEC), "Thu 17 Dec 23:46 SGT", "x", SES, {}, phase="open")


def test_a_health_care_go_on_a_tech_day_goes_to_review_and_says_why():
    names = {"GKOS": {"tier": "go", "changes": []}, "NVDA": {"tier": "go", "changes": []}}
    vols = {"GKOS": {"pace": 1.4}, "NVDA": {"pace": 1.4}}
    r = RV.block(_rb(), names, vols, PAPER, *MK, SES, SECT, LIVE, live_market=_lm(), leadership={"status": "MISSING", "reason": "not on the desk yet"})
    g, v = r["names"]["GKOS"], r["names"]["NVDA"]
    assert g["grade"] == "REVIEW" and g["fails"] == ["sector"]
    assert ("Healthcare is 10th of 11 sector funds today, 1.8 points behind the S&P; the money today is in Technology, Communication Services and "
            "Consumer Discretionary") in g["line"]
    assert g["sector_move_rank"] == 10 and g["sector_chg_1d"] == 0.5 and g["sector_move_live"]      # today's move order is the live one
    assert v["grade"] == "ACTION-READY" and "Technology (XLK) is 1st of 11 sector funds today" in v["line"]
    assert "the sector check fails for 1 of 2 (Healthcare behind today's money)" in r["headline"]
    sr = r["sector_read"]
    assert sr["short_status"] == "MISSING" and "the short-term leadership read is unavailable (not on the desk yet)" in sr["line"]   # LOUD
    assert "the short-term leadership read is unavailable" in g["checks"]["sector"]["text"]


def _lead(rot_flag, xlv_rotation, xlv_r3):
    rows = [{"etf": e, "name": n, "chg_1d": 0, "chg_3d": 0, "chg_5d": 0, "rank_3d": i, "rank_5d": i, "rank_long": i, "rotation": None}
            for i, (e, n) in enumerate(LM.SECTORS, 1)]
    for r in rows:
        if r["etf"] == "XLV":
            r["rank_3d"], r["rotation"] = xlv_r3, xlv_rotation
    return {"status": "OK", "reason": None, "as_of": PREV, "sectors": rows, "leaders_short": ["XLK"],
            "rotation": {"flag": rot_flag, "text": "money is moving from Health Care into Technology" if rot_flag else None}}


def test_short_term_read_fading_or_low_while_rotating():
    names = {"GKOS": {"tier": "go", "changes": []}}
    calm = LM.evaluate(None, None, _fq(SPY=1.0, RSP=1.0, **{e: 1.0 + i * 0.01 for i, (e, _) in enumerate(LM.SECTORS)}), "t", "x", SES, {}, phase="open")
    fade = RV.block(_rb(), names, {"GKOS": {"pace": 1.4}}, PAPER, *MK, SES, SECT, LIVE, live_market=calm, leadership=_lead(True, "fading", 4))
    assert fade["names"]["GKOS"]["fails"] == ["sector"]
    assert "Healthcare is fading on the short-term read while the money rotates (money is moving from Health Care into Technology)" in fade["names"]["GKOS"]["line"]
    low = RV.block(_rb(), names, {"GKOS": {"pace": 1.4}}, PAPER, *MK, SES, SECT, LIVE, live_market=calm, leadership=_lead(True, None, 9))
    assert "Healthcare ranks 9th of 11 over 3 days while the money rotates" in low["names"]["GKOS"]["line"]
    quiet = RV.block(_rb(), names, {"GKOS": {"pace": 1.4}}, PAPER, *MK, SES, SECT, LIVE, live_market=calm, leadership=_lead(False, "fading", 9))
    assert quiet["names"]["GKOS"]["grade"] == "ACTION-READY"                    # fading without a rotation flag is shown, not failed
    assert "short-term read: 9th over 3 days, 7th over 5 days, fading" in quiet["names"]["GKOS"]["checks"]["sector"]["text"]
    blind = RV.block(_rb(), names, {"GKOS": {"pace": 1.4}}, PAPER, *MK, SES, SECT, LIVE, live_market={"status": "NOT_OPEN", "reason": "premarket"},
                     leadership={"status": "MISSING", "reason": "x"})
    assert blind["names"]["GKOS"]["fails"] == ["sector"] and "no sector read at this check" in blind["names"]["GKOS"]["line"]
    assert blind["sector_read"]["live_status"] == "MISSING"


def test_load_leadership_missing_and_present(tmp_path):
    assert RV.load_leadership(tmp_path / "none.json")["status"] == "MISSING"
    (tmp_path / "l.json").write_text(json.dumps(_lead(True, "fading", 9)))
    assert RV.load_leadership(tmp_path / "l.json")["status"] == "OK"
    (tmp_path / "b.json").write_text(json.dumps({"status": "UNAVAILABLE", "reason": "the price file is missing"}))
    assert RV.load_leadership(tmp_path / "b.json") == {"status": "UNAVAILABLE", "reason": "the price file is missing"}


# ------------------------------------------------------------------ the monitor puts it together (fake FMP, no network)
def test_monitor_reads_the_market_live_and_says_what_is_not_refreshed(tmp_path, monkeypatch):
    now = datetime(2026, 12, 17, 15, 46, tzinfo=timezone.utc)   # 10:46 New York, 23:46 SGT
    ts = int(now.timestamp())
    ref = _ref()
    wx_checks = [{"id": f"wx{i:02d}", "key": k, "label": lab, "cadence": cad, "symbols": [], "as_of": PREV}
                 for i, (k, lab, _, cad, _, _) in enumerate(__import__("weather").SPEC, 1)]
    wx_checks = [{**c, "symbols": {"qqq_daily": ["QQQ"], "qqq_5d": ["QQQ"], "vix": ["^VIX"]}.get(c["key"], [])} for c in wx_checks]
    at_build = {c["id"]: {"state": "NOT_MET", "label": "Not met", "value": "build", "final": True} for c in wx_checks}
    book = {"built_at": "t", "session": PREV, "stocks": [{"ticker": "CRWD", "name": "CrowdStrike", "ref": {"avg30_vol": 1000}}],
            "triggers": [_tr("c1", "CRWD", "close_above", "acts", 278.37)], "weather": {"checks": wx_checks}, "at_build": {"items": at_build}, "live_ref": ref}
    fq = _fq(SPY=2.3, RSP=1.2, SMH=5.9, HYG=0.3, LQD=0.1, **SECT_17DEC)
    for v in fq.values():
        v["timestamp"] = ts
    calls = []

    def fake_get(path, tries=3):
        calls.append(path)
        if path.startswith("company-screener"):
            return _rows([104, 105, 111, 96, 89, 100.5, 99.5, 100, 101, 102])
        if path.startswith("quote?symbol="):
            sym = path.split("symbol=")[-1]
            if sym in fq:
                return [fq[sym]]
            if sym == "CRWD":
                return [{"price": 241.31, "dayHigh": 242, "dayLow": 236, "volume": 600, "timestamp": ts, "open": 236, "previousClose": 235.13}]
            return [{"price": 600.0, "timestamp": ts}]
        if path.startswith("historical-price-eod/light"):
            return [{"price": 600.0 - i} for i in range(130)]
        return None

    monkeypatch.setattr(monitor, "_get", fake_get)
    monkeypatch.setattr(monitor, "load_holidays", lambda: {})
    monkeypatch.setattr(RV, "load_leadership", lambda path=None: {"status": "MISSING", "reason": "not on the desk yet"})
    bp, pp, op = tmp_path / "book.json", tmp_path / "prev.json", tmp_path / "out.json"
    bp.write_text(json.dumps(book))
    pp.write_text(json.dumps({"names": {"CRWD": {"tier": "waiting", "changes": [], "broke": {"level": 240.95, "kind": "close_below", "session_date": PREV}}}}))
    st = monitor.run(bp, pp, op, False, now=now)
    lm = st["live_market"]
    assert lm["status"] == "OK" and lm["breadth"]["up4"] == 3 and lm["sectors"]["rows"][0]["etf"] == "XLK"
    assert sum(1 for c in calls if c.startswith("company-screener")) == 1 and sum(1 for c in calls if c.split("symbol=")[-1] in LM.FUNDS) == 16
    w = st["weather"]
    assert w["live"] == 12 and len(w["not_refreshed"]) == 4
    assert w["line"].startswith("Weather ") and "12 read live at Thu 17 Dec 23:46 SGT; 4 not refreshed at this check (QQQ weekly trend up: a weekly reading" in w["line"]
    assert st["items"]["wx12"]["note"].startswith("not refreshed at this check: the credit-spread table publishes a day late")
    assert st["items"]["wx04"]["live"] and st["items"]["wx04"]["label"] == "Met now (the close decides)"
    n = st["names"]["CRWD"]
    assert n["word"] == "Reclaimed" and n["tier"] == "ready" and "reclaimed 240.95" in n["reason"]
    assert st["review"]["sector_read"]["short_status"] == "MISSING"


def test_a_reclaimed_name_held_back_elsewhere_still_comes_back_on_the_board():
    # RBRK on 17 Dec: reclaimed 115.02 with strength, but its only buy level (the 110.17 pullback, bounced) is 5.6% behind it: "Met, not clean" sits off the
    # board, so the reclaim is what puts it back on watch, with the other reason kept
    book = _book([_tr("r1", "RBRK", "close_above", "acts", 110.17)], ["RBRK"])
    items = {"r1": {"state": "AWAITING_CLOSE", "price": 116.29, "dist_pct": -5.6}}
    prev = {"RBRK": {"tier": "waiting", "changes": [], "broke": {"level": 115.02, "kind": "close_below", "session_date": PREV}}}
    n = T.compute_names(book, items, prev, "Fri 18 Dec 00:04 SGT", "i", SES, vols={"RBRK": _vol(116.29, 113.5, 1.2)}, phase="open")["RBRK"]
    assert n["tier"] == "ready" and n["word"] == "Reclaimed" and n["reason"].endswith("; also already 5.6% above 110.17: extended")
