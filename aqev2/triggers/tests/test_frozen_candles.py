"""THE CANDLES AS THEY SETTLED (PM, 24 Dec 2026): a later rewrite by the price feed cannot change a finished candle or the opening gap; a GO is
given only on the newest candle or the one just settled; an older find goes on the review list; a wrong alert is corrected through the feed.
Cases: ZS and FOX, 23 Dec 2026. Run: python -m pytest aqev2/triggers/tests -q   (no network)."""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import monitor  # noqa: E402
import tactics as TC  # noqa: E402

NY = ZoneInfo("America/New_York")
SES = "2026-12-23"
PH = {"phase": "open", "session_date": SES}


def at(h, m, s=30):
    return datetime(2026, 12, 23, h, m, s, tzinfo=NY)


def row(t, o, h, lo, c, v=1000):
    return {"date": f"{SES} {t}:00", "open": o, "high": h, "low": lo, "close": c, "volume": v}


def bars(rows, now):
    return TC.bars_regular(list(reversed(rows)), SES, now.timestamp())


def test_a_candle_is_a_draft_once_then_frozen():
    st = {}
    r1 = [row("09:30", 10, 10.5, 9.8, 10.2)]
    assert TC.freeze(st, "X", bars(r1, at(9, 35)), at(9, 35))[0]["c"] == 10.2 and st["by"]["X"] == {}      # a draft: used, not kept
    r2 = [row("09:30", 10, 10.6, 9.8, 10.4), row("09:35", 10.4, 10.7, 10.3, 10.6)]
    out = TC.freeze(st, "X", bars(r2, at(9, 40)), at(9, 40))
    assert [b["c"] for b in out] == [10.4, 10.6] and list(st["by"]["X"]) == ["09:30"]                       # settled five minutes later: kept
    r3 = [row("09:30", 10.9, 11.0, 9.1, 10.9), row("09:35", 10.4, 10.7, 10.3, 10.6)]
    out = TC.freeze(json.loads(json.dumps(st)) and st, "X", bars(r3, at(9, 45)), at(9, 45))
    assert (out[0]["o"], out[0]["l"], out[0]["c"]) == (10, 9.8, 10.4) and st["rewritten"] == {"X": ["09:30"]}  # a rewrite is counted, never used
    out = TC.freeze(st, "X", [], at(9, 50))
    assert [b["t"].strftime("%H:%M") for b in out] == ["09:30", "09:35"]                                    # an empty answer loses nothing


ZS = {"status": "OK", "session": "2026-12-22", "names": [{"ticker": "ZS", "breaks": [], "range": 6.0, "ema50": 270.0, "avg_vol": 1e6, "line": None, "buy": None, "tactics": ["take-back"],
      "supports": [{"name": TC.GAP_EDGE, "level": 282.74, "cite": "c", "if_opens_above": True}]}]}


def zs(first_open):
    return [row("09:30", first_open, 283.5, 280.91, 281.13), row("09:35", 281.2, 282.6, 281.1, 282.0), row("09:40", 282.0, 283.85, 281.9, 283.6)]


def check(monkeypatch, rows, now, prev, store, quote=282.50, lst=ZS, voided=None):
    asked = []

    def many(m):
        asked.extend(m.values())
        return {t: [{"open": quote, "timestamp": now.timestamp()}] if p.startswith("quote") else list(reversed(rows)) for t, p in m.items()}
    monkeypatch.setattr(monitor, "_get_many", many)
    blk, _ = monitor.signals_block(lst, None, PH, now, prev, set(), candles=store, voided=voided)
    return blk, asked


def test_zs_a_rewritten_first_candle_no_longer_opens_a_gap(monkeypatch):
    store = {}
    a, q1 = check(monkeypatch, zs(282.50), at(9, 45), None, store)
    b, q2 = check(monkeypatch, zs(283.27), at(13, 41), a, store)
    assert a["items"] == [] and b["items"] == [] and store["opens"] == {"ZS": 282.50}
    assert sum(p.startswith("quote") for p in q1) == 1 and not any(p.startswith("quote") for p in q2)       # the official open is asked once
    c, _ = check(monkeypatch, zs(283.27), at(9, 45), None, {}, quote=283.27)                                 # a real gap still gives its GO
    assert [x["go"] for x in c["items"]] == [True]


def test_an_old_find_is_for_review_and_does_not_use_up_its_level(monkeypatch):
    late, _ = check(monkeypatch, zs(283.27), at(13, 41), None, {}, quote=283.27)
    x = late["items"][0]
    assert not x["go"] and not x["pushed"] and x["review"] and late["go"] == 0 and late["review"] == 1 and late["held"] == 0 and "for review only" in x["reason"]
    more = zs(283.27) + [row("13:40", 283.6, 283.7, 282.0, 282.2), row("13:45", 282.2, 284.5, 282.1, 284.4)]
    again, _ = check(monkeypatch, more, at(13, 50), late, {}, quote=283.27)
    assert [y["go"] for y in again["items"]] == [False, True] and again["items"][1]["id"] != x["id"]


def test_a_go_seen_when_its_candle_settles_five_minutes_later_is_still_given(monkeypatch):
    """SAIL, U and FOX, 23 Dec: the first copy of the candle closed under the line, the settled one over it. "The newest candle only" would lose them."""
    store, sail = {}, {"status": "OK", "session": "2026-12-22", "names": [{"ticker": "SAIL", "breaks": [{"name": "yesterday's high", "level": 27.86, "cite": "c"}], "supports": [],
                                                                          "range": 1.6, "ema50": 24.0, "avg_vol": 1e6, "line": 27.86, "buy": 27.86}]}
    base = [row("11:15", 27.5, 27.8, 27.40, 27.7)]
    a, _ = check(monkeypatch, base + [row("11:20", 27.7, 27.85, 27.7, 27.81)], at(11, 25), None, store, lst=sail)
    b, _ = check(monkeypatch, base + [row("11:20", 27.7, 28.02, 27.7, 28.00), row("11:25", 28.0, 28.1, 27.9, 28.0)], at(11, 30), a, store, lst=sail)
    assert a["items"] == [] and [x["go"] for x in b["items"]] == [True] and b["items"][0]["bar"] == "11:20"


def test_a_signal_held_on_a_draft_candle_is_read_again_when_the_candle_settles(monkeypatch):
    """RBRK, 23 Dec: the 09:40 candle's first copy closed at 140.74 (stop too close: held, and its id was used up), the settled one at 141.85: a GO
    the old rule never sent."""
    store, lst = {}, {"status": "OK", "session": "2026-12-22", "names": [{"ticker": "RBRK", "breaks": [{"name": "the base top", "level": 139.92, "cite": "c"}], "supports": [],
                                                                         "range": 8.96, "ema50": 120.0, "avg_vol": 1e6, "line": 135.11, "buy": 135.11, "tactics": ["break"]}]}
    base = [row("09:30", 139.4, 139.9, 139.01, 139.46), row("09:35", 139.22, 139.9, 139.07, 139.6)]
    a, _ = check(monkeypatch, base + [row("09:40", 139.51, 140.9, 139.5, 140.74)], at(9, 45), None, store, lst=lst)
    b, _ = check(monkeypatch, base + [row("09:40", 139.51, 142.04, 139.5, 141.85), row("09:45", 141.5, 141.5, 140.2, 140.65)], at(9, 50), a, store, lst=lst)
    assert a["items"] == [] and [(x["bar"], x["go"]) for x in b["items"]] == [("09:40", True)]


def test_a_go_given_on_a_draft_candle_spends_its_level_even_when_the_settled_candle_takes_it_back(monkeypatch):
    """CVLT, 23 Dec: the GO came on a first copy that closed at 182.00; the settled candle closed at 181.56 and its stop was too close. The next
    candle must not send a second GO for the same level."""
    store = {}
    lst = {"status": "OK", "session": "2026-12-22", "names": [{**ZS["names"][0], "ticker": "CVLT", "range": 7.6, "ema50": 170.0,
                                                               "supports": [{"name": TC.GAP_EDGE, "level": 180.0, "cite": "c", "if_opens_above": True}]}]}
    r0 = row("09:30", 181.47, 181.47, 179.95, 179.98)   # closes under the level, so the next candle is the first take-back
    a, _ = check(monkeypatch, [r0, row("09:35", 181.56, 182.0, 181.56, 182.0)], at(9, 40), None, store, quote=181.47, lst=lst)
    b, _ = check(monkeypatch, [r0, row("09:35", 181.56, 181.56, 181.56, 181.56), row("09:40", 182, 182.47, 182, 182.25)], at(9, 45), a, store, quote=181.47, lst=lst)
    assert a["go"] == 1 and b["go"] == 1


def _px(monkeypatch, rows, now, prev, store, live, lst):
    monkeypatch.setattr(monitor, "_get_many", lambda m: {t: [{"open": rows[0]["open"], "price": live, "timestamp": now.timestamp()}] if p.startswith("quote") else list(reversed(rows))
                                                         for t, p in m.items()})
    return monitor.signals_block(lst, None, PH, now, prev, set(), candles=store)[0]


CACI = {"status": "OK", "session": "2026-12-22", "names": [{"ticker": "CACI", "breaks": [], "range": 25.0, "ema50": 660.0, "avg_vol": 1e6, "line": None, "buy": None, "tactics": ["take-back"],
        "supports": [{"name": "yesterday's low", "level": 712.57, "cite": "c"}]}]}
CROWS = [row("09:30", 711.99, 712.0, 710.88, 711.76), row("09:35", 711.0, 711.2, 706.87, 710.88), row("09:40", 710.88, 713.8, 707.99, 713.8)]


def test_a_go_already_back_under_its_level_is_not_sent(monkeypatch):
    """CACI, 24 Dec: the phone said "back above 712.57 ... Now 708.40"."""
    store = {}
    a = _px(monkeypatch, CROWS, at(9, 46), None, store, 708.40, CACI)
    assert a["go"] == 0 and a["items"] == [] and list(store["fell_back"].values()) == [708.40]
    b = _px(monkeypatch, CROWS + [row("09:45", 709.5, 714.1, 707.5, 708.81), row("09:50", 710, 710.1, 706.9, 709.5)], at(9, 56), a, store, 709.0, CACI)
    assert b["go"] == 0 and b["items"][0]["review"] and "already back under 712.57" in b["items"][0]["reason"]
    c = _px(monkeypatch, CROWS + [row("09:45", 709.5, 714.1, 707.5, 708.81), row("09:50", 710, 710.1, 706.9, 709.5), row("09:55", 709.5, 715.0, 709.0, 714.5)], at(10, 1), b, store, 714.6, CACI)
    assert c["go"] == 1 and [x["bar"] for x in c["items"] if x["go"]] == ["09:55"]                       # its level can still give a real GO


def test_a_go_that_comes_back_over_its_level_while_fresh_is_sent_with_the_live_price(monkeypatch):
    store = {}
    a = _px(monkeypatch, CROWS, at(9, 46), None, store, 712.0, CACI)
    b = _px(monkeypatch, CROWS, at(9, 51), a, store, 713.9, CACI)
    assert a["go"] == 0 and b["go"] == 1 and b["items"][0]["price_now"] == 713.9


RBRK = {"status": "OK", "session": "2026-12-22", "names": [{"ticker": "RBRK", "breaks": [{"name": "yesterday's high", "level": 142.78, "cite": "c"}], "range": 9.0, "ema50": 130.0, "avg_vol": 1e6,
        "line": 142.78, "buy": 142.78, "tactics": ["break"], "supports": []}]}
RROWS = [row("09:30", 140.5, 141.0, 139.75, 140.2), row("12:25", 142.385, 142.7237, 142.1177, 142.3505), row("12:30", 142.685, 143.0648, 142.3773, 143.0648)]
R2 = RROWS + [row("12:35", 143.11, 143.25, 142.5701, 142.92)]


def test_a_go_held_back_on_a_dip_is_sent_when_the_next_candle_holds_above_the_level(monkeypatch):
    """RBRK, 24 Dec: 142.64 for a moment at the 12:40 check, then a second candle closed above 142.78 and it traded 142.84. It must be sent, once."""
    store = {}
    a = _px(monkeypatch, RROWS, at(12, 40), None, store, 142.64, RBRK)
    assert a["go"] == 0 and a["items"] == []
    b = _px(monkeypatch, R2, at(12, 46), a, store, 142.84, RBRK)
    gos = [x for x in b["items"] if x["go"]]
    assert [(x["bar"], x["price"], x["price_now"]) for x in gos] == [("12:35", 142.92, 142.84)]
    c = _px(monkeypatch, R2 + [row("12:40", 142.9, 143.4, 142.8, 143.3), row("12:45", 143.3, 143.5, 142.9, 143.2)], at(12, 56), b, store, 143.2, RBRK)
    assert c["go"] == 1 and c["new"] == []                                    # one GO for the level, never a second


def test_a_go_held_back_twice_is_still_not_sent_under_its_level(monkeypatch):
    store = {}
    a = _px(monkeypatch, RROWS, at(12, 40), None, store, 142.64, RBRK)
    b = _px(monkeypatch, R2, at(12, 46), a, store, 142.60, RBRK)
    assert b["go"] == 0


def test_a_corrected_go_is_no_go_any_more_and_its_level_stays_spent(monkeypatch):
    a, _ = check(monkeypatch, zs(283.27), at(9, 45), None, {}, quote=283.27)
    i = a["items"][0]["id"]
    more = zs(283.27) + [row("09:45", 283.6, 283.7, 282.0, 282.2), row("09:50", 282.2, 284.5, 282.1, 284.4)]
    b, _ = check(monkeypatch, more, at(9, 55), a, {}, quote=283.27, voided={i: {"text": "Ignore the ZS GO."}})
    assert b["go"] == 0 and b["items"][0]["corrected"] == "Ignore the ZS GO." and not any(x["go"] for x in b["items"])


def test_the_corrections_file_is_loud_when_it_is_wrong(tmp_path):
    p = tmp_path / "corrections.json"
    assert monitor.load_corrections(p) == ({}, None)
    good = {"corrects": "stop-FOX-1-64.72", "session": SES, "text": "Ignore it.", "at_iso": "2026-12-24T03:00:00+08:00"}
    p.write_text(json.dumps({"items": [good, {"corrects": "x"}]}))
    got, why = monitor.load_corrections(p)
    assert set(got) == {"stop-FOX-1-64.72"} and "1 of its entries" in why
    p.write_text("{")
    assert monitor.load_corrections(p)[0] == {} and monitor.load_corrections(p)[1]


def test_fox_end_to_end_the_false_stop_is_corrected_on_phone_and_cockpit(tmp_path, monkeypatch):
    now = at(14, 41)
    fox = {"id": "FOX-1", "ticker": "FOX", "shares": 739, "entry": 65.10, "entered_at_iso": "2026-12-23T13:45:25-05:00", "stop": 64.72, "initial_stop": 64.72, "stop_on": "trade", "status": "open"}
    five = [row("10:20", 64.9, 64.95, 64.71, 64.8), row("13:45", 65.0, 65.1, 64.9, 65.0), row("13:50", 65.0, 65.09, 65.01, 65.05)]

    def get(path, tries=3):
        if path.startswith("historical-chart/5min"):
            return list(reversed(five)) if "FOX" in path else []
        if "quote" in path:
            return [{"symbol": "FOX", "price": 65.05, "dayLow": 64.71, "dayHigh": 65.87, "open": 65.0, "previousClose": 64.9, "timestamp": int(now.timestamp())}]
        return None
    monkeypatch.setattr(monitor, "_get", get)
    monkeypatch.setattr(monitor, "load_holidays", lambda: {})
    monkeypatch.setattr(monitor.time, "sleep", lambda s: None)
    f = {k: tmp_path / f"{k}.json" for k in ("book", "prev", "out", "execution_list", "paper", "corrections")}
    f["book"].write_text(json.dumps({"built_at": "t", "session": "2026-12-22", "stocks": [], "triggers": []}))
    f["execution_list"].write_text(json.dumps({"status": "OK", "session": "2026-12-22", "count": 0, "names": []}))
    f["paper"].write_text(json.dumps({"version": 1, "trades": [fox]}))

    def run(when):
        return monitor.run(f["book"], f["prev"], f["out"], False, now=when, paper_path=f["paper"], list_path=f["execution_list"], reference=False)
    st = run(now)
    assert st["paper"]["marks"]["FOX-1"]["stop_state"] == "OK" and not any(x["id"].startswith("stop-") for x in st["pushes"]["items"])
    # the old false push, as it stood on the night, then its correction
    sid = "stop-FOX-1-64.72"
    st["pushes"]["items"].append({"id": sid, "kind": "held_book", "at": TC.sgt_iso(now), "ticker": "FOX", "text": "STOP HIT: FOX"})
    st["pushes"]["sent_ids"].append(sid)
    f["prev"].write_text(json.dumps(st))
    t2 = now + timedelta(minutes=5)
    f["corrections"].write_text(json.dumps({"items": [{"corrects": sid, "session": SES, "ticker": "FOX", "text": "CORRECTION: ignore the FOX stop alert.", "at_iso": TC.sgt_iso(t2)}]}))
    s2 = run(t2)
    items = {x["id"]: x for x in s2["pushes"]["items"]}
    assert items[f"fix-{sid}"]["kind"] == "correction" and f"fix-{sid}" in s2["pushes"]["new"] and items[sid]["corrected"].startswith("CORRECTION")
    assert s2["corrections"]["status"] == "OK" and s2["candles"]["session"] == SES
    f["prev"].write_text(json.dumps(s2))
    assert f"fix-{sid}" not in run(t2 + timedelta(minutes=5))["pushes"]["new"]                                # sent once
