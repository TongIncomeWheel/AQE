"""THE STRETCH IS READ AT THE ENTRY (coordinator 19 Dec, defect 1; his text PB 979, 986: the stretch is run "before the order exists, not after
the fill", on the EMA 50 of his charts, PB 387). The Entry Scanner's night stretch and "past the buy point" are a PREVIEW on the card, never a
Set-up hold; a cross is held at Trigger when the live price is 4+ daily ranges above the EMA 50. Made-up data, no network."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tactics as TC  # noqa: E402
import tier  # noqa: E402
from test_funnel import _cross, _es, _funnel, _live, _state, _stock  # noqa: E402


def test_the_night_stretch_and_past_the_buy_point_are_previews_and_other_no_buys_are_not():
    assert TC.is_preview("Entry Scanner: 4.1 daily ranges stretched above its 50-day (limit 4).")
    assert TC.is_preview("6.2% past the buy point 11.79 (limit 5%; at the close, a preview)")
    assert not TC.is_preview("Entry Scanner: the market reads risk off.") and not TC.is_preview("late in the run: base #5 (a fourth base or later)")


def test_the_stretch_at_a_cross_is_decided_at_the_level_and_the_live_price_is_only_a_flag():
    """Phase 4 (desk reading of PB 986, PM to confirm): decided at the signal's own price, the level it crossed. Where the price is now is said."""
    trs = _es("TECH", buy=100.0, stop=97.0)
    s = _funnel(_stock("TECH"), trs)
    s["stretch_ref"] = {"ema50": 89.5, "range": 2.5}          # at the level 100: 4.2 ranges: held
    r = _state(s, trs, _cross(trs, px=100.5), _live())
    assert r["funnel_read"]["stopped_at"] == "trigger" and "stretched 4.2 daily ranges above the EMA 50 at 100.00, the level it crossed" in r["funnel_read"]["line"]
    s["stretch_ref"] = {"ema50": 90.5, "range": 2.5}          # 3.8 at the level, 4.0 at 100.5: GO, with the flag
    r = _state(s, trs, _cross(trs, px=100.5), _live())
    assert r["word"] == "ACT" and r["funnel_read"]["stopped_at"] is None and "past his limit at this price" in r["checks"]["stretch_now"]["text"]


def test_the_close_read_holds_a_name_whose_buy_level_itself_is_stretched():
    trs = _es("TECH", buy=100.0, stop=97.0)
    s = _funnel(_stock("TECH"), trs)
    s["stretch_ref"] = {"ema50": 80.0, "range": 4.0}          # a cross at 100 would be 5.0 ranges above the EMA 50
    assert ["trigger", "a cross at 100.00 would be 5.0 daily ranges above the EMA 50 (limit 4, PB 979)"] in tier.static_holds(s, trs)
    s["stretch_ref"] = {"ema50": 90.0, "range": 4.0}
    assert not [h for h in tier.static_holds(s, trs) if "EMA 50" in h[1]]


def test_the_committed_book_carries_no_night_stretch_as_a_set_up_block():
    import json
    b = json.loads((Path(__file__).resolve().parents[2] / "dist" / "triggers.json").read_text())
    for s in b["stocks"]:
        assert not any(TC.is_preview(x["text"]) for x in s.get("blocked_by") or []), s["ticker"]
