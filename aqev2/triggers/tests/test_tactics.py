"""HIS 5-MINUTE TACTICS on the night list (tactics.py, 19 Dec: notify on every signal, no time-of-day filter).
Run: python -m pytest aqev2/triggers/tests -q   (made-up bars, no network)."""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tactics as TC  # noqa: E402

SES = "2026-12-17"


def _daily(n=60, start=100.0, step=0.5):
    d, out, px = date(2026, 9, 1), [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append({"d": d.isoformat(), "o": px, "h": px + 2, "l": px - 2, "c": px + 0.5, "v": 1_000_000})
            px += step
        d += timedelta(days=1)
    return out


def _bars(rows):
    """[(HH:MM, o, h, l, c, v)] -> FMP 5-minute rows (newest first, as FMP sends them)."""
    return [{"date": f"{SES} {t}:00", "open": o, "high": h, "low": lo, "close": c, "volume": v} for t, o, h, lo, c, v in reversed(rows)]


def _entry(yc=455.27, yh=459.26, yl=446.0, rng=24.3, line=464.84):
    return {"ticker": "PANW", "breaks": [{"name": "the flag trendline", "level": line, "cite": "PB 478"}, {"name": "yesterday's high", "level": yh, "cite": "PB 658"}],
            "supports": [{"name": "yesterday's low", "level": yl, "cite": "PB 650"}], "yc": yc, "range": rng, "ema50": 392.4, "avg_vol": 6_000_000,
            "line": line, "setup": "Momentum breakout READY", "on_execution_list": True}


def test_the_night_levels_are_drawn_from_the_daily_bars_and_only_under_the_close():
    lv = TC.levels(_daily())
    assert lv["yh"] == lv["close"] + 1.5 and lv["yl"] == lv["close"] - 2.5
    assert all(s["level"] < lv["close"] for s in lv["supports"]) and {s["name"] for s in lv["supports"]} >= {"yesterday's low", "the EMA 9", "the EMA 21"}
    assert lv["atr"] and lv["ema50"] and lv["avg_vol"] == 1_000_000


def test_panw_17_dec_the_take_back_above_the_opening_gap_and_vwap_fires_on_the_0940_candle():
    """PANW 17 Dec (his fill 459.57): opened 461.57 over the 16 Dec close 455.27, flushed to 451.88, the 09:35 candle closed under VWAP, the
    09:40 candle closed back above the gap's edge and VWAP. The push comes at the check after that candle (09:45), the stop is the day's low."""
    rows = _bars([("09:30", 461.57, 462.0, 451.88, 455.10, 900_000), ("09:35", 455.10, 456.5, 452.0, 454.70, 500_000),
                  ("09:40", 454.70, 459.5, 454.5, 459.14, 600_000)])
    bars = TC.bars_regular(rows, SES)
    sig = TC.read(_entry(), bars, SES)
    rc = [s for s in sig if s["tactic"] == "undercut-reclaim"]
    assert rc and rc[0]["level"] == 455.27 and rc[0]["bar"] == "09:40" and rc[0]["bar_end_iso"].endswith("09:45-05:00")
    assert rc[0]["stop"] == 451.88 and rc[0]["price"] == 459.14 and rc[0]["stop_ranges"] == round((459.14 - 451.88) / 24.3, 2) and not rc[0]["flags"]
    # not before the reclaim candle: on the first two candles alone the take-back has not happened
    assert not [s for s in TC.read(_entry(), bars[:2], SES) if s["tactic"] == "undercut-reclaim"]


def test_a_break_of_yesterdays_high_and_a_wide_stop_is_a_flag_never_a_withhold():
    rows = _bars([("09:30", 11.42, 12.09, 11.25, 12.09, 3_300_000)])
    e = {"ticker": "BB", "breaks": [{"name": "yesterday's high", "level": 11.81, "cite": "PB 658"}], "supports": [], "yc": 11.71, "range": 0.3,
         "ema50": 11.0, "avg_vol": 10_000_000, "line": 11.79}
    sig = TC.read(e, TC.bars_regular(rows, SES), SES)
    assert len(sig) == 1 and sig[0]["tactic"] == "break" and sig[0]["price"] == 11.81 and sig[0]["stop"] == 11.25
    # the stop is measured from the push price (the candle's close, 12.09): PB 388 reads the price against the day's low
    assert sig[0]["price_now"] == 12.09 and sig[0]["stop_ranges"] == round(0.84 / 0.3, 2) and "wider than his one-range rule" in sig[0]["flags"][0]
    j = TC.judge(sig[0], {"stages": [{"stage": "money", "ok": True, "line": "Money: x"}, {"stage": "setup", "ok": True, "line": "Set-up: y"}]}, "risk-off")
    assert j["go"] and len(j["text"]) < 200 and j["text"].startswith("BB break yesterday's high 11.81 at 09:35 ET: 11.81, now 12.09, stop 11.25")


def test_every_signal_fires_once_and_the_stretch_holds_but_still_pushes():
    rows = _bars([("09:30", 100, 101, 99, 100.5, 1000), ("09:35", 100.5, 106, 100, 105.5, 1000), ("09:40", 105.5, 107, 105, 106.5, 1000)])
    e = {"ticker": "X", "breaks": [{"name": "the flag trendline", "level": 100.8, "cite": "PB 478"}], "supports": [], "yc": 100.0, "range": 1.0,
         "ema50": 95.0, "avg_vol": 100_000, "line": 100.8}
    first = TC.read(e, TC.bars_regular(rows, SES), SES)
    assert [s["tactic"] for s in first] == ["break"] and first[0]["bar"] == "09:30"
    again = TC.read(e, TC.bars_regular(rows, SES), SES, {s["id"] for s in first})
    assert again == []
    j = TC.judge(first[0], {"stages": []}, None)
    assert j["holds"] and "stretched" in j["holds"][0] and not j["go"] and j["stopped_at"] == "trigger" and "Held" in j["text"]


def test_no_signal_before_the_first_finished_bar():
    rows = _bars([("09:30", 100, 101, 99, 100.5, 1000)])
    from datetime import datetime
    from zoneinfo import ZoneInfo
    t = datetime(2026, 12, 17, 9, 33, tzinfo=ZoneInfo("America/New_York")).timestamp()
    assert TC.bars_regular(rows, SES, t) == []


def test_a_gap_over_the_line_that_runs_in_the_first_candle_is_read_at_the_push_price():
    """PANW 18 Dec: opened 479.69 over the flag line 464.84 (3.2% past) and closed the first candle at 493.12 (6.1% past). The push can only
    go out after that candle, so the 5%-past limit and the stop are read at 493.12: held, not GO."""
    rows = _bars([("09:30", 479.69, 493.12, 479.69, 493.12, 1_000_000)])
    e = {"ticker": "PANW", "breaks": [{"name": "the flag trendline", "level": 464.84, "cite": "PB 478"}], "supports": [], "yc": 466.0,
         "range": 21.0, "ema50": 440.0, "avg_vol": 6_000_000, "line": 464.84}
    sig = TC.read(e, TC.bars_regular(rows, SES), SES)
    assert sig[0]["price"] == 479.69 and sig[0]["price_now"] == 493.12 and sig[0]["note"] == "opened above it"
    assert sig[0]["stop_pct"] == round((493.12 - 479.69) / 493.12 * 100, 1) and "past the buy line" in sig[0]["holds"][0]
    j = TC.judge(sig[0], {"stages": []}, None)
    assert not j["go"] and j["stopped_at"] == "trigger" and ", now 493.12" in j["text"] and len(j["text"]) < 200
