"""ONE STOPPING STAGE, 19 Dec (conductor fixes 2-4 and 10). The book, the arm (pilot/watch.py) and the monitor (stages.funnel_read at the close) name
the SAME stopping stage for every name; "able to GO" counts every hold a cross would meet, the RS gate included; the macro hold reads only a BEARISH
met line as against a long. Run: python -m pytest aqev2/triggers/tests -q   (made-up data, no network)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sources as SRC  # noqa: E402
import stages as SG  # noqa: E402
import tier  # noqa: E402
from test_funnel import RISK_ON, _es, _funnel, _std, _stock  # noqa: E402

HERE = Path(__file__).resolve().parents[1]


def test_a_back_to_neutral_line_under_a_bearish_call_never_holds_a_long():
    """17 Dec: the S&P closed ABOVE the 7,183 "back to neutral" line under a bearish call; that is better for longs, so it holds nothing."""
    assert SRC.tone("Back to neutral", "BEARISH") == "bullish"
    assert SRC.against_longs("Back to neutral", "BEARISH", "S&P 500 closes above 7,183", "close_above", 7183.0) is None
    txt = SRC.against_longs("Gets worse fast", "BEARISH", "S&P 500 closes under 7,000", "close_below", 7000.0)
    assert txt.startswith('the house view\'s "Gets worse fast" line is met (the S&P 500 closed under 7,000): a bearish macro read contradicts a long')
    assert "desk default, no PM ruling" in txt
    mac = [{"id": "m1", "cls": "macro", "against_longs": txt, "scope": "market", "kind": "close_below", "role": "acts", "level": 7000.0, "sources": ["Market read"]}]
    assert tier.macro_contradicts(mac, {"m1": {"state": "MET"}}) == txt
    assert tier.macro_contradicts(mac, {"m1": {"state": "NOT_YET"}}) is None


def test_the_rs_gate_is_a_close_hold_on_a_ticked_name_so_it_is_not_able_to_go():
    trs = [{**t, "cand": True} for t in _es("TECH")]
    s = _funnel(_stock("TECH"), trs)
    s["gate"] = {"group": True, "theme": False, "rs": False, "rs_rank": 0.69}
    f = tier.close_read(s, trs, "NEUTRAL", frozenset(), False, RISK_ON)
    assert f["holds"] and f["holds"][0][0] == "money" and f["stopped_at"] == "money" and f["can_go"] is False
    assert f["read"]["stopped_at"] == "money" and f["read"]["line"].startswith("Stopped at Money.")
    # the book's own levels are not the gate's business: the same name with its levels in the book is able to GO
    s2 = _funnel(_stock("TECH"), trs)
    s2["gate"] = dict(s["gate"])
    f2 = tier.close_read(s2, trs, "NEUTRAL", frozenset(t["id"] for t in trs), False, RISK_ON)
    assert f2["stopped_at"] is None and f2["can_go"] is True


def test_a_name_with_standard_levels_only_stops_at_set_up_everywhere():
    trs = _std("TECH")                                  # (a name in a leading sector: money passes, the set-up is the first stop)
    s = _funnel(_stock("TECH"), trs)
    f = tier.close_read(s, trs, "NEUTRAL", frozenset(), True, RISK_ON)
    assert f["stopped_at"] == "setup" and not f["can_go"] and f["read"]["stopped_at"] == "setup"


def test_a_later_failing_stage_goes_in_also_and_never_in_the_line():
    trs = [{**t, "cand": True} for t in _es("TECH")]
    s = _funnel(_stock("TECH"), trs)
    s["gate"] = {"group": True, "theme": False, "rs": False, "rs_rank": 0.69}
    s["entry"] = {"stop_ok": False, "stop_atr": 1.6, "stop_limit": 1.0}
    f = tier.close_read(s, trs, "NEUTRAL", frozenset(), False, RISK_ON)
    fr = f["read"]
    assert fr["stopped_at"] == "money" and "daily ranges away" not in fr["line"] and any("1.6 daily ranges away" in x for x in fr["also"])


def _book():
    p = HERE.parents[0] / "dist" / "triggers.json"
    return json.loads(p.read_text()) if p.exists() else None


def test_the_book_and_the_close_read_name_the_same_stopping_stage_for_every_name():
    """Parity across ALL names in the committed book: stocks[].funnel.stopped_at == stages.stopped_at(funnel) == funnel.read.stopped_at,
    and can_go == (stopped_at is None); at the close an able-to-GO name's line reads "Stopped at Trigger" (the one stage left)."""
    b = _book()
    if not b or not any((s.get("funnel") or {}).get("holds") is not None for s in b.get("stocks") or []):
        import pytest
        pytest.skip("the committed book predates the one-stop read")
    n = 0
    for s in b["stocks"]:
        f = s.get("funnel")
        if not f or "stopped_at" not in f:
            continue
        n += 1
        assert f["stopped_at"] == SG.stopped_at(f), s["ticker"]
        assert f["can_go"] == (f["stopped_at"] is None), s["ticker"]
        if f.get("read"):   # (at the close the trigger is not read yet: an able-to-GO name's line says "Stopped at Trigger", the one stage left)
            assert f["read"]["stopped_at"] == (f["stopped_at"] or "trigger"), s["ticker"]
    assert n > 0


def test_the_arm_and_the_monitor_name_the_same_stopping_stage_as_the_book_for_every_armed_name(tmp_path):
    """Fix 2 (19 Dec): ONE function decides the stopping stage (stages.stopped_at on tier.close_read's funnel). For every name the arm (watch.py arm)
    arms: able to GO == can_go == no stopping stage; the monitor's copy after armed.apply carries the same funnel; the close line names the same stage."""
    import copy
    b = _book()
    if not b or not (b.get("candidates") or {}).get("names") or not any("holds" in (v.get("stock", {}).get("funnel") or {})
                                                                         for v in b["candidates"]["names"].values() if "stock" in v):
        import pytest
        pytest.skip("the committed book predates the one-stop read")
    sys.path.insert(0, str(HERE.parent / "pilot"))
    import armed as AR
    import watch as W
    a = W.arm(str(tmp_path / "armed.json"))
    bk = copy.deepcopy(b)
    AR.apply(bk, a)
    mon = {s["ticker"]: s for s in bk["stocks"]}
    able = set(a["funnel"]["able_to_go"])
    held = set(a["funnel"]["held"])
    by_stage = {t: k for k, ts in a["funnel"]["by_stage"].items() for t in ts}
    assert a["names"]
    for tk, v in a["names"].items():
        f = v["stock"].get("funnel") or {}
        k = SG.stopped_at(f) if f else "data"
        if tk in held:
            continue
        assert (tk in able) == (k is None) == bool(f.get("can_go")), tk
        if k is not None:
            assert by_stage.get(tk) == k, tk
        mf = mon[tk].get("funnel") or {}
        assert SG.stopped_at(mf) == k if mf else k == "data", tk
        fr = SG.funnel_read(mon[tk], None, {"weather": RISK_ON})
        assert fr["stopped_at"] == (k or "trigger"), (tk, fr["line"][:120])


def test_an_undercut_and_rally_set_up_outside_a_strong_sector_is_not_able_to_go():
    """Row 27 (part of row 5): the monitor never watches an Undercut and rally set-up outside a strong sector, so the close read holds it at Money."""
    trs = [{**t, "setup_family": "unr", "setup": "Undercut and rally — Daily EMA9"} if t["role"] == "acts" else t for t in _es("TECH")]
    s = _funnel(_stock("TECH"), trs)
    f = tier.close_read(s, trs, "NEUTRAL", frozenset(t["id"] for t in trs), False, RISK_ON, unr_strong=set())
    assert f["stopped_at"] == "money" and not f["can_go"] and "not in a strong sector" in f["holds"][0][1]
    s2 = _funnel(_stock("TECH"), trs)
    f2 = tier.close_read(s2, trs, "NEUTRAL", frozenset(t["id"] for t in trs), False, RISK_ON, unr_strong={"TECH"})
    assert f2["can_go"]


def test_a_wrong_if_level_above_the_last_close_holds_the_close_read():
    """The monitor reads a met wrong-if level before any GO (Invalidated), so a price_below wrong-if level the close is already under is a hold."""
    trs = _es("TECH", buy=110.0, stop=101.0)            # the close is 100.00: under the 101.00 wrong-if level
    s = _funnel(_stock("TECH"), trs)
    f = tier.close_read(s, trs, "NEUTRAL", frozenset(t["id"] for t in trs), False, RISK_ON)
    assert f["stopped_at"] == "trigger" and not f["can_go"] and "above the last close 100.00" in f["holds"][-1][1]


def test_the_committed_book_carries_the_summary_of_the_one_execution_list():
    """ONE list (aqev2/PROCESS.md section 1): dist/execution_list.json, built by the Triggers step at the close; the book carries its summary."""
    b = _book()
    if not b or "execution_list" not in b:
        import pytest
        pytest.skip("the committed book predates the one list")
    el = b["execution_list"]
    doc = json.loads((HERE.parents[0] / "dist" / "execution_list.json").read_text())
    assert el["status"] == doc["status"] and el["count"] == doc["count"] == len([n for n in doc["names"] if not n.get("held")]) and "parts" not in doc and "night_list" not in b
    assert doc["his_count"] == sum(1 for n in doc["names"] if n["on_his_rules"] and not n.get("held")) and doc["held_on_list"] == [n["ticker"] for n in doc["names"] if n.get("held")]
    # two sources only: his rules, and the committee's ADVANCE picks of a run on the list's own session (PM, 21 Dec 2026: "Bring in committees
    # advance picks"). The shortlist is a read, not a source (19 Dec).
    assert all("tag" not in n and (n["on_his_rules"] or n.get("source") == "Committee pick") for n in doc["names"])
    assert doc.get("committee_count", 0) == sum(1 for n in doc["names"] if n.get("source") == "Committee pick" and not n.get("held"))
    assert doc["count"] == doc["his_count"] + doc.get("committee_count", 0)
    if "committee" in doc:   # the committee picks are never silent: OK, or a status with its reason
        assert doc["committee"]["status"] == "OK" or doc["committee"]["reason"]
