"""The `cockpit` block the 5-minute monitor writes (block.py): every price with its time, a missing price as a dash with the ticker and
never a partial total, and a missing source LOUD."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from aqev2.trade_cockpit import block as B  # noqa: E402
from aqev2.trade_cockpit import engine as E  # noqa: E402

NOW = datetime(2026, 12, 18, 11, 31, tzinfo=E.NY)
PH = {"phase": "open", "session_date": "2026-12-18"}
AT = "2026-12-19T00:31+08:00"


def bars(lo=12.9, n=24, vol=1000.0):
    t0 = datetime(2026, 12, 18, 9, 30, tzinfo=E.NY)
    return [{"t": t0 + timedelta(minutes=5 * i), "o": 13.0, "h": 13.2, "l": lo + (0.0 if i == 3 else 0.1), "c": 13.1, "v": vol} for i in range(n)]


def daily(n=25, c=13.0):
    return [{"d": f"2026-11-{i + 1:02d}", "h": c * 1.03, "l": c * 0.99, "c": c} for i in range(n)]


def trade(tk="ALKS", **k):
    return {"id": f"{tk}-1", "ticker": tk, "shares": 90, "entry": 53.5, "stop": 50.06, "entered_at_iso": "2026-12-11T23:18:00+08:00", "status": "open", **k}


EL = {"session": "2026-12-17", "names": [
    {"ticker": "BB", "name": "BlackBerry", "setup": {"name": "Momentum breakout", "status": "READY"}, "tactics": ["break"], "buy": 11.79, "yc": 11.71, "close": 11.71,
     "breaks": [{"name": "the flag line", "level": 11.79}], "supports": [{"name": "yesterday's low", "level": 11.4}]},
    {"ticker": "AHR", "name": "American Healthcare", "setup": {"name": "Undercut and rally", "status": "WAITING"}, "yc": 63.39, "close": 63.39}]}
SIG = {"session_date": "2026-12-18", "items": [{"id": "sig-BB", "ticker": "BB", "go": True, "tactic": "break", "level": 11.79, "level_name": "the flag line",
                                                "price": 11.79, "stop": 11.25, "at": "2026-12-18T22:36+08:00", "text": "BB through the flag line 11.79."}]}


MONEY = {"money": {"status": "OK", "reason": None, "as_of": "2026-12-17", "lead_themes": ["Space"], "rotation": {"flag": False, "text": None}, "etfs": {
    "XLK": {"name": "Technology", "short_lead": True, "long_ok": False, "strong": False, "fading": False, "rank_1d": 4, "rank_5d": 1, "rotation": "rising", "text": "4th of 11 on the day, 1st over 5 days"},
    "XLV": {"name": "Health Care", "short_lead": False, "long_ok": False, "strong": False, "fading": False, "rank_1d": 6, "rank_5d": 9, "rotation": "fading", "text": "6th of 11 on the day, 9th over 5 days"}}},
    "sector_of": {"BB": {"etf": "XLK", "sector": "Technology"}, "ALKS": {"etf": "XLV", "sector": "Health Care"}, "DIS": {"etf": "XLV", "sector": "Health Care"}, "NVDA": {"etf": "XLK", "sector": "Technology"}},
    "themes_of": {"AHR": ["Space"]}}


def build(doc=None, quotes=None, el=EL, bars_of=None, shortlist=None, info=None, **k):
    doc = {"updated_at_iso": "2026-12-18T10:00:00+08:00", "trades": [trade()]} if doc is None else doc
    quotes = {"ALKS": {"price": 68.44, "prev_close": 69.01, "at_iso": AT, "from": "the quote at this check"}} if quotes is None else quotes
    bars_of = {"BB": bars(), "AHR": bars(63.0), "SPY": bars(), "QQQ": bars(), "IWM": bars(), "RSP": bars(), "ALKS": bars(68.0)} if bars_of is None else bars_of
    k.setdefault("money", MONEY)
    return B.build(NOW, PH, el, None if el else "not built", doc, info or {"status": "OK"}, {"names": []}, quotes, {"ALKS": daily(c=60.0)}, bars_of, {},
                   SIG, {"items": [{"at": "2026-12-18T22:36+08:00", "kind": "go", "text": "BB through the flag line."}]},
                   shortlist if shortlist is not None else {"items": [{"t": "NVDA", "name": "Nvidia"}, {"t": "BB"}]}, [], None,
                   {"BB": {"pct": 5.86, "as_of": "2026-12-17", "prev_close": 11.71}}, **k)


def test_the_block_reads_ok_and_answers_first():
    b = build()
    assert b["status"] == "OK" and b["phase"] == "A" and b["live_orders"] is False
    assert b["headline"].startswith("Risk per trade is $310 (reduced: only 0 closed trades so far")
    assert json.loads(json.dumps(b))["tiles"]["one_r"] == 620.0            # the whole block is plain JSON


def test_every_price_carries_its_time_and_where_it_came_from():
    b = build()
    for g in b["focus"]["groups"]:
        for n in g["names"]:
            if n["price"] is not None:
                assert n["price_at_iso"] and n["price_from"], n["ticker"]
            else:
                assert n["price_reason"], n["ticker"]
    p = b["positions"][0]
    assert (p["price"], p["price_at_iso"], p["price_from"]) == (68.44, AT, "the quote at this check")
    bb = b["focus"]["groups"][0]["names"][0]
    assert bb["price_from"].startswith("the close of the 11:25 to 11:30 New York candle") and bb["price_at_iso"] == "2026-12-19T00:30+08:00"


def test_the_focus_list_is_the_list_by_set_up_then_held_then_index_funds_then_tracking():
    g = build()["focus"]["groups"]
    assert [(x["key"], x["label"]) for x in g] == [("list", "Momentum breakout"), ("list", "Undercut and rally"), ("held", "You hold"), ("index", "Index funds"),
                                                   ("tracking", "Tracking (your shortlist)")]
    assert [n["ticker"] for n in g[3]["names"]] == ["SPY", "QQQ", "IWM", "RSP"]
    assert [n["ticker"] for n in g[4]["names"]] == ["NVDA"]                # BB is already on the list: not listed twice
    bb = g[0]["names"][0]
    assert bb["go"][0]["stop"] == 11.25 and bb["levels"][0] == {"kind": "break", "name": "the flag line", "level": 11.79} and bb["adr_pct"] == 5.86


def test_each_name_has_its_stop_choices_from_finished_candles_and_the_day_low_is_the_default():
    bb = build()["focus"]["groups"][0]["names"][0]
    by = {s["key"]: s for s in bb["stops"]}
    assert list(by) == ["day", "c5", "c15", "c30", "vwap5", "premarket"] and bb["default_stop"] == "day"
    assert by["day"]["ok"] and by["day"]["price"] == 12.9 and "09:30 to 11:30 New York" in by["day"]["source"]
    assert by["c5"]["source"].startswith("the low of the 11:25 to 11:30 New York candle") and by["c5"]["adr_x"] is not None
    assert by["premarket"]["ok"] is False and by["premarket"]["reason"]    # not swapped for another level: it says why


def test_a_missing_price_is_a_dash_with_the_ticker_and_never_a_partial_total():
    doc = {"trades": [trade(), trade("MGNI", entry=10.0, stop=9.0)]}
    b = build(doc=doc)
    mg = [p for p in b["positions"] if p["ticker"] == "MGNI"][0]
    assert mg["price"] is None and mg["price_reason"] == "no price for MGNI at this check" and mg["pnl_usd"] is None
    t = b["totals"]
    assert t["missing"] == ["MGNI"] and t["open_pnl_usd"] is None and t["exposure_usd"] is None and b["tiles"]["exposure_pct"] is None
    assert t["open_risk_usd"] is not None                                   # the risk needs no price: stops and entries are on file
    assert "no price for MGNI" in b["headline"] and b["status"] == "PARTIAL" and "MGNI" in b["reason"]


def test_a_share_with_no_stop_makes_the_open_risk_no_limit():
    b = build(doc={"trades": [trade(stop=None)]})
    assert b["totals"]["no_limit"] and b["tiles"]["open_risk_usd"] is None and "no limit" in b["headline"] and b["pending"] == []


def test_pending_orders_are_the_paper_stops_in_or_out_of_the_money():
    b = build(doc={"trades": [trade(stop=53.55, initial_stop=50.06)]})
    p = b["pending"][0]
    assert (p["order"], p["action"], p["shares"], p["price"]) == ("Stop loss", "Sell", 90.0, 53.55) and p["if_filled"].startswith("a gain") and p["from_price_pct"] < 0
    assert b["positions"][0]["original_stop"] == 50.06 and b["positions"][0]["r"] == E.rnd((68.44 - 53.5) / 3.44, 2)


def test_a_missing_list_paper_book_or_fund_file_is_loud(tmp_path):
    b = build(el=None)
    assert b["focus"]["status"] == "MISSING" and "Execution List is not on the desk" in b["focus"]["reason"] and b["status"] == "PARTIAL"
    assert [g["key"] for g in b["focus"]["groups"]] == ["held", "index", "tracking"]
    b = B.build(NOW, PH, EL, None, None, {"status": "MISSING", "reason": "paper.json is not on the branch"}, None, {}, {}, {}, {}, None, None, None, [], None)
    assert b["status"] == "MISSING" and "paper.json is not on the branch" in b["reason"] and b["positions"] == []
    b = build(root=tmp_path)                                                # no fund file under this root
    assert b["status"] == "MISSING" and b["fund"]["one_r"] is None and b["headline"].startswith("The cockpit cannot size")


def test_the_curve_has_one_point_per_closed_trade_and_names_one_with_no_r():
    closed = [trade("MORN", status="closed", exit=50.06, exit_at_iso="2026-12-12T03:49:00+08:00"),
              trade("HAS", id="HAS-1", status="closed", exit=60.0, exit_at_iso="2026-12-13T03:49:00+08:00", stop=None)]
    b = build(doc={"trades": closed})
    assert [(p["ticker"], p["r"], p["cum"]) for p in b["curve"]["points"]] == [("MORN", -1.0, -1.0)] and b["curve"]["no_r"] == ["HAS (HAS-1)"]
    assert b["risk"]["mode"] == "reduced" and b["risk"]["budget"] == 310.0


def test_the_activity_log_is_newest_first_with_pushes_and_paper_events():
    doc = {"trades": [trade()], "cockpit_log": [{"at_iso": "2026-12-19T00:10:00+08:00", "kind": "Stop", "ticker": "ALKS", "trade_id": "ALKS-1", "text": "Stop moved on paper."}]}
    a = build(doc=doc)["activity"]
    assert [x["kind"] for x in a] == ["Cockpit", "GO"]                      # the ALKS entry is in the Cockpit's own log already
    a = build()["activity"]
    assert [x["kind"] for x in a] == ["GO", "Paper book"]


def test_the_engine_names_a_cockpit_trade_it_refuses():
    bad = trade(cockpit=True, initial_stop=50.06, shares=900, initial_shares=900, stop_shares=900, shares_seen=900)
    b = build(doc={"trades": [bad]})
    assert "more than your 1R" in b["checks"][0]["reason"] and b["positions"][0]["engine_refuses"] and b["headline"].startswith("The engine refuses 1 paper trade")


def test_the_pre_market_low_read_before_the_open_is_carried_into_the_session():
    prev = {"session_date": "2026-12-18", "premarket_levels": {"BB": {"low": 11.05, "high": 11.88, "from": "04:00", "to": "09:00"}}}
    b = B.build(NOW, PH, EL, None, {"trades": []}, {"status": "OK"}, None, {}, {}, {"BB": bars()}, {}, None, None, {"items": []}, [], prev)
    pm = [s for s in b["focus"]["groups"][0]["names"][0]["stops"] if s["key"] == "premarket"][0]
    assert pm["ok"] and pm["price"] == 11.05 and "04:00 to 09:00 New York" in pm["source"]


def test_with_the_market_shut_a_name_shows_its_last_close_dated_and_no_change_today():
    b = build(bars_of={}, quotes={})
    spy = [g for g in b["focus"]["groups"] if g["key"] == "index"][0]["names"][0]
    assert spy["price"] is None and spy["price_reason"] == "no price for SPY at this check"          # no bar, no quote, no close on file: a dash
    bb = b["focus"]["groups"][0]["names"][0]
    assert (bb["price"], bb["price_from"], bb["change_pct"]) == (11.71, "the 17 Dec close", None) and bb["price_at_iso"].startswith("2026-12-18T05:00")
    b = B.build(NOW, PH, EL, None, {"trades": []}, {"status": "OK"}, None, {}, {}, {}, {}, None, None, {"items": []}, [], None,
                {"SPY": {"pct": 1.84, "as_of": "2026-12-17", "prev_close": 719.14}})
    spy = [g for g in b["focus"]["groups"] if g["key"] == "index"][0]["names"][0]
    assert (spy["price"], spy["price_from"], spy["change_pct"]) == (719.14, "the 17 Dec close", None)


def test_a_committee_pick_on_the_list_is_in_the_focus_list_with_its_own_group_and_stop_choices():
    """PM, 21 Dec 2026: "Bring in committees advance picks". A pick is on the Execution List as its own source, so the Cockpit's focus list
    shows it in its own group (after his set-ups) with the committee's count, its levels and the same stop choices as any list name."""
    pick = {"ticker": "GD", "name": "General Dynamics", "source": "Committee pick", "on_his_rules": False,
            "setup": {"name": "Committee pick", "status": "3 of 7"}, "committee_pick": {"text": "Committee pick, 3 of 7"}, "tactics": ["break", "take-back"],
            "buy": None, "yc": 367.42, "close": 367.42, "no_level": None,
            "breaks": [{"name": "the TrendScan line", "level": 380.51, "buy": 380.51}], "supports": [{"name": "the Entry Scanner's buy point", "level": 362.03, "buy": 362.03}]}
    el = {**EL, "names": [{**EL["names"][0], "source": "His rules", "committee_pick": None}, EL["names"][1], pick]}
    gd_bars = [{**b, "o": 367.0, "h": 368.0, "c": 367.5} for b in bars(366.0)]
    out = build(el=el, bars_of={"BB": bars(), "AHR": bars(63.0), "GD": gd_bars, "SPY": bars(), "QQQ": bars(), "IWM": bars(), "RSP": bars(), "ALKS": bars(68.0)})
    g = out["focus"]["groups"]
    assert [(x["key"], x["label"]) for x in g][:3] == [("list", "Momentum breakout"), ("list", "Undercut and rally"), ("list", "Committee pick")]
    assert g[2]["note"].endswith("advanced by the committee, not on the list by his rules")
    gd = g[2]["names"][0]
    assert gd["ticker"] == "GD" and gd["source"] == "Committee pick" and gd["committee"] == "Committee pick, 3 of 7" and gd["setup_status"] == "3 of 7"
    assert gd["levels"] == [{"kind": "break", "name": "the TrendScan line", "level": 380.51}, {"kind": "support", "name": "the Entry Scanner's buy point", "level": 362.03}]
    by = {s["key"]: s for s in gd["stops"]}
    assert list(by) == ["day", "c5", "c15", "c30", "vwap5", "premarket"] and gd["default_stop"] == "day" and by["day"]["ok"] and by["day"]["price"] == 366.0
    assert g[0]["names"][0]["source"] == "His rules" and g[0]["names"][0]["committee"] is None and "source" not in g[1]["names"][0]   # an older list row is untouched


def _names(out):
    return {n["ticker"]: n for g in out["focus"]["groups"] for n in g["names"]}


def test_every_name_says_whether_it_is_where_the_money_is_and_fills_its_sector():
    """PM, 22 Dec 2026: "I still not sure i can see the sector and where the money is alignment"."""
    n = _names(build())
    assert (n["BB"]["money"]["side"], n["BB"]["money"]["word"], n["BB"]["sector"]) == ("with", "With the money", "Technology")
    assert "one of the 3 sectors leading over the last 5 days, moving up" in n["BB"]["money"]["line"]
    assert (n["ALKS"]["money"]["side"], n["ALKS"]["sector"]) == ("not", "Health Care")
    assert n["AHR"]["money"]["side"] == "with" and "leading theme (Space)" in n["AHR"]["money"]["line"]   # a leading theme counts without a sector
    gm = _names(build(shortlist={"items": [{"t": "ZZZ", "name": "Unknown"}]}))["ZZZ"]["money"]
    assert gm["side"] is None and gm["word"] == "Sector not known"


def test_todays_sector_ranks_turn_the_read_by_the_desks_live_rule():
    f = lambda tk, etf, rank, vs: B.money_of(tk, MONEY, {etf: {"etf": etf, "rank": rank, "vs_spy_pts": vs}})["side"]   # noqa: E731
    assert f("BB", "XLK", 11, -1.4) == "leaving" and f("BB", "XLK", 11, -0.4) == "with" and f("BB", "XLK", 8, -1.4) == "with"
    assert f("ALKS", "XLV", 2, 0.6) == "arriving" and f("ALKS", "XLV", 2, -0.1) == "not" and f("ALKS", "XLV", 4, 0.6) == "not"
    assert B.money_of("ALKS", MONEY, {"XLV": {"rank": 2, "vs_spy_pts": 0.6}})["today"] == "2nd of 11 now, 0.6 points ahead of the S&P"


def test_the_strip_lines_up_the_list_and_the_book_with_the_money():
    m = build()["money"]
    assert m["status"] == "OK" and [x["name"] for x in m["leaders"]] == ["Technology"] and m["fading"] == ["Health Care"]
    assert m["list"] == {"n": 2, "by": {"with": ["BB", "AHR"]}} and m["held"] == {"n": 1, "by": {"not": ["ALKS"]}}


def test_a_missing_money_read_is_loud_and_never_reads_as_aligned():
    out = build(money=None)
    assert out["money"]["status"] == "MISSING" and "Where the money is" in out["reason"] and out["status"] != "OK"
    assert all(n["money"]["side"] is None for n in _names(out).values() if "money" in n)


def test_a_position_keeps_the_case_it_was_bought_on_beside_todays_read():
    """PM, 22 Dec 2026: "it still feels like our process vs trade management is isolated proceses"."""
    case = {"session": "2026-12-10", "setup": "Momentum high", "vote": {"verdict": "Advance", "advance": 3, "voters": 7}, "money": {"side": "with", "line": "Health Care 1st"}, "trigger": "GO"}
    p = build(doc={"trades": [trade(thread=case)]}, facts={"ALKS": {"vote": {"verdict": "Hold", "advance": 0, "voters": 7}}})["positions"][0]["thread"]
    assert p["entry"] == case and p["now"]["money"]["side"] == "not" and p["now"]["vote"]["verdict"] == "Hold"
    assert build()["positions"][0]["thread"]["entry"] is None
