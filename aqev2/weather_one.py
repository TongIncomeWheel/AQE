"""AQEv2 -- ONE Weather reading (PM 2026-11-30: "one dashboard integrated for weather").

Joins every market check the desk measures into a single reading with one count and one word:
  Trend (QQQ daily / weekly / 5-day) and whole-market breadth from the AQEv2 price file (market_v2.py),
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


# Plain English for each area: (when it is good, when it is bad). PM 2026-11-30: "what does this even mean?"
PLAIN = {
    "Trend": ("the index trend is up", "the index trend is still down"),
    "Breadth": ("most stocks are rising with the index", "few stocks are joining in"),
    "Participation & leadership": ("the average stock and chips are keeping up with the index", "the index is being carried by a few names"),
    "Credit": ("lenders are calm", "lenders are nervous (junk-bond spreads widening)"),
    "Rates": ("bond yields are steady", "bond yields are jumping"),
    "Volatility": ("volatility is calming", "volatility is rising"),
    "Your own tape": ("your recent trades are working", "your last five closed trades lost money overall"),
}
MEANS = {"RISK ON": "Most signals are good: conditions favour taking new trades.",
         "NEUTRAL": "The signals are split: be choosy, only the best setups.",
         "RISK OFF": "Most signals are bad: conditions favour waiting."}


def _join(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _group(src_group: str, label: str = "") -> str:
    if not src_group:  # older snapshots saved checks without their group
        lab = (label or "").lower()
        src_group = ("Trend" if ("trend" in lab or "buy signal" in lab or "5-day line" in lab) else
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
    good = [PLAIN[g["name"]][0] for g in groups if g["name"] in PLAIN and g["known"] and g["passed"] / g["known"] > 0.5]
    bad = [PLAIN[g["name"]][1] for g in groups if g["name"] in PLAIN and g["known"] and g["passed"] / g["known"] < 0.5]
    tr = next((g for g in groups if g["name"] == "Trend"), None)
    if tr:
        off = [x for x in ("daily", "weekly") if any(c["pass"] is False and f"{x} trend" in c["label"].lower() for c in tr["checks"])]
        old = PLAIN["Trend"][1]
        new = "the index trend is still down" + (f" (QQQ's {' and '.join(off)} trend{'s are' if len(off) > 1 else ' is'} not up)" if off else "")
        bad = [new if b == old else b for b in bad]
    head = (f"Weather: {word.title()}. {MEANS[word]}" if word else "Weather: not read.")
    summary = f"{passed} of {len(known)} signals are good."
    if good:
        summary += " Good: " + _join(good) + "."
    if bad:
        summary += " Bad: " + _join(bad) + "."
    return {"status": "PARTIAL" if missing else "OK", "word": word, "passed": passed, "known": len(known),
            "share": round(share * 100, 1) if share is not None else None, "groups": groups,
            "strong": strong, "weak": weak, "headline": head, "summary": summary, "good": good, "bad": bad,
            "missing": [f"{g} checks not saved for this session" for g in missing],
            "rule": "Risk on when 65% or more of the checks hold, risk off at 35% or fewer, neutral between. "
                    "A reading, never a size."}
