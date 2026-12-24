"""The GO review (PM, 12 Dec) and the no-glitch rule: a missing quote never changes a tier."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import review as RV  # noqa: E402
import tier as T  # noqa: E402

SECT = {"AAA": {"sector": "Healthcare", "etf": "XLV", "rank": 2, "of": 11, "assessment": "STRONG"},
        "BBB": {"sector": "Technology", "etf": "XLK", "rank": 8, "of": 11, "assessment": "MIXED"},
        "HHH": {"sector": "Healthcare", "etf": "XLV", "rank": 2, "of": 11, "assessment": "STRONG"}}
PAPER = {"trades": [{"id": "H1", "ticker": "HHH", "status": "open"}], "marks": {"H1": {"risk_r": 1.0, "pnl_r": 0.2}},
         "summary": {"open_risk_r": 1.0, "open_pnl_r": 0.2}, "headline": "1 paper trade open"}
# a live market read where both sectors are mid-table today (the sector check passes), for the tests written before the sector check (PM, 17 Dec)
LM_OK = {"status": "OK", "at": "Fri 11 Dec 23:40 SGT", "sectors": {"status": "OK", "spy_chg": 0.5, "rows": [
    {"etf": e, "name": n, "chg_pct": c, "rank": i, "of": 11, "vs_spy_pts": round(c - 0.5, 2)} for i, (e, n, c) in enumerate(
        [("XLE", "Energy", 1.5), ("XLF", "Financials", 1.2), ("XLK", "Technology", 1.0), ("XLV", "Health Care", 0.8), ("XLI", "Industrials", 0.6),
         ("XLB", "Materials", 0.5), ("XLC", "Communication Services", 0.4), ("XLY", "Consumer Discretionary", 0.3), ("XLP", "Consumer Staples", 0.2),
         ("XLRE", "Real Estate", 0.1), ("XLU", "Utilities", 0.0)], 1)]}}
NO_LEAD = {"status": "MISSING", "reason": "not built yet"}
GOOD_MK = ({"met": 10, "of": 16}, {"call": "NEUTRAL", "word": "Neutral", "sp_now": 7100, "mas": {"ma50": 7000, "ma200": 6900}, "nearest": {"text": "x"}})


def _book(**kw):
    s = {"ticker": "BBB", "sources": ["AIC", "Entry Scanner"], "aic": {"verdict": "ADVANCE", "counts": {"ADVANCE": 4, "HOLD": 3, "PASS": 0}, "voters": 7}}
    s.update(kw)
    return {"stocks": [s, {"ticker": "AAA", "sources": ["Desk standard levels"]}], "holidays": []}


def test_action_ready_needs_every_check():
    names = {"BBB": {"tier": "go", "changes": [{"to": "go", "from": "ready", "session_date": "2026-12-11"}]}}
    live = {"reads": {"BBB": {"verdict": "ADVANCE", "counts": {"ADVANCE": 5, "HOLD": 2}, "voters": 7, "at": "Sat 12 Dec 02:40 SGT", "session_date": "2026-12-11"}}}
    r0 = RV.block(_book(), names, {"BBB": {"pace": 1.3}}, PAPER, *GOOD_MK, "2026-12-11", SECT, live_market=LM_OK, leadership=NO_LEAD)
    assert r0["names"]["BBB"]["fails"] == ["conviction"] and "morning read (last close, stale)" in r0["names"]["BBB"]["line"]   # the morning read is never enough
    old = {"reads": {"BBB": {**live["reads"]["BBB"], "session_date": "2026-12-10"}}}
    assert RV.block(_book(), names, {"BBB": {"pace": 1.3}}, PAPER, *GOOD_MK, "2026-12-11", SECT, old, live_market=LM_OK, leadership=NO_LEAD)["names"]["BBB"]["grade"] == "REVIEW"   # yesterday's sitting
    r = RV.block(_book(), names, {"BBB": {"pace": 1.3}}, PAPER, *GOOD_MK, "2026-12-11", SECT, live, live_market=LM_OK, leadership=NO_LEAD)
    assert r["names"]["BBB"]["grade"] == "ACTION-READY" and r["action_ready"] == ["BBB"] and r["names"]["BBB"]["committee"]["read"] == "live"
    r2 = RV.block(_book(), names, {"BBB": {"pace": 0.4}}, PAPER, *GOOD_MK, "2026-12-11", SECT, live, live_market=LM_OK, leadership=NO_LEAD)
    assert r2["names"]["BBB"]["grade"] == "REVIEW" and r2["names"]["BBB"]["fails"] == ["volume"] and "volume is light" in r2["names"]["BBB"]["line"]


def test_standard_levels_alone_never_action_ready_and_the_open_risk_is_reported_not_graded():
    names = {"AAA": {"tier": "go", "changes": []}}
    pap = {**PAPER, "marks": {"H1": {"risk_r": 1.8}}, "summary": {"open_risk_r": 1.8}}
    r = RV.block(_book(), names, {"AAA": {"pace": 2.0}}, pap, *GOOD_MK, "2026-12-11", SECT, live_market=LM_OK, leadership=NO_LEAD)
    v = r["names"]["AAA"]
    # FUNNEL.md row 28 (PM, 14 Dec: "I don't agree to hard caps"): 1.8R of Healthcare risk is reported, never graded on
    assert v["grade"] == "REVIEW" and "source" in v["fails"] and "book" not in v["fails"] and v["checks"]["book"]["ok"] is True
    assert "only desk standard levels" in v["line"] and "cap" not in v["line"] and "cap" not in v["checks"]["book"]["text"]
    assert v["sector_r"] == 1.8 and v["sector_r_after"] == 2.3 and "1.80R of open paper risk" in v["checks"]["book"]["text"]


def test_bearish_market_and_held_names_go_to_review():
    names = {"HHH": {"tier": "go", "changes": []}}
    bk = {"stocks": [{"ticker": "HHH", "sources": ["Daily Scan"], "scan": {"rise15": 50, "drop10": 30}}], "holidays": []}
    r = RV.block(bk, names, {"HHH": {"pace": 1.5}}, PAPER, {"met": 4, "of": 16}, {"call": "MILDLY BEARISH", "word": "Mildly bearish"}, "2026-12-11", SECT, live_market=LM_OK, leadership=NO_LEAD)
    v = r["names"]["HHH"]
    assert set(v["fails"]) == {"conviction", "book"} and v["checks"]["market"]["ok"] and "context only" in v["checks"]["market"]["text"] and "already in the paper book" in v["line"] and "no committee has reviewed it" in v["line"]


def test_history_counts_go_days_and_repeat_flips():
    rec = {"tier": "go", "changes": [{"from": "go", "to": "waiting", "session_date": "2026-12-09"},
                                     {"from": "waiting", "to": "go", "session_date": "2026-12-11"}, {"from": "go", "to": "ready", "session_date": "2026-12-11"},
                                     {"from": "ready", "to": "go", "session_date": "2026-12-11"}]}
    h = RV.history(rec, "2026-12-11")
    assert h == {"go_3s": 2, "go_days_3s": 2, "go_today": 2, "repeat_today": 1}


def test_missing_quote_keeps_the_last_tier():
    book = {"triggers": [], "stocks": [{"ticker": "MDLN", "sources": ["AIC"]}]}
    prev = {"MDLN": {"tier": "go", "word": "ACT", "reason": "every condition is met", "since": "2026-12-11T14:33:45+00:00", "changes": []}}
    out = T.compute_names(book, {}, prev, "Sat 12 Dec 01:59 SGT", "2026-12-11T17:59:07+00:00", "2026-12-11", no_price={"MDLN"})
    assert out["MDLN"]["tier"] == "go" and out["MDLN"]["stale"] and out["MDLN"]["changes"] == []
    out2 = T.compute_names(book, {}, prev, "Sat 12 Dec 01:59 SGT", "2026-12-11T17:59:07+00:00", "2026-12-11")
    assert out2["MDLN"]["tier"] != "go"   # without the guard, no levels/price would have changed it


def test_market_said_once_book_watch_and_price_note():
    """Polish (12 Dec): the market is said once at the top, not in every line; held names near the stop or with a live SKIP (PASS in older files) are flagged;
    one stale price is one sentence in the header."""
    names = {"HHH": {"tier": "go", "changes": []}, "BBB": {"tier": "go", "changes": []}}
    bk = {"stocks": [{"ticker": "HHH", "sources": ["Daily Scan"]}, {"ticker": "BBB", "sources": ["AIC"]}], "holidays": []}
    pap = {"trades": [{"id": "H1", "ticker": "HHH", "status": "open", "stop": 99.0}, {"id": "K1", "ticker": "KKK", "status": "open", "stop": 50.0}],
           "marks": {"H1": {"risk_r": 0.5, "pnl_r": -0.4, "stop_dist_pct": 0.9, "stop_state": "OK"}, "K1": {"risk_r": 0.5, "stop_dist_pct": 6.0, "stop_state": "OK"}},
           "summary": {"open_risk_r": 1.0}, "headline": "2 paper trades open."}
    live = {"reads": {"KKK": {"verdict": "PASS", "counts": {"ADVANCE": 0, "HOLD": 1, "PASS": 6}, "voters": 7, "session_date": "2026-12-11"}}}
    r = RV.block(bk, names, {"HHH": {"pace": 0.4}, "BBB": {"pace": 0.4}}, pap, {"met": 4, "of": 16}, {"call": "MILDLY BEARISH", "word": "Mildly bearish"},
                 "2026-12-11", SECT, live, quotes={"ok": 330, "wanted": 331, "missing": [], "stale": ["OGN"]})
    assert "market check fails" not in r["headline"] and r["market"]["check"]["fails_for"] == 0   # the market is context only (PM ruled 19 Dec)
    assert all("market" not in v["fails"] and "market is against" not in v["line"] for v in r["names"].values())
    assert r["book"]["watch"]["flags"] == {"H1": ["it is 0.9% above its stop 99.0"], "K1": ["the live committee skips it (6 of 7)"]}
    assert "Held names to look at: HHH: it is 0.9% above its stop 99.0; KKK:" in r["book"]["line"]
    assert r["quotes_note"].startswith("Prices: 330 of 331 live this check; OGN had only an earlier day's price")
    assert RV.quotes_note(331, 331) == ""


def test_sector_rank_carries_both_bases(tmp_path):
    f = tmp_path / "sq.json"
    f.write_text('{"sectors": [{"etf": "XLK", "name": "Technology", "fund": {"chg_1d": -1.0}, "members": [{"ticker": "BBB"}]},'
                 ' {"etf": "XLV", "name": "Health Care", "fund": {"chg_1d": 0.5}, "members": [{"ticker": "AAA"}]}]}')
    m = RV.sector_map(f)
    assert m["AAA"]["sector"] == "Healthcare" and (m["AAA"]["rank"], m["AAA"]["move_rank"], m["AAA"]["chg_1d"]) == (2, 1, 0.5)
    assert (m["BBB"]["rank"], m["BBB"]["move_rank"], m["BBB"]["move_of"]) == (1, 2, 2)


def test_impact_radius_ladder_book_and_sectors():
    """The impact radius (PM, 12 Dec): the desk's S&P lines against the paper book on beta; the spread line is never read as an S&P line;
    a stop needing more than a 10% S&P fall shows no S&P level; the sector radius sums each fund's 1% move."""
    import radius as RD
    betas = {"asof": "2026-12-10", "window": 120, "betas": {"AAA": [1.0, 0.5, 120, 1.2, 0.6, "XLV"], "BBB": [0.1, 0.05, 120, 0.8, 0.4, "XLK"]}}
    paper = {"trades": [{"id": "A1", "ticker": "AAA", "shares": 100, "entry": 100, "stop": 95.0, "status": "open"},
                        {"id": "B1", "ticker": "BBB", "shares": 62, "entry": 50, "stop": 49.0, "status": "open"}],
             "marks": {"A1": {"price": 100.0, "one_r": 620}, "B1": {"price": 50.0, "one_r": 620}}}
    flag = {"sp_now": 7000, "word": "Mildly bearish", "levels": [
        {"id": "sp6650", "plain": "S&P 500 closes under 6,650", "means": "bearish", "thr": 6650, "hit": False},
        {"id": "sp7200", "plain": "S&P 500 closes above 7,200", "means": "back to neutral", "thr": 7200, "hit": False},
        {"id": "spread360", "plain": "the junk-bond spread is back above 360bp", "means": "back to neutral", "thr": 360, "hit": True, "dist_pct": 1.4}]}
    sect = {"AAA": ("Healthcare", "XLV"), "BBB": ("Technology", "XLK")}
    r = RD.impact(paper, flag, {"met": 4, "of": 16}, betas, ["AAA"], sect)
    assert [x["level"] for x in r["ladder"]] == [7200, 6650]                      # the spread line is not an S&P line
    dn = r["down"]
    assert dn["level"] == 6650 and dn["stops_hit"] == ["AAA"]                       # -5% on beta 1.0 reaches the 95 stop
    assert abs(dn["book_dr"] - round((100 * 100 * 1.0 * -0.05 + 62 * 50 * 0.1 * -0.05) / 620, 2)) < 1e-9
    a = {t["ticker"]: t for t in r["book"]}
    assert a["AAA"]["stop_sp"] == 6650 and a["BBB"]["stop_sp"] is None            # BBB barely follows the S&P: no index level
    assert r["per_1pct_r"] == round((100 * 100 * 1.0 + 62 * 50 * 0.1) * 0.01 / 620, 2)
    assert r["sectors"][0]["sector"] == "Healthcare" and r["sectors"][0]["per_1pct_r"] == round(100 * 100 * 1.2 * 0.01 / 620, 2)
    assert "the market check needs 8 (4 short)" in r["weather"]["line"] and r["names"]["AAA"]["beta"] == 1.0
    assert RD.stop_in_sp(100, 80, 1.0, 7000) is None and RD.impact(paper, flag, {}, {}, [])["status"] == "MISSING"   # >10% S&P fall; no betas is LOUD


def test_on_deck_pre_review():
    names = {"BBB": {"tier": "ready", "changes": []}}
    r = RV.block(_book(), names, {"BBB": {"pace": 0.5}}, PAPER, *GOOD_MK, "2026-12-11", SECT, live_market=LM_OK, leadership=NO_LEAD)
    assert r["names"] == {} and r["on_deck"]["BBB"]["would_be"] == "REVIEW" and set(r["on_deck"]["BBB"]["fails"]) == {"conviction", "volume"}


def test_stop_already_hit_is_not_the_markets_doing():
    """12 Dec 03:57: MORN traded through its stop; the radius must not say a fall to the S&P line 'reaches' it, and the book flags it."""
    import radius as RD
    betas = {"betas": {"MMM": [-0.03, -0.01, 120], "AAA": [1.0, 0.5, 120]}}
    paper = {"trades": [{"id": "M1", "ticker": "MMM", "shares": 29, "entry": 242.19, "stop": 231.82, "status": "open"},
                        {"id": "A1", "ticker": "AAA", "shares": 100, "entry": 100, "stop": 95.0, "status": "open"}],
             "marks": {"M1": {"price": 230.84, "one_r": 620, "stop_state": "HIT", "stop_dist_pct": -0.4}, "A1": {"price": 100.0, "one_r": 620}}}
    flag = {"sp_now": 7000, "levels": [{"id": "sp6650", "plain": "S&P 500 closes under 6,650", "means": "bearish", "thr": 6650}]}
    r = RD.impact(paper, flag, {}, betas, [], {})
    assert r["down"]["stops_hit"] == ["AAA"] and r["through_stop"] == ["MMM"]
    assert r["headline"].startswith("MMM is already at or through the stop") and "S&P at 7,000, a fall to 6,650" in r["headline"]
    w = RV.book_watch(paper, None, "2026-12-11")
    assert w["flags"]["M1"][0].startswith("its stop 231.82 is hit at 230.84") and "A1" not in w["flags"]
