"""The held book (PM, 18 Dec 2026): a held name is never read as an entry; every held name gets a management read, alerts with stable ids,
and premarket confirm cards. Run: python -m pytest aqev2/triggers/tests -q   (made-up bars, no network)."""
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import held as H  # noqa: E402
import monitor  # noqa: E402
import paper as P  # noqa: E402
import tier as T  # noqa: E402

HAS = {"id": "HAS-20261209-0324", "ticker": "HAS", "shares": 61, "entry": 115.74, "entered_at": "Wed 09 Dec 03:24 SGT", "entered_at_iso": "2026-12-09T03:24:00+08:00",
       "stop": 110.74, "stop_on": "trade", "buy_point": 114.95, "target": None, "first_overhead": None, "status": "open"}
# HAS's real closes, 17 Nov to 17 Dec 2026 (FMP), the case that started the build
HAS_CLOSES = [("2026-11-06", 118.91), ("2026-11-09", 120.92), ("2026-11-10", 121.82), ("2026-11-11", 124.02), ("2026-11-12", 121.48), ("2026-11-13", 120.55),
              ("2026-11-16", 121.02), ("2026-11-17", 118.35), ("2026-11-18", 118.64), ("2026-11-19", 114.71), ("2026-11-20", 112.41), ("2026-11-23", 113.53),
              ("2026-11-24", 112.24), ("2026-11-25", 110.58), ("2026-11-27", 109.09), ("2026-11-30", 112.06), ("2026-12-01", 110.70), ("2026-12-02", 113.00),
              ("2026-12-03", 111.86), ("2026-12-04", 112.62), ("2026-12-07", 114.04), ("2026-12-08", 117.08), ("2026-12-09", 120.20), ("2026-12-10", 117.33),
              ("2026-12-11", 118.85), ("2026-12-14", 117.73), ("2026-12-15", 116.12), ("2026-12-16", 117.90), ("2026-12-17", 115.15)]


def _bars(closes, low_off=1.0):
    return [{"d": d, "h": c + 1, "l": c - low_off, "c": c} for d, c in closes]


def _pos(t):
    return H.positions({"trades": [t]}, None)[0]


def _sessions(start, n):
    d, out = date.fromisoformat(start), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def test_has_at_the_17_dec_close_reads_failing_with_a_giveback_alert():
    x = H.read(_pos(HAS), _bars(HAS_CLOSES), phase="closed", r1=620.0)
    assert x["state"] == "failing"
    assert x["sentence"].startswith("HAS: the trade is failing; the stop is the exit; it gave back all of its +0.44R book gain (+0.89R on its own risk, best close 120.20)")
    assert (x["best_r_book"], x["best_r_own"], x["pnl_r_book"], x["pnl_r_own"]) == (0.44, 0.89, -0.06, -0.12)
    assert (x["ma10"], x["ma21"], x["close_vs_ma10"], x["close_vs_ma21"]) == (116.7, 114.56, "below", "above")   # the true 21-day average: above it
    assert x["sessions_held"] == 8 and x["stop_dist_pct"] == 3.8
    assert "giveback" in x["flags"] and "ma21" not in x["flags"] and "stalled" not in x["flags"]   # it got to +0.89R: a giveback, not a stall
    ids = [a["id"] for a in x["alerts"]]
    assert ids == ["giveback-HAS-20261209-0324"]
    tr = x["trail"]
    assert tr["step"] == "none" and not tr["moved"] and tr["next_level"] == 120.74 and "breakeven" in tr["next_text"]


def test_alert_ids_are_stable_across_checks_and_the_ma21_run_starts_a_new_id():
    t = {**HAS, "id": "T1", "ticker": "TTT", "entry": 100.0, "stop": 95.0, "entered_at_iso": "2026-11-30T23:00:00+08:00"}
    days = _sessions("2026-10-26", 30)
    up = [100 + i * 0.5 for i in range(25)]
    closes = list(zip(days, up + [105.0, 104.0, 103.0, 102.0, 101.0]))   # 5 down closes: under its 21-day average from some day
    a = [a for a in H.read(_pos(t), _bars(closes), r1=620.0)["alerts"] if a["kind"] == "ma21"]
    assert len(a) == 1
    run_id = a[0]["id"]
    assert run_id.startswith("ma21-T1-")
    # a live check the next session: the finished bars are the same, so the id is the same
    b = [a for a in H.read(_pos(t), _bars(closes), px=100.5, px_date="2026-12-07", phase="open", r1=620.0)["alerts"] if a["kind"] == "ma21"]
    assert b[0]["id"] == run_id
    # one more close under: same run, same id
    more = closes + [("2026-12-07", 100.0)]
    assert [a for a in H.read(_pos(t), _bars(more), r1=620.0)["alerts"] if a["kind"] == "ma21"][0]["id"] == run_id
    # a close back above, then under again: a new run, a new id
    back = more + [("2026-12-08", 120.0), ("2026-12-09", 90.0)]
    c = [a for a in H.read(_pos(t), _bars(back), r1=620.0)["alerts"] if a["kind"] == "ma21"]
    assert c and c[0]["id"] == "ma21-T1-2026-12-09"
    # the block carries the first time an alert was seen
    hb1 = H.block([_pos(t)], {"TTT": _bars(closes)}, {}, {"phase": "closed", "at": "first"}, r1=620.0)
    hb2 = H.block([_pos(t)], {"TTT": _bars(closes)}, {}, {"phase": "closed", "at": "second"}, prev=hb1, r1=620.0)
    a1 = {a["id"]: a for a in hb1["alerts"]}
    a2 = {a["id"]: a for a in hb2["alerts"]}
    assert a1.keys() == a2.keys() and all(a2[k]["first_seen_at"] == "first" and not a2[k]["first_seen"] for k in a2)


def test_a_run_under_the_21_day_that_began_before_the_entry_is_not_a_push():
    """VNT, 25 Dec 2026: pushed three minutes after the entry, about closes since 10 Dec."""
    bars = _bars(list(zip(_sessions("2026-11-02", 28), [100.0] * 25 + [90.0] * 3)))
    run = bars[25]["d"]
    get = lambda d: [a for a in H.read(_pos({**HAS, "id": "V1", "ticker": "VVV", "entry": 90.0, "stop": 85.0, "entered_at_iso": d + "T23:59:00+08:00"}), bars, r1=620.0)["alerts"] if a["kind"] == "ma21"][0]  # noqa: E731
    assert get(bars[27]["d"])["before_entry"] is True and get(run)["before_entry"] is False


def test_a_breakout_that_went_nowhere_after_five_sessions_is_stalled():
    t = {**HAS, "id": "S1", "ticker": "STL", "entry": 50.0, "stop": 48.0, "entered_at_iso": "2026-12-10T23:00:00+08:00"}
    days = _sessions("2026-11-09", 30)
    closes = [(d, 49.0 + (0.02 * i)) for i, d in enumerate(days[:24])] + [(d, 50.3) for d in days[24:]]   # 5 sessions held from 10 Dec at +0.15R
    x = H.read(_pos(t), _bars(closes, low_off=0.2), r1=620.0)
    assert x["sessions_held"] >= 5 and x["stalled"] and x["state"] == "stalled" and "gone nowhere after" in x["sentence"]
    early = closes[:26]
    y = H.read(_pos(t), _bars(early, low_off=0.2), r1=620.0)
    assert not y["stalled"]


def test_near_stop_and_stop_hit_flags():
    t = {**HAS, "id": "N1", "ticker": "NNN", "entry": 100.0, "stop": 98.6, "entered_at_iso": "2026-12-15T23:00:00+08:00"}
    days = _sessions("2026-11-09", 30)
    closes = [(d, 100.0) for d in days[:-1]] + [(days[-1], 99.8)]
    x = H.read(_pos(t), _bars(closes, low_off=0.1), r1=620.0)
    assert x["near_stop"] and "near_stop" in x["flags"] and x["stop_dist_pct"] == 1.2
    m = {"stop_state": "HIT", "stop_hit": {"price": 98.2}, "trail": {}}
    y = H.read(_pos(t), _bars(closes, low_off=0.1), mark=m, r1=620.0)
    assert y["state"] == "stop hit" and "stop_hit" in y["flags"] and not y["near_stop"]


def test_the_trail_rule_is_described_as_it_is_never_changed():
    tr = {"step": "breakeven", "breakeven": 100.3, "ma21": 104.0}
    lv, txt = H.next_step(tr, 100.0, 5.0, 100.3)
    assert lv == 110.0 and "+2R" in txt and "21-day average (now 104.00)" in txt
    lv, txt = H.next_step({"step": "trail21", "ma21": 52.32}, 53.5, 3.44, 53.55)
    assert "still under the 53.55 stop" in txt and "until the 21-day average rises above 53.55" in txt
    lv, txt = H.next_step({"step": "trail21", "ma21": 60.0}, 53.5, 3.44, 53.55)
    assert lv is None and "trails the 21-day average (now 60.00)" in txt
    assert (P.TRAIL_BE_R, P.TRAIL_MA_R, P.TRAIL_MA_DAYS) == (1.0, 2.0, 21)   # the PM's 11 Dec rule, untouched


def test_a_held_name_is_never_scored_as_an_entry():
    book = {"triggers": [{"id": "p1", "ticker": "HAS", "scope": "stock", "role": "acts", "kind": "price_below", "level": 115.61, "valid_until": "2026-12-31",
                          "sources": ["Desk standard levels (no set-up on the chart)"], "plain": "pullback"}],
            "stocks": [{"ticker": "HAS", "ref": {"close": 115.15}, "blocked_by": []}]}
    items = {"p1": {"state": "UNDERCUT", "price": 112.31, "dist_pct": -2.9, "label": "Undercut"}}
    plain = T.compute_names(book, items, {}, "now", "2026-12-18T14:31:55+00:00", "2026-12-18")
    assert plain["HAS"]["tier"] == "ready" and plain["HAS"]["word"] == "At pullback"   # the entry read the PM saw on 17-18 Dec
    hr = {"HAS": {"ticker": "HAS", "state": "failing", "flags": ["giveback"], "sentence": "HAS: the trade is failing; the stop is the exit; ..."}}
    got = T.compute_names(book, items, {}, "now", "2026-12-18T14:31:55+00:00", "2026-12-18", held=hr)["HAS"]
    assert got["tier"] == "held" and got["word"] == "Held" and got["reason"].startswith("HAS: the trade is failing")
    assert got["levels_read"]["word"] == "At pullback" and got["held_state"] == "failing" and "GO" not in got["word"]
    # a tier change into "held" is logged with the management sentence, never as a GO
    again = T.compute_names(book, items, {"HAS": plain["HAS"]}, "later", "2026-12-18T15:00:00+00:00", "2026-12-18", held=hr)["HAS"]
    assert again["changes"][-1]["to"] == "held" and again["changes"][-1]["reason"].startswith("HAS: the trade is failing")


def test_real_positions_from_the_journal_are_held_too_and_shorts_are_said():
    j = {"status": "OK", "latest_date": "2026-12-08", "open_positions": [
        {"ticker": "BB", "qty": 700.0, "entry": 10.7641714, "entry_date": "2026-12-08", "stop_live_broker": 10.4, "mark_price": 11.05},
        {"ticker": "SPCX", "qty": -68.0, "entry": 140.11, "entry_date": "2026-11-11", "stop_live_broker": 142.45}]}
    pos = H.positions(None, j)
    assert [(p["ticker"], p["book"], p["id"]) for p in pos] == [("BB", "real", "real-BB-2026-12-08"), ("SPCX", "real", "real-SPCX-2026-11-11")]
    days = _sessions("2026-11-09", 25)
    x = H.read(pos[0], _bars([(d, 11.0) for d in days], low_off=0.05), r1=620.0)
    assert x["status"] == "OK" and x["own_risk_basis"] == "its stop" and x["r_per_share"] == 0.3642
    s = H.read(pos[1], _bars([(d, 140.0) for d in days]), r1=620.0)
    assert s["status"] == "MISSING" and "long trades only" in s["sentence"]
    assert H.journal_info({"status": "UNAVAILABLE", "reason": "x"})["status"] == "MISSING"


def test_premarket_cards_ask_for_a_confirm_and_never_write_an_empty_card():
    x = H.read(_pos(HAS), _bars(HAS_CLOSES), r1=620.0)
    hb = H.block([_pos(HAS)], {"HAS": _bars(HAS_CLOSES)}, {}, {"phase": "closed", "at": "a"}, r1=620.0)
    pc = H.premarket_cards(hb, "2026-12-18", "Fri 18 Dec 21:00 SGT", "2026-12-18T13:00:00+00:00")
    c = pc["cards"][0]
    assert c["id"] == "confirm-HAS-20261209-0324-2026-12-18" and pc["push_id"] == "premarket-2026-12-18"
    assert c["ask"] == "Confirm stop 110.74 for HAS?" and not c["change"] and c["proposed_stop"] == 110.74
    assert [f["kind"] for f in c["flags"]] == ["giveback"] and c["reason"].startswith("HAS: stop 110.74 stays under the existing trail rule (paper.py, agreed 11 Dec; not changed here); a close at or above 120.74")
    assert x["last_close"] == c["last_close"] == 115.15
    # the trail rule proposing a raise: the card says so and asks for the new stop
    t = {**HAS, "id": "U1", "ticker": "UPP", "entry": 100.0, "stop": 95.0, "entered_at_iso": "2026-12-01T23:00:00+08:00"}
    days = _sessions("2026-11-02", 30)
    closes = [(d, 99.0) for d in days[:-3]] + [(d, 106.0) for d in days[-3:]]
    hb2 = H.block([_pos(t)], {"UPP": _bars(closes, low_off=0.5)}, {}, {"phase": "closed", "at": "a"}, r1=620.0)
    c2 = H.premarket_cards(hb2, "2026-12-18", "t", "t")["cards"][0]
    assert c2["change"] and c2["proposed_stop"] == 100.07 and c2["ask"] == "Confirm stop 100.07 for UPP?" and "proposes raising the stop from 95.00 to 100.07" in c2["reason"] and "existing trail rule" in c2["reason"]
    # missing inputs are LOUD, never an empty card
    miss = H.premarket_cards({"status": "MISSING", "reason": "no book", "names": []}, "2026-12-18", "t", "t")
    assert miss["status"] == "MISSING" and miss["cards"] == [] and "not read" in miss["headline"]
    nb = H.block([_pos(HAS)], {}, {}, {"phase": "closed", "at": "a"}, r1=620.0)
    pc3 = H.premarket_cards(nb, "2026-12-18", "t", "t")
    assert pc3["cards"] == [] and pc3["status"] == "PARTIAL" and pc3["not_carded"][0]["ticker"] == "HAS"


def test_a_raised_stop_is_never_hit_by_bars_from_before_the_raise():
    alks = {"id": "ALKS-20261211-2318", "ticker": "ALKS", "shares": 90, "entry": 53.5, "entered_at_iso": "2026-12-11T23:18:00+08:00", "stop": 53.55, "initial_stop": 50.06,
            "stop_on": "trade", "buy_point": 52.47, "status": "open",
            "levels_from": "stop 50.06 the scanner's stop; stop raised from 50.06 to 53.55 (breakeven with fees, the trail rule) on the PM's word, Thu 17 Dec 22:38 SGT (via the alerts session)"}
    assert P.stop_session(alks, "2026-12-11") == "2026-12-17"
    # ALKS's real bars (FMP): lows of 50.86 (11 Dec), 53.23 (14 Dec) and 52.83 (15 Dec) are all under 53.55, but all BEFORE the raise on 17 Dec
    bars = [{"d": "2026-12-11", "h": 54.33, "l": 50.86, "c": 53.45}, {"d": "2026-12-14", "h": 54.65, "l": 53.23, "c": 53.34},
            {"d": "2026-12-15", "h": 54.58, "l": 52.83, "c": 53.39}, {"d": "2026-12-16", "h": 69.02, "l": 60.48, "c": 67.91}, {"d": "2026-12-17", "h": 69.49, "l": 67.39, "c": 69.01}]
    q = {"price": 69.01, "high": 69.49, "low": 67.39, "date": "2026-12-17", "prev_close": 67.91, "bars": bars}
    m = P.mark_trade(alks, q, {"phase": "closed", "at": "x"}, [], 620.0)
    assert m["stop_state"] == "OK" and m["stop_dist_pct"] == 22.4
    # the 22:55 SGT status on 18 Dec carried "STOP HIT ... low 50.86 on 11 Dec": that carried hit is dropped (it is from before the raise)
    old = {**m, "stop_state": "HIT", "stop_hit": {"on": "2026-12-11", "price": 50.86, "at": "Fri 18 Dec 22:55 SGT"}}
    live = {"price": 68.8, "high": 69.3, "low": 68.1, "date": "2026-12-18", "prev_close": 69.01}
    m2 = P.mark_trade(alks, live, {"phase": "open", "at": "y"}, [old], 620.0)
    assert m2["stop_state"] == "OK" and "STOP HIT" not in m2["sentence"]
    # stop_set_at_iso, when a raise writes it, wins over the note
    assert P.stop_session({**alks, "stop_set_at_iso": "2026-12-16T23:00:00+08:00"}, "2026-12-11") == "2026-12-16"
    # a trade under the raised stop AFTER the raise is still a hit
    assert P.mark_trade(alks, {**live, "low": 53.4, "price": 54.0}, {"phase": "open", "at": "z"}, [old], 620.0)["stop_state"] == "HIT"
    # a raise with no date in hand: only the current quote's own session is tested
    nodate = {**alks, "levels_from": "stop raised by hand"}
    assert P.stop_session(nodate, "2026-12-11") is None
    assert P.mark_trade(nodate, q, {"phase": "closed", "at": "x"}, [], 620.0)["stop_state"] == "OK"
    # the first stop is still tested on every bar after the entry day (that day: only prices after the entry, PM 24 Dec)
    first = {**alks, "stop": 53.0, "initial_stop": None}
    assert P.mark_trade(first, q, {"phase": "closed", "at": "x"}, [], 620.0)["stop_state"] == "HIT"


def test_the_21_day_average_comes_from_the_held_names_history_not_an_old_mark():
    t = {**HAS}
    q = {"price": 115.15, "high": 116.0, "low": 114.46, "date": "2026-12-17", "prev_close": 117.9, "hist": _bars(HAS_CLOSES)}
    old = {"trail": {"entry": 115.74, "risk_per_share": 5.0, "best_close": 120.2, "ma21": 115.5}}   # the stale mark the settle run used to fall back to
    m = P.mark_trade(t, q, {"phase": "closed", "at": "x"}, [old], 620.0)
    assert m["trail"]["ma21"] == 114.56 and m["trail"]["best_close"] == 120.2


def test_fmp_bars_drop_the_part_day_bar_while_open():
    rows = [{"date": "2026-12-18", "close": 109.4, "high": 112.6, "low": 108.8}, {"date": "2026-12-17", "close": 115.15, "high": 119.3, "low": 114.5}]
    assert [b["d"] for b in H.bars_from_fmp(rows)] == ["2026-12-17", "2026-12-18"]
    assert [b["d"] for b in H.bars_from_fmp(rows, before="2026-12-18")] == ["2026-12-17"]


NOW_PRE = datetime(2026, 12, 18, 13, 2, tzinfo=timezone.utc)    # 08:02 New York: the first premarket check (21:02 SGT)
NOW_OPEN = datetime(2026, 12, 18, 15, 0, tzinfo=timezone.utc)   # 10:00 New York


def _run(tmp_path, monkeypatch, now, book_extra=None):
    calls = []

    def fake_get(path, tries=3):
        calls.append(path)
        sym = path.split("symbol=")[-1].split("&")[0]
        if path.startswith("historical-price-eod/full") and sym == "HAS":
            return [{"date": d, "close": c, "high": c + 1, "low": c - 1, "volume": 1, "open": c} for d, c in reversed(HAS_CLOSES)]
        if path.startswith("quote?") and sym == "HAS":
            return [{"price": 112.3, "dayHigh": 113.0, "dayLow": 111.9, "volume": 1, "timestamp": int(now.timestamp()), "open": 112.5, "previousClose": 115.15}]
        if path.startswith("aftermarket-quote") and sym == "HAS":
            return [{"bidPrice": 114.0, "askPrice": 114.2, "timestamp": int(now.timestamp() * 1000)}]
        return None
    monkeypatch.setattr(monitor, "_get", fake_get)
    monkeypatch.setattr(monitor, "load_holidays", lambda: {})
    book = {"built_at": "t", "session": "2026-12-17", "funnel_gate": {"status": "OK", "money": {"status": "OK"}},
            "stocks": [{"ticker": "HAS", "name": "Hasbro", "ref": {"close": 115.15, "close_date": "2026-12-17"}, "blocked_by": []}],
            "triggers": [{"id": "p1", "ticker": "HAS", "scope": "stock", "role": "acts", "kind": "price_below", "level": 115.61, "valid_until": "2026-12-31",
                          "plain": "pullback", "sources": ["Desk standard levels (no set-up on the chart)"], "texts": ["pullback"]}],
            "held_book": {"real_positions": [], "sources": {"journal": {"status": "OK", "reason": None}}}, **(book_extra or {})}
    bp, pp, op, paper = tmp_path / "book.json", tmp_path / "prev.json", tmp_path / "out.json", tmp_path / "paper.json"
    bp.write_text(json.dumps(book))
    paper.write_text(json.dumps({"version": 1, "trades": [HAS]}))
    st = monitor.run(bp, pp, op, False, now=now, paper_path=paper, reference=False, list_path=tmp_path / "no_list.json")
    return st, calls


def test_the_monitor_reads_the_held_book_live_and_never_scores_has_as_an_entry(tmp_path, monkeypatch):
    st, calls = _run(tmp_path, monkeypatch, NOW_OPEN)
    hb = st["held_book"]
    assert hb["status"] == "OK" and hb["tickers"] == ["HAS"]
    x = hb["names"][0]
    assert x["price_basis"] == "live" and x["price"] == 112.3 and x["ma21"] == 114.56 and x["last_close"] == 115.15 and x["under_ma21_now"]
    assert [a["id"] for a in hb["alerts"]] == ["giveback-HAS-20261209-0324"]
    assert [p["id"] for p in st["pushes"]["items"] if p["kind"] == "held_book"] == ["giveback-HAS-20261209-0324"]   # pushed once (PROCESS.md 4)
    # one history call per held name while open, ~60 days back
    hist = [c for c in calls if c.startswith("historical-price-eod/full?symbol=HAS")]
    assert len(hist) == 1 and "from=2026-10-19" in hist[0]
    assert st["paper"]["marks"]["HAS-20261209-0324"]["trail"]["ma21"] == 114.56   # the known bug: the paper trail now has its 21-day average
    assert "premarket_confirm" not in st


def test_the_premarket_check_writes_one_confirm_card_per_open_trade(tmp_path, monkeypatch):
    st, calls = _run(tmp_path, monkeypatch, NOW_PRE)
    assert st["phase"] == "premarket"
    pc = st["premarket_confirm"]
    assert pc["status"] == "OK" and pc["push_id"] == "premarket-2026-12-18" and len(pc["cards"]) == 1
    c = pc["cards"][0]
    assert c["id"] == "confirm-HAS-20261209-0324-2026-12-18" and c["ask"] == "Confirm stop 110.74 for HAS?" and c["last_close"] == 115.15
    # the end-of-day call for a held name asks for the longer window; no extra call
    eod = [c for c in calls if c.startswith("historical-price-eod/full?symbol=HAS")]
    assert len(eod) == 1 and "from=2026-10-19" in eod[0]
    # the next check of the same day keeps the cards (same ids), so a dispatcher sends one push
    (tmp_path / "prev.json").write_text(json.dumps(st))
    st2 = monitor.run(tmp_path / "book.json", tmp_path / "prev.json", tmp_path / "out.json", False, now=NOW_OPEN, paper_path=tmp_path / "paper.json", reference=False, list_path=tmp_path / "no_list.json")
    assert st2["premarket_confirm"]["cards"][0]["id"] == c["id"]


def test_the_workflow_runs_at_13_utc_on_weekdays():
    wf = (Path(__file__).resolve().parents[3] / ".github" / "workflows" / "triggers-monitor.yml").read_text(encoding="utf-8")
    line = next(ln for ln in wf.splitlines() if "cron:" in ln)
    minute, hour, _, _, dow = line.split("'")[1].split()
    lo, hi = (int(x) for x in hour.split("-"))
    assert minute == "*/5" and lo <= 12 and hi >= 13 and dow == "1-5"   # 08:00 New York is 13:00 UTC in winter, 12:00 UTC in summer


def test_a_hit_stop_is_one_stop_alert_with_a_stable_id_its_first_time_and_says_how_far_under():
    """19 Dec items 6, 11, 14: kind "stop", id stop-<trade_id>-<stop>, pushed once (first_seen only on the first check), `at` = ISO SGT of the check
    it first fired; the sentence says how far UNDER the stop, never "above"; the monitor never closes a trade."""
    t = {**HAS, "id": "S1", "ticker": "SSS", "entry": 100.0, "stop": 98.6, "entered_at_iso": "2026-12-15T23:00:00+08:00"}
    days = _sessions("2026-11-09", 30)
    closes = [(d, 100.0) for d in days[:-1]] + [(days[-1], 98.9)]
    m = {"stop_state": "HIT", "stop_hit": {"price": 98.2}, "trail": {}}
    c1 = {"phase": "open", "at": "first", "at_iso": "2026-12-18T14:40:00+00:00"}
    c2 = {"phase": "open", "at": "second", "at_iso": "2026-12-18T15:10:00+00:00"}
    hb1 = H.block([_pos(t)], {"SSS": _bars(closes, low_off=0.1)}, {}, c1, marks={"S1": m}, r1=620.0)
    hb2 = H.block([_pos(t)], {"SSS": _bars(closes, low_off=0.1)}, {}, c2, marks={"S1": m}, prev=hb1, r1=620.0)
    a1 = [a for a in hb1["alerts"] if a["kind"] == "stop"]
    a2 = [a for a in hb2["alerts"] if a["kind"] == "stop"]
    assert len(a1) == 1 and a1[0]["id"] == "stop-S1-98.60" and a1[0]["first_seen"] and a1[0]["at"] == "2026-12-18T22:40:00+08:00"
    assert a2[0]["id"] == a1[0]["id"] and not a2[0]["first_seen"] and a2[0]["at"] == a1[0]["at"]
    assert "never closes a trade" in a1[0]["text"] and "under" in a1[0]["text"]
    s = hb1["names"][0]["sentence"]
    assert "it traded 98.20, 0.4% under the 98.60 stop" in s and "above the 98.60 stop" not in s


def test_the_premarket_push_is_one_line_under_200_characters_and_never_says_stalled():
    cards = [{"ticker": f"T{i}", "change": i % 2 == 0, "proposed_stop": 10.0 + i,
              "flags": [{"kind": "stalled", "text": "x"}, {"kind": "giveback", "text": "y"}, {"kind": "near_stop", "text": "z"}]} for i in range(30)]
    txt = H.push_text({"cards": cards, "not_carded": [{"ticker": "Q"}]})
    assert len(txt) < 200 and "\n" not in txt and "stall" not in txt.lower() and txt.startswith("30 stops to confirm")


def test_the_premarket_push_names_a_trade_bought_for_tonight():
    """22 Dec 2026: GKOS and GD were on the paper book, but the push only said "6 held stops to confirm"."""
    exb = {"count": 1, "names": [{"ticker": "A", "premarket": {"state": "waiting for the take-back"}}]}
    nc = [{"ticker": t, "first_session": True} for t in ("GKOS", "GD")]
    t = monitor.premarket_text(exb, {"cards": [{}] * 6, "not_carded": nc}, "Health: OK.")
    assert t == "Tonight's Execution List: 1 name (1 need a take-back). 6 held stops to confirm, GD, GKOS new tonight. Health: OK."
    assert "New tonight: GD, GKOS." in monitor.premarket_text(exb, {"cards": [], "not_carded": nc}, "Health: OK.")
    assert "new tonight" not in monitor.premarket_text(exb, {"cards": [{}], "not_carded": [{"ticker": "X", "first_session": False}]}, "Health: OK.")
