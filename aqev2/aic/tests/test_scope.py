"""The committee's names: a Momentum breakout still forming is not a set-up yet (22 Dec 2026: 727 of them made the packet 944 names)."""
import sys
from pathlib import Path

A = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(A / "aic"), str(A)]
import brief  # noqa: E402
import packet  # noqa: E402

MB, UR = "Momentum breakout", "Undercut and rally"


def _r(*fams, ok=True):
    return {"layers": {"setup": {"ok": ok}}, "setup": fams[0][0], "setup_status": fams[0][1], "setups_all": [{"family": f, "status": s} for f, s in fams]}


def test_only_a_forming_momentum_breakout_with_nothing_else_is_left_out():
    assert packet.forming_only(_r((MB, "WATCH")))
    assert not packet.forming_only(_r((MB, "READY")))
    assert not packet.forming_only(_r((MB, "WATCH"), (UR, "WATCH")))
    assert not packet.forming_only(_r((UR, "WATCH")))
    assert not packet.forming_only(_r((MB, "WATCH"), ok=False))


def test_the_lowest_gap_in_five_years_reads_low_not_usual():
    """Chips against the S&P 500, 22 Dec 2026: rank 0 of 100 was printed as the usual range."""
    assert [brief._band(x) for x in (0.0, 10, 11, 90, None)] == ["LOW", "LOW", "USUAL RANGE", "HIGH", "USUAL RANGE"]
