"""HIS 5-MINUTE TACTICS on the Execution List (tactics.py, 19 Dec: notify on every signal, no time-of-day filter; phase 4: one signal per ticker
per bar, decided at the signal's own price, no usable stop on a gap open, pushed only for the Execution List and the names able to GO).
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


def _go(sig, f=None):
    return TC.judge(sig, f if f is not None else {"stages": [{"stage": "money", "ok": True, "line": "Money: x"}]}, None)


def test_panw_17_dec_the_take_back_above_the_opening_gap_and_vwap_fires_on_the_0940_candle():
    """PANW 17 Dec (his fill 459.57): opened 461.57 over the 16 Dec close 455.27, flushed to 451.88, the 09:35 candle closed under VWAP, the
    09:40 candle closed back above the gap's edge and VWAP. The signal comes at the check after that candle (09:45), the stop is the day's low."""
    rows = _bars([("09:30", 461.57, 462.0, 451.88, 455.10, 900_000), ("09:35", 455.10, 456.5, 452.0, 454.70, 500_000),
                  ("09:40", 454.70, 459.5, 454.5, 459.14, 600_000)])
    bars = TC.bars_regular(rows, SES)
    e = _entry()
    e["breaks"] = []
    sig = TC.read(e, bars, SES)
    rc = [s for s in sig if s["tactic"] == "undercut-reclaim"]
    assert rc and rc[0]["level"] == 455.27 and rc[0]["bar"] == "09:40" and rc[0]["bar_end_iso"].endswith("09:45-05:00")
    assert rc[0]["id"] == f"sig-PANW-{SES}-undercut-reclaim-455.27" and rc[0]["price"] == 459.14 and rc[0]["stop"] == 451.88
    assert rc[0]["stop_ranges"] == round((459.14 - 451.88) / 24.3, 2) and not rc[0]["flags"]
    assert not [s for s in TC.read(e, bars[:2], SES) if s["tactic"] == "undercut-reclaim"]


def test_each_level_is_its_own_signal_decided_at_its_own_price():
    """BB 18 Dec: the 09:30 candle broke the flag line 11.79 and yesterday's high 11.81 (his add 11.82) and closed 12.09. PM 19 Dec: "One push
    per stock is not right": two signals, each decided at its own level (11.81: stretch 3.8, stop 0.93 ranges); the price at the push (12.09,
    4.2 stretched) is past his limit there: a flag, not a hold."""
    rows = _bars([("09:30", 11.42, 12.12, 11.25, 12.09, 3_300_000)])
    e = {"ticker": "BB", "breaks": [{"name": "the flag trendline", "level": 11.79, "cite": "PB 478"}, {"name": "yesterday's high", "level": 11.81, "cite": "PB 658"}],
         "supports": [], "yc": 11.71, "range": 0.6, "ema50": 9.55, "avg_vol": 10_000_000, "line": 11.79, "push": True, "push_why": "on the Execution List"}
    sig = TC.read(e, TC.bars_regular(rows, SES), SES)
    assert [(x["id"], x["price"]) for x in sig] == [(f"sig-BB-{SES}-break-11.79", 11.79), (f"sig-BB-{SES}-break-11.81", 11.81)]
    s1 = sig[1]
    assert s1["stop_ranges"] == round((11.81 - 11.25) / 0.6, 2) and s1["stretch"]["at_signal"] == round((11.81 - 9.55) / 0.6, 2)
    assert not s1["holds"] and any("past his limit at this price" in f for f in s1["flags"])
    j = _go(s1)
    assert j["go"] and j["pushed"] and len(j["text"]) < 200
    assert j["text"].startswith("BB through yesterday's high 11.81 at 09:35 ET. GO at 11.81 (stretch 3.8, stop 11.25")
    assert "Now 12.09: 4.2 stretched, past his limit at this price." in j["text"]


def test_a_stop_wider_than_one_range_is_a_flag_never_a_hold():
    rows = _bars([("09:30", 11.42, 11.95, 11.25, 11.90, 3_300_000)])
    e = {"ticker": "BB", "breaks": [{"name": "yesterday's high", "level": 11.81, "cite": "PB 658"}], "supports": [], "yc": 11.71, "range": 0.3,
         "ema50": 10.9, "avg_vol": 10_000_000, "line": None, "push": True}
    sig = TC.read(e, TC.bars_regular(rows, SES), SES)[0]
    assert sig["stop_ranges"] == round((11.81 - 11.25) / 0.3, 2) and not sig["holds"] and any("wider than his one-range rule" in f for f in sig["flags"])
    assert _go(sig)["go"]


def test_a_gap_open_over_the_line_has_no_usable_stop_until_the_low_comes_under_it():
    """PANW 18 Dec: opened 479.69 over the flag line 464.84 and yesterday's high 466.89, low = the open: no usable stop yet, held at Trigger,
    read again each bar; when a later candle's low goes under the line and it closes back over it, that is a new signal at the line."""
    rows = _bars([("09:30", 479.69, 493.12, 479.69, 493.12, 1_000_000), ("09:35", 493.0, 494.0, 470.0, 471.0, 500_000),
                  ("09:40", 471.0, 472.0, 463.0, 466.0, 500_000)])
    e = {"ticker": "PANW", "breaks": [{"name": "the flag trendline", "level": 464.84, "cite": "PB 478"}, {"name": "yesterday's high", "level": 466.89, "cite": "PB 658"}],
         "supports": [], "yc": 466.0, "range": 24.3, "ema50": 392.4, "avg_vol": 6_000_000, "line": 464.84, "push": True}
    bars = TC.bars_regular(rows, SES)
    first = TC.read(e, bars[:1], SES)
    assert len(first) == 2 and all(not x["usable_stop"] and x["holds"][0].startswith("no usable stop yet") for x in first)
    j = _go(first[0])
    assert not j["go"] and j["stopped_at"] == "trigger" and "Held (trigger: no usable stop yet)" in j["text"] and not j["pushed"] and j["digest"]
    later = TC.read(e, bars, SES, {x["id"] for x in first})
    assert [(s["bar"], s["level"], s["usable_stop"]) for s in later] == [("09:40", 464.84, True)]
    assert later[0]["price"] == 464.84 and later[0]["stop"] == 463.0 and later[0]["id"] == f"sig-PANW-{SES}-break-464.84-2"


def test_the_stretch_at_the_signal_price_decides_and_a_stretched_level_is_held():
    rows = _bars([("09:30", 100, 101, 99, 100.5, 1000), ("09:35", 100.5, 106, 100, 105.5, 1000)])
    e = {"ticker": "X", "breaks": [{"name": "the flag trendline", "level": 100.8, "cite": "PB 478"}], "supports": [], "yc": 100.0, "range": 1.0,
         "ema50": 95.0, "avg_vol": 100_000, "line": 100.8}
    first = TC.read(e, TC.bars_regular(rows, SES), SES)
    # the 09:30 candle broke 100.8 and closed back under it: held; the 09:35 re-cross is a new signal (attempt 2)
    assert [(s["bar"], s["attempt"]) for s in first] == [("09:30", 1), ("09:35", 2)] and first[1]["id"].endswith("-break-100.80-2")
    assert TC.read(e, TC.bars_regular(rows, SES), SES, {s["id"] for s in first}) == []
    j = _go(first[1], {"stages": []})
    assert j["stretch"]["at_signal"] == 5.8 and not j["go"] and j["stopped_at"] == "trigger" and "stretched 5.8" in j["holds"][0]


def test_a_break_that_closed_back_under_its_level_is_held_and_a_re_cross_is_a_new_signal():
    """PAY 18 Dec 09:30: opened 35.79 over the flag line 35.65 and closed 35.64 at its own low. Not a break: held at Trigger, in plain words."""
    rows = _bars([("09:30", 35.79, 35.85, 35.64, 35.64, 500_000), ("09:35", 35.64, 35.62, 35.55, 35.60, 300_000),
                  ("09:40", 35.60, 35.95, 35.58, 35.90, 300_000)])
    e = {"ticker": "PAY", "breaks": [{"name": "the flag trendline", "level": 35.65, "cite": "PB 478"}], "supports": [], "yc": 35.5, "range": 1.0,
         "ema50": 33.0, "avg_vol": 1_000_000, "line": 35.65, "push": True}
    bars = TC.bars_regular(rows, SES)
    first = TC.read(e, bars[:1], SES)
    assert len(first) == 1 and first[0]["price"] == 35.79 and first[0]["stop"] == 35.64 and first[0]["holds"][0] == "closed back under 35.65"
    j = _go(first[0])
    assert not j["go"] and j["stopped_at"] == "trigger" and "Held (trigger: closed back under 35.65)" in j["text"]
    later = TC.read(e, bars, SES, {first[0]["id"]})
    assert [(s["bar"], s["attempt"]) for s in later] == [("09:40", 2)]
    assert _go(later[0])["go"]


def test_a_name_held_at_money_or_not_on_the_push_list_is_logged_not_pushed():
    rows = _bars([("09:30", 11.42, 11.90, 11.25, 11.85, 3_300_000)])
    e = {"ticker": "BB", "breaks": [{"name": "yesterday's high", "level": 11.81, "cite": "PB 658"}], "supports": [], "yc": 11.71, "range": 0.6,
         "ema50": 9.55, "avg_vol": 10_000_000, "line": None, "push": False, "push_why": "logged only: an Entry Scanner set-up"}
    sig = TC.read(e, TC.bars_regular(rows, SES), SES)[0]
    assert not _go(sig)["pushed"] and not _go(sig)["digest"] and _go(sig)["go"]    # not on the Execution List: logged only, in neither
    sig["pushable"] = True
    assert _go(sig)["pushed"] and not _go(sig)["digest"]                             # a GO on an Execution List name pushes at once
    held = TC.judge(sig, {"stages": [{"stage": "money", "ok": False, "line": "Money: not in a leading group"}]}, None)
    # PM 19 Dec, "Same as alerts!": a held signal is never pushed on its own; it goes in the hourly held digest
    assert held["stopped_at"] == "money" and not held["pushed"] and held["digest"] and held["push_why"].startswith("in the hourly held digest")


def test_the_hourly_held_digest_lists_held_execution_list_signals_under_200_characters():
    from datetime import datetime, timezone
    now = datetime(2026, 12, 18, 15, 40, tzinfo=timezone.utc)                      # 23:40 SGT
    items = [{"ticker": f"T{i:02d}", "levels": [{"level": 100.0 + i}, {"level": 101.5 + i}], "stopped_at": "trigger",
              "held_word": "trigger: no usable stop yet", "digest": True, "at": "2026-12-18T23:35+08:00", "id": f"s{i}", "bar": "10:30"}
             for i in range(12)]
    items.append({**items[0], "ticker": "OLD", "at": "2026-12-18T22:35+08:00", "id": "old"})   # an earlier hour: not in this digest
    items.append({**items[0], "ticker": "GO1", "digest": False, "id": "go"})                   # a GO: pushed, never in the digest
    d = TC.held_digest(items, now, ["s11"])
    assert d["hour"] == "2026-12-18 23:00 SGT" and len(d["items"]) == 12 and d["new_count"] == 1
    assert len(d["text"]) < 200 and d["text"].startswith("Held 23:00 SGT: T00 100.00/101.50 trigger no-stop") and "more" in d["text"]
    assert "OLD" not in d["text"] and "GO1" not in d["text"]


def test_the_night_stretch_no_buy_is_a_preview_not_a_set_up_hold():
    rows = _bars([("09:30", 34.0, 34.9, 32.87, 34.68, 1_000_000)])
    e = {"ticker": "NTSK", "breaks": [], "supports": [{"name": "yesterday's low", "level": 34.62, "cite": "PB 650"}], "yc": 35.0, "range": 2.57,
         "ema50": 26.86, "avg_vol": 9_000_000, "line": 36.12}
    sig = TC.read(e, TC.bars_regular(rows, SES), SES)[0]
    f = {"stages": [{"stage": "setup", "ok": True, "line": "Set-up: MB WATCH"}],
         "holds": [["setup", "blocked: 4.1 daily ranges stretched above its 50-day (limit 4)"]]}
    j = TC.judge(sig, f, None)
    assert j["go"] and j["preview"] == ["4.1 daily ranges stretched above its 50-day (limit 4)"] and "at the close, a preview" in j["line"]
    f["holds"].append(["setup", "blocked: earnings in 3 sessions"])   # any other no-buy still holds at Set-up
    assert TC.judge(sig, f, None)["stopped_at"] == "setup"


def test_no_signal_before_the_first_finished_bar():
    rows = _bars([("09:30", 100, 101, 99, 100.5, 1000)])
    from datetime import datetime
    from zoneinfo import ZoneInfo
    t = datetime(2026, 12, 17, 9, 33, tzinfo=ZoneInfo("America/New_York")).timestamp()
    assert TC.bars_regular(rows, SES, t) == []
