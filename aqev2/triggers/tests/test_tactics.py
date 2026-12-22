"""THE CHECK (tactics.py; aqev2/PROCESS.md sections 2-4): a break is a 5-minute candle CLOSING above a break level; a take-back is an undercut of a
support, then a candle closing above it and above VWAP. The three tests run at the level's own price: the stop (the day's low, within one daily
range, PB 985), the stretch (under 4 ranges above the 50-day, PB 979), the chase (no more than 5% past the buy point, PB 979). GO is pushed;
held is not, with its one reason. Run: python -m pytest aqev2/triggers/tests -q   (made-up bars, no network)."""
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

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


def _e(tk, breaks=(), sups=(), rng=1.0, ema50=95.0, line=None, **kw):
    return {"ticker": tk, "breaks": [{"name": n, "level": L, "cite": "c"} for n, L in breaks], "supports": [{"name": n, "level": L, "cite": "c"} for n, L in sups],
            "range": rng, "ema50": ema50, "line": line, "avg_vol": 1_000_000, **kw}


def test_the_night_levels_are_drawn_from_the_daily_bars_and_only_under_the_close():
    lv = TC.levels(_daily())
    assert lv["yh"] == lv["close"] + 1.5 and lv["yl"] == lv["close"] - 2.5
    assert all(s["level"] < lv["close"] for s in lv["supports"]) and {s["name"] for s in lv["supports"]} >= {"yesterday's low", "the 9-day line", "the 21-day line"}
    assert lv["atr"] and lv["ema50"] and lv["avg_vol"] == 1_000_000


def test_the_break_levels_are_the_buy_point_the_base_top_and_yesterdays_high_each_once():
    row = {"setup": "VCP", "momentum_breakout": {"pivot": 160.0, "top_of_base": 161.0, "atr": 2.0}}
    lv = TC.levels_for("X", _daily(), row, 160.0)
    assert [b["name"] for b in lv["breaks"]] == ["the flag line", "the base top", "yesterday's high"] and lv["range"] == 2.0
    lv2 = TC.levels_for("X", _daily(), {"setup": "VCP"}, 130.0)
    assert lv2["breaks"][0] == {"name": "the buy point", "level": 130.0, "cite": "his VCP (Entry Scanner grader)"}


def test_panw_17_dec_the_take_back_above_the_opening_gap_and_vwap_fires_on_the_0940_candle():
    """PANW 17 Dec (his fill 459.57): opened 461.57 over the 16 Dec close, flushed to 451.88, the 09:35 candle closed under VWAP, the 09:40 candle
    closed back above the gap's edge 455.27 and VWAP: a take-back at the 09:45 check; the stop is the day's low."""
    rows = _bars([("09:30", 461.57, 462.0, 451.88, 455.10, 900_000), ("09:35", 455.10, 456.5, 452.0, 454.70, 500_000),
                  ("09:40", 454.70, 459.5, 454.5, 459.14, 600_000)])
    bars = TC.bars_regular(rows, SES)
    e = _e("PANW", sups=[("the gap of 12-16", 455.27)], rng=24.3, ema50=392.4, line=464.84)
    tb = TC.read(e, bars, SES)
    assert len(tb) == 1 and tb[0]["tactic"] == "take-back" and tb[0]["bar"] == "09:40" and tb[0]["bar_end_iso"].endswith("09:45-05:00")
    assert tb[0]["id"] == f"sig-PANW-{SES}-take-back-455.27" and tb[0]["price"] == 459.14 and tb[0]["price_bar"] == 459.14 and tb[0]["stop"] == 451.88
    assert tb[0]["go"] and tb[0]["pushed"] and [t["ok"] for t in tb[0]["tests"]] == [True, True, True]
    assert TC.read(e, bars[:2], SES) == []                      # the 09:35 candle closed under VWAP: not yet


def test_each_level_is_its_own_signal_decided_at_its_own_price_and_a_limit_passed_only_now_is_said():
    """BB 18 Dec: the 09:30 candle broke the flag line 11.79 and yesterday's high 11.81 and closed 12.09: two signals, each tested at its level
    (11.81: 3.8 ranges above the 50-day, stop 0.93 ranges); at 12.09 it is 4.2 stretched, past his limit there: said in the push, not a hold."""
    rows = _bars([("09:30", 11.42, 12.12, 11.25, 12.09, 3_300_000)])
    e = _e("BB", breaks=[("the flag trendline", 11.79), ("yesterday's high", 11.81)], rng=0.6, ema50=9.55, line=11.79, reads={"weather": "risk off"})
    sig = TC.read(e, TC.bars_regular(rows, SES), SES, weather="risk off")
    assert [(x["id"], x["price"], x["go"]) for x in sig] == [(f"sig-BB-{SES}-break-11.79", 11.79, True), (f"sig-BB-{SES}-break-11.81", 11.81, True)]
    s1 = sig[1]
    assert s1["stop_ranges"] == round((11.81 - 11.25) / 0.6, 2) and s1["tests"][1]["value"] == round((11.81 - 9.55) / 0.6, 2)
    assert "past his limit at this price" in s1["now_flag"] and len(s1["text"]) < 200
    assert s1["text"] == ("BB through yesterday's high 11.81 (09:35 ET). GO at 11.81, stop 11.25 (4.7%, 0.9 of a day's range). "
                          "Now 12.09, already past his stretch limit at this price. Weather risk off.")
    assert sig[0]["text"].startswith("BB through the flag line 11.79 (09:35 ET). GO at 11.79, stop 11.25 (4.6%, 0.9 of a day's range). Now 12.09")


def test_a_take_back_is_tested_at_the_close_of_its_candle_where_his_order_fills():
    """BB 18 Dec: the same 09:30 candle undercut yesterday's low 11.31 (low 11.25) and closed 12.09 over VWAP. "Buy the close above VWAP"
    (PB 585): the take-back is tested at 12.09: its stop is 1.40 ranges away and it is 4.2 ranges over the 50-day, so it is held (PROCESS.md
    section 3, 19 Dec)."""
    rows = _bars([("09:30", 11.42, 12.12, 11.25, 12.09, 3_300_000)])
    sig = TC.read(_e("BB", sups=[("yesterday's low", 11.31)], rng=0.6, ema50=9.55, line=11.79), TC.bars_regular(rows, SES), SES)[0]
    assert sig["tactic"] == "take-back" and sig["price"] == 12.09 and not sig["go"] and not sig["pushed"]
    assert sig["reason"].startswith("stop 11.25, 1.40 daily ranges under 12.09") and sig["stop_ranges"] == round((12.09 - 11.25) / 0.6, 2)
    assert [t["ok"] for t in sig["tests"]] == [False, False, True] and sig["tests"][1]["text"].startswith("4.2 daily ranges above the 50-day at 12.09")


def test_a_stop_more_than_one_range_under_the_level_is_held_with_that_reason():
    rows = _bars([("09:30", 11.42, 11.95, 11.25, 11.90, 3_300_000)])
    sig = TC.read(_e("BB", breaks=[("yesterday's high", 11.81)], rng=0.3, ema50=10.9), TC.bars_regular(rows, SES), SES)[0]
    assert not sig["go"] and not sig["pushed"] and sig["reason"].startswith("stop 11.25, 1.87 daily ranges under 11.81 (more than one, PB 985)")
    assert sig["text"].startswith("BB through yesterday's high 11.81 (09:35 ET). Held: stop 11.25, 1.87 daily ranges under 11.81.")


def test_a_gap_open_over_the_line_has_no_usable_stop_until_the_low_comes_under_it():
    """PANW 18 Dec: opened 479.69 over the flag line 464.84, low = the open: held "no usable stop yet"; when a later candle's low goes under the
    line and it closes back over it, that is the signal (attempt 2), at the line, stop = the day's low."""
    rows = _bars([("09:30", 479.69, 493.12, 479.69, 493.12, 1_000_000), ("09:35", 493.0, 494.0, 470.0, 471.0, 500_000),
                  ("09:40", 471.0, 472.0, 458.0, 466.0, 500_000)])
    e = _e("PANW", breaks=[("the flag line", 464.84)], rng=24.3, ema50=392.4, line=464.84)
    bars = TC.bars_regular(rows, SES)
    first = TC.read(e, bars[:1], SES)
    assert len(first) == 1 and not first[0]["go"] and first[0]["reason"].startswith("no usable stop yet") and not first[0]["pushed"]
    later = TC.read(e, bars, SES, {x["id"] for x in first})
    assert [(s["bar"], s["level"], s["go"]) for s in later] == [("09:40", 464.84, True)]
    assert later[0]["price"] == 464.84 and later[0]["stop"] == 458.0 and later[0]["id"] == f"sig-PANW-{SES}-break-464.84-2"


def test_the_stretch_at_the_level_decides():
    rows = _bars([("09:30", 100.2, 101.5, 100.1, 101.4, 1000)])
    sig = TC.read(_e("X", breaks=[("the flag line", 100.8)], rng=1.0, ema50=95.0, line=100.8), TC.bars_regular(rows, SES), SES)[0]
    assert not sig["go"] and sig["reason"].startswith("5.8 daily ranges above the 50-day at 100.80 (4 or more, PB 979)")


def test_more_than_five_percent_past_the_buy_point_is_held():
    rows = _bars([("09:30", 104.9, 106.5, 104.0, 106.2, 1000)])
    e = _e("X", breaks=[("yesterday's high", 105.5)], rng=2.0, ema50=100.0, line=100.0)
    sig = TC.read(e, TC.bars_regular(rows, SES), SES)[0]
    assert not sig["go"] and sig["reason"].startswith("5.5% past the buy point 100.00 (more than 5%, PB 979)")


def test_a_candle_that_closes_back_under_its_level_is_not_a_signal_and_a_level_gives_one_go_a_session():
    """PAY 18 Dec 09:30: opened 35.79 over the flag line 35.65 and closed 35.64: not a break. The 09:40 close 35.90 is the GO; after it
    closes under again, the next close above is attempt 2, shown on the desk and NOT pushed (PROCESS.md section 3, 19 Dec)."""
    rows = _bars([("09:30", 35.79, 35.85, 35.64, 35.64, 500_000), ("09:35", 35.64, 35.62, 35.55, 35.60, 300_000),
                  ("09:40", 35.60, 35.95, 35.58, 35.90, 300_000), ("09:45", 35.90, 35.92, 35.50, 35.60, 300_000),
                  ("09:50", 35.60, 35.99, 35.58, 35.95, 300_000)])
    e = _e("PAY", breaks=[("the flag line", 35.65)], rng=0.4, ema50=35.0, line=35.65)
    bars = TC.bars_regular(rows, SES)
    assert TC.read(e, bars[:1], SES) == []
    sig = TC.read(e, bars, SES)
    assert [(s["bar"], s["attempt"], s["price"], s["go"], s["pushed"], s["repeat"]) for s in sig] == \
        [("09:40", 1, 35.65, True, True, False), ("09:50", 2, 35.65, False, False, True)]
    assert sig[1]["reason"] == "already signalled at 22:45 SGT: this level gave its GO today" and sig[1]["text"].endswith("Not pushed: already signalled at 22:45 SGT: this level gave its GO today.")
    assert sig[1]["id"].endswith("-break-35.65-2") and TC.read(e, bars, SES, {s["id"] for s in sig}) == []


def test_a_cross_held_by_a_test_leaves_the_level_free_for_its_first_go():
    """The first cross fails the stop test (no usable stop yet: the day's low over the level); a later cross with the low under it is the
    level's first GO and is pushed."""
    rows = _bars([("09:30", 50.6, 51.0, 50.55, 50.9, 1000), ("09:35", 50.9, 50.95, 50.2, 50.3, 1000), ("09:40", 50.3, 50.9, 50.25, 50.8, 1000)])
    sig = TC.read(_e("ABC", breaks=[("yesterday's high", 50.5)], rng=2.0, ema50=48.0, line=50.5), TC.bars_regular(rows, SES), SES)
    assert [(s["bar"], s["go"], s["pushed"], s["repeat"]) for s in sig] == [("09:30", False, False, False), ("09:40", True, True, False)]
    assert sig[0]["reason"].startswith("no usable stop yet")


def test_a_name_with_no_buy_point_has_nothing_to_chase():
    rows = _bars([("09:30", 50.0, 51.2, 49.8, 51.0, 1000)])
    sig = TC.read(_e("UNR", breaks=[("yesterday's high", 50.5)], rng=2.0, ema50=48.0, buy=None), TC.bars_regular(rows, SES), SES)[0]
    assert sig["go"] and sig["tests"][2]["text"].startswith("no buy point on the list") and "tag" not in sig


def test_the_tactic_follows_the_set_up_pb_431():
    """An Undercut and rally waiting GOes on a take-back only; its break of yesterday's high is shown, not pushed. A breakout name GOes on the
    break; its take-back is shown, not pushed. A name with both keeps both."""
    rows = _bars([("09:30", 50.2, 50.4, 49.7, 50.3, 1000), ("09:35", 50.3, 51.0, 50.2, 50.9, 1000)])
    bars = TC.bars_regular(rows, SES)
    kw = dict(breaks=[("yesterday's high", 50.5)], sups=[("yesterday's low", 50.0)], rng=2.0, ema50=48.0, buy=None)
    unr = TC.read(_e("U", tactics=["take-back"], **kw), bars, SES)
    assert [(x["tactic"], x["go"], x["pushed"], x["off_setup"]) for x in unr] == [("take-back", True, True, False), ("break", False, False, True)]
    assert unr[1]["reason"] == "a break, not his entry for this set-up (PB 431)"
    assert unr[1]["text"] == "U through yesterday's high 50.50 (09:40 ET). Not pushed: a break, not his entry for this set-up (PB 431)."
    brk = TC.read(_e("B", tactics=["break"], **kw), bars, SES)
    assert [(x["tactic"], x["go"], x["off_setup"]) for x in brk] == [("take-back", False, True), ("break", True, False)]
    both = TC.read(_e("X", tactics=["break", "take-back"], **kw), bars, SES)
    assert [x["go"] for x in both] == [True, True]


def test_panw_17_dec_takes_back_the_opening_gaps_edge_on_the_first_candle():
    """PANW 17 Dec, the real first candle: opened 461.57 over the 16 Dec close 455.27 (the gap's edge, known the night before, PB 411), traded
    451.88 and closed 459.97 over the edge and over VWAP (458.48): his take-back, tested at 459.97, stop 451.88 (0.3 of a day's range)."""
    lv = TC.levels_for("PANW", _daily(), {}, None)
    edge = next(x for x in lv["supports"] if x["name"] == TC.GAP_EDGE)
    assert edge["level"] == lv["yc"] and edge["if_opens_above"]
    rows = _bars([("09:30", 461.57, 463.59, 451.88, 459.97, 424_152)])
    e = _e("PANW", breaks=[("yesterday's high", 459.26)], sups=[], rng=24.3, ema50=389.41, buy=None, tactics=["take-back"])
    e["supports"] = [{"name": TC.GAP_EDGE, "level": 455.27, "cite": "c", "if_opens_above": True}]
    sig = TC.read(e, TC.bars_regular(rows, SES), SES, weather="risk off")
    tb = next(x for x in sig if x["tactic"] == "take-back")
    assert tb["go"] and tb["price"] == 459.97 and tb["stop"] == 451.88 and tb["bar"] == "09:30"
    assert tb["text"] == ("PANW back above the opening gap's edge (yesterday's close) 455.27 (09:35 ET). GO at 459.97, stop 451.88 (1.8%, 0.3 of a "
                          "day's range). Weather risk off.")
    assert next(x for x in sig if x["tactic"] == "break")["off_setup"]
    rows2 = _bars([("09:30", 454.0, 458.0, 451.0, 457.0, 1000)])                  # opened UNDER yesterday's close: no gap, no gap support
    assert [x for x in TC.read(e, TC.bars_regular(rows2, SES), SES) if x["tactic"] == "take-back"] == []


def _room(rows, **kw):
    return TC.read(_e("DUOL", rng=8.0, ema50=165.0, **kw), TC.bars_regular(_bars(rows), SES), SES)


def test_a_stop_closer_than_a_quarter_of_a_range_is_held_until_a_candle_has_room():
    """PM, 23 Dec 2026: "Do you want GOs held until the stop is at least a quarter of a day's range away?" "Yes". DUOL 22 Dec: GO at 175.56, stop 175.54."""
    rows = [("09:30", 176.5, 178.2, 175.54, 176.28, 1000), ("09:35", 176.3, 177.0, 176.1, 176.9, 1000), ("09:40", 176.9, 178.0, 176.8, 177.6, 1000),
            ("09:45", 177.6, 179.0, 177.5, 178.9, 1000)]
    sig = _room(rows, breaks=[("the base top", 175.56)], buy=175.56)
    assert [(s["bar"], s["price"], s["go"], s["pushed"], s["attempt"]) for s in sig] == [("09:30", 175.56, False, False, 1), ("09:40", 177.6, True, True, 2)]
    assert sig[0]["reason"].startswith("no usable stop yet: the day's low 175.54 is only 0.00 of a day's range under 175.56") and len(sig[0]["text"]) < 200
    assert sig[1]["stop"] == 175.54 and sig[1]["stop_ranges"] >= TC.MIN_STOP_RANGES and "priced at this candle's close" in sig[1]["note"]


def test_a_stop_too_close_at_the_level_with_room_at_the_candles_close_goes_at_the_close():
    sig = _room([("09:30", 175.0, 178.5, 174.9, 178.0, 1000)], breaks=[("the base top", 175.56)], buy=175.56)
    assert [(s["price"], s["go"], s["attempt"]) for s in sig] == [(178.0, True, 1)]


def test_a_take_back_waits_for_room_too_and_starts_again_when_the_price_closes_back_under():
    rows = [("09:30", 176.0, 176.5, 175.4, 176.4, 1000), ("09:35", 176.4, 176.4, 175.3, 175.5, 1000), ("09:40", 175.5, 178.0, 175.5, 177.9, 1000)]
    sig = _room(rows, sups=[("yesterday's low", 175.56)], buy=None, tactics=["take-back"])
    assert [(s["bar"], s["price"], s["go"], s["stop"]) for s in sig] == [("09:30", 176.4, False, 175.4), ("09:40", 177.9, True, 175.3)]


def test_exactly_a_quarter_of_a_range_is_enough_and_the_other_tests_still_run():
    assert _room([("09:30", 175.0, 176.0, 173.56, 175.9, 1000)], breaks=[("the base top", 175.56)], buy=175.56)[0]["go"]
    late = _room([("09:30", 175.5, 176.0, 175.5, 175.9, 1000), ("09:35", 175.9, 186.0, 175.8, 185.0, 1000)], breaks=[("the base top", 175.56)], buy=175.56)
    assert [s["go"] for s in late] == [False, False] and late[1]["reason"].startswith("stop 175.50, 1.19 daily ranges under")


def test_ntsk_take_back_push_reads_for_the_phone():
    rows = _bars([("09:30", 34.0, 34.9, 32.87, 34.68, 1_000_000)])
    sig = TC.read(_e("NTSK", sups=[("yesterday's low", 34.62)], rng=2.47, ema50=26.5, buy=None, tactics=["take-back"]),
                  TC.bars_regular(rows, SES), SES, weather="risk off")[0]
    assert sig["text"] == "NTSK back above yesterday's low 34.62 (09:35 ET). GO at 34.68, stop 32.87 (5.2%, 0.7 of a day's range). Weather risk off."


def test_no_signal_before_the_first_finished_bar():
    rows = _bars([("09:30", 100, 101, 99, 100.5, 1000)])
    t = datetime(2026, 12, 17, 9, 33, tzinfo=ZoneInfo("America/New_York")).timestamp()
    assert TC.bars_regular(rows, SES, t) == []


def test_a_go_first_seen_long_after_its_candle_says_so_and_is_scored_from_the_price_at_that_check():
    """ZS, 22 Dec 2026: the feed corrected the day's low from above 279.37 to 279.34, and the 10:00 GO came out at 11:41."""
    import go_record as GR
    rows = [("09:30", 283.86, 285.0, 279.34, 281.14, 60_000), ("09:35", 281.0, 283.0, 280.2, 282.4, 90_000), ("09:40", 282.4, 283.3, 282.2, 282.89, 5_000)]
    e = _e("ZS", sups=[("yesterday's low", 279.37)], rng=16.5, ema50=239.0, buy=None, tactics=["take-back"])
    e["range"] = 12.0
    def sig_at(h, m):
        now = datetime(2026, 12, 17, h, m, tzinfo=ZoneInfo("America/New_York"))
        bars = TC.bars_regular(_bars(rows), SES, now.timestamp())
        return TC.mark_late(TC.read(e, bars, SES, weather="risk off")[0], bars, now), bars
    on_time, _ = sig_at(9, 46)
    assert "late_min" not in on_time and "seen" not in on_time["text"]
    sig, bars = sig_at(11, 41)
    end = datetime.fromisoformat(sig["bar_end_iso"])
    assert sig["go"] and sig["pushed"] and sig["late_min"] == (datetime(2026, 12, 17, 11, 41, tzinfo=end.tzinfo) - end).seconds // 60
    assert "late). GO was at" in sig["text"] and "Now 282.89." in sig["text"] and len(sig["text"]) < 200
    r = GR.entry_of(sig)
    assert r["entry"] == 282.89 and r["bar_end_iso"].startswith("2026-12-17T09:45") and r["late_min"] == sig["late_min"]
    assert GR.entry_of(on_time)["entry"] == on_time["price_bar"]
