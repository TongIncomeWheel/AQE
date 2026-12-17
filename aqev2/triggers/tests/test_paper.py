"""The PM's paper book (PM, 8 Dec 2026): marked on every monitor check and on every book build. PAPER trades, never orders.
Run: python -m pytest aqev2/triggers/tests -q   (made-up quotes, no network)."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import monitor  # noqa: E402
import paper as P  # noqa: E402

SEED = json.loads(P.SEED.read_text(encoding="utf-8"))
TR = {t["ticker"]: t for t in SEED["trades"]}
OPEN = {"phase": "open", "at": "Tue 08 Dec 23:40 SGT", "at_iso": "2026-12-08T23:40:00+08:00"}
CLOSED = {"phase": "closed", "at": "Wed 09 Dec 05:20 SGT", "at_iso": "2026-12-09T05:20:00+08:00"}


def q(price, low=None, high=None, date="2026-12-08", prev_close=None, bars=None):
    return {"price": price, "low": low if low is not None else price, "high": high if high is not None else price, "date": date, "prev_close": prev_close, **({"bars": bars} if bars else {})}


# ---------------------------------------------------------------- the seed and the arithmetic
def test_the_seed_holds_the_four_trades_the_pm_gave():
    assert set(TR) == {"MORN", "DIS", "MGNI", "GMAB"} and all(t["status"] == "open" for t in TR.values())
    m, d, g = TR["MORN"], TR["DIS"], TR["MGNI"]
    assert (m["shares"], m["entry"], m["stop"], m["stop_on"], m["buy_point"], m["first_overhead"], m["target"]) == (29, 242.19, 231.82, "trade", 241.11, 251.04, None)
    assert (d["shares"], d["entry"], d["stop"], d["stop_on"], d["buy_point"], d["target"]) == (17, 133.21, 115.11, "close", 133.08, None)
    assert (g["shares"], g["entry"], g["stop"], g["stop_on"], g["buy_point"], g["target"]) == (138, 30.85, 28.61, "trade", 30.85, 34.79)
    assert m["entered_at"] == "Tue 08 Dec 03:07 SGT" and d["entered_at"] == g["entered_at"] == "Tue 08 Dec 22:49 SGT"
    gm = TR["GMAB"]   # PM, 9 Dec: a full 1R by his own choice, over his half-R rule; the buy point is the Daily Scan's own 56.61 check (cited)
    assert (gm["shares"], gm["entry"], gm["stop"], gm["stop_on"], gm["buy_point"], gm["target"], gm["entered_at"]) == (174, 56.82, 53.26, "trade", 56.61, 64.69, "Wed 09 Dec 00:01 SGT")
    assert gm["size_note"].startswith("full 1R ($619) by your choice; volume had not confirmed") and "56.61" in gm["levels_from"] and "Daily Scan" in gm["levels_from"]
    assert len({t["id"] for t in SEED["trades"]}) == 4


def test_risk_at_entry_is_shares_times_entry_minus_stop_and_reads_half_r():
    for tk, usd, lab in (("MORN", 300.73, "½R"), ("DIS", 307.70, "½R"), ("MGNI", 309.12, "½R"), ("GMAB", 619.44, "1R")):
        x = P.mark_trade(TR[tk], q(TR[tk]["entry"]), OPEN, r1=620)
        assert abs(x["risk_usd"] - usd) < 0.01 and abs(x["risk_r"] - usd / 620) < 0.006 and x["risk_label"] == lab, tk
    assert P.risk_label(1.02) == "1R" and P.risk_label(0.31) == "0.31R"


def test_dis_stop_is_over_the_desks_8_percent_cap_and_the_row_says_so():
    x = P.mark_trade(TR["DIS"], q(133.5), OPEN, r1=620)
    assert x["over_cap"] and x["stop_from_entry_pct"] == 13.6 and x["cap_pct"] == 8.0
    assert "13.6% under the entry, over the desk's 8% cap" in x["sentence"]
    assert not P.mark_trade(TR["MGNI"], q(31.0), OPEN, r1=620)["over_cap"]


def test_pnl_in_dollars_and_r_and_the_plain_sentence():
    x = P.mark_trade(TR["MGNI"], q(31.50), OPEN, r1=620)
    assert x["state"] == "open" and x["pnl_usd"] == 89.7 and x["pnl_r"] == 0.14 and x["pnl_pct"] == 2.1 and x["basis"] == "live"
    assert x["stop_dist_pct"] == 9.2 and x["target_dist_pct"] == 10.4
    assert x["sentence"] == "MGNI is 2.1% above entry, +0.14R (+$90); the stop at 28.61 is 9.2% below (0.64R left before the plan's exit at -0.50R); the 34.79 target is 10.4% above."
    y = P.mark_trade(TR["MORN"], q(242.00), OPEN, r1=620)
    assert y["pnl_usd"] == -5.51 and y["sentence"].startswith("MORN is 0.1% below entry, -0.01R (-$6)") and "first overhead at 251.04 is 3.7% above" in y["sentence"]
    z = P.mark_trade(TR["DIS"], q(133.10), OPEN, r1=620)
    assert z["sentence"].startswith("DIS is 0.1% below entry, -0.00R (-$2)")   # the R carries the dollars' sign


# ---------------------------------------------------------------- the stop: a trade under vs a close under
def test_a_trade_stop_is_hit_by_a_trade_under_it_and_stays_flagged():
    x = P.mark_trade(TR["MGNI"], q(28.90, low=28.55), OPEN, r1=620)
    assert x["stop_state"] == "HIT" and x["stop_hit"]["price"] == 28.55 and x["stop_hit"]["at"] == OPEN["at"]
    assert "STOP HIT: it traded under the 28.61 stop on 8 Dec (lowest since 28.55)" in x["sentence"] and "never closes a paper trade" in x["sentence"]
    later = {"phase": "open", "at": "Wed 09 Dec 00:10 SGT", "at_iso": "2026-12-09T00:10:00+08:00"}
    y = P.mark_trade(TR["MGNI"], q(29.40, low=29.30), later, [x], r1=620)    # back above: the hit is carried, with its first time
    assert y["stop_state"] == "HIT" and y["stop_hit"]["at"] == OPEN["at"]
    raised = {**TR["MGNI"], "stop": 28.0}
    assert P.mark_trade(raised, q(29.40, low=29.30), later, [x], r1=620)["stop_state"] == "OK"   # carried on the same stop only


def test_a_close_stop_only_warns_during_the_session_and_is_hit_on_the_close():
    x = P.mark_trade(TR["DIS"], q(114.80, low=114.5), OPEN, r1=620)
    assert x["stop_state"] == "UNDER" and "under the 115.11 stop now" in x["sentence"] and "acts only on the close" in x["sentence"]
    y = P.mark_trade(TR["DIS"], q(116.0, low=114.5), CLOSED, [x], r1=620)    # traded under, closed above: not hit
    assert y["stop_state"] == "OK"
    z = P.mark_trade(TR["DIS"], q(114.9, low=114.5), CLOSED, [x], r1=620)    # closed under: hit on the close
    assert z["stop_state"] == "HIT_CLOSE" and z["stop_hit"]["price"] == 114.9 and "STOP HIT ON THE CLOSE: it closed at 114.90 on 8 Dec" in z["sentence"]
    nxt = P.mark_trade(TR["DIS"], q(117.0, date="2026-12-09", prev_close=114.9), OPEN, r1=620)   # next day, read from the previous close alone
    assert nxt["stop_state"] == "HIT_CLOSE"


# ---------------------------------------------------------------- confirmed on the close
def test_confirmed_on_the_close_waits_for_the_entry_sessions_close():
    assert P.mark_trade(TR["MGNI"], q(31.0), OPEN, r1=620)["confirm"] == {"state": "pending", "session": "2026-12-08"}
    yes = P.mark_trade(TR["MGNI"], q(30.90), CLOSED, r1=620)["confirm"]
    assert yes == {"state": "yes", "session": "2026-12-08", "close": 30.9}
    assert P.mark_trade(TR["DIS"], q(133.0), CLOSED, r1=620)["confirm"]["state"] == "no"
    # MORN: entered in the 7 Dec session (03:07 SGT on 8 Dec); on 8 Dec the quote's previous close (241.05) is that session's close: under 241.11
    m = P.mark_trade(TR["MORN"], q(243.0, prev_close=241.05), OPEN, r1=620)
    assert m["entry_session"] == "2026-12-07" and m["confirm"] == {"state": "no", "session": "2026-12-07", "close": 241.05}
    later = P.mark_trade(TR["MORN"], q(243.0, date="2026-12-10", prev_close=244.0), OPEN, [m], r1=620)   # carried once read
    assert later["confirm"]["state"] == "no"


def test_entry_session_in_new_york():
    assert P.entry_session("2026-12-08T03:07:00+08:00") == "2026-12-07"   # 14:07 New York on Monday
    assert P.entry_session("2026-12-08T22:49:00+08:00") == "2026-12-08"   # 09:49 New York on Tuesday
    assert P.entry_session("2026-12-09T05:30:00+08:00") == "2026-12-09"   # 16:30 New York: after the close, the next session
    assert P.entry_session("2026-12-12T23:00:00+08:00") == "2026-12-14"   # a Saturday: Monday
    assert P.entry_session("2026-12-25T23:00:00+08:00") == "2026-12-28"   # Christmas (Friday): Monday


def test_a_price_from_before_the_entry_is_not_a_mark():
    x = P.mark_trade(TR["DIS"], q(132.94, date="2026-12-07"), CLOSED, r1=620)
    assert x["state"] == "before_entry" and "not marked yet" in x["sentence"] and "pnl_usd" not in x


def test_the_target_is_flagged_when_reached_never_closed():
    x = P.mark_trade(TR["MGNI"], q(34.50, high=34.85), OPEN, r1=620)
    assert x["target_hit"]["price"] == 34.85 and "the 34.79 target was reached (high 34.85)" in x["sentence"] and x["state"] == "open"


def test_the_book_reads_every_bar_since_the_entry():
    bars = [{"d": "2026-12-07", "h": 31, "l": 28.0, "c": 30.25}, {"d": "2026-12-08", "h": 31.2, "l": 28.5, "c": 31.0}, {"d": "2026-12-09", "h": 32.0, "l": 30.6, "c": 31.8}]
    x = P.mark_trade(TR["MGNI"], q(31.8, low=30.6, high=32.0, date="2026-12-09", prev_close=31.0, bars=bars), CLOSED, r1=620)
    assert x["stop_state"] == "HIT" and x["stop_hit"]["on"] == "2026-12-08" and x["stop_hit"]["price"] == 28.5   # the 7 Dec low (before the entry) is not read
    assert x["confirm"] == {"state": "yes", "session": "2026-12-08", "close": 31.0}


def test_a_closed_trade_shows_its_result():
    t = {**TR["MGNI"], "status": "closed", "exit": 32.10, "exit_at": "Thu 10 Dec 01:15 SGT", "exit_reason": "PM's call"}
    x = P.mark_trade(t, q(33.0), OPEN, r1=620)
    assert x["state"] == "closed" and x["pnl_usd"] == 172.5 and x["pnl_r"] == 0.28
    assert x["sentence"] == "MGNI closed at 32.10 (Thu 10 Dec 01:15 SGT): +$173, +0.28R (PM's call)."


def test_the_summary_line_comes_first():
    marks = {t["id"]: P.mark_trade(t, q(t["entry"] + 1), OPEN, r1=620) for t in SEED["trades"]}
    s = P.summarise(SEED["trades"], marks)
    assert s["open"] == 4 and s["marked"] == 4 and s["open_pnl_usd"] == 358.0
    assert s["open_risk_usd"] == 1536.99 and s["open_risk_r"] == 2.48       # the total open risk in R (PM, 9 Dec)
    assert s["headline"] == ("4 paper trades open, together +0.58R (+$358); open risk 2.48R ($1,537) from the entries to the stops; "
                             "if every stop not yet hit is hit from here, the book gives up another 3.05R.")


# ---------------------------------------------------------------- the file: created once, LOUD when missing or unreadable
def test_absent_file_is_created_from_the_seed_only_when_asked(tmp_path):
    d, info = P.load(tmp_path / "paper.json")
    assert info["status"] == "MISSING" and "not on GitHub yet" in info["reason"] and d["trades"] and not (tmp_path / "paper.json").exists()
    d, info = P.load(tmp_path / "paper.json", create=True)
    assert info["status"] == "OK" and info["created"] and json.loads((tmp_path / "paper.json").read_text()) == SEED


def test_unreadable_or_misshapen_file_is_loud_and_marks_nothing(tmp_path):
    (tmp_path / "paper.json").write_text("{not json")
    d, info = P.load(tmp_path / "paper.json", create=True)
    assert d is None and info["status"] == "MISSING" and "could not be read" in info["reason"]
    assert (tmp_path / "paper.json").read_text() == "{not json"   # never overwritten
    b = P.block(d, info, {}, OPEN)
    assert b["status"] == "MISSING" and b["marks"] == {} and b["trades"] is None
    (tmp_path / "paper.json").write_text(json.dumps({"version": 1}))
    assert P.load(tmp_path / "paper.json")[1]["status"] == "MISSING"


def test_no_price_is_partial_and_keeps_the_last_mark(tmp_path):
    first = P.block(SEED, {"status": "OK"}, {"MORN": q(243.0, prev_close=241.05), "DIS": q(133.5), "MGNI": q(31.0), "GMAB": q(57.0)}, OPEN, r1=620)
    nxt = P.block(SEED, {"status": "OK"}, {"MORN": q(243.5), "DIS": None, "MGNI": q(31.1), "GMAB": q(57.2)}, OPEN, prev_block=first, r1=620)
    assert nxt["status"] == "PARTIAL" and "No price for DIS" in nxt["reason"]
    dm = nxt["marks"][TR["DIS"]["id"]]
    assert dm["stale"] and dm["price"] == 133.5 and "this is the mark of Tue 08 Dec 23:40 SGT" in dm["note"]


# ---------------------------------------------------------------- the monitor marks the paper book on every check
NOW = datetime(2026, 12, 8, 15, 40, tzinfo=timezone.utc)   # 10:40 New York, Tuesday 8 Dec
BOOK = {"built_at": "t", "session": "2026-12-07", "stocks": [{"ticker": "AAA", "name": "Aaa", "ref": {"close": 98.0}, "blocked_by": []}],
        "triggers": [{"id": "a1", "ticker": "AAA", "scope": "stock", "role": "acts", "kind": "close_above", "level": 100.0, "valid_until": "2026-12-10", "plain": "p",
                      "sources": ["Entry Scanner"], "texts": ["p"]}]}


def _run(tmp_path, monkeypatch, paper=None, create=False, px=None):
    calls = []
    px = px or {"AAA": 98.5, "MORN": 243.0, "DIS": 133.5, "MGNI": 31.2, "GMAB": 57.1}

    def fake_get(path, tries=3):
        calls.append(path)
        sym = path.split("symbol=")[-1].split("&")[0]
        p = px.get(sym)
        if path.startswith("quote?") and p:
            return [{"price": p, "dayHigh": p + 0.5, "dayLow": p - 0.5, "volume": 1000, "timestamp": int(NOW.timestamp()), "open": p, "previousClose": {"MORN": 241.05}.get(sym, p - 1)}]
        return None
    monkeypatch.setattr(monitor, "_get", fake_get)
    monkeypatch.setattr(monitor, "load_holidays", lambda: {})
    monkeypatch.setattr(monitor.time, "sleep", lambda s: None)
    bp, pp, op = tmp_path / "book.json", tmp_path / "prev.json", tmp_path / "out.json"
    bp.write_text(json.dumps(BOOK))
    if paper is not None:
        (tmp_path / "paper.json").write_text(paper if isinstance(paper, str) else json.dumps(paper))
    st = monitor.run(bp, pp, op, False, now=NOW, create_paper=create)
    return st, calls


def test_the_monitor_marks_every_open_paper_trade_and_keeps_its_own_tally(tmp_path, monkeypatch):
    st, calls = _run(tmp_path, monkeypatch, SEED)
    p = st["paper"]
    assert p["status"] == "OK" and p["phase"] == "open" and p["marked_at"] == "Tue 08 Dec 23:40 SGT" and len(p["trades"]) == 4
    assert {m["ticker"]: m["state"] for m in p["marks"].values()} == {"MORN": "open", "DIS": "open", "MGNI": "open", "GMAB": "open"}
    assert p["marks"][TR["MORN"]["id"]]["confirm"]["state"] == "no"
    assert p["headline"].startswith("4 paper trades open, together ") and "open risk 2.48R ($1,537)" in p["headline"]
    assert sum(1 for c in calls if c.startswith("quote?symbol=MGNI")) == 1                 # one quote per paper name
    assert st["quotes_wanted"] == 1 and st["quotes_missing"] == [] and st["status"] == "OK"  # paper names never count in the trigger checks
    assert json.loads(json.dumps(st))                                                       # the status file stays plain JSON


def test_the_first_run_creates_the_paper_book_from_the_seed(tmp_path, monkeypatch):
    st, _ = _run(tmp_path, monkeypatch, None, create=True)
    assert (tmp_path / "paper.json").exists() and st["paper"]["status"] == "OK" and st["paper"]["created"]
    st2, _ = _run(tmp_path, monkeypatch, None, create=True)   # second run: read, never rewritten
    assert not st2["paper"]["created"]


def test_a_missing_or_broken_paper_book_is_loud_in_the_status_file(tmp_path, monkeypatch):
    st, _ = _run(tmp_path, monkeypatch, None)
    assert st["paper"]["status"] == "MISSING" and st["paper"]["reason"] and st["status"] == "OK"
    st, _ = _run(tmp_path, monkeypatch, "{broken")
    assert st["paper"]["status"] == "MISSING" and "could not be read" in st["paper"]["reason"] and st["paper"]["marks"] == {}


def test_a_closed_trade_is_not_priced(tmp_path, monkeypatch):
    doc = json.loads(json.dumps(SEED))
    doc["trades"][2].update({"status": "closed", "exit": 32.0, "exit_at": "x", "exit_reason": "PM's call"})
    st, calls = _run(tmp_path, monkeypatch, doc)
    assert not any("MGNI" in c for c in calls) and st["paper"]["marks"][TR["MGNI"]["id"]]["state"] == "closed"
    assert "1 closed, together +0.26R (+$159)" in st["paper"]["headline"]


def test_trail_rule_suggests_only_and_raises_only():
    """The trail rule (PM, 11 Dec): breakeven with fees after a close at +1R, under the 21-day average from +2R; a suggestion, raise only."""
    t = {"id": "X", "ticker": "X", "shares": 100, "entry": 50.0, "stop": 48.0, "stop_on": "trade", "buy_point": 49.9,
         "entered_at_iso": "2026-12-08T22:49:00+08:00", "status": "open"}
    hist = [{"d": f"2026-11-{d:02d}", "h": 50, "l": 49, "c": 49.5} for d in range(2, 28)]
    bars = hist + [{"d": "2026-12-08", "h": 51, "l": 49.8, "c": 50.5}, {"d": "2026-12-09", "h": 52.3, "l": 50.4, "c": 52.1}]
    ctx = {"phase": "closed", "at": "Wed 09 Dec 05:20 SGT", "at_iso": "2026-12-09T05:20:00+08:00"}
    m = P.mark_trade(t, {"price": 52.1, "high": 52.3, "low": 50.4, "date": "2026-12-09", "prev_close": 50.5, "bars": bars}, ctx, [], 620.0)
    tr = m["trail"]
    assert tr["step"] == "breakeven" and tr["acts_on"] == "trade"
    assert tr["suggest"] == 50.04   # 50 + 2 x $1.99 minimum fee / 100 shares, rounded up to the cent
    assert t["stop"] == 48.0 and "your call, nothing moves it" in m["sentence"]
    m2 = P.mark_trade({**t, "stop": 50.10, "initial_stop": 48.0}, {"price": 52.1, "high": 52.3, "low": 50.4, "date": "2026-12-09", "prev_close": 50.5, "bars": bars}, ctx, [], 620.0)
    assert m2["trail"]["suggest"] is None and "already at or above" in m2["trail"]["text"]


# ---------------------------------------------------------------- the stop ladder (PM, 14 Dec: better stop triggers and notifications, no hard caps)
def test_stop_ladder_near_close_and_r_left():
    t = {"id": "X1", "ticker": "XX", "shares": 100, "entry": 50.0, "stop": 46.9, "status": "open", "entered_at_iso": "2026-12-08T23:00:00+08:00"}
    near = P.mark_trade(t, q(47.5, low=47.4), OPEN, r1=620)
    assert near["stop_zone"] == "NEAR" and near["r_at_stop"] == -0.5 and near["r_to_stop"] == 0.1
    assert "NEAR THE STOP: the stop at 46.90 is 1.3% below (0.10R left before the plan's exit at -0.50R)" in near["sentence"]
    close = P.mark_trade(t, q(47.1, low=47.0), OPEN, r1=620)
    assert close["stop_zone"] == "CLOSE" and "VERY CLOSE TO THE STOP" in close["sentence"]
    s = P.summarise([t], {"X1": close})
    assert s["near_stop"] == [{"id": "X1", "ticker": "XX", "zone": "CLOSE", "dist_pct": 0.4, "r_to_stop": 0.03}]
    assert "near the stop: XX 0.4% away (0.03R left)" in s["headline"]


def test_hit_and_still_open_counts_sessions_and_r_beyond_plan_and_keeps_the_first_breach():
    t = {"id": "M1", "ticker": "MM", "shares": 29, "entry": 242.19, "stop": 231.82, "status": "open", "entered_at_iso": "2026-12-08T03:07:00+08:00"}
    fri = {"phase": "open", "at": "Sat 12 Dec 03:49 SGT", "at_iso": "2026-12-12T03:49:00+08:00"}
    m1 = P.mark_trade(t, q(230.84, low=230.5, date="2026-12-11"), fri, r1=620)
    assert m1["stop_hit"]["on"] == "2026-12-11" and m1["hit_sessions"] == 1
    mon = {"phase": "open", "at": "Mon 14 Dec 23:27 SGT", "at_iso": "2026-12-14T23:27:00+08:00"}
    m2 = P.mark_trade(t, q(225.93, low=224.07, date="2026-12-14"), mon, priors=[m1], r1=620)
    assert m2["stop_hit"]["on"] == "2026-12-11" and m2["stop_hit"]["at"] == "Sat 12 Dec 03:49 SGT" and m2["stop_hit"]["low_since"] == 224.07
    assert m2["hit_sessions"] == 2 and m2["r_at_stop"] == -0.49 and m2["pnl_r"] == -0.76 and m2["beyond_plan_r"] == -0.28
    assert "through it for 2 sessions; the plan's exit was -0.49R, it is -0.76R now: 0.28R given up beyond the plan" in m2["sentence"]
    s = P.summarise([t], {"M1": m2})
    assert s["hit_open"][0]["sessions"] == 2 and s["beyond_plan_r"] == -0.28
    assert "STOP HIT and still open: MM (2 sessions, 0.28R beyond its plan): 0.28R ($171) given up beyond the plan's exits so far, and closing is your call" in s["headline"]


def test_a_moved_hit_day_is_repaired_from_the_first_check_time():
    """Before 14 Dec the hit day moved to the latest day (MORN read 14 Dec); the first check's time (Sat 12 Dec 03:49 SGT) puts it back on 11 Dec."""
    t = {"id": "M1", "ticker": "MM", "shares": 29, "entry": 242.19, "stop": 231.82, "status": "open", "entered_at_iso": "2026-12-08T03:07:00+08:00"}
    old = {"id": "M1", "stop": 231.82, "stop_on": "trade", "state": "open", "stop_state": "HIT", "stop_hit": {"on": "2026-12-14", "price": 224.07, "at": "Sat 12 Dec 03:49 SGT"}}
    mon = {"phase": "open", "at": "Mon 14 Dec 23:27 SGT", "at_iso": "2026-12-14T23:27:00+08:00"}
    m = P.mark_trade(t, q(225.93, low=224.07, date="2026-12-14"), mon, priors=[old], r1=620)
    assert m["stop_hit"]["on"] == "2026-12-11" and m["hit_sessions"] == 2


# ---------------------------------------------------------------- a session no run settled is settled by a later run (11 Dec was missed)
def test_catch_up_settles_a_missed_session():
    hol = {}
    prev = {"settled_session": "2026-12-10"}
    mon_early = datetime(2026, 12, 14, 12, 5, tzinfo=timezone.utc)      # Mon 07:05 ET: closed, before the premarket
    ph = monitor.catch_up(monitor.market_phase(mon_early, hol), prev, mon_early, hol)
    assert ph == {"phase": "settle", "session_date": "2026-12-11", "minutes": None, "catch_up": True}
    fri_late = datetime(2026, 12, 11, 21, 50, tzinfo=timezone.utc)      # Fri 16:50 ET: after the settling window
    assert monitor.catch_up(monitor.market_phase(fri_late, hol), prev, fri_late, hol)["session_date"] == "2026-12-11"
    done = {"settled_session": "2026-12-11"}
    assert monitor.catch_up(monitor.market_phase(mon_early, hol), done, mon_early, hol)["phase"] == "closed"
    fri_open = datetime(2026, 12, 11, 18, 0, tzinfo=timezone.utc)       # during the session: never a catch-up
    assert monitor.catch_up(monitor.market_phase(fri_open, hol), prev, fri_open, hol)["phase"] == "open"
