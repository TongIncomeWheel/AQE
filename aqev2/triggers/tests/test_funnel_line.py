"""ONE FUNNEL LINE PER NAME (FUNNEL.md, "What gets built now", PM 18 Dec 23:10 SGT: "test and deploy the logic and consistency").
Every name's line shows the five stages in one order (Weather, Money, Set-up, Committee, Trigger; Data first when stale) and opens with the ONE
stage that stopped it. Rule 16 (the 8% stop limit) is reported, never a gate; rule 21 (firm source) is gone; rule 28's caps are reported only.
Run: python -m pytest aqev2/triggers/tests -q   (made-up data, no network)."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import review as RV  # noqa: E402
import stages as SG  # noqa: E402
import tier  # noqa: E402
from test_funnel import MT, RISK_OFF, SES, _cross, _es, _funnel, _live, _state, _std, _stock, _t  # noqa: E402

ORDER = ["Weather:", "Money:", "Set-up:", "Committee:", "Trigger:"]
HERE = Path(__file__).resolve().parents[1]


def _order_ok(line):
    pos = [line.find(w) for w in ORDER]
    return all(p >= 0 for p in pos) and pos == sorted(pos)


def test_a_go_line_says_go_first_and_carries_the_five_stages_in_order_with_the_stop_reported():
    trs = _es("TECH", buy=100.0, stop=90.0)              # a stop 10.5% away: no cap (row 16)
    r = _state(_funnel(_stock("TECH"), trs), trs, _cross(trs), _live())
    fr = r["funnel_read"]
    assert r["word"] == "ACT" and fr["stopped_at"] is None and fr["line"].startswith("GO: every stage passes. Weather:")
    assert _order_ok(fr["line"]) and "stop 90.00, 10.5% away" in fr["line"] and "cap" not in fr["line"]


def test_a_cross_with_no_set_up_stops_at_set_up_and_a_lagging_sector_at_money():
    trs = _std("TECH")
    r = _state(_funnel(_stock("TECH"), trs), trs, _cross(trs), _live())
    assert r["word"] == "Watch" and r["funnel_read"]["stopped_at"] == "setup" and r["funnel_read"]["line"].startswith("Stopped at Set-up. ")
    assert _order_ok(r["funnel_read"]["line"])
    h = _es("HLTH")
    r = _state(_funnel(_stock("HLTH"), h), h, _cross(h), _live())            # Health Care: strong on the long test but fading while rotating
    assert r["funnel_read"]["stopped_at"] == "money" and r["reason"].startswith("Money: Health Care")


def test_the_first_failing_stage_is_named_even_when_a_later_check_also_fails():
    """A ticked name held by the RS gate (row 5: Money) AND extended (row 17: Trigger) is stopped at Money, and its reason says so."""
    trs = [{**t, "cand": True} for t in _es("TECH")]
    s = _funnel(_stock("TECH"), trs)
    s["gate"] = {"group": True, "theme": False, "rs": False, "rs_rank": 0.69}
    items = _cross(trs, px=104.0)                       # 4% past the buy point: extended
    r = _state(s, trs, items, _live())
    assert r["word"] == "Testing" and r["funnel_read"]["stopped_at"] == "money"
    assert r["reason"].startswith("the gate holds GO") and "the gate needs 80" in r["reason"]
    line = r["funnel_read"]["line"]
    # ONE STOPPING STAGE (item 10, 19 Dec): the line names Money only; the later Trigger hold (extended) goes in `also`, never in the line
    assert line.startswith("Stopped at Money.") and "extended" not in line and line.find("Weather:") < line.find("Money:")
    assert any("held: already 4.0% above 100.00: extended" in x for x in r["funnel_read"]["also"])


def test_a_name_that_has_not_crossed_is_stopped_at_trigger_and_a_stale_close_at_data():
    trs = _es("TECH")
    items = {t["id"]: {"state": "NEAR" if t["role"] == "acts" else "NOT_YET", "price": 99.0, "dist_pct": 1.0} for t in trs}
    r = _state(_funnel(_stock("TECH"), trs), trs, items, _live())
    assert r["word"] == "Near" and r["funnel_read"]["stopped_at"] == "trigger" and r["funnel_read"]["line"].startswith("Stopped at Trigger. ")
    assert "Trigger: near: 1.0% under 100.00" in r["funnel_read"]["line"] and _order_ok(r["funnel_read"]["line"])
    old = _funnel(_stock("TECH", ref_date="2026-12-11"), trs)
    r = _state(old, trs, items, _live())
    assert r["funnel_read"]["stopped_at"] == "data" and r["funnel_read"]["line"].startswith("Stopped at Data. Data: its last close on file is 11 Dec")


def test_the_book_writes_the_same_line_at_the_close_and_the_weather_never_stops_a_name():
    trs = _es("TECH")
    s = _funnel(_stock("TECH"), trs, wx=RISK_OFF)       # risk-off narrows money; Technology leads on the short-term read, so it still passes
    fr = SG.funnel_read(s, None, {"weather": RISK_OFF})
    assert fr["stopped_at"] == "trigger" and "Weather: risk-off, 6 of 16 signals good" in fr["line"] and "Trigger: not read yet" in fr["line"]


def test_compute_names_writes_the_line_and_the_go_review_copies_it_word_for_word():
    trs = _es("TECH", buy=100.0, stop=90.0)
    s = _funnel(_stock("TECH"), trs)
    s["sources"] = ["Entry Scanner"]
    book = {"stocks": [s], "triggers": trs, "holidays": []}
    names = tier.compute_names(book, _cross(trs), {}, "Thu 17 Dec 23:10 SGT", "2026-12-17T15:10:00+00:00", SES, vols={"TECH": {"phase": "open", "avg30": 1e6, "pace": 1.2}},
                               call="NEUTRAL", gate=_live())
    n = names["TECH"]
    assert n["tier"] == "go" and n["funnel_read"]["line"].startswith("GO: every stage passes.") and n["changes"] == []
    rv = RV.review_one("TECH", s, n, {"pace": 1.2}, {"weather_met": 10, "weather_of": 16, "call": "NEUTRAL"}, {"by_sector": {}, "held": {}, "total": 0.0}, None,
                       {"go_3s": 1, "go_days_3s": 1, "go_today": 1, "repeat_today": 0})
    assert rv["funnel_line"] == n["funnel_read"]["line"] and rv["stopped_at"] is None


def test_a_held_name_reads_held_never_an_entry():
    trs = _es("TECH", buy=100.0, stop=90.0)
    s = _funnel(_stock("TECH"), trs)
    book = {"stocks": [s], "triggers": trs, "holidays": []}
    names = tier.compute_names(book, _cross(trs), {}, "x", "2026-12-17T15:10:00+00:00", SES, gate=_live(),
                               held={"TECH": {"ticker": "TECH", "state": "working", "sentence": "TECH: working, +0.40R."}})
    assert names["TECH"]["tier"] == "held" and names["TECH"]["funnel_read"] == {"stopped_at": "held", "line": "Held: managed in the held book, never scored as an entry. TECH: working, +0.40R."}


def test_no_rule_is_badged_as_the_pms_where_he_never_ruled():
    """FUNNEL.md: the false "(PM, 4 Dec night)" label on the 8% limit is gone, and the unruled numbers say "desk default, no PM ruling"."""
    src = {p.name: p.read_text(encoding="utf-8") for p in HERE.glob("*.py")}
    assert "GO_STOP_CAP" not in src["tier.py"] and "PM, 4 Dec night" not in src["tier.py"] and "FIRM =" not in src["tier.py"]
    assert "SECTOR_CAP_R" not in src["review.py"].split('"""', 2)[2] and "BOOK_CAP_R =" not in src["review.py"]
    assert "8% cap" not in src["paper.py"] and "over_cap" not in src["paper.py"]
    for f, rows in {"tier.py": [16, 17, 20, 21, 25, 26], "stages.py": [1, 4, 7, 8, 10, 11, 12, 13], "review.py": [4, 28], "check.py": [19], "funnel.py": [5, 26]}.items():
        for r in rows:
            assert "FUNNEL.md" in src[f] and re.search(rf"[Rr]ows? (\d+ and )?{r}\b", src[f]), (f, r)
    assert src["tier.py"].count("desk default, no PM ruling") >= 4 and "kept by \"keep the holds\" (18 Dec)" in src["tier.py"]
    page = (HERE.parents[0] / "dist" / "index.html").read_text(encoding="utf-8")
    assert "over the 8% cap" not in page and "PP_CAP" not in page and "over the desk's" not in page
