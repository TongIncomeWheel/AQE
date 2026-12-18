"""PM fixes of 4 Dec (live US session): the open check is a skip filter only, never a buy signal; a live trade through a buy level is GO the moment it
happens (the close confirms, it is not a condition); the stop's distance at the CURRENT price is reported on every GO (the 8% cap is gone: FUNNEL.md row 16); rebound names need the
committee and the odds; volume is read against the 30-day average for this time of day, and a volume that cannot be read never reads as "short".
Run: python -m pytest aqev2/triggers/tests -q   (made-up quotes built from the 23:26 SGT numbers, no network)."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check  # noqa: E402
import monitor  # noqa: E402
import sources  # noqa: E402
import tier  # noqa: E402

OPEN = {"phase": "open", "session_date": "2026-12-04", "frac": 0.2, "checked_at": "Fri 04 Dec 23:26 SGT"}


def _t(i, tk, kind, role, level, src="Entry Scanner", **k):
    return {"id": i, "ticker": tk, "scope": "stock", "role": role, "kind": kind, "level": level, "valid_until": "2026-12-10", "plain": "p", "sources": [src], "texts": ["p"], **k}


def _stock(tk, rebound=False, verdict=None, adv=None, rise=None, drop=None, close=100.0):
    return {"ticker": tk, "name": tk, "ref": {"close": close, "avg30_vol": 1_000_000}, "blocked_by": [], "entry": None, "exempt": {"rebound": rebound, "advance": verdict == "ADVANCE"},
            "aic": {"verdict": verdict, "counts": {"ADVANCE": adv, "HOLD": 7 - adv, "PASS": 0}, "voters": 7} if verdict else None,
            "evidence": {"odds": {"up": rise > drop, "rise15": rise, "drop10": drop} if rise is not None else None}}


# ---------------------------------------------------------------- volume against the 30-day average
def test_avg30_is_the_mean_of_the_last_30_full_sessions():
    v = [10.0] * 70 + [100.0] * 30
    ch = {"c": [1.0] * 100, "d": ["2026-12-03"] * 100, "h": [1.0] * 100, "l": [1.0] * 100, "v": v}
    r = sources._chart_ref(ch)
    assert r["avg30_vol"] == 100.0 and r["avg30_to"] == "2026-12-03" and "avg20_vol" not in r
    assert sources._chart_ref({**ch, "v": [1.0] * 20})["avg30_vol"] is None      # fewer than 30 sessions: no average is invented


def test_pace_is_volume_so_far_against_the_30_day_average_for_this_time_of_day():
    assert check.vol_pace(360_000, 1_000_000, 0.2) == 1.8
    assert check.vol_pace(None, 1_000_000, 0.2) is None and check.vol_pace(1, None, 0.2) is None and check.vol_pace(1, 1, 0.0) is None
    assert check.pace_text({"phase": "open", "pace": 1.8, "avg30": 1e6}) == "volume 1.8× its 30-day pace for this time of day"
    assert "30-day average of 1.35M shares a day" in check.pace_text({"phase": "premarket", "avg30": 1_348_761})
    assert check.pace_text({"phase": "closed", "pace": 1.2, "avg30": 1e6}).startswith("market closed: the day's volume was 1.2× its 30-day average")
    assert check.pace_text({"phase": "open", "avg30": None}) == "volume: no 30-day average in the desk's files"


def test_a_volume_test_uses_the_30_day_average_and_an_unreadable_volume_never_reads_short():
    t = _t("a", "X", "close_above", "acts", 100.0, vol_mult=1.4, vol_ref="avg30", ref={"avg30_vol": 1_000_000, "avg20_vol": 5_000_000})
    r = check.evaluate(t, {"price": 101, "high": 101, "low": 99, "volume": 300_000, "date": "2026-12-04"}, OPEN)
    assert r["vol_ratio"] == 1.5 and r["state"] == "AWAITING_CLOSE"                  # 300k / (1M x 0.2): the 30-day average, not the 20-day
    unk = check.evaluate({**t, "ref": {}}, {"price": 101, "high": 101, "low": 99, "volume": 300_000, "date": "2026-12-04"}, OPEN)
    assert unk["state"] == "AWAITING_CLOSE" and unk["vol_unknown"] is True and unk["vol_ratio"] is None   # neither passes nor blocks
    novol = check.evaluate(t, {"price": 101, "high": 101, "low": 99, "volume": None, "date": "2026-12-04"}, OPEN)
    assert novol["state"] != "PARTIAL" and novol["vol_unknown"]


def test_volume_is_always_the_30_day_pace_even_where_the_source_said_the_day_before():
    t = _t("a", "X", "close_above", "acts", 100.0, vol_mult=1.0, vol_ref="prev", ref={"prev_vol": 1_000, "last_vol": 2_000, "avg30_vol": 4_000, "close_date": "2026-12-03"})
    live = check.evaluate(t, {"price": 101, "high": 101, "low": 99, "volume": 400, "date": "2026-12-04"}, OPEN)
    assert live["vol_ratio"] == 0.5 and live["vol_light"] and live["state"] == "AWAITING_CLOSE"   # 400 / (4,000 x 0.2); light, but the cross stands


def test_light_volume_never_holds_a_live_cross_it_is_an_amber_warning():
    """PM, 4 Dec: SN through 258.98 at 0.43x its 30-day pace (O'Neil asked 1.4x) is GO if otherwise clean; the tile warns."""
    rows = [_t("sn", "SN", "close_above", "acts", 258.98, src="AIC oneil (advance)", vol_mult=1.4, vol_ref="avg30", ref={"avg30_vol": 3_000_000}),
            _t("snw", "SN", "price_below", "wrong", 245.58, src="AIC oneil (advance)")]
    it = {"sn": check.evaluate(rows[0], {"price": 263.39, "high": 264, "low": 255, "volume": 258_000, "date": "2026-12-04"}, OPEN), "snw": {"state": "NOT_YET"}}
    assert it["sn"]["state"] == "AWAITING_CLOSE" and it["sn"]["vol_ratio"] == 0.43
    r = tier.stock_state(_stock("SN", verdict="ADVANCE", adv=4, close=255.0), rows, it, False)
    assert r["word"] == "ACT" and tier.tier_of(r) == "go" and r["vol_light"] is True
    assert r["vol_text"] == "volume light: 0.43× its 30-day pace for this time of day (the source asked 1.4×)" and r["checks"]["volume"]["warn"]
    it["sn"] = check.evaluate(rows[0], {"price": 263.39, "high": 264, "low": 255, "volume": 960_000, "date": "2026-12-04"}, OPEN)
    r = tier.stock_state(_stock("SN", verdict="ADVANCE", adv=4, close=255.0), rows, it, False)
    assert r["word"] == "ACT" and r["vol_text"] == "volume 1.6× its 30-day pace (the source asked 1.4×) ✓" and r["vol_light"] is False
    # a "volume short" reading written by an older monitor is read as through, never as READY
    old = {"sn": {"state": "PARTIAL", "price": 263.39, "vol_ratio": 0.43}, "snw": {"state": "NOT_YET"}}
    assert tier.stock_state(_stock("SN", verdict="ADVANCE", adv=4, close=255.0), rows, old, False)["word"] == "ACT"



# ---------------------------------------------------------------- the open check is a skip filter only
def _rebound_book(tk, skip, stop, extra=()):
    return [_t("g" + tk, tk, "open_gap", "acts", skip, src="Daily Scan open rebound (Retrace Building)", valid_until="2026-12-04"),
            _t("w" + tk, tk, "price_below", "wrong", stop, src="Daily Scan open rebound (Retrace Building)"), *extra]


def test_the_open_check_alone_is_never_go_and_says_so():
    rows = _rebound_book("CAKE", 109.03, 101.95)
    s = _stock("CAKE", rebound=True, verdict="HOLD", adv=2, rise=45, drop=54)
    it = {"gCAKE": check.evaluate(rows[0], {"price": 107.67, "open": 108.06, "prev_close": 106.89, "date": "2026-12-04"}, OPEN), "wCAKE": {"state": "NOT_YET"}}
    r = tier.stock_state(s, rows, it, False)
    assert r["word"] == "No buy level" and tier.tier_of(r) == "waiting"
    assert r["reason"] == "open rebound candidate: no buy level set; opened +1.1% (not skipped); now −0.4% vs today's open 108.06"
    prev = {"CAKE": {"tier": "go", "word": "ACT", "changes": []}}       # the GO the old rule gave tonight
    book = {"triggers": rows, "stocks": [s]}
    n = tier.compute_names(book, it, prev, "Fri 04 Dec 23:31 SGT", "2026-12-04T15:31:00+00:00", "2026-12-04")
    c = n["CAKE"]["changes"][-1]
    assert (c["from"], c["to"]) == ("go", "waiting") and c["reason"].startswith("the open check is not a buy signal; open rebound candidate")


def test_opening_two_percent_or_more_over_the_prior_close_skips_the_name_for_the_day():
    rows = _rebound_book("VSXY", 70.65, 60.0, extra=[_t("eVSXY", "VSXY", "price_above", "acts", 71.0)])
    it = {"gVSXY": check.evaluate(rows[0], {"price": 73.0, "open": 72.77, "prev_close": 69.24, "date": "2026-12-04"}, OPEN), "wVSXY": {"state": "NOT_YET"},
          "eVSXY": {"state": "MET", "price": 73.0}}
    r = tier.stock_state(_stock("VSXY", rebound=True), rows, it, False)
    assert r["word"] == "Skipped" and r["reason"] == "opened +5.1% over the prior close (2% or more): skipped for the day"   # even with a buy level met


def test_a_rebound_name_with_a_real_buy_level_needs_the_committee_and_the_odds():
    rows = _rebound_book("ECO", 81.59, 76.0, extra=[_t("eECO", "ECO", "price_above", "acts", 80.0)])
    it = {"gECO": check.evaluate(rows[0], {"price": 80.6, "open": 80.52, "prev_close": 79.99, "date": "2026-12-04"}, OPEN), "wECO": {"state": "NOT_YET"},
          "eECO": {"state": "MET", "price": 80.6}}
    s = _stock("ECO", rebound=True, verdict="HOLD", adv=0, rise=45, drop=54)
    r = tier.stock_state(s, rows, it, False)
    assert r["word"] == "Met, not clean" and r["reason"] == "committee on hold (0 of 7 advance); odds lean down (45% chance of +15% against 54% of -10%)"
    assert r["checks"]["committee"]["ok"] is False and r["checks"]["open"]["text"].startswith("opened +0.7% (not skipped)")
    assert tier.stock_state(s, rows, it, False, lane_gate=False)["word"] == "ACT"          # the Control switch off: the real buy level decides
    ok = _stock("ECO", rebound=True, verdict="ADVANCE", adv=4, rise=55, drop=40)
    assert tier.stock_state(ok, rows, it, False)["word"] == "ACT"


# ---------------------------------------------------------------- live breakouts and the stop at the current price
def test_a_live_trade_through_a_close_level_is_go_now_and_the_close_only_confirms():
    rows = [_t("sn", "SN", "close_above", "acts", 258.98, src="AIC oneil (advance)"), _t("snw", "SN", "price_below", "wrong", 245.58, src="AIC oneil (advance)")]
    it = {"sn": check.evaluate(rows[0], {"price": 261.65, "high": 262, "low": 255, "volume": 900_000, "date": "2026-12-04"}, OPEN), "snw": {"state": "NOT_YET"}}
    assert it["sn"]["state"] == "AWAITING_CLOSE"
    s = _stock("SN", verdict="ADVANCE", adv=4, close=255.0)
    r = tier.stock_state(s, rows, it, False)
    assert r["word"] == "ACT" and r["checks"]["level"]["text"] == "THROUGH 258.98 now: 261.65 (first seen Fri 04 Dec 23:26 SGT); the close confirms" and r["live_thru"]
    assert r["crossed_at"] == "Fri 04 Dec 23:26 SGT"
    back = {"sn": check.evaluate(rows[0], {"price": 258.2, "high": 262, "low": 255, "volume": 900_000, "date": "2026-12-04"}, OPEN, it["sn"]), "snw": {"state": "NOT_YET"}}
    rb = tier.stock_state(s, rows, back, False)
    assert rb["word"] == "Back under" and tier.tier_of(rb) == "ready" and rb["reason"] == "back under 258.98: now 258.20"
    book = {"triggers": rows, "stocks": [s]}
    n1 = tier.compute_names(book, it, {"SN": {"tier": "ready", "changes": []}}, "Fri 04 Dec 23:26 SGT", "2026-12-04T15:26:00+00:00", "2026-12-04")
    n2 = tier.compute_names(book, back, n1, "Fri 04 Dec 23:40 SGT", "2026-12-04T15:40:00+00:00", "2026-12-04")
    assert [(c["to"], c["at"]) for c in n2["SN"]["changes"]] == [("go", "Fri 04 Dec 23:26 SGT"), ("ready", "Fri 04 Dec 23:40 SGT")]
    assert n2["SN"]["changes"][-1]["reason"] == "back under 258.98: now 258.20"


def test_an_intraday_touch_that_falls_back_is_not_go():
    rows = [_t("p", "X", "price_above", "acts", 50.0), _t("w", "X", "price_below", "wrong", 48.0)]
    it = {"p": check.evaluate(rows[0], {"price": 49.8, "high": 50.4, "low": 49, "volume": 1, "date": "2026-12-04"}, OPEN), "w": {"state": "NOT_YET"}}
    assert it["p"]["state"] == "MET"                     # the touch is a fact for the session...
    assert tier.stock_state(_stock("X"), rows, it, False)["word"] == "Back under"   # ...but the name is not GO while the price is back under


def test_a_wide_stop_is_reported_with_its_distance_and_never_holds_a_go():
    rows = [_t("a", "PLSE", "price_above", "acts", 49.0), _t("w", "PLSE", "price_below", "wrong", 44.01)]
    s = _stock("PLSE")
    near_stop = [rows[0], {**rows[1], "level": 46.5}]
    go = tier.stock_state(s, near_stop, {"a": {"state": "MET", "price": 50.0}, "w": {"state": "NOT_YET"}}, False)
    assert go["word"] == "ACT" and round(go["risk"], 1) == 7.0          # (50.00 - 46.50) / 50.00
    wide = tier.stock_state(s, rows, {"a": {"state": "MET", "price": 50.41}, "w": {"state": "NOT_YET"}}, False)   # tonight's PLSE: 50.41 against a stop at 44.01
    # FUNNEL.md row 16 (PM, 18 Dec 22:56: "I never recalled 8% rule"): the distance is reported, never a gate
    assert wide["word"] == "ACT" and wide["checks"]["stop"] == {"ok": True, "text": "stop 44.01, 12.7% away"} and round(wide["risk"], 1) == 12.7


def test_a_crossed_buy_point_whose_scanner_test_is_not_met_never_reads_as_volume_short():
    t = _t("a", "AKR", "close_above", "acts", 20.18, gate="the Entry Scanner's own entry test (a close back above the undercut level (the reclaim)) is not met")
    it = {"a": check.evaluate(t, {"price": 20.43, "high": 20.5, "low": 20, "volume": 1, "date": "2026-12-04"}, OPEN)}
    r = tier.stock_state(_stock("AKR"), [t], it, False)
    assert r["word"] == "Entry test not met" and "volume" not in r["reason"] and tier.tier_of(r) == "ready"


# ---------------------------------------------------------------- the monitor carries the open and the pace for every name
def test_the_monitor_writes_the_pace_for_every_name_and_reads_the_rebound_price_each_check(tmp_path, monkeypatch):
    rows = _rebound_book("CAKE", 109.03, 101.95)
    book = {"built_at": "t", "stocks": [{**_stock("CAKE", rebound=True, verdict="HOLD", adv=2, rise=45, drop=54), "ref": {"close": 106.89, "avg30_vol": 1_300_000}}], "triggers": rows}
    ts = int(datetime(2026, 12, 4, 15, 26, tzinfo=timezone.utc).timestamp())

    def fake_get(path, tries=3):
        if path.startswith("quote?symbol=CAKE"):
            return [{"symbol": "CAKE", "price": 107.67, "dayHigh": 108.3, "dayLow": 107.1, "volume": 390_000, "open": 108.06, "previousClose": 106.89, "timestamp": ts}]
        return None

    monkeypatch.setattr(monitor, "_get", fake_get)
    monkeypatch.setattr(monitor, "load_holidays", lambda: {})
    bp, pp, op = tmp_path / "b.json", tmp_path / "p.json", tmp_path / "o.json"
    bp.write_text(json.dumps(book))
    prev = {"names": {"CAKE": {"tier": "go", "word": "ACT", "changes": []}}, "items": {"gCAKE": {"state": "MET", "decided_on": "2026-12-04", "open": 108.06, "gap_pct": 1.1}}, "log": []}
    pp.write_text(json.dumps(prev))
    st = monitor.run(bp, pp, op, False, now=datetime(2026, 12, 4, 15, 26, tzinfo=timezone.utc))
    assert st["items"]["gCAKE"]["state"] == "OPEN_OK" and st["items"]["gCAKE"]["price"] == 107.67 and st["items"]["gCAKE"]["vs_open_pct"] == -0.36
    v = st["vol"]["CAKE"]
    assert v["phase"] == "open" and v["avg30"] == 1_300_000 and v["pace"] is not None and 0 < v["frac"] < 0.3
    assert st["names"]["CAKE"]["tier"] == "waiting" and st["names"]["CAKE"]["changes"][-1]["reason"].startswith("the open check is not a buy signal")


# ---------------------------------------------------------------- undercut and rally, already through at the build, gaps
def _unr(tk, level, stop):
    return [_t("u" + tk, tk, "close_above", "acts", level, setup="Undercut and rally — Trendline", setup_family="unr", active_from="2026-12-04"),
            _t("s" + tk, tk, "price_below", "wrong", stop)]


def _q(price, low, pc, op=None):
    return {"price": price, "high": max(price, op or price), "low": low, "volume": 1, "date": "2026-12-04", "prev_close": pc, "open": op}


def test_undercut_and_rally_is_a_live_reclaim_with_four_plain_states():
    rows = _unr("ASR", 269.69, 262.0)
    s = _stock("ASR")
    ev = lambda q, prev=None: {"uASR": check.evaluate(rows[0], q, OPEN, prev), "sASR": {"state": "NOT_YET"}}   # noqa: E731
    today = ev(_q(271.5, 265.0, 270.5))                  # yesterday's close above, today's low under: reclaimed today
    assert today["uASR"]["undercut"] == "today" and today["uASR"]["state"] == "AWAITING_CLOSE"
    r = tier.stock_state(s, rows, today, False)
    assert r["word"] == "ACT" and r["checks"]["level"]["text"].startswith("reclaimed 269.69 today: the low 265.00 was under it, now 271.50 (first seen Fri 04 Dec 23:26 SGT)")
    prevc = ev(_q(271.5, 270.0, 266.19))                 # low stayed above, yesterday's close under: reclaimed from under yesterday's close
    assert tier.stock_state(s, rows, prevc, False)["checks"]["level"]["text"].startswith("reclaimed 269.69 from under yesterday's close 266.19: now 271.50")
    under = ev(_q(268.0, 265.0, 270.5), today["uASR"])
    ru = tier.stock_state(s, rows, under, False)
    assert ru["word"] == "Undercut" and tier.tier_of(ru) == "ready" and ru["reason"] == "undercut now, reclaim pending: 268.00 under 269.69"
    never = ev(_q(275.0, 271.0, 272.0))
    rn = tier.stock_state(s, rows, never, False)
    assert rn["word"] == "Never undercut" and tier.tier_of(rn) == "waiting"
    assert rn["reason"] == "never undercut: the low 271.00 stayed above 269.69 and yesterday's close 272.00 was above it: no set-up today"


def test_unr_ignores_the_scanners_snapshot_gate_and_extended_or_wide_stops_still_hold_it_back():
    rows = _unr("PHG", 29.81, 29.39)
    rows[0]["gate"] = "the Entry Scanner's own entry test (a close back above the undercut level (the reclaim)) is not met"
    it = {"uPHG": check.evaluate(rows[0], _q(30.2, 29.9, 29.72), OPEN), "sPHG": {"state": "NOT_YET"}}
    assert it["uPHG"]["state"] == "AWAITING_CLOSE" and "gated" not in it["uPHG"]
    assert tier.stock_state(_stock("PHG"), rows, it, False)["word"] == "ACT"
    far = {"uPHG": check.evaluate(rows[0], _q(31.0, 29.5, 29.72), OPEN), "sPHG": {"state": "NOT_YET"}}
    assert tier.stock_state(_stock("PHG"), rows, far, False)["reason"].startswith("already 4.0% above 29.81: extended")


def test_a_buy_point_already_closed_above_at_the_build_is_never_go_and_rearms_after_a_close_under():
    tb = {"close": 84.0, "date": "2026-12-03"}
    rows = [_t("d", "DAL", "close_above", "acts", 83.12, setup="Lines bunched (weekly)", setup_family="other", through_at_build=tb), _t("dw", "DAL", "price_below", "wrong", 81.98)]
    it = {"d": check.evaluate(rows[0], _q(83.88, 83.0, 84.0), OPEN, {"state": "MET", "met_session": "2026-12-03", "first_met_at": "the close of 2026-12-03"}), "dw": {"state": "NOT_YET"}}
    assert it["d"]["state"] == "ALREADY_THROUGH"
    r = tier.stock_state(_stock("DAL"), rows, it, False)
    assert r["word"] == "Already through" and tier.tier_of(r) == "waiting"
    assert r["reason"] == "already above its 83.12 buy point at the 3 Dec close (84.00): not a fresh breakout"
    closed = {"phase": "closed", "session_date": "2026-12-04", "frac": 1.0, "checked_at": "Sat 05 Dec 05:33 SGT"}
    c = check.evaluate(rows[0], _q(82.5, 82.0, 84.0), closed, it["d"])
    assert c["rearm_after"] == "2026-12-04" and c["state"] != "MET"                        # closed back under on 4 Dec
    nxt = check.evaluate(rows[0], {**_q(83.5, 82.4, 82.5), "date": "2026-12-07"}, {**OPEN, "session_date": "2026-12-07"}, c)
    assert nxt["state"] == "AWAITING_CLOSE"                                                 # re-armed: a new cross on 7 Dec counts
    b = json.loads((Path(__file__).resolve().parents[2] / "dist" / "triggers.json").read_text(encoding="utf-8"))
    for t in b["triggers"]:      # in the real book: no Undercut and rally level is ever marked already-through; every other buy point the close was above is
        st = next((x for x in b["stocks"] if x["ticker"] == t["ticker"]), {})
        c0 = (st.get("ref") or {}).get("close")
        if t["role"] == "acts" and t["kind"] in ("close_above", "price_above") and t.get("level") is not None and c0 is not None:
            assert bool(t.get("through_at_build")) == (c0 > t["level"] and t.get("setup_family") != "unr"), t["ticker"]


def test_an_open_above_a_breakout_level_is_a_gap_with_the_stretch_and_stop_checks():
    rows = [_t("b", "X", "close_above", "acts", 100.0, setup_family="breakout"), _t("bw", "X", "price_below", "wrong", 95.0)]
    it = {"b": check.evaluate(rows[0], _q(101.5, 100.8, 99.0, op=101.0), OPEN), "bw": {"state": "NOT_YET"}}
    assert it["b"]["gap_open"] == {"open": 101.0, "gap_pct": 2.0}
    r = tier.stock_state(_stock("X"), rows, it, False)
    assert r["word"] == "ACT" and r["checks"]["level"]["text"] == "opened above 100.00 at 101.00 (gap +2.0%); now 101.50; the close confirms"
    far = {"b": check.evaluate(rows[0], _q(104.0, 103.5, 99.0, op=103.6), OPEN), "bw": {"state": "NOT_YET"}}
    assert tier.stock_state(_stock("X"), rows, far, False)["word"] == "Met, not clean"      # 4% past the level: stretched
