"""ARM ALERTS (PM, 7 Dec): the page writes armed.json to triggers-data; the 5-minute monitor watches exactly the armed names on their own levels.
Run: python -m pytest aqev2/triggers/tests -q   (made-up quotes, no network)."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import armed as AR  # noqa: E402
import check  # noqa: E402
import monitor  # noqa: E402

NOW = datetime(2026, 12, 7, 15, 30, tzinfo=timezone.utc)   # 10:30 New York, Monday 7 Dec: the market is open


def _cand(tk, role, kind, level, src):
    t = {"ticker": tk, "role": role, "kind": kind, "level": level, "plain": f"{src}: {role} {level}"}
    return {"id": check.trigger_id(t), "role": role, "kind": kind, "level": level, "sources": [src], "texts": [t["plain"]], "valid_until": "2026-12-18",
            "session": "2026-12-04", "active_from": "2026-12-07"}


def _armed(session="2026-12-04"):
    st = {"ticker": "TRI", "name": "Triangle Co", "ref": {"close": 59.0, "close_date": "2026-12-04", "avg30_vol": 1_000_000, "volume": 900_000},
          "gate": {"group": True, "theme": False, "rs": True}, "exempt": {"advance": False, "rebound": False}, "blocked_by": [], "sources": ["TrendScan"]}
    trs = [_cand("TRI", "acts", "close_above", 60.0, "TrendScan: Triangle or wedge (weekly chart)"), _cand("TRI", "wrong", "close_below", 57.0, "TrendScan: Triangle or wedge (weekly chart)")]
    # the funnel at the close (PM, 18 Dec): a triangle forming is a named set-up with its own stop; Technology leads the short-term read
    st["funnel"] = {"armed": True, "failed": None, "etf": "XLK", "sector": "Technology", "short_lead": True, "long_ok": False,
                    "setups": {trs[0]["id"]: {"name": "TrendScan triangle or wedge forming (weekly chart)", "level": 60.0, "stop": 57.0}},
                    "stages": [{"stage": "money", "ok": True, "line": "Money: Technology: one of the 3 sectors leading over the last 5 days"},
                               {"stage": "setup", "ok": True, "line": "Set-up: TrendScan triangle or wedge forming (weekly chart), buy 60.00, stop 57.00"},
                               {"stage": "committee", "ok": True, "line": "Committee: not reviewed by the AIC (no skip majority)"}]}
    return {"version": 1, "armed_at": "Mon 07 Dec 14:05 SGT", "armed_at_iso": "2026-12-07T06:05:00Z", "session": session, "tickers": ["TRI", "NOPE"],
            "names": {"TRI": {"stock": st, "triggers": trs}}, "none": {"NOPE": "TrendScan: its trend template list draws no line"},
            "counts": {"names": 1, "levels": 2}}


BOOK = {"built_at": "t", "session": "2026-12-04", "candidates": {"session": "2026-12-04"}, "funnel_gate": {"status": "OK", "money": {"status": "OK"}},
        "stocks": [{"ticker": "AAA", "name": "Aaa", "ref": {"close": 98.0}, "blocked_by": []}],
        "triggers": [{"id": "a1", "ticker": "AAA", "scope": "stock", "role": "acts", "kind": "close_above", "level": 100.0, "valid_until": "2026-12-10", "plain": "p",
                      "sources": ["Entry Scanner"], "texts": ["p"]}]}


def _run(tmp_path, monkeypatch, armed=None, book=BOOK):
    def fake_get(path, tries=3):
        sym = path.split("symbol=")[-1].split("&")[0]
        px = {"AAA": 98.5, "TRI": 60.6}.get(sym)
        if path.startswith("quote?") and px:
            return [{"price": px, "dayHigh": px, "dayLow": px - 1, "volume": 500_000, "timestamp": int(NOW.timestamp()), "open": px - 0.5, "previousClose": px - 1}]
        return None
    monkeypatch.setattr(monitor, "_get", fake_get)
    monkeypatch.setattr(monitor, "load_holidays", lambda: {})
    bp, pp, op, ap = tmp_path / "book.json", tmp_path / "prev.json", tmp_path / "out.json", tmp_path / "armed.json"
    bp.write_text(json.dumps(book))
    if armed is not None:
        ap.write_text(json.dumps(armed))
    return monitor.run(bp, pp, op, False, now=NOW)


def test_an_unreadable_armed_set_is_loud(tmp_path):
    p = tmp_path / "armed.json"
    p.write_text("{not json")
    d, why = AR.load(p)
    assert d is None and "could not be read" in why
    assert AR.apply({"triggers": [], "stocks": []}, d, why)["status"] == "MISSING"


def test_expand_matches_the_page(tmp_path):
    a = _armed()
    s = a["names"]["TRI"]["stock"]
    t = AR.expand("TRI", a["names"]["TRI"]["triggers"][0], s)
    assert t["ticker"] == "TRI" and t["scope"] == "stock" and t["cand"] and t["armed"] and t["plain"] == t["texts"][0]
    assert t["ref"] == {"prev_vol": None, "last_vol": 900_000, "close_date": "2026-12-04", "avg30_vol": 1_000_000}
    assert check.trigger_id(t) == t["id"]                                    # the compact level keeps its identity
