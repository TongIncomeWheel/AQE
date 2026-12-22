"""The Cockpit's engine: sizing, fees, stop choices, the clock, R, the risk that follows results, totals, suggestions.
(The build guide's checklist items are named in the test names: sizing S1-S3, clock C1-C2.)"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from trade_cockpit import engine as E  # noqa: E402

NY = ZoneInfo("America/New_York")
CFG = E.load_config()
GUIDE = E.schedule(CFG, "guide_example")
PAPER = E.schedule(CFG)
EXAMPLES = [("long", 100, 97, 50_000, 0.5, 0.04, 81, 248.42), ("short", 40, 41.20, 50_000, 0.5, 0.02, 203, 249.90), ("long", 10, 9.80, 25_000, 0.25, 0.01, 283, 62.37)]


# ---------------------------------------------------------------- sizing
@pytest.mark.parametrize("side,entry,stop,account,risk,spread,shares,loss", EXAMPLES)
def test_S1_the_four_sizing_examples_to_the_cent(side, entry, stop, account, risk, spread, shares, loss):
    r = E.size(side, entry, stop, account=account, risk_pct=risk, spread=spread, sched=GUIDE)
    assert r["ok"] and r["shares"] == shares and r["loss"] == loss


def test_S1_the_fourth_example_is_refused_at_zero_shares():
    r = E.size("long", 500, 470, account=10_000, risk_pct=0.25, spread=0.10, sched=GUIDE)
    assert not r["ok"] and r["shares"] == 0 and "one share" in r["reason"]


@pytest.mark.parametrize("sched", [GUIDE, PAPER])
def test_S2_one_more_share_would_always_go_over_the_budget(sched):
    n = 0
    for side in ("long", "short"):
        for entry in (3.17, 11.79, 34.68, 102.51, 459.97, 1890.4):
            for pct in (0.2, 0.9, 2.5, 6.0, 14.0):
                for budget in (310.0, 620.0, 55.0):
                    for spread in (0.0, 0.01, 0.07):
                        stop = round(entry * (1 - pct / 100) if side == "long" else entry * (1 + pct / 100), 2)
                        r = E.size(side, entry, stop, budget=budget, spread=spread, sched=sched)
                        if not r["ok"]:
                            assert E.loss_at_stop(side, 1, entry, stop, spread, sched) > budget
                            continue
                        n += 1
                        assert E.loss_at_stop(side, r["shares"], entry, stop, spread, sched) <= budget + 1e-9
                        assert E.loss_at_stop(side, r["shares"] + 1, entry, stop, spread, sched) > budget
                        assert r["shares"] == int(r["shares"]) and r["loss"] <= budget
    assert n > 300


@pytest.mark.parametrize("entry,stop,budget,word", [
    (100, 101, 620, "wrong side"), (100, 100, 620, "wrong side"), (0, 97, 620, "above zero"), (100, 0, 620, "above zero"), (100, -3, 620, "above zero"),
    (None, 97, 620, "missing"), (100, None, 620, "missing"), (100, "", 620, "missing"), ("abc", 97, 620, "not a number"), (100, "ninety", 620, "not a number"),
    (100, 97, 0, "above zero"), (100, 97, None, "missing"), (100, 97, "lots", "not a number"), (float("nan"), 97, 620, "not a number"), (True, 97, 620, "missing")])
def test_S3_wrong_side_zero_missing_and_text_values_are_refused(entry, stop, budget, word):
    r = E.size("long", entry, stop, budget=budget, sched=PAPER) if budget is not None else E.size("long", entry, stop, account=None, risk_pct=None, sched=PAPER)
    assert not r["ok"] and r["shares"] == 0 and word in r["reason"]


def test_S3_a_short_with_its_stop_under_the_entry_is_refused_and_so_is_a_bad_side_or_spread():
    assert "wrong side" in E.size("short", 40, 39, budget=620, sched=PAPER)["reason"]
    assert not E.size("sideways", 40, 39, budget=620, sched=PAPER)["ok"]
    assert "spread" in E.size("long", 40, 39, budget=620, spread=-0.01, sched=PAPER)["reason"].lower()
    assert "spread" in E.size("long", 40, 39, budget=620, spread="wide", sched=PAPER)["reason"].lower()


def test_the_paper_book_fee_schedule_is_the_default_and_matches_paper_py():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "triggers"))
    import paper as P
    assert CFG["fees"]["default"] == "paper_book" and PAPER["per_share"] == P.FEE_PER_SHARE and PAPER["minimum"] == P.FEE_MIN
    for sh in (1, 50, 137, 138, 700, 5000):
        assert E.fee(PAPER, sh, 30.0, False) == E.fee(PAPER, sh, 30.0, True) == max(P.FEE_MIN, P.FEE_PER_SHARE * sh)
    t = {"shares": 90, "entry": 53.5, "stop": 50.06}
    assert E.breakeven("long", 53.5, 90, PAPER) == P.trail(t, {}, [57.0], None)["breakeven"]   # the same breakeven the trail rule proposes


def test_the_budget_is_the_1R_read_only_from_the_fund_file_and_half_of_it_when_reduced():
    f = E.fund(CFG)
    assert f["status"] == "OK" and f["one_r"] == 620.0 and f["account"]
    assert E.risk_mode([], f["one_r"], CFG["risk"])["budget"] == 310.0
    assert E.risk_mode([], f["one_r"], CFG["risk"], lock="normal")["budget"] == 620.0
    r = E.size("long", 34.68, 33.10, budget=620, spread=0.01, sched=PAPER, account=f["account"])
    assert r["shares"] == 382 and r["loss"] == 618.46 and r["next_loss"] > 620
    assert E.fund(CFG, root=Path("/nonexistent"))["status"] == "MISSING"      # no fund file: LOUD, and no fallback number to size from


def test_a_ceiling_refuses_a_budget_above_it_and_a_bad_risk_setting_stops_the_start():
    assert "ceiling" in E.size("long", 100, 97, budget=700, sched=PAPER, max_budget=620)["reason"]
    for bad in ({"normal_r": 0, "reduced_r": 0.5}, {"normal_r": 1, "reduced_r": -1}, {"reduced_r": 0.5}, {"normal_r": 1.0, "reduced_r": 0.5, "max_r": 0.75}):
        with pytest.raises(E.Refuse):
            E.check_config({**CFG, "risk": {**bad, "curve_points": 10}})


# ---------------------------------------------------------------- the clock
def at(d, hm):
    return datetime.fromisoformat(f"{d}T{hm}:00").replace(tzinfo=NY)


def test_C1_holiday_early_close_weekend_and_both_us_clock_changes():
    assert E.session_at(at("2026-12-25", "10:30"))["session"] == "closed"                      # Christmas: a holiday
    assert "holiday" in E.session_at(at("2026-12-25", "10:30"))["reason"]
    assert E.session_at(at("2026-12-26", "10:30"))["session"] == "closed"                      # Saturday
    assert E.session_at(at("2026-12-27", "10:30"))["orders"] == []                             # Sunday: no order kind is allowed
    e = E.session_at(at("2026-12-24", "12:59"))                                                # the early close at 13:00
    assert e["session"] == "regular" and e["early_close"] and e["close"] == "13:00"
    assert E.session_at(at("2026-12-24", "13:00"))["session"] == "after"
    assert E.session_at(at("2026-12-23", "13:00"))["session"] == "regular" and E.session_at(at("2026-12-23", "16:00"))["session"] == "after"
    for hm, want in (("03:59", "closed"), ("04:00", "premarket"), ("09:29", "premarket"), ("09:30", "regular"), ("15:59", "regular"), ("16:00", "after"), ("19:59", "after"), ("20:00", "closed")):
        assert E.session_at(at("2026-12-21", hm))["session"] == want, hm
    assert E.session_at(at("2026-12-21", "09:29"))["orders"] == ["limit"] and E.session_at(at("2026-12-21", "16:30"))["orders"] == ["limit"]
    # both US clock changes: the rule stays 09:30 New York; only the Singapore display moves (22:30 in winter, 21:30 in summer)
    assert E.session_at(at("2027-03-12", "09:30"))["open_sgt"] == "22:30" and E.session_at(at("2027-03-15", "09:30"))["open_sgt"] == "21:30"
    assert E.session_at(at("2027-11-05", "09:30"))["open_sgt"] == "21:30" and E.session_at(at("2027-11-08", "09:30"))["open_sgt"] == "22:30"
    sg = ZoneInfo("Asia/Singapore")
    assert E.session_at(datetime(2027, 3, 15, 21, 30, tzinfo=sg))["session"] == "regular" and E.session_at(datetime(2027, 3, 12, 21, 30, tzinfo=sg))["session"] == "premarket"
    assert E.session_at(datetime(2027, 11, 8, 21, 30, tzinfo=sg))["session"] == "premarket" and E.session_at(datetime(2027, 11, 5, 21, 30, tzinfo=sg))["session"] == "regular"


def test_C1_the_calendar_running_out_refuses_and_a_time_without_a_zone_is_refused():
    s = E.session_at(at("2028-01-03", "10:30"))
    assert not s["calendar_ok"] and s["orders"] == [] and "calendar" in s["reason"]
    assert E.entry_kind_allowed(s, "market") == s["reason"]
    with pytest.raises(E.Refuse):
        E.session_at(datetime(2026, 12, 21, 10, 30))


def test_which_entry_kinds_each_session_allows():
    reg, pre, shut = E.session_at(at("2026-12-21", "10:30")), E.session_at(at("2026-12-21", "08:00")), E.session_at(at("2026-12-26", "10:30"))
    assert all(E.entry_kind_allowed(reg, k) is None for k in ("market", "limit", "stop"))
    assert E.entry_kind_allowed(pre, "limit") is None and "limit" in E.entry_kind_allowed(pre, "market") and "stop entry" in E.entry_kind_allowed(pre, "stop")
    assert "planning" in E.entry_kind_allowed(shut, "limit")
    assert E.typed_price_ok("limit", 105.1, 100, CFG) and E.typed_price_ok("limit", 104.9, 100, CFG) is None
    assert E.typed_price_ok("stop", 116, 100, CFG) and E.typed_price_ok("stop", 114, 100, CFG) is None


# ---------------------------------------------------------------- stop choices
def rows(day, bars):
    return [{"date": f"{day} {hm}:00", "open": o, "high": h, "low": lo, "close": c, "volume": v} for hm, o, h, lo, c, v in bars]


DAY = "2026-12-21"
RAW = rows(DAY, [("09:30", 34.0, 34.6, 33.9, 34.5, 1000), ("09:35", 34.5, 34.9, 34.4, 34.8, 800), ("09:40", 34.8, 35.0, 34.3, 34.35, 900),
                 ("09:45", 34.35, 34.7, 34.2, 34.6, 700), ("09:50", 34.6, 34.8, 34.5, 34.7, 600), ("09:55", 34.7, 34.75, 33.2, 33.5, 5000),   # 09:55 is still forming at 09:58
                 ("08:00", 33.0, 33.4, 32.8, 33.3, 100), ("08:05", 33.3, 33.6, 33.1, 33.5, 100)])


def choices(now_hm, side="long", price=34.72, typed=None, day=DAY, raw=RAW):
    now = at(day, now_hm)
    ses = E.session_at(now)
    reg = E.bars_5m(raw, day, now)
    pre = E.bars_5m(raw, day, now, start=(4, 0), end=(9, 30))
    return {c["key"]: c for c in E.stop_choices(side, ses, now, reg, pre, None, price, typed, adr=4.0)}


def test_C2_the_forming_candle_is_never_used_as_a_stop():
    c = choices("09:58")                                           # the 09:55 candle (low 33.20) is still forming
    assert c["day"]["price"] == 33.9 and c["c5"]["price"] == 34.5 and "09:50 to 09:55" in c["c5"]["source"]
    assert c["c15"]["price"] == 33.9 and "09:30 to 09:45" in c["c15"]["source"]   # 09:45 to 10:00 is still forming too
    assert not c["c30"]["ok"] and "30-minute" in c["c30"]["reason"]              # no 30-minute candle has finished: refused, not swapped
    assert all(33.2 != x["price"] for x in c.values())
    d = choices("10:00", price=33.6)                               # two minutes later it has finished and counts
    assert d["day"]["price"] == 33.2 and d["c5"]["price"] == 33.2 and d["c15"]["price"] == 33.2 and d["c30"]["price"] == 33.2
    e = choices("09:32")                                           # nothing has finished: every candle stop is refused, never quietly replaced
    assert not e["day"]["ok"] and not e["c5"]["ok"] and "has not finished" in e["day"]["reason"]


def test_stop_choices_say_their_candle_and_refuse_a_stop_the_price_is_through():
    c = choices("09:58")
    assert c["premarket"]["price"] == 32.8 and "pre-market" in c["premarket"]["source"]
    assert c["vwap5"]["price"] == 34.3 and "09:40 to 09:45" in c["vwap5"]["source"] and "VWAP" in c["vwap5"]["source"]
    assert c["day"]["pct"] == pytest.approx(2.36, abs=0.01) and c["day"]["adr_x"] == pytest.approx(0.59, abs=0.01)
    assert "SGT" in c["c5"]["source"] and "22:50 to 22:55" in c["c5"]["source"]
    assert not c["typed"]["ok"]
    t = choices("09:58", typed="34.10")
    assert t["typed"]["ok"] and t["typed"]["price"] == 34.1 and t["typed"]["source"] == "your typed price"
    assert "not a number" in choices("09:58", typed="abc")["typed"]["reason"]
    low = choices("09:58", price=34.4)                              # the price is under the 5-minute low: that choice is refused
    assert not low["c5"]["ok"] and "already at or under" in low["c5"]["reason"] and low["day"]["ok"]
    s = choices("09:58", side="short", price=34.72)
    assert s["day"]["price"] == 35.0 and s["day"]["label"] == "Day's high" and s["c5"]["price"] == 34.8
    assert s["vwap5"]["price"] == 34.8 and "above VWAP" in s["vwap5"]["source"]
    assert not choices("09:58", side="short", price=35.0)["day"]["ok"]


def test_before_the_open_the_day_and_candle_stops_use_pre_market_data_and_closed_uses_the_last_session():
    p = choices("08:12")
    assert p["day"]["price"] == 32.8 and "pre-market" in p["day"]["source"] and p["c5"]["price"] == 33.1 and not p["vwap5"]["ok"]
    now = at("2026-12-26", "10:00")                                # a Saturday: the last finished session, for planning
    ses = E.session_at(now)
    last = E.bars_5m(RAW, DAY, now)
    c = {x["key"]: x for x in E.stop_choices("long", ses, now, [], [], last, 34.72, None, 4.0)}
    assert c["day"]["price"] == 33.2 and "last finished session (21 Dec)" in c["day"]["source"] and c["c30"]["price"] == 33.2


def test_adr_is_the_average_of_high_over_low_on_the_last_20_finished_days():
    daily = [{"h": 10.4, "l": 10.0}] * 5 + [{"h": 10.2, "l": 10.0}] * 20
    assert E.adr_pct(daily) == 2.0 and E.adr_pct(daily[:19]) is None
    assert E.stop_distance("long", 100, 97, 2.0) == {"pct": 3.0, "adr_x": 1.5} and E.stop_distance("long", 100, 97, None)["adr_x"] is None


# ---------------------------------------------------------------- R, rows, totals
LOT = {"id": "A", "ticker": "NTSK", "shares": 100, "initial_shares": 100, "entry": 34.68, "stop": 33.10, "initial_stop": 33.10, "stop_shares": 100}
CTX = {"account": 66_699.0, "one_r": 620.0, "sched": PAPER, "prev_close": 34.0, "sessions_held": 2}


def test_R_is_always_from_the_original_stop_even_after_the_stop_moves():
    a = E.position_row("NTSK", [LOT], 37.84, CTX)
    b = E.position_row("NTSK", [{**LOT, "stop": 34.72}], 37.84, CTX)
    assert a["r"] == b["r"] == 2.0 and b["stop"] == 34.72 and b["risk_usd"] == 0.0 and a["risk_usd"] == 158.0
    assert b["at_risk"] is False and a["at_risk"] is True                      # a stop at breakeven or better on every share is no longer at risk


def test_after_an_add_R_uses_the_share_weighted_entry_and_original_stop():
    add = {"id": "B", "ticker": "NTSK", "shares": 50, "initial_shares": 50, "entry": 36.0, "stop": 35.0, "initial_stop": 35.0, "stop_shares": 50, "add_to": "A"}
    v = E.lots_view([LOT, add])
    assert v["entry"] == pytest.approx((100 * 34.68 + 50 * 36.0) / 150) and v["original_stop"] == pytest.approx((100 * 33.10 + 50 * 35.0) / 150)
    r = E.position_row("NTSK", [LOT, add], 37.0, CTX)
    assert r["r"] == E.rnd((37.0 - v["entry"]) / (v["entry"] - v["original_stop"]), 2) and r["shares"] == 150 and r["stop"] is None and r["stops"] == [33.10, 35.0]


def test_R_is_a_dash_when_the_original_stop_is_unknown_and_a_missing_price_is_never_guessed():
    r = E.position_row("X", [{"id": "X1", "shares": 10, "entry": 50.0, "stop": None}], 55.0, CTX)
    assert r["r"] is None and r["no_stop"] and r["risk_usd"] is None
    m = E.position_row("NTSK", [LOT], None, CTX)
    assert m["price"] is None and m["pnl_usd"] is None and m["r"] is None and m["risk_usd"] == 158.0


def test_totals_never_leave_a_name_out_and_read_no_limit_without_a_stop():
    a = E.position_row("AAA", [LOT], 36.0, CTX)
    b = E.position_row("BBB", [{**LOT, "id": "B", "stop": 35.0}], None, CTX)
    t = E.totals([a, b], 66_699.0, 620.0)
    assert t["open_pnl_usd"] is None and t["exposure_usd"] is None and t["missing"] == ["BBB"]          # a dash and the ticker, never a partial total
    assert t["open_risk_usd"] == 158.0 and t["at_stop_usd"] == E.rnd(-158.0 + 32.0) and not t["no_limit"]
    c = E.position_row("CCC", [{"id": "C", "shares": 10, "entry": 50.0, "stop": None}], 55.0, CTX)
    t2 = E.totals([a, c], 66_699.0, 620.0)
    assert t2["no_limit"] and t2["open_risk_usd"] is None and t2["unstopped"] == ["CCC"] and t2["open_pnl_usd"] == E.rnd(132.0 + 50.0)
    t3 = E.totals([a], 66_699.0, 620.0)
    assert t3["open_pnl_pct"] == E.rnd(132.0 / 66_699 * 100, 2) and t3["give_back_usd"] == 290.0 and t3["open_risk_r"] == 0.25
    half = E.position_row("DDD", [{**LOT, "id": "D", "stop_shares": 60}], 36.0, CTX)                    # a stop that covers only some shares: no limit
    assert half["no_stop"] and E.totals([half], 66_699.0, 620.0)["no_limit"]


def test_reminders_count_trades_today_and_still_at_risk_and_never_block():
    ses = lambda iso: (iso or "")[:10]   # noqa: E731
    trades = [{"ticker": "A", "entered_at_iso": "2026-12-21T23:00"}, {"ticker": "A", "entered_at_iso": "2026-12-21T23:30", "add_to": "x"},
              {"ticker": "B", "entered_at_iso": "2026-12-21T23:40"}, {"ticker": "B", "entered_at_iso": "2026-12-21T23:40", "trim_of": "y"},
              {"ticker": "C", "entered_at_iso": "2026-12-18T23:40"}, {"ticker": "D", "entered_at_iso": "2026-12-21T23:50"}]
    rows_ = [{"ticker": "A", "at_risk": True}, {"ticker": "B", "at_risk": False}, {"ticker": "C", "at_risk": True}]
    r = E.reminders(trades, rows_, "2026-12-21", ses, CFG["reminders"])
    assert r["trades_today"] == 3 and r["over_trades"] and r["at_risk"] == 2 and not r["over_at_risk"]


# ---------------------------------------------------------------- the risk that follows results
def test_risk_is_reduced_under_ten_closed_trades_and_follows_the_curve_after():
    assert E.risk_mode([1.0] * 9, 620, CFG["risk"])["mode"] == "reduced"
    up = E.risk_mode([1.0] * 10, 620, CFG["risk"])
    assert up["mode"] == "normal" and up["budget"] == 620.0 and up["curve"][-1] == 10.0 and up["average"] == 5.5
    down = E.risk_mode([1.0] * 10 + [-1.0] * 6, 620, CFG["risk"])
    assert down["mode"] == "reduced" and down["budget"] == 310.0 and down["curve"][-1] == 4.0 and down["average"] > 4.0
    assert E.risk_mode([1.0] * 10 + [-1.0] * 6, 620, CFG["risk"], lock="normal")["locked"]
    assert E.risk_mode([None, 1.0], 620, CFG["risk"])["counted"] == 1                # a trade with no R is not counted (and is named by closed_r)


def test_closed_R_is_on_the_original_risk_with_the_trims_counted_in():
    trades = [{"id": "A", "ticker": "NTSK", "status": "closed", "shares": 67, "entry": 34.68, "stop": 34.72, "initial_stop": 33.10, "exit": 36.26, "exit_at_iso": "2026-12-22T01:00"},
              {"id": "A-t1", "trim_of": "A", "ticker": "NTSK", "status": "closed", "shares": 33, "entry": 34.68, "stop": 33.10, "initial_stop": 33.10, "exit": 39.42, "exit_at_iso": "2026-12-21T23:00"},
              {"id": "B", "ticker": "HAS", "status": "closed", "shares": 61, "entry": 115.74, "stop": 110.74, "exit": 109.04, "exit_at_iso": "2026-12-18T22:37"},
              {"id": "C", "ticker": "ZZZ", "status": "closed", "shares": 10, "entry": 10.0, "stop": None, "exit": 11.0, "exit_at_iso": "2026-12-19T22:37"},
              {"id": "D", "ticker": "OPEN", "status": "open", "shares": 10, "entry": 10.0, "stop": 9.0}]
    rs = E.closed_r(trades)
    assert [x["id"] for x in rs] == ["B", "C", "A"]
    assert rs[0]["r"] == E.rnd((109.04 - 115.74) / 5.0, 2) and rs[1]["r"] is None
    assert rs[2]["r"] == E.rnd((67 * 1.58 + 33 * 4.74) / (100 * 1.58), 2)


# ---------------------------------------------------------------- the entry, checked again
def test_review_entry_refuses_with_one_reason_and_never_sends_more_than_was_seen():
    seen = {"ticker": "NTSK", "side": "long", "entry": 34.68, "stop": 33.10, "shares": 190, "session": "regular", "at": 1000.0}
    ok = {"orders_on": True, "entry": 34.70, "stop": 33.10, "shares": 191, "session": "regular", "now": 1005.0, "price_at": 1004.0}
    assert E.review_entry(seen, ok, CFG) == {"ok": True, "reason": None, "shares": 190}        # the fresh size is bigger: no more than he saw
    assert E.review_entry(seen, {**ok, "shares": 150}, CFG)["shares"] == 150
    for change, word in (({"orders_on": False}, "switched off"), ({"now": 1016.0, "price_at": 1015.0}, "expired"), ({"session": "after"}, "session changed"),
                         ({"price_at": 990.0}, "too old"), ({"stop": 33.25}, "stop level moved"), ({"entry": 35.08}, "jumped"), ({"shares": 0}, "not even one share"),
                         ({"block": "You hold the other side of NTSK: use Manage to get out first."}, "other side"), ({"kind_reason": "In pre-market only a limit order may go."}, "limit")):
        r = E.review_entry(seen, {**ok, **change}, CFG)
        assert not r["ok"] and r["shares"] == 0 and word in r["reason"], change
    assert E.review_entry(seen, {**ok, "entry": 35.07}, CFG)["ok"]                              # inside a quarter of the stop distance


# ---------------------------------------------------------------- suggestions
def test_the_default_rule_set_is_the_pm_s_own_and_the_example_set_is_the_alternative():
    row = E.position_row("NTSK", [LOT], 37.0, CTX)
    assert CFG["rule_set"] == "pm_trail" and CFG["rule_sets"]["pm_trail"]["label"] == "Your rule"
    s = E.suggestion(CFG, row, {"step": "breakeven", "suggest": 34.75, "acts_on": "trade"})
    assert s["text"].startswith("Your rule: move the stop to 34.75") and s["alert"] and "Your click" in s["text"]
    assert "no change now" in E.suggestion(CFG, row, {"step": "none", "suggest": None, "next_text": "a close at or above 36.26 (+1R on its own risk) would move the stop to breakeven"})["text"]
    assert "not read" in E.suggestion(CFG, row, None)["text"]
    alt = {**CFG, "rule_set": "guide_example"}
    assert E.suggestion(alt, row)["text"] == "The example rule: trim 33% at 3R (39.42)."
    hit = E.position_row("NTSK", [LOT], 39.5, CTX)
    assert E.suggestion(alt, hit)["text"] == "The example rule: 3R reached. Trim 33%." and E.suggestion(alt, hit)["alert"]
    trimmed = E.position_row("NTSK", [{**LOT, "shares": 67, "stop_shares": 67}], 39.5, CTX)
    assert "move the stop to breakeven" in E.suggestion(alt, trimmed)["text"]
    at_be = E.position_row("NTSK", [{**LOT, "shares": 67, "stop_shares": 67, "stop": 34.80}], 39.5, CTX)
    assert "trail with the daily 9-day line (now 37.10)" in E.suggestion(alt, at_be, None, 37.1, 38.0)["text"]
    assert "Sell the rest" in E.suggestion(alt, at_be, None, 37.1, 36.9)["text"]
    assert "R is not known" in E.suggestion(alt, E.position_row("X", [{"id": "X", "shares": 5, "entry": 9.0, "stop": None}], 9.5, CTX))["text"]
