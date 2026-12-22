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


def _trig(i, tk, kind, role, level, **k):
    return {"id": i, "ticker": tk, "scope": "stock", "role": role, "kind": kind, "level": level, "valid_until": "2026-12-10", "plain": "p", "sources": ["Entry Scanner"], "texts": {}, **k}


BOOK = {"built_at": "t", "stocks": [{"ticker": "AAA", "name": "Aaa"}, {"ticker": "BBB", "name": "Bbb"}, {"ticker": "CCC", "name": "Ccc"}],
        "triggers": [_trig("a1", "AAA", "close_above", "acts", 100.0), _trig("a2", "AAA", "close_below", "wrong", 90.0),
                     _trig("b1", "BBB", "open_gap", "acts", 51.0, valid_until="2026-12-04"),
                     _trig("c1", "CCC", "close_above", "acts", 20.0)]}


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
