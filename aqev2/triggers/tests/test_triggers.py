"""Run: python -m pytest aqev2/triggers/tests -q   (no network)."""
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check  # noqa: E402
import monitor  # noqa: E402
from common import add_sessions, read_levels  # noqa: E402

CTX = {"phase": "open", "session_date": "2026-12-03", "frac": 0.5, "checked_at": "t1"}


def T(**k):
    base = {"ticker": "X", "role": "acts", "kind": "close_above", "level": 100.0, "valid_until": "2026-12-10", "plain": "p", "ref": {"avg20_vol": 1000, "prev_vol": 900}}
    base.update(k)
    return base


# --- reading sentences
def test_close_above_with_window_and_volume():
    r = read_levels("It closes above 32.60 within 5 sessions on volume well above 1.5 times normal.")
    assert r == [{"kind": "close_above", "level": 32.6, "vol_mult": 1.5, "window": 5}]


def test_skips_day_counts_and_percents():
    assert read_levels("A close above its 20-day high of 33.58 on heavier volume")[0]["level"] == 33.58
    assert read_levels("A close under its 50-day average (8.8% below price now)") == []


def test_falls_under_is_a_price_level_and_tightens_is_not():
    assert read_levels("It falls under 27.91, the scan's stop level, or the colour turns red.")[0]["kind"] == "price_below"
    assert read_levels("I would look again if it tightens under 32.21 with small daily ranges") == []


def test_thousands_separator():
    assert read_levels("a close under the 200-day average (7,362)")[0]["level"] == 7362.0


# --- checker
def test_close_above_is_only_awaiting_during_session():
    q = {"price": 101, "high": 101, "low": 99, "volume": 5000}
    assert check.evaluate(T(), q, CTX)["state"] == "AWAITING_CLOSE"
    assert check.evaluate(T(), q, {**CTX, "phase": "closed"})["state"] == "MET"


def test_near_is_within_one_and_a_half_percent():
    assert check.evaluate(T(), {"price": 98.6, "high": 98.6, "low": 98, "volume": 1}, CTX)["state"] == "NEAR"
    assert check.evaluate(T(), {"price": 98.0, "high": 98.0, "low": 97, "volume": 1}, CTX)["state"] == "NOT_YET"


def test_stop_at_todays_low_is_not_a_break():
    t = T(role="wrong", kind="price_below", level=168.39)
    assert check.evaluate(t, {"price": 176, "high": 176.5, "low": 168.39, "volume": 1}, CTX)["state"] == "NOT_YET"
    assert check.evaluate(t, {"price": 170, "high": 176.5, "low": 168.0, "volume": 1}, CTX)["state"] == "MET"
    assert check.evaluate(t, {"price": 170, "high": 176.5, "low": 168.0, "volume": 1}, CTX)["label"] == "INVALIDATED"


def test_volume_never_holds_a_cross():
    """PM, 4 Dec: a light volume is a warning, never a hold. The ratio is still measured and flagged."""
    t = T(vol_mult=1.5, vol_ref="avg20")
    r = check.evaluate(t, {"price": 102, "high": 102, "low": 99, "volume": 600}, {**CTX, "phase": "closed", "frac": 0.5})
    assert r["state"] == "MET" and r["vol_ratio"] == 1.2 and r["vol_light"] is True and r["vol_need"] == 1.5
    r = check.evaluate(t, {"price": 102, "high": 102, "low": 99, "volume": 800}, {**CTX, "phase": "closed", "frac": 0.5})
    assert r["state"] == "MET" and r["vol_light"] is False


def test_met_stays_met_and_keeps_first_time():
    q = {"price": 101, "high": 101, "low": 99, "volume": 1}
    a = check.evaluate(T(), q, {**CTX, "phase": "closed"})
    b = check.evaluate(T(), {"price": 99, "high": 99, "low": 98, "volume": 1}, {**CTX, "phase": "closed", "checked_at": "t2"}, a)
    assert b["state"] == "MET" and b["first_met_at"] == a["first_met_at"] and b["now_through"] is False


def test_intraday_touch_does_not_carry_to_next_session():
    t = T(kind="price_above", level=100)
    a = check.evaluate(t, {"price": 99, "high": 101, "low": 98, "volume": 1}, CTX)
    assert a["state"] == "MET"
    b = check.evaluate(t, {"price": 97, "high": 98, "low": 96, "volume": 1}, {**CTX, "session_date": "2026-12-04"}, a)
    assert b["state"] == "NOT_YET"


def test_expired_manual_and_no_quote_are_loud_states():
    assert check.evaluate(T(valid_until="2026-12-02"), {"price": 1}, CTX)["state"] == "EXPIRED"
    assert check.evaluate(T(kind="manual", level=None), None, CTX)["state"] == "MANUAL"
    assert check.evaluate(T(), None, CTX)["state"] == "NO_QUOTE"


# --- clock
HOL = {"2026-12-25": {"closed": True}, "2026-11-27": {"closed": False, "close": "13:00"}}


def test_session_hours_in_winter_are_2230_to_0500_singapore():
    open_ = datetime(2026, 12, 3, 14, 30, tzinfo=timezone.utc)  # 22:30 SGT = 09:30 EST
    assert monitor.market_phase(open_, HOL)["phase"] == "open"
    assert monitor.market_phase(datetime(2026, 12, 3, 12, 59, tzinfo=timezone.utc), HOL)["phase"] == "closed"
    assert monitor.market_phase(datetime(2026, 12, 3, 21, 0, tzinfo=timezone.utc), HOL)["phase"] == "settle"  # 16:00 EST
    assert monitor.market_phase(datetime(2026, 12, 3, 21, 50, tzinfo=timezone.utc), HOL)["phase"] == "closed"


def test_holiday_weekend_and_early_close():
    assert monitor.market_phase(datetime(2026, 12, 25, 16, 0, tzinfo=timezone.utc), HOL)["phase"] == "closed"
    assert monitor.market_phase(datetime(2026, 12, 5, 16, 0, tzinfo=timezone.utc), HOL)["phase"] == "closed"  # Saturday
    assert monitor.market_phase(datetime(2026, 11, 27, 18, 30, tzinfo=timezone.utc), HOL)["phase"] == "settle"  # 13:30 EST, after the 13:00 early close


def test_sessions_skip_weekends_and_holidays():
    assert add_sessions("2026-12-02", 5) == "2026-12-09"
    assert add_sessions("2026-12-24", 1) == "2026-12-28"


def test_summary_counts_in_plain_english():
    book = {"triggers": [dict(T(), id="a"), dict(T(level=90), id="b"), dict(T(role="wrong", kind="price_below", level=80), id="c")]}
    st = {"items": {"a": {"state": "MET"}, "b": {"state": "NEAR"}, "c": {"state": "NOT_YET"}}}
    s = check.summarise(book, st)
    assert s["acts_met"] == 1 and s["acts_total"] == 2 and s["near"] == 1 and s["headline"].startswith("1 of 2 buy levels are confirmed by a close")


def test_level_written_after_a_session_applies_from_the_next_one():
    t = T(kind="price_above", level=100, role="block", active_from="2026-12-03")
    pre = check.evaluate(t, {"price": 101, "high": 102, "low": 99, "volume": 1, "date": "2026-12-02"}, {**CTX, "phase": "closed"})
    assert pre["state"] == "NOT_YET" and pre["label"].startswith("Applies from")
    live = check.evaluate(t, {"price": 101, "high": 102, "low": 99, "volume": 1, "date": "2026-12-03"}, CTX)
    assert live["state"] == "MET"


def test_close_met_is_dated_by_the_close_not_the_check():
    r = check.evaluate(T(), {"price": 101, "high": 101, "low": 99, "volume": 1, "date": "2026-12-02"}, {**CTX, "phase": "closed"})
    assert r["first_met_at"] == "the close of 2026-12-02"


def test_indicator_readings_are_not_prices():
    assert read_levels("A momentum dip under -100 that turns up near the 20-day, or a close above 120.78 with positive flow.") == [
        {"kind": "close_above", "level": 120.78, "vol_mult": None, "window": None}]


def test_scanner_gate_keeps_a_crossed_buy_point_from_being_met():
    t = T(gate="the Entry Scanner's own trigger test is not met")
    r = check.evaluate(t, {"price": 101, "high": 101, "low": 99, "volume": 1, "date": "2026-12-03"}, {**CTX, "phase": "closed"})
    assert r["state"] == "PARTIAL" and "scanner" in r["label"]


# --- Weather (PM 3 Dec): 16 mechanical checks
import weather  # noqa: E402


def test_weather_has_sixteen_checks_and_three_are_live():
    assert len(weather.SPEC) == 16 and sum(1 for s in weather.SPEC if s[3] == "live") == 3


def test_weather_numbers_agree_with_the_build_reading():
    info, w = weather.build()
    assert info["status"] == "OK" and len(w["checks"]) == 16
    assert not [r for r in w["checks"] if r.get("differs")], "a check's numbers disagree with the Weather reading"
    assert sum(1 for r in w["checks"] if r.get("ok_build")) == w["passed"]


def test_weather_live_qqq_daily_follows_the_market_v2_rule():
    up = [100 + 0.5 * i for i in range(60)][::-1]  # newest first, rising
    rec = {"key": "qqq_daily"}
    assert weather.evaluate_live(rec, up, False, "t")["state"] == "MET"
    down = [100 - 0.5 * i for i in range(60)][::-1]
    assert weather.evaluate_live(rec, down, False, "t")["state"] == "NOT_MET"
    assert weather.evaluate_live(rec, up[:10], False, "t")["state"] == "NO_QUOTE"  # not enough history: loud, never a guess


def test_weather_live_is_not_final_while_the_market_is_open():
    r = weather.evaluate_live({"key": "vix"}, [18.0] + [20.0] * 25, True, "t")
    assert r["state"] == "MET" and r["final"] is False and "close decides" in r["label"]


# --- the market flag card (PM 4 Dec)
import json as _json  # noqa: E402
import flag  # noqa: E402

DAYS = {"2026-11-30": {"outlook": "NEUTRAL"}, "2026-12-01": {"outlook": "NEUTRAL"}, "2026-12-02": {"outlook": "MILDLY BULLISH"}}
NUMS = {"spread_bp": 351, "spread_chg_bp": -21, "y2_chg_bp": 21, "a50": 54.5, "vix": 18.38, "vix_ma20": 23.36, "qqq_week_close": 650.99, "qqq_ma30": 708.0}
CL = [("2026-11-25", 7182.78), ("2026-11-27", 7297.49), ("2026-11-30", 7344.73), ("2026-12-01", 7404.2), ("2026-12-02", 7401.26), ("2026-12-03", 7405.98)]


# 200 sessions of S&P history: 150 at 7,291, 44 at 7,575, then the last six closes; the 200-day average lands near 7,355 and the 50-day near 7,547
LONG = [(f"2026-{i // 28 + 1:02d}-{i % 28 + 1:02d}", 7291.0) for i in range(150)] + [(f"2026-{i // 28 + 7:02d}-{i % 28 + 1:02d}", 7575.0) for i in range(44)] + CL


def test_flag_moving_average_levels_are_computed_from_the_closes_not_typed():
    mas = flag.ma_levels(LONG)
    assert mas["ma200"] == sum(c for _, c in LONG[-200:]) / 200 and mas["ma50"] == sum(c for _, c in LONG[-50:]) / 50
    f = flag.compute(DAYS, LONG, 7405.98, NUMS)
    lv = {x["id"]: x for x in f["levels"]}
    assert lv["sp200d"]["thr"] == mas["ma200"] and lv["sp50d"]["thr"] == mas["ma50"]
    assert f"{mas['ma200']:,.0f}" in lv["sp200d"]["plain"] and f"{mas['ma50']:,.0f}" in lv["sp50d"]["plain"]
    assert "708" in lv["qqqwk"]["plain"]  # the QQQ average comes from the weather numbers, not the wording
    longer = LONG + [("2027-03-01", 7600.0)] * 5
    assert flag.compute(DAYS, longer, 7600.0, NUMS)["levels"][1]["thr"] != mas["ma200"]  # the line moves as sessions are added


def test_flag_short_history_says_so_instead_of_guessing():
    f = flag.compute(DAYS, CL, 7405.98, NUMS)
    lv = {x["id"]: x for x in f["levels"]}
    assert lv["sp200d"]["hit"] is None and lv["sp200d"]["thr"] is None and lv["sp50d"]["hit"] is None
    assert "200-day" in f["sp_missing"]
    g = flag.compute(DAYS, None, 7405.98, NUMS, fallback_mas={"ma50": 7569.0, "ma200": 7365.0})  # closes unreadable: the last build's lines are used
    lg = {x["id"]: x for x in g["levels"]}
    assert lg["sp200d"]["thr"] == 7365.0 and lg["sp50d"]["thr"] == 7569.0 and "7,365" in lg["sp200d"]["plain"]


LOW = [(f"2026-{i // 28 + 1:02d}-{i % 28 + 1:02d}", 7100.0) for i in range(194)] + CL  # a quiet history with no crossings, so no U-turn


def test_flag_turned_bullish_with_date_and_nearest_level():
    f = flag.compute(DAYS, LOW, 7405.98, NUMS)
    assert f["word"] == "Mildly bullish" and f["tone"] == "blue" and f["flag"] == "Turned bullish" and f["flag_since"] == "2026-12-02"
    assert f["nearest"]["id"] == "spread360" and f["nearest"]["dist_pct"] == 2.5 and not f["level_hit"]


def test_flag_no_change_once_the_turn_is_old():
    days = {f"2026-11-{i:02d}": {"outlook": "NEUTRAL"} for i in range(1, 20)}
    days["2026-11-20"] = {"outlook": "BEARISH"}
    assert flag.compute(days, None, None, {})["flag"] == "Turned bearish"  # a fresh change reads Turned bearish
    days2 = {f"2026-10-{i:02d}": {"outlook": "NEUTRAL"} for i in range(1, 28)}
    days2["2026-10-01"] = {"outlook": "BEARISH"}
    assert flag.compute(days2, None, None, {})["flag"] == "No change"


def test_flag_u_turn_needs_break_and_recovery_within_three_sessions():
    broke = [("2026-12-01", 7400), ("2026-12-02", 7350), ("2026-12-03", 7380), ("2026-12-04", 7390)]
    u = flag.u_turn(broke, [{"thr": 7362.0}])
    assert u and "under 7,362" in u["text"] and "back above" in u["text"]
    slow = [("2026-11-20", 7400), ("2026-11-23", 7350), ("2026-11-24", 7340), ("2026-11-25", 7345), ("2026-11-26", 7350), ("2026-11-27", 7380), ("2026-11-30", 7400)]
    assert flag.u_turn(slow, [{"thr": 7362.0}]) is None  # recovery took more than 3 sessions


def test_flag_level_hit_only_for_levels_crossed_since_the_call():
    base = flag.compute(DAYS, LONG, 7405.98, NUMS)["baseline"]
    assert "y2jump" in base["hit_ids"] and "sp7354" not in {l["id"] for l in flag.LEVELS}  # already hit when the call was written: not a new hit
    f = flag.compute(DAYS, LONG, 7350.0, NUMS, baseline=base)
    assert f["level_hit"] and any(h["id"] == "sp200d" for h in f["hits"])
    assert flag.compute(DAYS, LONG, 7405.98, NUMS, baseline=base)["level_hit"] is False


def test_flag_missing_numbers_are_said_not_guessed():
    f = flag.compute(DAYS, None, None, {})
    assert f["status"] == "OK" and f["nearest"] is None
    assert all(s["hit"] is None for s in f["levels"] if s["id"].startswith("sp"))


def test_flag_thresholds_come_from_the_market_read_and_weather_checks():
    """Tripwire: no level of our own. If the Market read changes its lines, this fails and LEVELS must be updated with it."""
    hv = _json.loads((Path(__file__).resolve().parents[2] / "dist" / "house_view.json").read_text(encoding="utf-8"))
    text = " ".join(x for d in list(hv["days"].values()) + list(hv["weeks"].values()) for x in d.get("wrong_if", []))
    # the 50-day and 200-day lines are computed daily (test above); these are the fixed numbers the Market read wrote
    for needle in ("7,183", "7,000", "360bp", "45%", "10bp"):
        assert needle in text, f"{needle} is no longer in the Market read's wrong-if lines"


# --- valid-until and expiry (PM, 4 Dec): a level whose date has passed drops off the board and leaves one Log line per stock
import monitor  # noqa: E402


def test_expired_levels_leave_one_log_line_per_stock():
    trig = [{"id": "a", "ticker": "AAA", "scope": "stock", "role": "acts", "level": 10.0, "valid_until": "2026-12-03"},
            {"id": "b", "ticker": "AAA", "scope": "stock", "role": "wrong", "level": 9.0, "valid_until": "2026-12-03"},
            {"id": "c", "ticker": "BBB", "scope": "stock", "role": "acts", "level": 5.0, "valid_until": "2026-12-03"},
            {"id": "d", "ticker": "CCC", "scope": "stock", "role": "acts", "level": 7.0, "valid_until": "2026-12-20"},
            {"id": "e", "ticker": "DDD", "scope": "stock", "role": "acts", "level": 3.0, "valid_until": "2026-12-03"}]
    prev = {"a": {"state": "NEAR"}, "b": {"state": "NOT_YET"}, "c": {"state": "MET"}, "d": {"state": "NOT_YET"}, "e": {"state": "EXPIRED"}}
    now = {"a": {"state": "EXPIRED"}, "b": {"state": "EXPIRED"}, "c": {"state": "EXPIRED"}, "d": {"state": "NOT_YET"}, "e": {"state": "EXPIRED"}}
    out = monitor.expired_log(trig, prev, now, "2026-12-04", "Fri 04 Dec 22:33 SGT")
    assert [e["ticker"] for e in out] == ["AAA", "BBB"]                      # DDD was already expired, CCC is still valid
    assert "2 levels passed their valid-until date and dropped off the board" in out[0]["plain"] and out[0]["role"] == "expired"
    assert monitor.expired_log(trig, {}, now, "2026-12-04", "x") == []      # no earlier check to compare with: nothing is claimed


# --- the gate, the buy levels and the evidence (PM design, 4 Dec night)
import funnel  # noqa: E402
import check  # noqa: E402

TH = ["Lidar", "Biotechnology"]


def test_gate_group_or_theme_and_rs_leader(monkeypatch):
    # strong industry = the desk's ONE strong-industry test (data.json stock_industries.strong, PM 6 Dec), never the scan's industry rank
    monkeypatch.setattr(funnel, "strong_industries", lambda: {"Biotechnology"})
    scan = {"industry_rank": 0.84, "rs_rank": 0.85, "industry": "Biotechnology"}
    g = funnel.gate_for(scan, None, {"themes": ["Biotechnology"]}, TH)
    assert g["group"] and g["theme"] and g["rs"] and g["themes"] == ["Biotechnology"]
    g = funnel.gate_for({"industry_rank": 0.99, "rs_rank": 0.79, "industry": "Banks - Regional"}, None, {"themes": ["Cruise"]}, TH)
    assert not g["group"] and not g["theme"] and not g["rs"]      # a top industry rank alone is not a strong industry; under the top 20%; not a leading theme
    es = {"layers": {"groups": {"ok": True}, "leader": {"ok": True}}}
    g = funnel.gate_for(None, es, None, TH)                       # no scan row, no RS rank: the Entry Scanner's groups and leader layers decide
    assert g["group"] and g["rs"] and "leader layer" in g["rs_src"]
    g = funnel.gate_for(None, {"rs_rank": 91, "layers": {}}, None, TH)   # the Entry Scanner's RS rank is a percentile out of 100
    assert g["rs"] and abs(g["rs_rank"] - 0.91) < 1e-9
    assert funnel.gate_for(None, None, {"rs": 85}, TH)["rs"]       # the sector table's RS rank is the last fallback


def test_evidence_ranks_and_never_counts_a_pass_vote():
    per = {"X": {"conviction_voices": ["a", "b"]}, "Y": {"conviction_voices": []}}
    e = funnel.evidence_for("X", {"rise15": 40, "drop10": 25}, per, {"X": {"via": ["avwap"], "patterns": ["First test of an anchored VWAP"], "themes": ["Lidar"]}})
    assert e["odds"]["up"] and e["committee"] == 2 and e["ts"] == ["avwap"]
    e = funnel.evidence_for("Y", {"rise15": 20, "drop10": 30}, per, {})
    assert e["odds"]["up"] is False and e["committee"] == 0 and e["ts"] == []
    assert funnel.evidence_for("Z", None, per, {})["odds"] is None   # no scan row: no odds claimed


def test_funnel_verdict_flip_uses_each_voices_own_levels_nearest_first():
    n = {"ticker": "X", "verdict": "HOLD", "close": 30.0, "counts": {"ADVANCE": 2},
         "stances": {"a": {"stance": "ADVANCE", "acts_when": "close above 29"}, "b": {"stance": "ADVANCE", "acts_when": "close above 28"},
                     "livermore": {"stance": "HOLD", "acts_when": "A close above 31.34 on volume."}, "c": {"stance": "PASS", "acts_when": "A close above 36."}}}
    f = funnel._flip(n)
    assert f["dir"] == "up" and f["need"] == 1 and f["level"] == 31.34 and f["voices"][0]["voice"] == "livermore"   # 2 of 7 on ADVANCE: one more voice is needed
    n["counts"]["ADVANCE"] = 0
    g0 = funnel._flip(n)
    assert g0["need"] == 3 and g0["level"] is None   # three voices are needed but only two non-ADVANCE voices gave a level: no level is invented
    up = {"ticker": "S", "verdict": "ADVANCE", "close": 258.0, "counts": {"ADVANCE": 4},
          "stances": {"o": {"stance": "ADVANCE", "wrong_if": "A close under 245.58."}, "m": {"stance": "ADVANCE", "wrong_if": "A close under 250."}, "h": {"stance": "HOLD", "wrong_if": "close under 240"}}}
    g = funnel._flip(up)
    assert g["dir"] == "down" and g["need"] == 2 and [v["voice"] for v in g["voices"]] == ["m", "o"] and g["level"] == 245.58   # 4 of 7 drops to HOLD when 2 backers go


def test_open_gap_is_judged_once_at_the_open_from_that_days_own_bar():
    t = {"id": "g", "ticker": "X", "role": "acts", "kind": "open_gap", "level": 10.2, "valid_until": "2026-12-04"}
    ctx = {"phase": "open", "session_date": "2026-12-04", "frac": 0.1, "checked_at": "Fri 04 Dec 22:33 SGT"}
    ok = check.evaluate(t, {"price": 10.1, "open": 10.05, "prev_close": 10.0, "date": "2026-12-04"}, ctx)
    assert ok["state"] == "OPEN_OK" and ok["gap_pct"] == 0.5 and ok["label"].startswith("Opened under the skip line")   # a skip filter: never "met"
    skip = check.evaluate(t, {"price": 10.5, "open": 10.4, "prev_close": 10.0, "date": "2026-12-04"}, ctx)
    assert skip["state"] == "SKIPPED" and skip["gap_pct"] == 4.0
    again = check.evaluate(t, {"price": 10.9, "open": 10.9, "prev_close": 10.0, "date": "2026-12-04"}, ctx, ok)
    assert again["state"] == "OPEN_OK" and again["price"] == 10.9 and again["vs_open_pct"] == 8.46   # decided once; the price is still read every check
    stale = check.evaluate(t, {"price": 10.1, "open": 10.05, "prev_close": 10.0, "date": "2026-12-03"}, ctx)
    assert stale["state"] == "NOT_YET"                                 # yesterday's bar is not today's open
    before = check.evaluate(t, {"price": 10.1, "open": 10.05, "prev_close": 10.0, "date": "2026-12-04"}, {**ctx, "session_date": "2026-12-03"})
    assert before["state"] == "NOT_YET"
    assert check.evaluate(t, None, {**ctx, "session_date": "2026-12-05"})["state"] == "EXPIRED"


def test_book_buy_levels_come_from_two_places_and_every_stock_carries_its_gate_and_evidence():
    b = _json.loads((Path(__file__).resolve().parents[2] / "dist" / "triggers.json").read_text(encoding="utf-8"))
    assert list(b["sections"]) == ["Daily Scan", "TrendScan", "Entry Scanner", "AIC"] and all(v["status"] == "OK" for v in b["sections"].values())
    stocks = {s["ticker"]: s for s in b["stocks"]}
    for t in b["triggers"]:
        if t["scope"] == "market" or t["role"] != "acts":
            continue
        if t.get("cand"):     # a ticked name's own module level (PM, 7 Dec): only on a shortlisted stock
            assert stocks[t["ticker"]]["shortlisted"], t["ticker"]
            continue
        # a buy level is an Entry Scanner set-up, a voice on ADVANCE, or the open check: nothing else. A merged level lists every source that wrote it,
        # so a holding voice may sit beside the set-up that brought the level in (the test read every source before 18 Dec and failed on such merges)
        assert any(src.startswith("Entry Scanner") or (src.startswith("AIC") and "(advance)" in src) or src.startswith("Daily Scan open rebound")
                   for src in t["sources"]), t["sources"]
    for tk, s in stocks.items():
        assert {"group", "theme", "rs"} <= set(s["gate"]) and {"odds", "committee", "ts"} <= set(s["evidence"]) and {"advance", "rebound"} <= set(s["exempt"]), tk
    for tk, s in stocks.items():
        if s["exempt"]["advance"]:
            assert s["aic"]["verdict"] == "ADVANCE"
    for v in b["sections"].values():
        assert v["role"] and v["contributes"] and v["validity"] and v["filters"]
    for s in b["stocks"]:       # a PASS vote never counts toward the committee evidence
        voices = {v["id"]: v for v in (s.get("aic") or {}).get("voices", [])}
        for vid in s["evidence"]["committee_voices"]:
            assert voices[vid]["stance"] in ("ADVANCE", "HOLD") and (voices[vid]["conviction"] or 0) >= 4


# --- when and why each name changed tier (PM, 4 Dec): the monitor keeps it, carried across runs
import tier  # noqa: E402


def _book_one(level=100.0, stop=95.0):
    acts = {"id": "a1", "ticker": "AAA", "scope": "stock", "role": "acts", "kind": "close_above", "level": level, "sources": ["Entry Scanner"], "valid_until": "2026-12-20"}
    wrong = {"id": "w1", "ticker": "AAA", "scope": "stock", "role": "wrong", "kind": "price_below", "level": stop, "sources": ["Entry Scanner"], "valid_until": "2026-12-20"}
    return {"triggers": [acts, wrong], "stocks": [{"ticker": "AAA", "name": "A", "ref": {"close": 99.0}, "blocked_by": [], "entry": None}]}


def test_history_records_ready_to_go_with_the_checks_and_carries_across_runs():
    book = _book_one()
    near = {"a1": {"state": "NEAR", "label": "Near", "price": 99.4, "dist_pct": 0.6}, "w1": {"state": "NOT_YET"}}
    n1 = tier.compute_names(book, near, {}, "Fri 04 Dec 22:33 SGT", "2026-12-04T14:33:00+00:00", "2026-12-04")
    assert n1["AAA"]["tier"] == "ready" and n1["AAA"]["changes"] == []           # the first sight is not a change
    met = {"a1": {"state": "MET", "label": "MET", "price": 101.2, "dist_pct": -1.2, "vol_ratio": 1.7}, "w1": {"state": "NOT_YET"}}
    n2 = tier.compute_names(book, met, n1, "Fri 04 Dec 23:03 SGT", "2026-12-04T15:03:00+00:00", "2026-12-04")
    c = n2["AAA"]["changes"]
    assert n2["AAA"]["tier"] == "go" and len(c) == 1 and (c[0]["from"], c[0]["to"]) == ("ready", "go")
    assert c[0]["price"] == 101.2 and c[0]["at"] == "Fri 04 Dec 23:03 SGT" and "closed above 100.00" in c[0]["reason"] and "stop 6.1% away" in c[0]["reason"]
    assert set(c[0]["checks"]) >= {"level", "volume", "extension", "stop", "market", "live"} and all(v["ok"] for k, v in c[0]["checks"].items() if k != "clean" or v["ok"])
    n3 = tier.compute_names(book, met, n2, "Fri 04 Dec 23:33 SGT", "2026-12-04T15:33:00+00:00", "2026-12-04")
    assert len(n3["AAA"]["changes"]) == 1                                          # no change, no new line; the old one is carried
    broke = {"a1": met["a1"], "w1": {"state": "MET", "label": "INVALIDATED", "price": 94.0}}
    n4 = tier.compute_names(book, broke, n3, "Sat 05 Dec 00:03 SGT", "2026-12-04T16:03:00+00:00", "2026-12-04")
    assert n4["AAA"]["tier"] == "broken" and [x["to"] for x in n4["AAA"]["changes"]] == ["go", "broken"] and "price hit 95.00" in n4["AAA"]["changes"][-1]["reason"]


def test_go_checks_say_why_a_name_is_not_clean():
    book = _book_one(stop=80.0)         # the nearest stop is 20% below: reported, never a gate (FUNNEL.md row 16)
    met = {"a1": {"state": "MET", "label": "MET", "price": 106.0, "dist_pct": -6.0}, "w1": {"state": "NOT_YET"}}
    r = tier.stock_state(book["stocks"][0], book["triggers"], met, False)
    assert r["word"] == "Met, not clean" and r["checks"]["extension"]["ok"] is False and r["checks"]["stop"]["ok"] is True and r["checks"]["stop"]["text"] == "stop 80.00, 24.5% away"
    assert r["reason"].startswith("already 6.0% above")


def test_gate_uses_the_finest_desk_wide_measure_first():
    scan = {"industry_rank": 0.2, "rs_rank": 0.25, "industry": "X"}                        # the scan's own rank is coarse and low
    g = funnel.gate_for(scan, None, {"rs": 97}, TH)
    assert g["rs"] and "sector table" in g["rs_src"]                                       # the sector table (desk-wide) wins over the scan's rs_rank
    g = funnel.gate_for({**scan, "rs_pct": 0.5}, None, {"rs": 97}, TH)
    assert not g["rs"] and "scan's RS percentile" in g["rs_src"]                           # when the Daily Scan publishes rs_pct it comes first
    g = funnel.gate_for({**scan, "rs_leader": True, "rs_pct": 0.9}, None, {"rs": 10}, TH)
    assert g["rs"] and "RS leader flag" in g["rs_src"]
    g = funnel.gate_for(scan, None, None, TH)
    assert not g["rs"] and "coarse" in g["rs_src"]                                         # the coarse scan rank is the last numeric source
    es = {"layers": {"groups": {"ok": False}}}
    assert funnel.gate_for(scan, es, None, TH, strong={"AAA"}, ticker="AAA")["group"]      # the Entry Scanner's desk-wide list decides when it is published
    assert not funnel.gate_for({**scan, "industry_rank": 0.99}, {"layers": {"groups": {"ok": True}}}, None, TH, strong={"BBB"}, ticker="AAA")["group"]
    assert funnel.gate_for({**scan, "strong_group": True}, None, None, TH)["group"]        # else the scan row's own flag
