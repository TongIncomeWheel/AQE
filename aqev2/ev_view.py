"""AQEv2 -- EV Finder view: packs the EV Finder outputs for the page.

    python aqev2/ev_view.py       (also run by build.py)

Reads, and never computes:
  dist/ev_finder.json                         AQEv2's own run of the peer's method (aqev2/ev_finder.py)
  archive/ev_finder/*_published.json          the peer's own published lists (newest is shown beside ours)
  archive/ev_finder/calibration_*.json        how closely our replica matched his last published run
Writes dist/ev_finder.js (window.AQE_EV). A missing piece is LOUD: its block carries status + reason.
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIST, ARCH = HERE / "dist", HERE / "archive" / "ev_finder"


def _load(p: Path, what: str) -> dict:
    if not p or not p.exists():
        return {"status": "UNAVAILABLE", "reason": f"{what}: not built yet"}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        d.setdefault("status", "OK")
        return d
    except Exception as exc:  # noqa: BLE001
        return {"status": "UNAVAILABLE", "reason": f"{what} unreadable: {type(exc).__name__}: {exc}"}


def _newest(pattern: str) -> Path | None:
    files = sorted(ARCH.glob(pattern))
    return files[-1] if files else None


def build() -> dict:
    doc = {"ours": _load(DIST / "ev_finder.json", "AQEv2 run (aqev2/ev_finder.py)"),
           "peer": _load(_newest("*_published.json"), "peer's published list"),
           "calibration": _load(_newest("calibration_*.json"), "Calibration against the peer's list")}
    body = json.dumps(doc, ensure_ascii=False, separators=(",", ":"), default=str)
    (DIST / "ev_finder.js").write_text("window.AQE_EV=" + body.replace("</", "<\\/") + ";\n", encoding="utf-8")
    return doc


if __name__ == "__main__":
    d = build()
    print("ev_view: " + " · ".join(f"{k} {v.get('status')}" for k, v in d.items()))
