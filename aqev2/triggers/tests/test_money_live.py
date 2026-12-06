"""Where the money is, live (aqev2/money_live.py). Run: python -m pytest aqev2/triggers/tests -q   (no network)."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import money_live as ML  # noqa: E402

OPEN_NOW = datetime(2026, 12, 4, 16, 0, tzinfo=timezone.utc)      # Fri 4 Dec, 11:00 New York: market open
CLOSED_NOW = datetime(2026, 12, 5, 16, 0, tzinfo=timezone.utc)    # Saturday
TS = int(datetime(2026, 12, 4, 15, 59, tzinfo=timezone.utc).timestamp())
CLOSES = [["2026-11-25", 99.0], ["2026-11-27", 100.0], ["2026-11-30", 101.0], ["2026-12-03", 102.0]]


def ref_file(tmp_path, groups=None, symbols=None, **extra):
    groups = groups or [
        {"kind": "market", "name": "S&P 500", "symbol": "SPY", "members": ["SPY"]},
        {"kind": "sector", "name": "Utilities", "symbol": "XLU", "members": ["XLU"], "build_rank": 1, "build_of": 3, "build_side": "strong", "build_rank_watched": 1},
        {"kind": "sector", "name": "Discretionary", "symbol": "XLY", "members": ["XLY"], "build_rank": 2, "build_of": 3, "build_side": "middle", "build_rank_watched": 2},
        {"kind": "sector", "name": "Technology", "symbol": "XLK", "members": ["XLK"], "build_rank": 3, "build_of": 3, "build_side": "weak", "build_rank_watched": 3},
        {"kind": "theme", "name": "Lidar", "symbol": None, "members": ["A1", "A2"], "build_rank": 1, "build_of": 96, "build_side": "strong", "build_rank_watched": 1},
        {"kind": "theme", "name": "China EV", "symbol": None, "members": ["B1", "B2"], "build_rank": 96, "build_of": 96, "build_side": "weak", "build_rank_watched": 2},
    ]
    syms = symbols or {s: {"prev_close": 102.0, "closes": CLOSES} for g in groups for s in g["members"]}
    p = tmp_path / "ref.json"
    p.write_text(json.dumps({"status": "OK", "reason": None, "ref_session": "2026-12-03", "groups": groups, "symbols": syms, **extra}))
    return p


def quotes(table):
    """table: sym -> (price, open, previousClose) or None (no quote)."""
    def q(sym):
        v = table.get(sym)
        if v is None:
            return None
        return {"symbol": sym, "price": v[0], "open": v[1], "previousClose": v[2], "timestamp": TS}
    return q


BASE = {"SPY": (101.0, 100.0, 100.0), "XLU": (101.0, 100.0, 99.0), "XLY": (100.2, 100.0, 100.0), "XLK": (99.0, 100.0, 101.0),
        "A1": (103.0, 100.0, 100.0), "A2": (101.0, 100.0, 100.0), "B1": (99.0, 100.0, 100.0), "B2": (99.6, 100.0, 100.0)}


def run(tmp_path, table=BASE, now=OPEN_NOW, prev=None, ref=None, **k):
    out = tmp_path / "money_status.json"
    pv = tmp_path / "prev.json"
    if prev is not None:
        pv.write_text(json.dumps(prev))
    return ML.run_live(ref or ref_file(tmp_path), out, pv, now=now, holidays={}, quote=quotes(table), **k), out


def test_measures_and_ranks(tmp_path):
    s, out = run(tmp_path)
    assert s["status"] == "OK" and json.loads(out.read_text())["session_date"] == "2026-12-04"
    g = {r["name"]: r for r in s["groups"]}
    assert g["Utilities"]["vs_open_pct"] == 1.0 and g["Utilities"]["vs_prev_close_pct"] == 2.02  # 101/99
    assert g["Utilities"]["vs_week_pct"] == 1.0                                                 # week close 100 (27 Nov)
    assert g["Lidar"]["vs_open_pct"] == 2.0 and g["Lidar"]["priced"] == 2 and g["Lidar"]["of"] == 2  # equal weight (3% + 1%)
    assert g["Technology"]["live_rank"] == 3 and g["Technology"]["live_of"] == 3
    assert g["Utilities"]["live_rank"] == 1 and g["Utilities"]["rank_move"] == 0
    assert g["China EV"]["live_rank"] == 2 and g["Lidar"]["live_rank"] == 1
    assert g["S&P 500"]["rank_move"] is None
    for k in ("status", "reason", "checked_at", "checked_at_iso", "session_date", "ref_session", "headline", "groups", "into", "out_of", "changes"):
        assert k in s


def test_into_out_of_thresholds(tmp_path):
    s, _ = run(tmp_path)
    # sectors: Utilities +1.0 (in), Discretionary +0.2 (below 0.5: not in), Technology -1.0 (out); themes: Lidar +2.0 in, China EV -0.7 out
    assert s["into"] == ["Utilities", "Lidar"]
    assert s["out_of"] == ["Technology", "China EV"]
    assert s["headline"].startswith("Money is going into Utilities (up 1.0%) and Lidar (up 2.0%) since the open; Technology (down 1.0%) and China EV (down 0.7%) are being sold.")
    assert "A turn" not in s["headline"]
    assert "S&P 500 is up 1.0% on the day" in s["headline"]


def test_small_moves_leave_lists_empty(tmp_path):
    flat = {k: (100.3, 100.0, 100.0) for k in BASE}
    s, _ = run(tmp_path, flat)
    assert s["into"] == [] and s["out_of"] == [] and s["changes"] == []
    assert s["headline"].startswith("No sector or watched theme has moved 0.5%")


def test_previous_close_falls_back_to_reference(tmp_path):
    t = dict(BASE, XLU=(103.02, 100.0, None))
    s, _ = run(tmp_path, t)
    assert {r["name"]: r for r in s["groups"]}["Utilities"]["vs_prev_close_pct"] == 1.0  # 103.02 / 102 (3 Dec close)


def test_changes_only_on_entering_or_leaving(tmp_path):
    prev = {"session_date": "2026-12-04", "into": ["Utilities"], "out_of": ["Technology"],
            "changes": [{"at": "x", "name": "Utilities", "from": "middle", "to": "into", "why": "w"}]}
    s, _ = run(tmp_path, prev=prev)
    names = [(c["name"], c["from"], c["to"]) for c in s["changes"]]
    assert names == [("Utilities", "middle", "into"), ("Lidar", "middle", "into"), ("China EV", "middle", "out of")]
    assert s["changes"][-1]["why"] == "down 0.7% since the open, now 2nd of 2 themes"   # "since the open" said once
    # a new day starts a fresh log
    s2, _ = run(tmp_path, prev={**prev, "session_date": "2026-12-03"})
    assert ("Utilities", "middle", "into") in [(c["name"], c["from"], c["to"]) for c in s2["changes"]] and len(s2["changes"]) == 4


def test_changes_capped_at_50(tmp_path):
    prev = {"session_date": "2026-12-04", "into": [], "out_of": [], "changes": [{"at": str(i), "name": "n", "from": "a", "to": "b", "why": ""} for i in range(60)]}
    s, _ = run(tmp_path, prev=prev)
    assert len(s["changes"]) == 50 and s["changes"][-1]["name"] == "China EV"


def test_missing_prices_are_loud(tmp_path):
    t = dict(BASE, A2=None)
    s, _ = run(tmp_path, t)
    lid = {r["name"]: r for r in s["groups"]}["Lidar"]
    assert s["status"] == "PARTIAL" and "A2" in s["reason"]
    assert lid["priced"] == 1 and lid["of"] == 2 and lid["vs_open_pct"] == 3.0 and "A2" in lid["note"]
    s, _ = run(tmp_path, {})
    assert s["status"] == "MISSING" and s["reason"] and all(r["vs_open_pct"] is None for r in s["groups"])
    assert all(r["note"] for r in s["groups"])


def test_stale_quote_counts_as_missing(tmp_path):
    def q(sym):
        v = BASE[sym]
        return {"price": v[0], "open": v[1], "previousClose": v[2], "timestamp": TS - 86400}
    s = ML.run_live(ref_file(tmp_path), tmp_path / "o.json", None, now=OPEN_NOW, holidays={}, quote=q)
    assert s["status"] == "MISSING" and len(s["quotes_stale"]) == 8


def test_missing_reference_is_loud(tmp_path):
    out = tmp_path / "o.json"
    s = ML.run_live(tmp_path / "nope.json", out, None, now=OPEN_NOW, holidays={}, quote=quotes(BASE))
    assert s["status"] == "MISSING" and "reference" in s["reason"] and out.exists()


def test_market_closed_writes_nothing(tmp_path):
    s, out = run(tmp_path, now=CLOSED_NOW)
    assert s is None and not out.exists()
    s, out = run(tmp_path, now=datetime(2026, 12, 4, 21, 10, tzinfo=timezone.utc))  # 16:10 New York: after the close
    assert s is None and not out.exists()


def test_holiday_writes_nothing(tmp_path):
    out = tmp_path / "o.json"
    s = ML.run_live(ref_file(tmp_path), out, None, now=OPEN_NOW, holidays={"2026-12-04": {"closed": True, "close": None}}, quote=quotes(BASE))
    assert s is None and not out.exists()


def test_pick_groups_uses_desk_ranking():
    data = {"brief": {"sectors": {"status": "OK", "rows": [
        {"etf": e, "name": n, "breadth": {"above_50": 90 - 5 * i}, "chg_1m": 0} for i, (e, n) in enumerate(ML.SECTORS.items())],
        "strong_etfs": [list(ML.SECTORS)[1], list(ML.SECTORS)[3]]}},
        "themes": {"status": "OK", "baskets": [
            {"name": f"T{i}", "display_name": f"T{i}", "rs_1m": 100 - i, "thrust": 50, "ret_pct": {"1m": 0}, "leading": i < 8,
             "members": [f"M{i}{j}" for j in range(7)], "leaders": [{"ticker": f"M{i}{j}", "dv_m": j} for j in range(7)]} for i in range(20)]}}
    uni = {"M00": {"market_cap": 1}, "M01": {"market_cap": 5}}
    groups, problems = ML.pick_groups(data, uni, lambda s: True)
    sec = [g for g in groups if g["kind"] == "sector"]
    th = [g for g in groups if g["kind"] == "theme"]
    # strong = the desk's strong-sector test (brief.sectors.strong_etfs), never a top-5 rank; weak = the bottom 5 (PM 5 Dec)
    assert len(sec) == 11 and [g["symbol"] for g in sec if g["build_side"] == "strong"] == [list(ML.SECTORS)[1], list(ML.SECTORS)[3]]
    assert [g["build_side"] for g in sec].count("weak") == 5 and [g["build_side"] for g in sec].count("middle") == 4
    assert len(th) == 13 and [g["name"] for g in th[:8]] == [f"T{i}" for i in range(8)] and [g["name"] for g in th[8:]] == [f"T{i}" for i in range(15, 20)]
    assert th[-1]["build_rank"] == 20 and th[-1]["build_rank_watched"] == 13 and th[-1]["build_side"] == "weak"
    assert th[0]["members"] == ["M01", "M00", "M06", "M05", "M04"]   # largest on the stock list first, then dollar volume
    assert problems == []


def test_pick_groups_loud_when_tables_missing():
    groups, problems = ML.pick_groups({}, {}, lambda s: True)
    assert len([g for g in groups if g["kind"] == "sector"]) == 11 and not [g for g in groups if g["kind"] == "theme"]
    assert len(problems) == 2


def test_headline_names_a_turn(tmp_path):
    t = dict(BASE, XLK=(101.5, 100.0, 100.0), XLU=(99.0, 100.0, 100.0), XLY=(100.0, 100.0, 100.0))
    s, _ = run(tmp_path, t)
    assert s["into"][0] == "Technology" and s["out_of"][0] == "Utilities"
    assert "A turn: Technology was among the weakest at the last close." in s["headline"]
    assert "A turn: Utilities was among the strongest at the last close." in s["headline"]
    s, _ = run(tmp_path, t, force=True, now=CLOSED_NOW)
    assert s["forced"] and s["headline"].startswith("Dry run outside market hours")


# --- premarket (PM, 4 Dec): sectors and themes against the last close from the bid/ask mid
PRE_NOW = datetime(2026, 12, 4, 13, 15, tzinfo=timezone.utc)   # 08:15 ET
PRE_TS = int(datetime(2026, 12, 4, 13, 10, tzinfo=timezone.utc).timestamp())


def test_premarket_reads_vs_last_close_from_the_mid(tmp_path):
    mids = {"SPY": (101.0, 101.4), "XLU": (104.0, 104.4), "XLY": (100.0, 100.2), "XLK": (97.0, 97.4), "A1": (106.0, 106.4), "A2": (104.0, 104.4), "B1": (98.0, 98.4), "B2": (99.0, 99.4)}
    pm = lambda s: ({"symbol": s, "bidPrice": mids[s][0], "askPrice": mids[s][1], "timestamp": PRE_TS} if s in mids else None)  # noqa: E731
    out = tmp_path / "ms.json"
    s = ML.run_live(ref_file(tmp_path), out, None, now=PRE_NOW, holidays={}, quote=lambda x: (_ for _ in ()).throw(AssertionError("the regular quote is not used")), pm_quote=pm)
    g = {r["name"]: r for r in s["groups"]}
    assert s["premarket"] is True and s["phase"] == "premarket" and s["status"] == "OK"
    assert g["Utilities"]["vs_open_pct"] is None and g["Utilities"]["vs_prev_close_pct"] is not None      # no open yet: only the move against the last close
    assert g["Utilities"]["vs_prev_close_pct"] > 0 > g["Technology"]["vs_prev_close_pct"]
    assert "premarket" in s["headline"] and "since the open" not in s["headline"]
    assert "Utilities" in s["into"] and "Technology" in s["out_of"]
    # an unreliable quote (no bid) leaves that symbol out and says so
    mids2 = dict(mids)
    pm2 = lambda s: ({"symbol": s, "bidPrice": 0 if s == "XLU" else mids2[s][0], "askPrice": mids2[s][1], "timestamp": PRE_TS} if s in mids2 else None)  # noqa: E731
    s2 = ML.run_live(ref_file(tmp_path), out, None, now=PRE_NOW, holidays={}, quote=None, pm_quote=pm2)
    assert s2["status"] in ("PARTIAL", "MISSING") and "XLU" in s2["quotes_missing"]


def test_theme_never_shares_a_sector_name():
    data = {"brief": {"sectors": {"status": "OK", "rows": [{"etf": "XLE", "name": "Energy", "breadth": {"above_50": 50}, "chg_1m": 0}]}},
            "themes": {"status": "OK", "baskets": [{"name": "Energy", "rs_1m": 90, "thrust": 50, "ret_pct": {"1m": 0}, "members": ["E1"], "leaders": []}]}}
    groups, _ = ML.pick_groups(data, {}, lambda s: True)
    assert [g["name"] for g in groups if g["kind"] == "theme"] == ["Energy (theme)"]


def test_error_reply_from_fmp_reads_as_no_price(monkeypatch):
    monkeypatch.setattr(ML.M, "_get", lambda path: {"Error Message": "limit"})
    monkeypatch.setattr(ML.time, "sleep", lambda s: None)
    assert ML.fmp_quote("XLK") is None
