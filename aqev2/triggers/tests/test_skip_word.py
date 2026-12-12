"""PM, 12 Dec 2026: the committee's "pass" is now "skip" (pass has multiple meanings). Older files still say PASS and must read as SKIP."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "aic"))
import tally as TL  # noqa: E402
import validate as V  # noqa: E402


def test_tally_reads_old_pass_as_skip():
    final = {"AAA": {"a": "PASS", "b": "SKIP", "c": "SKIP", "d": "PASS", "e": "HOLD"}}
    out = TL.tally(final, {})
    assert TL.STANCES == ("ADVANCE", "HOLD", "SKIP")
    assert out["AAA"]["verdict"] == "SKIP" and out["AAA"]["counts"] == {"ADVANCE": 0, "HOLD": 1, "SKIP": 4}


def test_validator_upgrades_old_forms_replies_and_challenges():
    doc = {"answers": [{"stance": "PASS"}, {"stance": "HOLD"}], "replies": [{"stance_after": "PASS"}], "challenges": [{"target": "PASS"}]}
    V.upgrade(doc)
    assert [a["stance"] for a in doc["answers"]] == ["SKIP", "HOLD"]
    assert doc["replies"][0]["stance_after"] == "SKIP" and doc["challenges"][0]["target"] == "SKIP"
