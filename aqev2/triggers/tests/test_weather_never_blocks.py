"""PM RULING, 19 Dec 2026: "Drop weather as block, that's always been the Origi ask". No Weather value, risk off included, can change GO or the
stopping stage of any name: not at the close (the book, the arm), not live (the board), not at a 5-minute signal, not on the Execution List.
The Weather stays on every line and push as context. Run: python -m pytest aqev2/triggers/tests -q   (made-up data, no network)."""
import copy
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "daily_scan"))
import execution_list as EL  # noqa: E402
import stages as SG  # noqa: E402
import tactics as TC  # noqa: E402
import tier  # noqa: E402
from test_funnel import MT, SECTOR_OF, SES, _cross, _es, _std, _stock  # noqa: E402

WEATHERS = [SG.weather_read(16, 16, "RISK ON"), SG.weather_read(8, 16, "NEUTRAL"), SG.weather_read(2, 16, "RISK OFF"),
            SG.weather_read(0, 16, "RISK OFF"), SG.weather_read(None, None)]
CALLS = ["BULLISH", "NEUTRAL", "MILDLY BEARISH", "BEARISH", None]
NOBUY = {"text": "Entry Scanner: the market reads risk off.", "source": "Entry Scanner"}


def _names():
    """Every made-up shape: a leading sector, a strong-but-not-leading one, a fading one; a set-up, standard levels only, a pullback level."""
    out = []
    for tk in ("TECH", "INDU", "HLTH"):
        out.append((tk, _es(tk)))
        out.append((tk, _std(tk)))
    return out


def _read(tk, trs, wx, call, nobuy):
    s = _stock(tk)
    if nobuy:
        s["blocked_by"] = [dict(NOBUY)]
    s["funnel"] = SG.funnel_for(s, trs, SES, wx, MT, SECTOR_OF, {})
    f = tier.close_read(s, trs, call, frozenset(t["id"] for t in trs), False, wx)
    live = tier.stock_state(copy.deepcopy(s), trs, _cross(trs), False, True, None, call=call,
                            gate=SG.gate_ctx(wx, {}, "Fri 18 Dec 23:10 SGT", True, MT))
    return f["stopped_at"], f["can_go"], live["word"], (live.get("funnel_read") or {}).get("stopped_at"), s


def test_no_weather_value_or_market_call_changes_go_or_the_stopping_stage_for_any_name():
    for tk, trs in _names():
        base = _read(tk, trs, WEATHERS[0], "NEUTRAL", False)[:4]
        for wx in WEATHERS:
            for call in CALLS:
                for nb in (False, True):
                    assert _read(tk, trs, wx, call, nb)[:4] == base, (tk, wx["line"], call, nb)


def test_the_money_stage_never_reads_the_weather():
    for e in ("XLK", "XLI", "XLV", "XLB", None):
        assert len({SG.money_for(e, [], MT, r)["ok"] for r in (True, False, None)}) == 1, e


def test_a_signal_is_go_or_held_the_same_in_any_weather_and_says_the_weather():
    from test_tactics import _bars
    rows = _bars([("09:30", 11.42, 11.95, 11.25, 11.90, 3_300_000)])
    e = {"ticker": "BB", "breaks": [{"name": "yesterday's high", "level": 11.81, "cite": "PB 658"}], "supports": [], "yc": 11.71, "range": 0.6,
         "ema50": 9.55, "avg_vol": 10_000_000, "line": None, "push": True}
    sig = TC.read(e, TC.bars_regular(rows, "2026-12-17"), "2026-12-17")[0]
    f = {"stages": [{"stage": "money", "ok": True, "line": "Money: x"}, {"stage": "setup", "ok": True, "line": "Set-up: x"}],
         "holds": [["setup", "blocked: the market reads risk off"]]}
    outs = [TC.judge(sig, f, w["line"]) for w in WEATHERS]
    assert {(o["go"], o["stopped_at"], o["pushed"]) for o in outs} == {(True, None, True)}
    assert "Weather: risk off." in outs[2]["text"] and "context only" in outs[2]["line"]


def test_the_execution_list_never_reads_the_weather():
    mb = {"status": "READY", "pivot": 100.0, "atr": 3.0, "swing_stop": 95.0, "lod_floor": 97.0, "checks": []}
    row = {"ticker": "AAA", "close": 99.0, "dollar_vol_m": 1500.0, "warnings": [], "layers": {"groups": {"ok": True}, "leader": {"ok": True}},
           "momentum_breakout": mb}
    a = EL.build([{**row, "no_buy": []}], str(date(2026, 12, 17)))
    b = EL.build([{**row, "no_buy": ["the market reads risk off"]}], str(date(2026, 12, 17)))
    assert a["names"][0]["clean"] is b["names"][0]["clean"] is True and b["names"][0]["no_buy"] == []
    assert TC.close_read({"stages": [], "holds": [["setup", "blocked: the market reads risk off"]]})["ok"] is True


def test_the_entry_scanner_no_longer_writes_the_weather_no_buy():
    src = (Path(__file__).resolve().parents[2] / "daily_scan" / "entry_scanner.py").read_text(encoding="utf-8")
    assert 'nob.append("the market reads risk off")' not in src and 'G["weather"] = {"ok": True' in src
