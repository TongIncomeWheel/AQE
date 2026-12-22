"""The Leadership pass (daily_scan/leadership.py, PM 17 Dec 2026): the short-term group read, the stock cut, the levels, and the wiring
into the AIC packet (aqev2/aic/packet.py) and the pilot watch list (aqev2/pilot/watch.py). Made-up prices and files only, except the
last test, which reads the real 16 Dec price file when it is on this machine (skipped otherwise)."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent
AQ = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(AQ / "aic"))
sys.path.insert(0, str(AQ / "pilot"))
sys.path.insert(0, str(AQ / "triggers"))
import leadership as LP  # noqa: E402

DATES = pd.bdate_range("2026-10-01", periods=80)
SES = str(DATES[-1].date())


def path(g3: float, g5: float, n: int = 80) -> np.ndarray:
    """Flat at 100, then the last five sessions give a g5 move over 5 sessions and a g3 move over the last 3 (fractions)."""
    y = 100 * (1 + g5)
    x = y / (1 + g3)
    c = np.full(n, 100.0)
    c[-4:-1] = x
    c[-1] = y
    return c


def wide(series: dict) -> pd.DataFrame:
    return pd.DataFrame({t: v for t, v in series.items()}, index=DATES)


def base_series():
    s = {e: path(-0.02, -0.04) for e in LP.SECTORS}     # every sector fund trails...
    s["SPY"] = path(-0.01, -0.03)                       # ...the S&P 500, except the ones set below
    s["XLK"] = path(0.05, 0.03)     # leads on both
    s["XLU"] = path(0.01, -0.05)    # top 3 on 3 days but behind SPY over 5: not leading
    s["XLRE"] = path(0.00, -0.02)   # ahead of SPY on both, 3rd on 3 days: leads
    return s


# ---------------------------------------------------------------- the group read
def test_sector_rule_needs_both_spans_ahead_of_spy_and_a_top3_rank():
    r = LP.compute_read(wide(base_series()), [])
    assert r["spy"]["chg_3d"] == pytest.approx(-1.0) and r["spy"]["chg_5d"] == pytest.approx(-3.0)
    assert set(r["leaders_short"]) == {"Technology", "Real Estate"}
    xlk = next(s for s in r["sectors"] if s["etf"] == "XLK")
    assert xlk["rank_3d"] == 1 and xlk["rank_5d"] == 1 and xlk["chg_3d"] == pytest.approx(5.0)


def test_rotation_words_use_the_month_rank():
    r = LP.compute_read(wide(base_series()), [], long_chg={**{e: 0.0 for e in LP.SECTORS}, "XLK": -9.0, "XLE": 9.0, "XLB": 8.0, "XLI": 7.0})
    xlk = next(s for s in r["sectors"] if s["etf"] == "XLK")
    assert xlk["rotation"] == "rising" and "Technology" in r["rotation"]["text"]


def test_theme_rule_needs_four_stocks_and_beats_spy():
    s = base_series()
    for i in range(4):
        s[f"CY{i}"] = path(0.08, 0.06)
    for i in range(3):
        s[f"SM{i}"] = path(0.20, 0.20)          # strong, but only three stocks on file: not read
    for i in range(5):
        s[f"LG{i}"] = path(-0.03, -0.05)        # behind the S&P 500
    bk = [{"name": "Cyber", "members": [f"CY{i}" for i in range(4)]}, {"name": "Small", "members": [f"SM{i}" for i in range(3)]},
          {"name": "Lag", "members": [f"LG{i}" for i in range(5)]}]
    r = LP.compute_read(wide(s), bk)
    assert r["leading_themes"] == ["Cyber"]
    assert [t["name"] for t in r["themes"]] == ["Cyber", "Lag"]


# ---------------------------------------------------------------- leadership.json first, the fallback said out loud
def test_reads_the_where_the_money_is_file_when_it_is_there_and_current():
    lf = {"status": "OK", "reason": None, "as_of": SES,
          "sectors": [{"etf": "XLK", "name": "Technology", "chg_1d": 1, "chg_3d": 6.2, "chg_5d": 4, "rank_3d": 1, "rank_5d": 1, "rank_long": 7, "rotation": "rising"}],
          "themes": [{"name": "Cyber Security", "chg_1d": 1, "chg_3d": 5.2, "chg_5d": 3, "rank_3d": 2, "rank_5d": 3},
                     {"name": "Gold", "chg_1d": 0, "chg_3d": -4, "chg_5d": -6, "rank_3d": 2, "rank_5d": 90}],
          "leaders_short": ["Technology", "Nonsense"], "rotation": {"flag": True, "text": "into tech"}}
    r, why = LP.read_file(lf, SES, {"chg_3d": -1.0, "chg_5d": -3.0})
    assert why is None and r["leaders_short"] == ["Technology"] and r["leading_themes"] == ["Cyber Security"]
    r2, _ = LP.read_file({**lf, "leaders_short_themes": ["Gold"]}, SES, {"chg_3d": -1.0, "chg_5d": -3.0})
    assert r2["leading_themes"] == ["Gold"]       # the file's own theme list wins when it carries one


@pytest.mark.parametrize("lf,word", [(None, "not on file"), ({"status": "OK"}, "not in the agreed shape"),
                                      ({"status": "FAILED", "reason": "x", "sectors": [], "leaders_short": []}, "says FAILED"),
                                      ({"status": "OK", "as_of": "2026-01-02", "sectors": [], "leaders_short": []}, "not the")])
def test_a_missing_bad_or_stale_file_is_named(lf, word):
    r, why = LP.read_file(lf, SES, {})
    assert r is None and word in why


# ---------------------------------------------------------------- the stock cut
def member(t, etf="XLK", stage="Rising", rs=90, tt=7, **k):
    return {"ticker": t, "name": t + " Inc", "etf": etf, "sector": LP.SECTORS[etf], "industry": "Software", "close": 100.0,
            "stage": stage, "rs": rs, "tt_checks": tt, "tt_missing": [], "vs_50d": 5.0, "from_high": -3.0, "themes": [], **k}


def test_select_applies_the_four_checks_in_order_and_lists_everyone():
    read = {"sectors": [{"etf": "XLK", "name": "Technology"}], "leaders_short": ["Technology"], "leading_themes": ["Cyber"],
            "spy": {"chg_3d": -1.0}}
    mem = {f"T{i:02d}": member(f"T{i:02d}") for i in range(40)}           # 40 names pass: never capped
    mem.update(BASE=member("BASE", stage="Basing"), TOP=member("TOP", stage="Topping"), WEAK=member("WEAK", rs=60),
               LOOSE=member("LOOSE", tt=5), LAG=member("LAG"), OUT=member("OUT", etf="XLE"), THM=member("THM", etf="XLE"))
    ch = {t: (0.5, 2.0, 1.0) for t in mem}
    ch["LAG"] = (0.0, -2.0, -3.0)
    sel = LP.select(read, mem, {"Cyber": ["THM", "SMALLCAP"]}, ch)
    got = {r["ticker"] for r in sel["rows"]}
    assert len(got) == 42 and {"BASE", "THM"} <= got and not got & {"TOP", "WEAK", "LOOSE", "LAG", "OUT"}
    assert [s["count"] for s in sel["funnel"]] == [47, 45, 44, 43, 42]
    assert {n["ticker"]: n["misses"] for n in sel["near"]} == {"TOP": "in a rising or basing weekly stage", "WEAK": "12-month strength 80+",
                                                               "LOOSE": "6+ of 8 trend-template checks", "LAG": "ahead of the S&P 500 over 3 sessions"}
    assert sel["not_read"] == ["SMALLCAP"]
    thm = next(r for r in sel["rows"] if r["ticker"] == "THM")
    assert thm["groups"] == [{"kind": "theme", "name": "Cyber"}]


# ---------------------------------------------------------------- levels
def bars(t="ABC", n=80, seed=1):
    rng = np.random.default_rng(seed)
    c = 100 * np.cumprod(1 + rng.normal(0.002, 0.02, n))
    return pd.DataFrame({"date": DATES[-n:], "ticker": t, "open": c * 0.995, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1e6})


def test_standard_levels_match_the_trigger_books_own(tmp_path):
    import candidates as CD
    g = bars()
    p = tmp_path / "panel.parquet"
    g.to_parquet(p)
    items, none, st = CD.standard_levels(["ABC"], SES, panel_path=p)
    book = sorted(x["level"] for x in items["ABC"])
    mine = LP.standard_levels(g)
    assert sorted([mine["breakout"], mine["ma21"], mine["stop"]]) == book


def test_an_entry_scanner_set_up_wins_over_the_standard_levels():
    es = {"setup": "VCP", "setup_status": "READY", "pivot": 105.0, "stop": 100.0, "layers": {"setup": {"ok": True}}}
    lv = LP.levels_for(103.0, es, bars())
    assert lv["source"] == "Entry Scanner set-up" and lv["buy"] == 105.0 and lv["stop"] == 100.0 and lv["stop_ok"]
    assert "a close above 105.00" in lv["text"]


def test_standard_levels_say_pullback_or_reclaim_and_a_crossed_stop():
    g = bars()
    lv = LP.standard_levels(g)
    up = LP.levels_for(lv["ma21"] * 1.02, None, g)
    assert up["ma21_role"] == "pullback" and "Pullback" in up["text"]
    under = LP.levels_for(min(lv["ma21"], lv["stop"]) * 0.97, None, g)
    assert under["ma21_role"] == "reclaim" and under["stop_pct"] < 0 and not under["stop_ok"] and "ABOVE the close" in under["text"]
    far = LP.levels_for(lv["stop"] * 1.20, None, g)
    assert far["stop_pct"] > LP.GO_STOP_PCT and not far["stop_ok"] and "wider than" in far["text"]
    assert LP.levels_for(100.0, None, g.tail(30))["source"] is None


# ---------------------------------------------------------------- build(): loud on every missing input
def long_panel(series: dict) -> pd.DataFrame:
    rows = []
    for t, c in series.items():
        rows.append(pd.DataFrame({"date": DATES, "ticker": t, "open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1e6}))
    return pd.concat(rows, ignore_index=True)


def fixture():
    s = base_series()
    s["NETX"] = path(0.09, 0.05)
    s["SLOW"] = path(-0.03, -0.04)
    s["CYB"] = path(0.04, 0.02)
    p = long_panel(s)
    sq = {"session": SES, "sectors": [{"etf": "XLK", "name": "Technology", "members": [member("NETX", close=float(s["NETX"][-1])),
                                                                                        member("SLOW")]},
                                      {"etf": "XLE", "name": "Energy", "members": [member("CYB", etf="XLE", close=float(s["CYB"][-1]))]}]}
    d = {"themes": {"baskets": [{"name": "Cyber Security", "members": ["CYB", "NETX", "SLOW", "XLK"]}]},
         "brief": {"sectors": {"rows": [{"etf": e, "chg_1m": 0.0} for e in LP.SECTORS]}}}
    return p, sq, d


def test_build_fallback_is_partial_and_names_its_reason():
    p, sq, d = fixture()
    charts = {}
    doc = LP.build(p, DATES[-1], d, [], charts, lambda g: {"d": [1]}, sq, None, None, write_archive=False)
    assert doc["status"] == "PARTIAL" and "not on file yet" in doc["reason"] and doc["source"]["used"] is False
    assert [r["ticker"] for r in doc["rows"]] == ["NETX", "CYB"] and set(charts) == {"NETX", "CYB"}
    assert doc["rows"][0]["levels"]["source"] == "Desk standard levels" and "Technology" in doc["leading_sectors"]
    assert "Cyber Security" in doc["leading_themes"] and doc["counts"]["names"] == 2


def test_build_uses_the_file_and_fails_loud_without_the_drill_down():
    p, sq, d = fixture()
    lf = {"status": "OK", "as_of": SES, "sectors": [{"etf": "XLE", "name": "Energy"}], "themes": [], "leaders_short": ["Energy"]}
    doc = LP.build(p, DATES[-1], d, [], {}, lambda g: {}, sq, lf, None, write_archive=False)
    assert doc["status"] == "OK" and doc["source"]["used"] and [r["ticker"] for r in doc["rows"]] == ["CYB"]
    lf2 = {**lf, "sectors": [{"etf": "XLE", "name": "Energy (short name)"}], "leaders_short": ["Energy (short name)"], "leaders_short_themes": []}
    doc2 = LP.build(p, DATES[-1], d, [], {}, lambda g: {}, sq, lf2, None, write_archive=False)
    assert doc2["rows"][0]["groups"] == [{"kind": "sector", "name": "Energy (short name)", "etf": "XLE"}]   # the file's own sector names
    bad = LP.build(p, DATES[-1], d, [], {}, lambda g: {}, None, lf, None, write_archive=False)
    assert bad["status"] == "FAILED" and "Sector drill-down" in bad["reason"]
    stale = LP.build(p, DATES[-1], d, [], {}, lambda g: {}, {**sq, "session": "2026-01-02"}, lf, None, write_archive=False)
    assert stale["status"] == "FAILED" and "not the" in stale["reason"]


# ---------------------------------------------------------------- wiring: the AIC packet and the pilot watch list
def lp_doc(status="OK"):
    return {"status": status, "session": SES, "reason": None if status == "OK" else "boom", "headline": "2 stocks", "spy": {"chg_3d": -1.0},
            "leading_sectors": ["Technology"], "leading_themes": ["Cyber Security"], "rotation": {"text": None},
            "rows": [{"ticker": "NETX", "name": "Netx", "sector": "Technology", "industry": "Software", "close": 108.0,
                      "groups": [{"kind": "sector", "name": "Technology", "etf": "XLK"}, {"kind": "theme", "name": "Cyber Security"}],
                      "chg_3d": 9.0, "chg_5d": 5.0, "why": "NETX is in ...",
                      "levels": {"source": "Desk standard levels", "breakout": 110.0, "ma21": 101.0, "ma21_role": "pullback", "stop": 98.0,
                                 "stop_pct": 9.3, "stop_ok": False, "text": "Breakout ..."}},
                     {"ticker": "PINN", "name": "Pinned", "sector": "Technology", "industry": "Software", "close": 10.0,
                      "groups": [{"kind": "sector", "name": "Technology", "etf": "XLK"}], "chg_3d": 2.0, "chg_5d": 1.0, "why": "",
                      "levels": {"source": "Desk standard levels", "breakout": 11.0, "ma21": 9.5, "ma21_role": "pullback", "stop": 9.0,
                                 "stop_pct": 10.0, "stop_ok": False, "text": ""}}]}


def write_dist(tmp, lp):
    scan = {"session": SES, "rows": [{"ticker": "SCN", "name": "Scan Co", "sector": "Energy", "industry": "Oil", "close": 50.0, "list": "Main",
                                      "rank": 3, "setup": "Flush"}], "charts": {}}
    es = {"session": SES, "rows": [], "charts": {}, "sectors": [], "themes": []}
    if lp is not None:
        es["leadership_pass"] = lp
    for n, v in (("scan.json", scan), ("entry_scanner.json", es), ("sector_query.json", {"session": SES, "sectors": []}),
                 ("stage_weather.json", {}), ("house_view.json", {}), ("data.json", {})):
        (tmp / n).write_text(json.dumps(v))


def test_packet_takes_the_pass_as_a_third_source(tmp_path, monkeypatch):
    import packet as PK
    write_dist(tmp_path, lp_doc())
    monkeypatch.setattr(PK, "DIST", tmp_path)
    pk = PK.build()
    by = {r["ticker"]: r for r in pk["names"]}
    assert set(by) == {"SCN", "NETX", "PINN"} and pk["status"] == "OK"
    n = by["NETX"]
    assert n["in_lists"] == {"scan": False, "entry_scanner": False, "leadership": True}
    assert n["from"][0].startswith("Leadership pass: in the Technology sector, the Cyber Security theme")
    assert n["levels"]["leadership_breakout_close_above"] == 110.0 and n["levels"]["leadership_stop_close_below_50d"] == 98.0
    assert n["leadership_pass"]["groups"] == ["Technology", "Cyber Security"]
    assert pk["scope"]["leadership_pass"] == 2 and pk["scope"]["leadership_only"] == 2 and pk["scope"]["names"] == 3
    assert "leadership_pass" in PK.slice_for(pk, "oneil")["names"][1] or "leadership_pass" in PK.slice_for(pk, "oneil")["names"][0]


@pytest.mark.parametrize("lp,word", [(None, "not in entry_scanner.json"), ("FAILED", "failed")])
def test_packet_is_partial_and_loud_without_the_pass(tmp_path, monkeypatch, lp, word):
    import packet as PK
    write_dist(tmp_path, None if lp is None else lp_doc(lp))
    monkeypatch.setattr(PK, "DIST", tmp_path)
    pk = PK.build()
    assert pk["status"] == "PARTIAL" and word in pk["reason"] and [r["ticker"] for r in pk["names"]] == ["SCN"]


def pilot_dist(tmp, lp, std_meta=True):
    data = {"brief": {"sectors": {"strong": ["Health Care"], "strong_etfs": ["XLV"]}}}
    sq = {"session": SES, "sectors": [{"etf": "XLK", "name": "Technology", "members": [{"ticker": "NETX", "name": "Netx", "rs": 95}]}]}
    meta = {"source": "Desk standard levels (no set-up on the chart)", "session": SES, "valid_until": "2026-12-31", "active_from": "2026-12-17",
            "roles": ["acts", "acts", "wrong"], "kinds": ["close_above", "price_below", "close_below"],
            "texts": ["breakout {x}", "pullback {x}", "wrong {x}"]}
    trg = {"session": SES, "candidates": {"session": SES, "names": {"NETX": {"stock": {"ticker": "NETX"}, "triggers": [
        {"session": SES, "valid_until": "2026-12-31", "role": "wrong", "kind": "close_below", "level": 97.0, "id": "aaaa", "sources": ["TrendScan: x"],
         "texts": ["t"], "active_from": "2026-12-17"}]}}, "none": {}, "none_reasons": [], "std_meta": meta if std_meta else None}}
    lead = {"status": "OK", "reason": None, "as_of": SES, "leaders_short": ["Technology"], "rotation": {"flag": True, "text": "x"},
            "sectors": [{"etf": "XLK", "name": "Technology", "chg_1d": 1.0, "chg_3d": 6.2, "chg_5d": 4.0, "rank_1d": 1, "rank_3d": 1, "rank_5d": 1,
                         "rank_long": 7, "rotation": "rising"},
                        {"etf": "XLV", "name": "Health Care", "chg_1d": -1.0, "chg_3d": -0.7, "chg_5d": -4.1, "rank_1d": 10, "rank_3d": 9, "rank_5d": 7,
                         "rank_long": 1, "rotation": "fading"}]}   # the funnel's money stage reads it (PR #227): without it the list is loud PARTIAL
    for n, v in (("data.json", data), ("sector_query.json", sq), ("triggers.json", trg), ("shortlist.json", {"items": []}), ("leadership.json", lead),
                 ("entry_scanner.json", {"session": SES, **({"leadership_pass": lp} if lp is not None else {})})):
        (tmp / n).write_text(json.dumps(v))


def test_pilot_list_gets_its_own_leadership_group_and_skips_pinned_names(tmp_path, monkeypatch):
    import watch as W
    pilot_dist(tmp_path, lp_doc())
    monkeypatch.setattr(W, "DIST", tmp_path)
    monkeypatch.setitem(W.CFG, "deal_pinned", {"PINN": "pinned by a deal"})
    out = W.build_list()
    it = {i["t"]: i for i in out["items"]}
    assert "NETX" in it and "PINN" not in it
    # with the funnel's money read on (PR #227) NETX is also an RS leader in a leading sector: both groups, the pass among them
    assert "Leadership pass: Technology, Cyber Security" in it["NETX"]["groups"] and "Leadership pass" in it["NETX"]["src"]
    assert out["counts"]["Leadership pass"] == 1 and out["leadership_pass"]["names"] == 1 and out["status"] == "OK"
    assert "Leadership pass" in out["rule"]


def test_pilot_arm_tops_up_a_buy_level_when_the_book_has_only_a_wrong_if(tmp_path, monkeypatch):
    import watch as W
    from check import trigger_id
    pilot_dist(tmp_path, lp_doc())
    monkeypatch.setattr(W, "DIST", tmp_path)
    monkeypatch.setitem(W.CFG, "deal_pinned", {})
    W.build_list()
    a = W.arm(str(tmp_path / "armed.json"))
    trs = a["names"]["NETX"]["triggers"]
    assert a["counts"]["leadership_topped_up"] == ["NETX", "PINN"]   # PINN has no book entry at all: armed on the pass's three levels
    assert sorted(t["level"] for t in a["names"]["PINN"]["triggers"]) == [9.0, 9.5, 11.0] and "PINN" not in a["none"]
    acts = sorted((t["kind"], t["level"]) for t in trs if t["role"] == "acts")
    assert acts == [("close_above", 110.0), ("price_below", 101.0)]
    assert {t["id"] for t in trs} >= {trigger_id({"ticker": "NETX", "role": "acts", "kind": "close_above", "level": 110.0})}
    assert any(t["id"] == "aaaa" for t in trs)          # the module's own level is kept


@pytest.mark.parametrize("lp,word", [(None, "not in dist/entry_scanner.json"), ("FAILED", "failed")])
def test_pilot_list_is_loud_without_the_pass(tmp_path, monkeypatch, lp, word):
    import watch as W
    pilot_dist(tmp_path, None if lp is None else lp_doc(lp))
    monkeypatch.setattr(W, "DIST", tmp_path)
    out = W.build_list()
    assert out["status"] == "PARTIAL" and word in out["reason"] and out["leadership_pass"]["names"] == 0


# ---------------------------------------------------------------- the 16 Dec close (real files, when they are on this machine)
def test_on_the_16_dec_close_the_pass_picks_the_cyber_and_tech_leaders():
    panel = AQ / "data" / "panel_daily.parquet"
    sq = LP._load(AQ / "dist" / "sector_query.json")
    if not panel.exists() or not sq or sq.get("session") != "2026-12-16":
        pytest.skip("needs the 16 Dec price file and Sector drill-down")
    p = pd.read_parquet(panel)
    p["date"] = pd.to_datetime(p["date"]).astype("datetime64[ns]")
    D = pd.Timestamp("2026-12-16")
    p = p[p["date"] <= D]
    doc = LP.build(p, D, LP._load(AQ / "dist" / "data.json"), [], {}, lambda g: {}, sq, None, None, write_archive=False)
    got = {r["ticker"] for r in doc["rows"]}
    assert "Technology" in doc["leading_sectors"] and "Cyber Security" in doc["leading_themes"]
    assert {"RBRK", "NET", "OKTA", "CRWD", "ZS", "PANW", "S", "FTNT"} <= got
    assert "DDOG" not in got          # a topping stage, 12-month strength 57, 3 of 8 trend checks: not a leader on its own chart
