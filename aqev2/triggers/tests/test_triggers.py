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


def test_volume_short_is_partial_not_met():
    t = T(vol_mult=1.5, vol_ref="avg20")
    r = check.evaluate(t, {"price": 102, "high": 102, "low": 99, "volume": 600}, {**CTX, "phase": "closed", "frac": 0.5})
    assert r["state"] == "PARTIAL" and r["vol_ratio"] == 1.2
    assert check.evaluate(t, {"price": 102, "high": 102, "low": 99, "volume": 800}, {**CTX, "phase": "closed", "frac": 0.5})["state"] == "MET"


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
    assert monitor.market_phase(datetime(2026, 12, 3, 14, 29, tzinfo=timezone.utc), HOL)["phase"] == "closed"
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
    assert s["acts_met"] == 1 and s["acts_total"] == 2 and s["near"] == 1 and s["headline"].startswith("1 of 2 acts-when triggers are met")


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
