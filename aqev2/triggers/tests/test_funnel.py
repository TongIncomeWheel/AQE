"""ONE FUNNEL before any GO (PM, 18 Dec 2026: "No setup, no funnel process from weather to money to triggers, stale data. All wtf. Fix it!").
Weather -> money -> a named set-up with its own stop -> committee -> the trigger, and fresh data. Intraday GO stays (PM, 18 Dec 00:18 SGT);
volume is reported, never a gate (00:19 SGT). Run: python -m pytest aqev2/triggers/tests -q   (made-up data, no network)."""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pilot"))
import armed as AR  # noqa: E402
import book as BK  # noqa: E402
import check  # noqa: E402
import stages as SG  # noqa: E402
import tier  # noqa: E402

SES = "2026-12-16"
STD_SRC = "Desk standard levels (no set-up on the chart)"
# the 16 Dec close's short-term read, cut down: Technology leads (and is moving up), Health Care is strong on the long test but fading
LEAD = {"status": "OK", "as_of": SES, "leaders_short": ["Real Estate", "Communication", "Technology"], "leaders_short_themes": ["Semis AI"],
        "rotation": {"flag": True, "text": "Money is rotating"},
        "sectors": [{"etf": "XLK", "name": "Technology", "rank_1d": 1, "rank_3d": 3, "rank_5d": 3, "rotation": "rising"},
                    {"etf": "XLV", "name": "Health Care", "rank_1d": 7, "rank_3d": 5, "rank_5d": 7, "rotation": "fading"},
                    {"etf": "XLI", "name": "Industrials", "rank_1d": 4, "rank_3d": 8, "rank_5d": 8, "rotation": None}]}
MT = SG.money_table(LEAD, ["XLV", "XLI"])
SECTOR_OF = {"TECH": {"etf": "XLK"}, "HLTH": {"etf": "XLV"}, "INDU": {"etf": "XLI"}}
RISK_ON = SG.weather_read(10, 16, "RISK ON")
RISK_OFF = SG.weather_read(6, 16, "RISK OFF")


def _t(tk, role, kind, level, src, **kw):
    t = {"ticker": tk, "scope": "stock", "role": role, "kind": kind, "level": level, "sources": [src], "texts": [f"{src}: {level}"], "valid_until": "2026-12-30", **kw}
    t["id"] = check.trigger_id({**t, "plain": t["texts"][0]})
    return t


def _stock(tk, aic=None, ref_date=SES, scan=None):
    return {"ticker": tk, "ref": {"close": 100.0, "close_date": ref_date}, "aic": aic, "scan": scan, "blocked_by": [],
            "gate": {"group": True, "theme": False, "rs": True}, "exempt": {"advance": False, "rebound": False}}


def _es(tk, buy=100.0, stop=95.0):
    return [_t(tk, "acts", "close_above", buy, "Entry Scanner", setup="Tight coil"), _t(tk, "wrong", "price_below", stop, "Entry Scanner")]


def _std(tk):
    return [_t(tk, "acts", "close_above", 100.0, STD_SRC), _t(tk, "acts", "price_below", 96.0, STD_SRC), _t(tk, "wrong", "close_below", 93.0, STD_SRC)]


def _funnel(s, trs, wx=RISK_ON):
    s["funnel"] = SG.funnel_for(s, trs, SES, wx, MT, SECTOR_OF, {})
    return s


def _live(sectors=None, wx=RISK_ON):
    return SG.gate_ctx(wx, sectors or {}, "Thu 17 Dec 23:10 SGT", True, MT)


def _cross(trs, px=100.6, vol_ratio=None):
    """Every buy level through now (live), every wrong-if level untouched."""
    items = {}
    for t in trs:
        if t["role"] == "acts":
            items[t["id"]] = {"state": "AWAITING_CLOSE" if t["kind"] == "close_above" else "MET", "price": px, "first_thru_at": "Thu 17 Dec 22:47 SGT",
                              **({"undercut": "today", "low": t["level"] - 0.5} if t["kind"] == "price_below" else {}), **({"vol_ratio": vol_ratio} if vol_ratio else {})}
        else:
            items[t["id"]] = {"state": "NOT_YET", "price": px}
    return items


VOL = {"phase": "open", "avg30": 1_000_000, "pace": 0.6, "volume": 200_000}


def _state(s, trs, items, gate, vol=VOL, call="NEUTRAL"):
    return tier.stock_state(s, trs, items, False, True, vol, call=call, gate=gate)


# ------------------------------------------------------------------ 1. no set-up, no GO
def test_a_name_with_only_standard_levels_never_goes():
    trs = _std("TECH")
    s = _funnel(_stock("TECH"), trs)
    assert s["funnel"]["armed"] is False and s["funnel"]["failed"] == "setup"
    r = _state(s, trs, _cross(trs), _live())
    assert r["cls"] != "green" and r["word"] == "Watch" and tier.tier_of(r) == "ready"
    assert "only the desk's standard levels" in r["reason"] and "never a GO" in r["reason"]
    # the armed copy (three numbers in the book) is rebuilt with the same funnel
    C = {"session": SES, "names": {"TECH": {"stock": {"ticker": "TECH", "ref": {"close_date": SES}}, "std": [[t["id"], t["level"]] for t in trs]}},
         "std_meta": {"source": STD_SRC, "session": SES, "valid_until": "2026-12-30", "active_from": "2026-12-17", "roles": ["acts", "acts", "wrong"],
                      "kinds": ["close_above", "price_below", "close_below"], "texts": ["{x}", "{x}", "{x}"]}}
    f = AR.cand_entry(C, "TECH")["stock"]["funnel"]
    assert f["armed"] is False and f["failed"] == "setup" and SG.why_of(f) == SG.STD_LINE


def test_a_committee_voice_level_alone_is_not_a_set_up_and_a_cross_of_it_is_watch():
    trs = [_t("TECH", "acts", "close_above", 100.0, "AIC oneil (hold)"), _t("TECH", "wrong", "close_below", 95.0, "AIC oneil (hold)")]
    s = _funnel(_stock("TECH", aic={"verdict": "HOLD", "counts": {"HOLD": 5, "ADVANCE": 2}, "voters": 7}), trs)
    r = _state(s, trs, _cross(trs), _live())
    assert r["word"] == "Watch" and "no module gives it a buy point with its own stop" in r["reason"]


def test_a_named_set_up_crossing_in_a_leading_group_is_go_with_five_plain_lines_and_volume_only_reported():
    trs = _es("TECH") + _std("TECH")
    s = _funnel(_stock("TECH", aic={"verdict": "HOLD", "counts": {"HOLD": 4, "ADVANCE": 3}, "voters": 7}), trs)
    assert s["funnel"]["armed"] is True
    r = _state(s, trs, _cross(trs, px=100.6), _live({"XLK": {"rank": 1, "of": 11, "text": "1st of 11 sector funds today (+1.9%)", "leading_now": True, "lagging": False}}))
    assert r["cls"] == "green" and tier.tier_of(r) == "go"
    assert r["lvl"] == 100.0 and r["stop"] == 95.0                  # the set-up's own buy point and its own stop (not the standard 50-day)
    lines = r["funnel"]
    assert [x.split(":")[0] for x in lines] == ["Weather", "Money", "Set-up", "Committee", "Trigger"]
    assert lines[2] == "Set-up: Entry Scanner tight coil, buy 100.00, stop 95.00"
    assert lines[3] == "Committee: HOLD (hold 4, advance 3)"
    assert "1st of 11 sector funds today" in lines[1]
    assert "volume 0.6× its 30-day pace for this time of day" in lines[4]   # light volume: reported, never a hold (PM, 18 Dec 00:19 SGT)
    assert "stop 95.00, 5.6% away" in lines[4]
    assert r["setup"] == "Entry Scanner tight coil"


def test_a_standard_level_cross_on_a_set_up_name_is_not_its_go():
    trs = _es("TECH", buy=104.0, stop=97.0) + _std("TECH")     # the 20-day high (100) crosses; the set-up's own buy point (104) does not
    s = _funnel(_stock("TECH"), trs)
    items = _cross(trs, px=100.6)
    items[trs[0]["id"]] = {"state": "NEAR", "price": 100.6, "dist_pct": 3.3}
    r = _state(s, trs, items, _live())
    assert r["word"] == "Watch" and "not one of its set-ups' buy points" in r["reason"]


# ------------------------------------------------------------------ 2. money: the fading sector stays WATCH
def test_a_name_in_a_fading_sector_fails_the_money_stage_at_the_close_and_reads_testing_on_a_cross():
    trs = _es("HLTH")
    s = _funnel(_stock("HLTH"), trs)
    f = s["funnel"]
    assert f["armed"] is False and f["failed"] == "money" and f["long_ok"] is False
    assert SG.why_of(f) == "Money: Health Care 7th of 11 on the day, 7th over 5 days: strong on the long test, but fading while the money rotates"
    lag = {"XLV": {"rank": 10, "of": 11, "text": "10th of 11 sector funds today (-1.4%)", "leading_now": False, "lagging": True,
                   "fail": "Health Care is 10th of 11 sector funds today, 2.0 points behind the S&P"}}
    r = _state(s, trs, _cross(trs), _live(lag))
    assert r["cls"] != "green" and r["word"] == "Testing" and tier.tier_of(r) == "ready"
    assert "fading while the money rotates" in r["reason"] and "lagging today" in r["reason"]


def test_money_stage_rules():
    assert SG.money_for("XLK", [], MT, True)["ok"] is True                     # leading short-term: passes even in a risk-off market
    assert SG.money_for("XLI", [], MT, False)["ok"] is True                    # strong on the long test, not fading, risk-on
    assert SG.money_for("XLI", [], MT, True)["ok"] is True                     # ... and in a risk-off market too (PM ruled 19 Dec: the Weather never blocks)
    assert SG.money_for("XLV", [], MT, False)["ok"] is False                   # strong but fading while the money rotates
    assert SG.money_for("XLV", ["Semis AI"], MT, True)["ok"] is True           # a leading theme counts
    miss = SG.money_table(None, ["XLV"])
    m = SG.money_for("XLK", [], miss, False)
    assert miss["status"] == "MISSING" and m["ok"] is False and "no GO on a guess" in m["line"]


def test_a_sector_leading_today_opens_the_money_stage_live_and_lagging_today_closes_it():
    trs = _es("HLTH")
    s = _funnel(_stock("HLTH"), trs, wx=RISK_OFF)              # Health Care at the close: strong on the long test but fading: fails
    assert s["funnel"]["failed"] == "money"
    now = {"XLV": {"rank": 2, "of": 11, "text": "2nd of 11 sector funds today (+1.1%)", "leading_now": True, "lagging": False}}
    assert _state(s, trs, _cross(trs), _live(now, wx=RISK_OFF))["cls"] == "green"
    trs = _es("INDU")
    assert _funnel(_stock("INDU"), trs, wx=RISK_OFF)["funnel"]["failed"] is None   # risk-off holds nothing (PM ruled 19 Dec)
    s2 = _funnel(_stock("INDU"), trs, wx=RISK_ON)
    lag = {"XLI": {"rank": 11, "of": 11, "leading_now": False, "lagging": True, "fail": "Industrials is 11th of 11 sector funds today"}}
    assert _state(s2, trs, _cross(trs), _live(lag))["word"] == "Testing"


def test_the_pilot_list_holds_back_a_strong_sector_that_is_fading():
    import watch as WL   # noqa: F401  (the pilot list reads the same money stage; its rule names it)
    assert "fading" in WL.__doc__ and "short-term read" in WL.__doc__
    held = {e: SG.money_for(e, [], MT, True) for e in ("XLV", "XLK")}
    assert held["XLV"]["ok"] is False and held["XLK"]["ok"] is True


# ------------------------------------------------------------------ 3. the trigger: chase line and stop limit; the committee; data
def test_past_the_do_not_chase_line_reads_testing_and_a_wide_stop_is_reported_not_held():
    trs = _es("TECH") + [_t("TECH", "block", "price_above", 100.4, "Entry Scanner")]
    s = _funnel(_stock("TECH"), trs)
    items = _cross(trs)
    items[trs[2]["id"]] = {"state": "MET", "price": 100.6}
    r = _state(s, trs, items, _live())
    assert r["word"] == "Testing" and "do-not-chase" in r["reason"]
    wide = _es("TECH", buy=100.0, stop=90.0)
    s = _funnel(_stock("TECH"), wide)
    r = _state(s, wide, _cross(wide), _live())   # FUNNEL.md row 16: a stop 10% away is reported, never a gate
    assert r["word"] == "ACT" and r["checks"]["stop"]["ok"] is True and "cap" not in r["checks"]["stop"]["text"]
    assert "stop 90.00, " in r["checks"]["stop"]["text"] and "% away" in r["checks"]["stop"]["text"]
    assert r["funnel_read"]["stopped_at"] is None and r["funnel_read"]["line"].startswith("GO: every stage passes.")


def test_a_committee_skip_majority_is_watch():
    trs = _es("TECH")
    s = _funnel(_stock("TECH", aic={"verdict": "SKIP", "counts": {"SKIP": 4, "HOLD": 3}, "voters": 7}), trs)
    assert s["funnel"]["failed"] == "committee"
    r = _state(s, trs, _cross(trs), _live())
    assert r["word"] == "Watch" and "4 of 7 voices skip it, a majority" in r["reason"]


def test_daily_scan_watch_plans_need_odds_that_do_not_lean_down_and_a_stop_must_sit_under_the_buy_point():
    ds = [_t("TECH", "acts", "close_above", 100.0, "Daily Scan Watch #12"), _t("TECH", "wrong", "price_below", 95.0, "Daily Scan Watch #12")]
    against = _funnel(_stock("TECH", scan={"rise15": 31, "drop10": 44, "setup": "Momentum high Building"}), ds)["funnel"]
    assert against["failed"] == "setup" and "31% for +15% against 44% for -10%" in SG.why_of(against)
    up = _funnel(_stock("TECH", scan={"rise15": 46, "drop10": 30, "setup": "Momentum high Building"}), ds)["funnel"]
    assert up["armed"] is True and next(iter(up["setups"].values()))["name"] == "Daily Scan Watch (momentum high building)"
    bad = _funnel(_stock("TECH"), _es("TECH", buy=24.31, stop=24.63))["funnel"]     # TNGX on 16 Dec: a stop above its buy point is no set-up
    assert bad["failed"] == "setup" and "not under it" in SG.why_of(bad)


def test_a_stale_reference_is_not_armed_and_is_listed_with_its_date():
    trs = _es("TECH")
    s = _funnel(_stock("TECH", ref_date="2026-12-11"), trs)
    f = s["funnel"]
    assert f["armed"] is False and f["failed"] == "data" and SG.why_of(f) == "Data: its last close on file is 11 Dec, not the 16 Dec session: stale, not armed"
    r = _state(s, trs, _cross(trs), _live())
    assert r["word"] == "Watch" and r["reason"].startswith("Data:")


def test_the_arm_report_counts_armed_watch_only_and_stale_names(tmp_path, monkeypatch):
    import watch as WL
    good, std, old = _funnel(_stock("TECH"), _es("TECH")), _stock("HLTH"), _funnel(_stock("OLD", ref_date="2026-12-11"), _es("OLD"))
    C = {"session": SES, "names": {"TECH": {"stock": good, "triggers": _es("TECH")}, "OLD": {"stock": old, "triggers": _es("OLD")},
                                   "HLTH": {"stock": {"ticker": "HLTH", "ref": {"close_date": SES}}, "std": [[t["id"], t["level"]] for t in _std("HLTH")]}},
         "std_meta": {"source": STD_SRC, "session": SES, "valid_until": "2026-12-30", "active_from": "2026-12-17", "roles": ["acts", "acts", "wrong"],
                      "kinds": ["close_above", "price_below", "close_below"], "texts": ["{x}", "{x}", "{x}"]}, "none": {}, "none_reasons": []}
    files = {"triggers.json": {"session": SES, "candidates": C}, "shortlist.json": {"items": []},
             "pilot_watch.json": {"items": [{"t": "TECH", "src": "Pilot: x"}, {"t": "HLTH", "src": "Pilot: x"}, {"t": "OLD", "src": "Pilot: x"}]}}
    monkeypatch.setattr(WL, "_load", lambda name: files.get(name))
    a = WL.arm(str(tmp_path / "armed.json"))
    assert a["counts"]["names"] == 3 and a["counts"]["able_to_go"] == 1 and a["funnel"]["able_to_go"] == ["TECH"]
    assert a["counts"]["stale"] == 1 and a["funnel"]["stale"] == {"OLD": "2026-12-11"}
    assert a["funnel"]["watch_only"]["HLTH"] == SG.STD_LINE
    assert json.loads((tmp_path / "armed.json").read_text())["counts"]["levels_able_to_go"] == 2


def test_the_book_takes_every_reference_from_the_price_file_at_the_session_close(tmp_path):
    days = pd.bdate_range("2026-10-01", SES)
    rows = [{"date": d, "ticker": tk, "open": 10.0, "high": 10.5, "low": 9.5, "close": 10.0 + i * 0.01, "volume": 1000 + i}
            for tk in ("OLD", "NEW") for i, d in enumerate(days)]
    pq = tmp_path / "panel.parquet"
    pd.DataFrame(rows).to_parquet(pq)
    charts = {"OLD": {"d": ["2026-12-10", "2026-12-11"], "c": [1.0, 2.0], "h": [1, 2], "l": [1, 2], "v": [1, 2]},          # TrendScan's weekly chart file
              "NEW": {"d": ["2026-12-15", SES], "c": [3.0, 4.0], "h": [3, 4], "l": [3, 4], "v": [3, 4]}}
    pc = BK.refresh_charts(charts, ["OLD", "NEW", "NONE"], SES, pq)
    assert set(pc) == {"OLD"} and charts["OLD"]["d"][-1] == SES and charts["NEW"]["c"][-1] == 4.0   # a module chart already at the session is kept
    ref = BK._chart_ref(charts["OLD"])
    assert ref["close_date"] == SES and ref["avg30_vol"] is not None


def test_the_arm_always_carries_the_committee_advance_names_of_the_books_own_session(tmp_path, monkeypatch):
    """PM, 21 Dec 2026: "Bring in committees advance picks". On 21 Dec GKOS and GD advanced and neither was armed: the arm took only the
    shortlist and the pilot list. An ADVANCE from a run on another session is never armed, and the arm says so."""
    import watch as WL
    C = {"session": SES, "names": {"TECH": {"stock": _funnel(_stock("TECH"), _es("TECH")), "triggers": _es("TECH")},
                                   "ADV": {"stock": _funnel(_stock("ADV"), _es("ADV")), "triggers": _es("ADV")}}, "none": {}, "none_reasons": []}
    files = {"triggers.json": {"session": SES, "candidates": C}, "shortlist.json": {"items": []},
             "pilot_watch.json": {"items": [{"t": "TECH", "src": "Pilot: x"}]},
             "aic.json": {"session": SES, "names": [{"ticker": "ADV", "verdict": "ADVANCE"}, {"ticker": "TECH", "verdict": "HOLD"}, {"ticker": "GONE", "verdict": "ADVANCE"}]}}
    monkeypatch.setattr(WL, "_load", lambda name: files.get(name))
    a = WL.arm(str(tmp_path / "armed.json"))
    assert "ADV" in a["names"] and a["names"]["ADV"]["from"] == "AIC advance" and a["tickers"] == ["TECH", "ADV", "GONE"]
    assert a["committee"] == {"status": "OK", "reason": None, "session": SES, "advance": ["ADV", "GONE"], "armed": ["ADV"], "no_level": ["GONE"]}
    files["aic.json"]["session"] = "2026-12-11"
    b = WL.arm(str(tmp_path / "armed.json"))
    assert "ADV" not in b["names"] and b["committee"]["status"] == "MISSING" and "2026-12-11" in b["committee"]["reason"] and b["committee"]["advance"] == []
