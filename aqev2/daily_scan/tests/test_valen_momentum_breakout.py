"""Valen's Momentum Breakout as written (setups.grade_momentum_breakout), his four-condition parabolic warning, and the
night-before Execution List (execution_list.py)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parents[2]))
import execution_list as EL  # noqa: E402
import setups as SU  # noqa: E402

PANEL = HERE.parents[2] / "data" / "panel_daily.parquet"


def frame(o, h, l_, c, v):
    n = len(c)
    return pd.DataFrame({"date": pd.bdate_range("2025-01-01", periods=n), "open": o, "high": h, "low": l_, "close": c, "volume": v})


def base_chart(base_vol=0.6e6, base_lows=None):
    """Slow riser, a 45% pole over 35 sessions on volume, then an 8-session base: highs easing, lows and closes rising,
    narrow quiet days, the last day down (MB 56-67)."""
    c = list(40 * np.cumprod(np.full(200, 1.001)))
    o, h, l_, v = [x * 0.999 for x in c], [x * 1.02 for x in c], [x * 0.98 for x in c], [1e6] * 200
    for _ in range(35):
        p = c[-1]
        o.append(p * 1.001); c.append(p * 1.011); h.append(p * 1.045); l_.append(p * 0.975); v.append(1.5e6)
    top = max(h)
    hs = [top * x for x in (0.995, 0.993, 0.991, 0.988, 0.985, 0.982, 0.979, 0.971)]
    ls = base_lows or [top * x for x in (0.950, 0.952, 0.954, 0.956, 0.958, 0.960, 0.962, 0.964)]
    cs = [top * x for x in (0.962, 0.964, 0.966, 0.968, 0.970, 0.972, 0.975, 0.974)]
    for a, b_, cc in zip(hs, ls, cs):
        o.append((a + b_) / 2); h.append(a); l_.append(b_); c.append(cc); v.append(base_vol)
    return frame(o, h, l_, c, v)


def test_ready_base_reads_his_checklist_with_the_line_as_trigger():
    g = SU.grade_momentum_breakout(SU.Bars(base_chart()))
    assert g is not None and g["setup"] == "Momentum breakout"
    assert g["status"] == "READY", g["fails"]
    assert g["pole_pct"] >= SU.MB_POLE_MIN_PCT
    assert g["pivot"] < g["top_of_base"]                 # the line across falling base highs sits under the top (PB 478)
    assert g["lod_floor"] == pytest.approx(g["pivot"] - g["atr"], abs=0.02)
    rules = " ".join(x["rule"] for x in g["checks"])
    for cite in ("MB 56", "MB 60", "MB 61", "MB 63", "MB 64", "MB 67", "PB 979"):
        assert cite in rules


def test_no_pole_no_setup():
    df = base_chart()
    flat = frame(*(np.full(len(df), 50.0) for _ in range(4)), np.full(len(df), 1e6))
    assert SU.grade_momentum_breakout(SU.Bars(flat)) is None


def test_loud_volume_in_the_base_fails_dry_up():
    g = SU.grade_momentum_breakout(SU.Bars(base_chart(base_vol=3e6)))
    assert g["status"] == "WATCH"
    assert any("Volume drying up" in f for f in g["fails"])


def test_lower_lows_fail_higher_lows():
    df = base_chart()
    top = float(df["high"].max())
    lows = [top * x for x in (0.950, 0.952, 0.954, 0.956, 0.958, 0.960, 0.962, 0.959)]
    g = SU.grade_momentum_breakout(SU.Bars(base_chart(base_lows=lows)))
    assert any("Higher lows" in f for f in g["fails"])


def test_trigger_day_grades_with_low_of_day_stop():
    df = base_chart()
    g0 = SU.grade_momentum_breakout(SU.Bars(df))
    line, last = g0["pivot"], df.iloc[-1]
    day = {"date": df["date"].iloc[-1] + pd.offsets.BDay(1), "open": line * 0.995, "high": line * 1.06,
           "low": line * 0.99, "close": line * 1.055, "volume": 3e6}
    g = SU.grade_momentum_breakout(SU.Bars(pd.concat([df, pd.DataFrame([day])], ignore_index=True)))
    assert g["status"] == "TRIGGERED", g["fails"]
    assert g["stop"] == pytest.approx(line * 0.99 - 0.01, abs=0.01)
    assert any(x["rule"].startswith("Trigger day: Volume above the day before") for x in g["checks"])
    assert last["close"] < line * 1.06


def test_trendline_is_flat_when_highs_do_not_fall():
    h = np.array([10.0, 9.5, 10.0, 9.8])
    assert SU.mb_trendline(h, 0, 3) == (0.0, 10.0)
    slope, nxt = SU.mb_trendline(np.array([10.0, 9.8, 9.7]), 0, 2)
    assert slope == pytest.approx(-0.15) and nxt == pytest.approx(9.55)


def parabolic_chart(crack: bool):
    c = [20.0 + 0.01 * i for i in range(80)]
    for _ in range(18):
        c.append(c[-1] * 1.045)          # a vertical run, the last 18 sessions all up
    h = [x * 1.01 for x in c]
    l_ = [x * 0.99 for x in c]
    o = [x * 0.995 for x in c]
    v = [1e6] * len(c)
    if crack:                            # a big red bar: opens high, closes under the prior close, range over a daily range
        p = c[-1]
        o.append(p * 1.005); h.append(p * 1.008); l_.append(p * 0.90); c.append(p * 0.92); v.append(3e6)
    return frame(o, h, l_, c, v)


def test_parabolic_needs_all_four_of_his_conditions():
    assert SU.warn_parabolic(SU.Bars(parabolic_chart(crack=False))) is None      # run, streak, stretch, but no crack
    w = SU.warn_parabolic(SU.Bars(parabolic_chart(crack=True)))
    assert w is not None and w["status"] == SU.CRACKED
    assert all(x["result"] == SU.PASS for x in w["checks"])
    assert all("v1 proposal line 98" in x["rule"] for x in w["checks"])


def test_execution_list_and_premarket_confirm():
    rows = [{"ticker": "AAA", "name": "A", "sector": "Tech", "close": 99.0, "dollar_vol_m": 1500.0, "no_buy": [], "warnings": [],
             "layers": {"groups": {"ok": True}, "leader": {"ok": True}},
             "momentum_breakout": {"status": "READY", "pivot": 100.0, "atr": 3.0, "swing_stop": 95.0, "lod_floor": 97.0,
                                   "top_of_base": 104.0, "base_sessions": 8, "pole_pct": 45.0, "checks": []}},
            {"ticker": "BBB", "close": 10.0, "momentum_breakout": {"status": "WATCH"}},
            {"ticker": "CCC", "close": 49.0, "dollar_vol_m": 60.0, "no_buy": ["earnings in 2 sessions"], "warnings": [],
             "layers": {"groups": {"ok": False}, "leader": {"ok": True}},
             "momentum_breakout": {"status": "READY", "pivot": 50.0, "atr": 2.0, "swing_stop": 47.0, "lod_floor": 48.0, "checks": []}},
            {"ticker": "DDD", "close": 80.0, "dollar_vol_m": 5000.0, "no_buy": [], "warnings": [],          # a long base, far under its line
             "layers": {"groups": {"ok": True}, "leader": {"ok": True}},
             "momentum_breakout": {"status": "READY", "pivot": 100.0, "atr": 3.0, "swing_stop": 75.0, "lod_floor": 97.0, "checks": []}}]
    ex = EL.build(rows, "2026-12-17")
    assert [x["ticker"] for x in ex["names"]] == ["AAA", "CCC", "DDD"] and ex["clean"] == 2 and ex["armed"] is False
    # phase 4: "more than 2 ranges under its line" is the desk's default, not his: a flag, never a reason it is not clean
    assert ex["names"][2]["clean"] and "desk default, not his" in ex["names"][2]["flags"][0]
    assert ex["far_from_line"] == ["DDD"] and ex["names"][-1]["line_ranges_above_close"] == pytest.approx(6.67, abs=0.01)
    a = ex["names"][0]
    assert a["trigger"] == 100.0 and a["skip_floor"] == 97.0 and a["swing_stop_ranges"] == pytest.approx(1.67, abs=0.01)
    assert a["past_buy_limit"] == 105.0 and a["over_1bn"] is True
    q = EL.premarket_confirm(ex, {"AAA": 101.0, "CCC": None})
    assert q[0]["state"] == "confirmed" and q[-1]["state"] == "not read" and "check by hand" in q[-1]["line"]
    assert EL.premarket_confirm(ex, {"AAA": 106.0, "CCC": 49.0})[0]["state"] == "not yet"   # CCC: under its line, above its floor
    assert any(x["state"] == "gapped past 5%" for x in EL.premarket_confirm(ex, {"AAA": 106.0, "CCC": 49.0}))
    assert any(x["state"] == "under the skip floor" for x in EL.premarket_confirm(ex, {"AAA": 96.0}))
    assert [x["clean"] for x in ex["names"]] == [True, False, True] and "earnings in 2 sessions" in ex["names"][1]["why_not_clean"]
    # the status file's block (19 Dec) and the premarket bar from FMP's extended-hours 5-minute rows
    bar = EL.premarket_bar([{"date": "2026-12-18 09:25:00", "close": 101.5}, {"date": "2026-12-18 09:30:00", "close": 103.0},
                            {"date": "2026-12-18 07:55:00", "close": 99.0}], "2026-12-18")
    assert bar == {"at": "2026-12-18T09:30-05:00", "price": 101.5}
    blk = EL.status_block(ex, "2026-12-18", {"AAA": bar, "CCC": None, "DDD": None})
    assert blk["status"] == "PARTIAL" and blk["names"][0]["premarket"]["state"] == "confirmed" and blk["names"][0]["line"] == 100.0
    assert set(blk["names"][0]) >= {"ticker", "line", "top", "stop", "skip_floor", "ranges_under_line", "clean", "why_not_clean", "premarket"}
    assert EL.status_block(None, "2026-12-18")["status"] == "MISSING"
    # ONE FUNNEL (phase 4): given the trigger book's reads, clean is the book's funnel, the read the signals use
    rd = {"AAA": {"ok": False, "why": ["Money: not leading"], "preview": []}, "CCC": {"ok": True, "why": [], "preview": []}}
    blk = EL.status_block(ex, "2026-12-18", None, reads=rd)
    assert [(n["ticker"], n["clean"]) for n in blk["names"]] == [("AAA", False), ("CCC", True), ("DDD", False)]
    assert blk["names"][2]["why_not_clean"] == ["not in the trigger book, so its funnel was not read"] and blk["headline"].startswith("1 of the 3")


def test_ready_but_for_the_night_stretch_is_on_the_list_labelled_and_the_weather_never_blocks():
    """BB 17 Dec: every check of his Momentum Breakout checklist passed but "Not stretched" (4.05 ranges on the 50-day at the close): on the
    list, labelled (desk reading of PB 986, PM to confirm), its stretch a preview. The market reading risk off is never a reason (PM 19 Dec)."""
    mb = {"status": "WATCH", "pivot": 11.79, "atr": 0.6, "swing_stop": 10.9, "lod_floor": 11.19, "top_of_base": 12.4,
          "checks": [{"rule": "Not stretched: under 4 daily ranges above the 50-day [PB 979]", "value": 4.05, "result": "FAIL"},
                     {"rule": "Pole linear", "value": 0.9, "result": "INFO"}]}
    rows = [{"ticker": "BB", "close": 11.48, "dollar_vol_m": 140.0, "warnings": [], "layers": {"groups": {"ok": True}, "leader": {"ok": True}},
             "no_buy": ["4.1 daily ranges stretched above its 50-day (limit 4; at the close, a preview)", "the market reads risk off"],
             "momentum_breakout": mb},
            {"ticker": "VOL", "close": 10.0, "no_buy": [], "layers": {}, "momentum_breakout": {**mb, "checks": mb["checks"] + [
                {"rule": "Volume drying up in the base [MB 61]", "value": None, "result": "FAIL"}]}}]
    ex = EL.build(rows, "2026-12-17")
    assert [x["ticker"] for x in ex["names"]] == ["BB"] and ex["names"][0]["listed_as"].startswith("READY but for the stretch at the close")
    assert ex["names"][0]["clean"] and ex["names"][0]["preview"] and ex["names"][0]["no_buy"] == [ex["names"][0]["preview"][0]]


def test_momentum_breakout_is_a_best_setup_so_in_the_trigger_book():
    import entry_scanner as ES  # noqa: PLC0415
    assert ES.MB_IN_BEST is True   # 19 Dec: wired into the trigger book's set-up stage (the conductor, for the PM's merge decision)
    assert ES.family("Momentum breakout") == "Momentum breakout"
    assert ES.STOP_LIMITS["Momentum breakout"] == SU.MB_STOP_MAX_ATR == 1.0


@pytest.mark.skipif(not PANEL.exists(), reason="AQEv2 price file not present (gitignored)")
def test_real_file_three_names_on_17_dec():
    p = pd.read_parquet(PANEL)
    p["date"] = pd.to_datetime(p["date"])
    if p["date"].max() < pd.Timestamp("2026-12-17"):
        pytest.skip("price file older than 17 Dec 2026")
    read = {}
    for tk in ("BB", "PANW", "NTSK"):
        df = p[(p["ticker"] == tk) & (p["date"] <= "2026-12-17")].sort_values("date").tail(400)
        read[tk] = SU.grade_momentum_breakout(SU.Bars(df))
    assert read["BB"]["status"] == "WATCH"                    # inside its five-month base from 13.59, stretched on 17 Dec
    assert read["BB"]["top_of_base"] == pytest.approx(13.59) and read["BB"]["base_sessions"] > 100
    assert read["PANW"]["status"] == "READY" and read["PANW"]["pivot"] == pytest.approx(464.84)
    assert read["NTSK"]["status"] == "WATCH"


@pytest.mark.skipif(not PANEL.exists(), reason="AQEv2 price file not present (gitignored)")
def test_real_file_bb_long_base_is_seen():
    """PM 18 Dec: BB had a long base (13 Jul to 27 Nov) and a two-week flag on top of it. The grader must see both,
    and never read "no base" on 15-17 Dec."""
    p = pd.read_parquet(PANEL, filters=[("ticker", "==", "BB")])
    p["date"] = pd.to_datetime(p["date"])
    if p["date"].max() < pd.Timestamp("2026-12-17"):
        pytest.skip("price file older than 17 Dec 2026")
    p = p.sort_values("date")
    g = {d: SU.grade_momentum_breakout(SU.Bars(p[p["date"] <= d])) for d in ("2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17")}
    assert all(x is not None for x in g.values())
    f = g["2026-12-14"]
    assert f["status"] == "READY" and f["pivot"] == pytest.approx(10.98) and f["top_of_base"] == pytest.approx(11.47)
    assert f["outer_bases"][0]["top_high"] == pytest.approx(13.59) and f["outer_bases"][0]["sessions"] > 100


def long_base_chart(flag: bool):
    """A 3x pole, then an 80-session base well under the top (flat lows, capped highs, falling volume). With flag=True:
    a 35% run off the base low to a new top still under the old one, then an 8-session flag."""
    c = list(10 * np.cumprod(np.full(200, 1.001)))
    o, h, l_, v = [x * 0.999 for x in c], [x * 1.02 for x in c], [x * 0.98 for x in c], [1e6] * 200
    for _ in range(40):
        p = c[-1]
        o.append(p * 1.001); c.append(p * 1.03); h.append(p * 1.045); l_.append(p * 0.995); v.append(2e6)
    top = max(h)
    for i in range(80):
        w = 0.80 + 0.04 * np.sin(i / 4)
        o.append(top * w); h.append(top * (w + 0.03)); l_.append(top * (w - 0.04)); c.append(top * (w + 0.01)); v.append(0.7e6)
    if flag:
        p = top * 0.77
        for _ in range(10):
            o.append(p); p *= 1.025; c.append(p); h.append(p * 1.01); l_.append(c[-2] * 0.995); v.append(1.5e6)
        ft = max(h[-10:])
        for x, y, z in zip((0.995, 0.993, 0.991, 0.988, 0.985, 0.982, 0.979, 0.971), (0.950, 0.952, 0.954, 0.956, 0.958, 0.960, 0.962, 0.964),
                           (0.962, 0.964, 0.966, 0.968, 0.970, 0.972, 0.975, 0.974)):
            o.append(ft * (x + y) / 2); h.append(ft * x); l_.append(ft * y); c.append(ft * z); v.append(0.5e6)
    return frame(o, h, l_, c, v), top


def test_long_base_is_read_not_blinded():
    df, top = long_base_chart(flag=False)
    g = SU.grade_momentum_breakout(SU.Bars(df))
    assert g is not None and g["top_of_base"] == pytest.approx(top, abs=0.01) and g["base_sessions"] == 80
    assert any(x["rule"].startswith("Base: length") and x["value"].startswith("80 sessions") for x in g["checks"])


def test_flag_on_top_of_a_long_base_names_both():
    df, top = long_base_chart(flag=True)
    g = SU.grade_momentum_breakout(SU.Bars(df))
    assert g is not None and g["top_of_base"] < top and g["base_sessions"] == 8
    assert g["outer_bases"] and g["outer_bases"][0]["top_high"] == pytest.approx(top, abs=0.01)
    base = next(x for x in g["checks"] if x["rule"].startswith("Base: length"))
    assert "on top of a 98-session base" in base["value"]
