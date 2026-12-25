"""THE DAILY PROCESS end to end in the monitor (aqev2/PROCESS.md: one list, one check, one push). Made-up list, bars and clock; no network.
  - the list is dist/execution_list.json from the close before; missing or stale is an ALARM push, never an empty list
  - the premarket check reads every list name and sends ONE premarket push with one health clause
  - the session check: a GO is pushed at once (one level, one push, under 200 characters); a held signal is NOT pushed
  - held-book alerts are pushed once each, ever; a late monitor is an alarm
  - the settle run scores every GO (go_record.py); a GO that cannot be scored is LOUD
Run: python -m pytest aqev2/triggers/tests -q"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import go_record as GR  # noqa: E402
import monitor  # noqa: E402

PRE = datetime(2026, 12, 18, 13, 5, tzinfo=timezone.utc)      # 08:05 New York (21:05 SGT)
OPEN = datetime(2026, 12, 18, 14, 46, tzinfo=timezone.utc)    # 09:46 New York: the 09:30, 09:35 and 09:40 candles are finished
SETTLE = datetime(2026, 12, 18, 21, 10, tzinfo=timezone.utc)  # 16:10 New York
LIST = {"status": "OK", "reason": None, "session": "2026-12-17", "headline": "2 names on tonight's Execution List by his rules: AAA, BBB (the 2026-12-17 close).",
        "count": 2, "his_count": 2, "names": [
            {"ticker": "AAA", "on_his_rules": True, "tag": None, "line": 100.0, "skip_floor": 98.0, "setup": {"name": "Momentum breakout", "status": "READY", "buy": 100.0},
             "breaks": [{"name": "the flag line", "level": 100.0, "cite": "PB 478"}], "supports": [], "range": 2.0, "ema50": 95.0, "avg_vol": 1e6,
             "stop_rule": "the day's low", "reads": {"weather": "risk off"}},
            {"ticker": "BBB", "on_his_rules": True, "tag": None, "line": 50.0, "skip_floor": 49.0, "setup": {"name": "VCP", "status": "READY", "buy": 50.0},
             "breaks": [{"name": "the buy point", "level": 50.0, "cite": "VCP"}], "supports": [], "range": 0.5, "ema50": 40.0, "avg_vol": 1e6,
             "stop_rule": "the day's low", "reads": {"weather": "risk off"}}]}
REG = {"AAA": [("09:30", 99.0, 100.2, 98.9, 99.8), ("09:35", 99.8, 100.9, 99.5, 100.6), ("09:40", 100.6, 101.0, 100.3, 100.9)],
       "BBB": [("09:30", 49.0, 50.4, 48.0, 50.3), ("09:35", 50.3, 50.5, 50.1, 50.4), ("09:40", 50.4, 50.6, 50.2, 50.5)]}


def _rows(day, bars):
    return [{"date": f"{day} {t}:00", "open": o, "high": h, "low": lo, "close": c, "volume": 1000} for t, o, h, lo, c in reversed(bars)]


def _run(tmp_path, monkeypatch, now, lst=LIST, prev=None, extra=None):
    calls = []

    def fake_get(path, tries=3):
        calls.append(path)
        sym = path.split("symbol=")[-1].split("&")[0]
        if path.startswith("historical-chart/5min") and "extended=true" in path:
            return _rows("2026-12-18", [("08:00", 101.0, 101.2, 100.8, 101.1)]) if sym == "AAA" else []
        if path.startswith("historical-chart/5min"):
            return _rows("2026-12-18", REG.get(sym, []) + ((extra or {}).get(sym) or []))
        if path.startswith("historical-price-eod/full"):
            return [{"date": "2026-12-18", "open": 99.0, "high": 101.5, "low": 98.9, "close": 101.2, "volume": 1}]
        return None
    monkeypatch.setattr(monitor, "_get", fake_get)
    monkeypatch.setattr(monitor, "load_holidays", lambda: {})
    monkeypatch.setattr(monitor.time, "sleep", lambda s: None)
    bp, pp, op, lp = tmp_path / "book.json", tmp_path / "prev.json", tmp_path / "out.json", tmp_path / "execution_list.json"
    bp.write_text(json.dumps({"built_at": "t", "session": "2026-12-17", "stocks": [], "triggers": []}))
    if lst is not None:
        lp.write_text(json.dumps(lst))
    elif lp.exists():
        lp.unlink()
    (tmp_path / "paper.json").write_text(json.dumps({"version": 1, "trades": []}))   # no held positions in these cases
    if prev is not None:
        pp.write_text(json.dumps(prev))
    st = monitor.run(bp, pp, op, False, now=now, paper_path=tmp_path / "paper.json", list_path=lp, reference=False)
    return st, calls


def test_the_premarket_check_reads_every_list_name_and_sends_one_push_with_its_health(tmp_path, monkeypatch):
    st, calls = _run(tmp_path, monkeypatch, PRE)
    ex = st["execution_list"]
    assert ex["list_session"] == "2026-12-17" and [n["premarket"]["state"] for n in ex["names"]] == ["confirmed", "not read"]
    assert ex["status"] == "PARTIAL" and "BBB" in ex["reason"]                       # a name with no premarket price is said
    ps = st["pushes"]["items"]
    assert [p["kind"] for p in ps] == ["premarket"] and ps[0]["id"] == "premarket-2026-12-18" and len(ps[0]["text"]) < 200
    assert ps[0]["text"].startswith("Tonight's Execution List: 2 names (1 through the line premarket).")
    assert "Health: list from the 17 Dec close, data PARTIAL (BBB not read premarket" in ps[0]["text"]
    assert not any(c.startswith("historical-chart/5min") and "extended=true" not in c for c in calls)   # no regular bars before the open
    st2, calls2 = _run(tmp_path, monkeypatch, PRE.replace(minute=10), prev=st)
    assert st2["pushes"]["new"] == [] and not any("extended=true" in c for c in calls2)   # one push; re-read at most every 30 minutes


def test_a_go_is_pushed_at_once_and_a_held_signal_is_not(tmp_path, monkeypatch):
    st, _ = _run(tmp_path, monkeypatch, OPEN)
    sg = st["signals"]
    by = {x["ticker"]: x for x in sg["items"]}
    assert by["AAA"]["go"] and by["AAA"]["bar"] == "09:35" and by["AAA"]["price"] == 100.0 and by["AAA"]["stop"] == 98.9
    assert not by["BBB"]["go"] and by["BBB"]["reason"].startswith("stop 48.00, 4.00 daily ranges under 50.00")
    ps = st["pushes"]["items"]
    assert [(p["kind"], p["ticker"]) for p in ps] == [("go", "AAA")] and ps[0]["id"] == "sig-AAA-2026-12-18-break-100.00"
    assert ps[0]["text"] == by["AAA"]["text"] and len(ps[0]["text"]) < 200 and ps[0]["text"].endswith("Weather risk off at the 17 Dec close.")   # not read live here: the close read, dated
    st2, _ = _run(tmp_path, monkeypatch, OPEN.replace(minute=51), prev=st)
    assert st2["pushes"]["new"] == [] and len(st2["signals"]["items"]) == 2                # each id once


def test_a_missing_or_stale_list_is_an_alarm_push_never_an_empty_list(tmp_path, monkeypatch):
    st, _ = _run(tmp_path, monkeypatch, OPEN, lst=None)
    assert st["execution_list"]["status"] == "MISSING" and "not built at the close" in st["execution_list"]["reason"]
    assert st["signals"]["status"] == "MISSING" and st["status"] == "PARTIAL"
    ps = st["pushes"]["items"]
    assert [p["id"] for p in ps] == ["alarm-list-2026-12-18"] and ps[0]["text"].startswith("ALARM: no Execution List for 2026-12-18")
    st, _ = _run(tmp_path, monkeypatch, PRE, lst={**LIST, "session": "2026-12-16"})
    assert st["execution_list"]["status"] == "MISSING" and "not the 2026-12-17 close" in st["execution_list"]["reason"]
    assert [p["kind"] for p in st["pushes"]["items"]] == ["alarm"]


def test_a_late_monitor_and_missing_bars_are_alarms(tmp_path, monkeypatch):
    prev = {"session_date": "2026-12-18", "checked_at_iso": "2026-12-18T14:16:00+00:00", "pushes": {"session_date": "2026-12-18", "items": [], "sent_ids": []}}
    st, _ = _run(tmp_path, monkeypatch, OPEN, prev=prev)
    kinds = {p["id"].split("-2026")[0]: p for p in st["pushes"]["items"]}
    assert "alarm-late" in kinds and "30 minutes since the check before" in kinds["alarm-late"]["text"] and st["health"]["monitor"]["status"] == "LATE"

    def none_for_bbb(path, tries=3):
        return None if "BBB" in path else orig(path, tries)
    orig = monitor._get
    monkeypatch.setattr(monitor, "_get", none_for_bbb)
    st = monitor.run(tmp_path / "book.json", tmp_path / "nope.json", tmp_path / "out.json", False, now=OPEN, paper_path=tmp_path / "paper.json",
                     list_path=tmp_path / "execution_list.json", reference=False)
    assert st["signals"]["status"] == "PARTIAL" and any(p["id"] == "alarm-bars-2026-12-18-BBB" for p in st["pushes"]["items"])


def test_a_pushed_id_is_never_pushed_again_even_on_a_later_session():
    f1 = monitor.push_feed(None, "2026-12-17", [{"id": "ma21-T1-2026-12-17", "kind": "held_book", "at": "x", "text": "T1 closed under its 21-day line."}])
    f2 = monitor.push_feed(f1, "2026-12-18", [{"id": "ma21-T1-2026-12-17", "kind": "held_book", "at": "y", "text": "again"},
                                              {"id": "x" * 3, "kind": "alarm", "at": "y", "text": "A" * 400}])
    assert f1["new"] == ["ma21-T1-2026-12-17"] and f2["new"] == ["xxx"] and len(f2["items"][0]["text"]) < 200 and f2["by_kind"] == {"alarm": 1}


def test_the_settle_run_scores_every_go_at_the_close(tmp_path, monkeypatch):
    st, _ = _run(tmp_path, monkeypatch, OPEN)
    st2, _ = _run(tmp_path, monkeypatch, SETTLE, prev=st)
    g = st2["go_record"]
    e = g["entries"][0]
    assert [x["ticker"] for x in g["entries"]] == ["AAA"] and e["entry"] == 100.6 and e["stop"] == 98.9
    # tested at the level 100.00 (PROCESS.md section 3), scored from the candle close 100.60 where the PM could act
    assert e["close"] == {"status": "OK", "price": 100.9, "stop_hit": False, "r": round(0.3 / 1.7, 2)} and e["s5"] is None
    assert g["line"].startswith("1 GO so far; at the close 0 of 1 hit the stop, 1 were up, average +0.18R") and st2["settled_session"] == "2026-12-18"


def test_the_record_scores_5_10_and_20_sessions_and_is_loud_when_it_cannot():
    e = GR.entry_of({"id": "s1", "ticker": "AAA", "session": "2026-12-01", "tactic": "break", "level": 100.0, "price": 100.0, "stop": 98.0, "bar_end_iso": "x"})
    rec = {"entries": [dict(e, close={"status": "OK", "r": 0.5, "stop_hit": False, "price": 101.0})]}
    days = [{"d": f"2026-12-{d:02d}", "l": 99.0, "c": 100.0 + d * 0.1} for d in range(1, 31)]
    days[8]["l"] = 97.5                                                # the 8th session after the GO trades under the stop
    out = GR.update(rec, [], {}, {"AAA": days}, "2026-12-31", "t", settled=True)
    x = out["entries"][0]
    assert x["s5"]["r"] == round((days[5]["c"] - 100.0) / 2.0, 2) and not x["s5"]["stop_hit"]
    assert x["s10"] == {"status": "OK", "as_of": days[10]["d"], "price": days[10]["c"], "stop_hit": True, "r": -1.0} and x["s20"]["stop_hit"]
    assert "after 10 sessions 1 of 1 hit the stop" in out["line"]
    out2 = GR.update({"entries": [dict(e)]}, [], {}, {}, "2026-12-31", "t", settled=True)
    assert out2["status"] == "PARTIAL" and "AAA (s1): no daily bars read at this check" in out2["reason"]


def test_a_held_name_never_produces_a_go_or_a_held_signal(tmp_path, monkeypatch):
    """DIS and MGNI are open paper trades: on the list for the read ("held: managed in the held book, not an entry"), never checked for an
    entry, so never a GO, a held signal or a push. Both routes: the list's own `held` flag and the monitor's held set."""
    flagged = {**LIST, "names": [dict(LIST["names"][0], held=True, held_why="held: managed in the held book, not an entry"), LIST["names"][1]]}
    st, calls = _run(tmp_path, monkeypatch, OPEN, lst=flagged)
    sg = st["signals"]
    assert {x["ticker"] for x in sg["items"]} == {"BBB"} and sg["held_skipped"] == ["AAA"] and sg["watching"] == 1
    assert not any("symbol=AAA" in c and c.startswith("historical-chart/5min") and "extended" not in c for c in calls)
    assert all(p.get("ticker") != "AAA" for p in st["pushes"]["items"])
    ph = {"phase": "open", "session_date": "2026-12-18"}
    monkeypatch.setattr(monitor, "_get_many", lambda m: {k: _rows("2026-12-18", REG[k]) for k in m})
    blk, _ = monitor.signals_block(LIST, None, ph, OPEN, None, {"AAA", "BBB"})
    assert blk["items"] == [] and blk["go"] == 0 and blk["held"] == 0 and blk["held_skipped"] == ["AAA", "BBB"]


def test_an_alarm_item_is_built_when_the_list_was_not_built(tmp_path, monkeypatch):
    """The README's sample alarm item, built: no list at the open is one ALARM push with its id, kind, time and text, never an empty list."""
    st, _ = _run(tmp_path, monkeypatch, OPEN, lst=None)
    a = st["pushes"]["items"][0]
    assert set(a) >= {"id", "kind", "at", "text"} and a["id"] == "alarm-list-2026-12-18" and a["kind"] == "alarm" and len(a["text"]) < 200
    assert st["pushes"]["new"] == ["alarm-list-2026-12-18"] and "alarm-list-2026-12-18" in st["pushes"]["sent_ids"]
    assert st["quotes_wanted"] == 0 and st["checked_at"]



def test_a_check_after_the_close_is_processed_adds_no_signal(monkeypatch):
    """ZS, 23 Dec 2026: a forced check after the settle gave a GO for a 10:20 ET candle. The settle itself still reads the last candles."""
    ph = {"phase": "settle", "session_date": "2026-12-18"}
    monkeypatch.setattr(monitor, "_get_many", lambda m: {k: _rows("2026-12-18", REG[k]) for k in m})
    first, _ = monitor.signals_block(LIST, None, ph, OPEN, None, set())
    assert first["items"] and first["new"]
    after, bars = monitor.signals_block(LIST, None, ph, OPEN, None, set(), settled=True)
    assert after["items"] == [] and after["new"] == [] and after["status"] == "OK" and set(bars) == {"AAA", "BBB"}
    kept, _ = monitor.signals_block(LIST, None, ph, OPEN, {**first, "session_date": "2026-12-18"}, set(), settled=True)
    assert kept["items"] == first["items"] and kept["new"] == []


def test_christmas_is_closed_whatever_the_feed_calls_it_and_mondays_list_is_good(monkeypatch, tmp_path):
    """25 Dec 2026: FMP sent Christmas as isClosed with no isFullyClosed; the desk ran as if open and Monday would have refused the 24 Dec list."""
    from datetime import datetime as DT
    rows = [{"date": "2026-12-25", "name": "Christmas", "isClosed": True, "adjCloseTime": None},
            {"date": "2026-12-24", "isClosed": None, "isFullyClosed": False, "adjCloseTime": "13:00"},
            {"date": "2026-12-30", "name": "a day of mourning the desk does not know", "isClosed": True},
            {"date": "2027-01-01", "isFullyClosed": False}]
    p = tmp_path / "el.json"
    p.write_text(json.dumps({"status": "OK", "session": "2026-12-24", "names": []}), encoding="utf-8")
    for feed in (rows, [], None):   # the feed as sent, empty, and not answering
        monkeypatch.setattr(monitor, "_get", lambda *_a, **_k: feed)
        h = monitor.load_holidays()
        assert monitor.market_phase(DT(2026, 12, 25, 13, 30, tzinfo=monitor.NY), h)["phase"] == "closed"
        assert monitor.market_phase(DT(2026, 12, 24, 12, 59, tzinfo=monitor.NY), h)["phase"] == "open"
        assert monitor.market_phase(DT(2026, 12, 24, 13, 1, tzinfo=monitor.NY), h)["phase"] != "open"
        assert monitor.market_phase(DT(2027, 1, 1, 10, 0, tzinfo=monitor.NY), h)["phase"] == "closed"
        assert monitor.prev_session("2026-12-28", h) == "2026-12-24"
        assert monitor.load_list(p, "2026-12-28", h)[1] is None
    monkeypatch.setattr(monitor, "_get", lambda *_a, **_k: rows)
    assert monitor.load_holidays()["2026-12-30"]["closed"]
