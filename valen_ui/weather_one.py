"""VALEN desk -- ONE Weather reading (PM 2026-11-30: "one dashboard integrated for weather").

Joins every market check the desk measures into a single reading with one count and one word:
  Trend (QQQ daily / weekly / 5-day) and whole-market breadth from AQE's VALEN dashboard file,
  participation, leadership, credit, rates and volatility from the brief's cross-asset checks,
  and the PM's own last five trades.
Word: RISK ON when 65% or more of the known checks hold, RISK OFF at 35% or fewer, NEUTRAL between.
A reading, never a size. A check that could not be read is skipped, never counted as failed.
"""
from __future__ import annotations

ON, OFF = 0.65, 0.35
ORDER = ["Trend", "Breadth", "Participation & leadership", "Credit", "Rates", "Volatility", "Your own tape"]
NOUN = {"Trend": "trend", "Breadth": "breadth", "Participation & leadership": "participation",
        "Credit": "credit", "Rates": "rates", "Volatility": "volatility", "Your own tape": "your own trades"}


def _group(src_group: str, label: str = "") -> str:
    if not src_group:  # older snapshots saved checks without their group
        lab = (label or "").lower()
        src_group = ("Trend" if ("buy signal" in lab or "5-day line" in lab) else
                     "Your own tape" if "trades" in lab else "Breadth")
    g = (src_group or "").lower()
    if g.startswith("trend"):
        return "Trend"
    if g.startswith("breadth"):
        return "Breadth"
    if g in ("participation", "leadership"):
        return "Participation & leadership"
    if g.startswith("credit"):
        return "Credit"
    if g.startswith("rates"):
        return "Rates"
    if g.startswith("volatility"):
        return "Volatility"
    if "tape" in g:
        return "Your own tape"
    return src_group or "Other"


def build(weather_checks, confirmation) -> dict:
    checks = []
    for c in weather_checks or []:
        g = _group(c.get("group"), c.get("label"))
        checks.append({"group": g, "label": c.get("label"), "pass": c.get("pass"),
                       "detail": c.get("detail") or ("on QQQ" if g == "Trend" else "whole market" if g == "Breadth" else "")})
    if isinstance(confirmation, dict) and confirmation.get("status") == "OK":
        for c in confirmation.get("checks") or []:
            checks.append({"group": _group(c.get("group")), "label": c.get("label"), "pass": c.get("pass"),
                           "detail": c.get("detail") or ""})
    if not checks:
        return {"status": "UNAVAILABLE", "reason": "no checks read"}
    known = [c for c in checks if c["pass"] is not None]
    passed = sum(1 for c in known if c["pass"])
    share = passed / len(known) if known else None
    word = None if share is None else "RISK ON" if share >= ON else "RISK OFF" if share <= OFF else "NEUTRAL"
    groups = []
    for g in ORDER + sorted({c["group"] for c in checks} - set(ORDER)):
        cs = [c for c in checks if c["group"] == g]
        if cs:
            k = [c for c in cs if c["pass"] is not None]
            groups.append({"name": g, "passed": sum(1 for c in k if c["pass"]), "known": len(k), "checks": cs})
    strong = [NOUN.get(g["name"], g["name"]) for g in groups if g["known"] and g["passed"] / g["known"] > 0.5]
    weak = [NOUN.get(g["name"], g["name"]) for g in groups if g["known"] and g["passed"] / g["known"] < 0.5]
    missing = [g for g in ("Trend", "Breadth") if not any(x["name"] == g for x in groups)]
    head = f"Weather: {word.title() if word else 'not read'}. {passed} of {len(known)} checks hold."
    if strong:
        head += " Holding up: " + ", ".join(strong) + "."
    if weak:
        head += " Not holding: " + ", ".join(weak) + "."
    return {"status": "PARTIAL" if missing else "OK", "word": word, "passed": passed, "known": len(known),
            "share": round(share * 100, 1) if share is not None else None, "groups": groups,
            "strong": strong, "weak": weak, "headline": head,
            "missing": [f"{g} checks not saved for this session" for g in missing],
            "rule": "Risk on when 65% or more of the checks hold, risk off at 35% or fewer, neutral between. "
                    "A reading, never a size."}
