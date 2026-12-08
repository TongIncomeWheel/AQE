"""Premarket phase (PM, 4 Dec): the first sync of each day reads FMP's aftermarket-quote; it never marks a level MET and never turns GO.
Run: python -m pytest aqev2/triggers/tests -q   (made-up quotes, no network)."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import monitor  # noqa: E402

HOL: dict = {}
NOW = datetime(2026, 12, 4, 13, 15, tzinfo=timezone.utc)   # 08:15 ET = 21:15 SGT... premarket
TS = int(datetime(2026, 12, 4, 13, 10, tzinfo=timezone.utc).timestamp())


def test_phase_boundaries():
    ph = lambda h, m: monitor.market_phase(datetime(2026, 12, 4, h, m, tzinfo=timezone.utc), HOL)["phase"]  # noqa: E731
    assert ph(12, 59) == "closed" and ph(13, 0) == "premarket" and ph(14, 29) == "premarket"   # 08:00 to 09:29 ET (winter)
    assert ph(14, 30) == "open" and ph(21, 0) == "settle"
    s = monitor.market_phase(datetime(2026, 7, 6, 12, 0, tzinfo=timezone.utc), HOL)   # summer: 12:00 UTC is 08:00 ET
    assert s["phase"] == "premarket" and s["session_date"] == "2026-07-06"
    assert monitor.market_phase(datetime(2026, 12, 5, 13, 30, tzinfo=timezone.utc), HOL)["phase"] == "closed"   # Saturday


def test_mid_and_the_reasons_a_quote_is_not_used():
    ok = monitor.premarket_price({"bidPrice": 259.67, "askPrice": 260.80, "volume": 4042, "timestamp": TS}, NOW)
    assert ok["reliable"] and ok["mid"] == 260.24 and ok["volume"] == 4042 and ok["at"].endswith("SGT")
    assert not monitor.premarket_price({"bidPrice": 0, "askPrice": 260.8, "timestamp": TS}, NOW)["reliable"]
    assert "no bid or ask" in monitor.premarket_price({"askPrice": 260.8, "timestamp": TS}, NOW)["reason"]
    wide = monitor.premarket_price({"bidPrice": 100, "askPrice": 103, "timestamp": TS}, NOW)
    assert not wide["reliable"] and "no reliable premarket price" in wide["reason"] and "3" in wide["reason"]
    assert monitor.premarket_price({"bidPrice": 100, "askPrice": 102, "timestamp": TS}, NOW)["reliable"]   # a 2% spread is the limit
    old = int(datetime(2026, 12, 3, 23, 0, tzinfo=timezone.utc).timestamp())   # yesterday's after-hours
    assert "before today's premarket" in monitor.premarket_price({"bidPrice": 100, "askPrice": 100.5, "timestamp": old}, NOW)["reason"]
    assert monitor.premarket_price({"bidPrice": 100, "askPrice": 100.5, "timestamp": TS * 1000}, NOW)["reliable"]   # milliseconds are accepted
    assert not monitor.premarket_price(None, NOW)["reliable"]


def test_last_premarket_trade_is_shown_for_the_lane_only_and_never_used_for_the_skip():
    fresh = [{"price": 51.9, "size": 100, "timestamp": int(datetime(2026, 12, 4, 13, 8, tzinfo=timezone.utc).timestamp())}]
    old = [{"price": 51.9, "size": 100, "timestamp": int(datetime(2026, 12, 4, 12, 50, tzinfo=timezone.utc).timestamp())}]
    assert monitor.last_premarket_trade(fresh, NOW)["price"] == 51.9 and monitor.last_premarket_trade(old, NOW) is None   # 15 minutes at most
    assert monitor.last_premarket_trade([], NOW) is None and monitor.last_premarket_trade(None, NOW) is None
    q = {"AAA": {"price": 98.0}, "BBB": {"price": 50.0}, "CCC": {"price": 19.0}}
    pm = {"AAA": {"bidPrice": 0, "askPrice": 101.3, "timestamp": TS}, "BBB": {"bidPrice": 0, "askPrice": 51.6, "timestamp": TS}}
    b = monitor.premarket_block(BOOK, q, pm, NOW, {"AAA": fresh, "BBB": fresh})
    assert "last_trade" not in b["names"]["AAA"]                          # not the lane: only open-rebound names get the fallback
    assert b["names"]["BBB"]["last_trade"]["price"] == 51.9
    assert b["names"]["BBB"]["levels"][0]["would_skip"] is None and b["summary"]["over_skip"] == []   # the last trade is never used for the skip test


def _trig(i, tk, kind, role, level, **k):
    return {"id": i, "ticker": tk, "scope": "stock", "role": role, "kind": kind, "level": level, "valid_until": "2026-12-10", "plain": "p", "sources": ["Entry Scanner"], "texts": {}, **k}


BOOK = {"built_at": "t", "stocks": [{"ticker": "AAA", "name": "Aaa"}, {"ticker": "BBB", "name": "Bbb"}, {"ticker": "CCC", "name": "Ccc"}],
        "triggers": [_trig("a1", "AAA", "close_above", "acts", 100.0), _trig("a2", "AAA", "close_below", "wrong", 90.0),
                     _trig("b1", "BBB", "open_gap", "acts", 51.0, valid_until="2026-12-04"),
                     _trig("c1", "CCC", "close_above", "acts", 20.0)]}


def test_premarket_block_gap_distance_and_skip():
    q = {"AAA": {"price": 98.0}, "BBB": {"price": 50.0}, "CCC": {"price": 19.0}}
    pm = {"AAA": {"bidPrice": 100.9, "askPrice": 101.3, "timestamp": TS}, "BBB": {"bidPrice": 51.4, "askPrice": 51.6, "timestamp": TS}, "CCC": {"bidPrice": 0, "askPrice": 19.5, "timestamp": TS}}
    b = monitor.premarket_block(BOOK, q, pm, NOW)
    a = b["names"]["AAA"]
    assert a["mid"] == 101.1 and a["gap_pct"] == 3.2 and a["last_close"] == 98.0
    assert a["levels"] == [{"id": "a1", "kind": "close_above", "level": 100.0, "above": True, "dist_pct": -1.1}]   # already indicated above; the close decides
    assert b["names"]["BBB"]["levels"][0]["would_skip"] is True      # 51.5 is over the 51.0 skip line
    assert b["names"]["CCC"]["reliable"] is False and b["names"]["CCC"]["levels"][0]["above"] is None
    s = b["summary"]
    assert s["over_skip"] == ["BBB"] and s["above_buy"] == ["AAA"] and s["unreliable"] == ["CCC"] and s["gaps"][0]["ticker"] == "AAA" and s["read"] == 2 and s["of"] == 3


def test_a_premarket_run_never_marks_met_or_changes_the_history(tmp_path, monkeypatch):
    bars = {"AAA": [{"date": "2026-12-03", "close": 98.0, "high": 99, "low": 97, "volume": 1000, "open": 97.5}, {"date": "2026-12-02", "close": 97.0}],
            "BBB": [{"date": "2026-12-03", "close": 50.0, "high": 51, "low": 49, "volume": 1000, "open": 49.5}, {"date": "2026-12-02", "close": 49.0}],
            "CCC": [{"date": "2026-12-03", "close": 19.0, "high": 20, "low": 18, "volume": 1000, "open": 18.5}, {"date": "2026-12-02", "close": 18.0}]}
    pm = {"AAA": {"symbol": "AAA", "bidPrice": 105.0, "askPrice": 105.4, "timestamp": TS}, "BBB": {"symbol": "BBB", "bidPrice": 55.0, "askPrice": 55.3, "timestamp": TS},
          "CCC": {"symbol": "CCC", "bidPrice": 19.9, "askPrice": 20.1, "timestamp": TS}}
    calls = []

    def fake_get(path, tries=3):
        calls.append(path)
        sym = path.split("symbol=")[-1].split("&")[0]
        if path.startswith("aftermarket-quote"):
            return [pm[sym]] if sym in pm else None   # (a name it does not know, e.g. a paper trade: no price)
        if path.startswith("historical-price-eod/full"):
            return bars.get(sym)
        return None

    monkeypatch.setattr(monitor, "_get", fake_get)
    monkeypatch.setattr(monitor, "load_holidays", lambda: {})
    bp, pp, op = tmp_path / "book.json", tmp_path / "prev.json", tmp_path / "out.json"
    bp.write_text(json.dumps(BOOK))
    prev = {"names": {"AAA": {"tier": "ready", "changes": [{"from": "waiting", "to": "ready"}]}}, "items": {}, "log": [], "settled_session": "2026-12-03"}
    pp.write_text(json.dumps(prev))
    st = monitor.run(bp, pp, op, False, now=NOW)
    assert st["phase"] == "premarket" and "premarket" in st
    assert not any(v["state"] == "MET" for v in st["items"].values())          # prices of 105 and 55 are over the levels, but premarket never marks MET
    assert st["items"]["b1"]["state"] == "NOT_YET"                            # the open-rebounds lane is judged only from the day's own open
    assert st["names"] == prev["names"]                                        # premarket is not a tier change
    assert st["settled_session"] == "2026-12-03"
    assert st["premarket"]["names"]["BBB"]["levels"][0]["would_skip"] is True
    assert all(c.startswith(("aftermarket-quote", "historical-price-eod", "holidays")) for c in calls)
    assert not any(c.startswith("quote?") for c in calls)                      # the regular quote is not used before the open
