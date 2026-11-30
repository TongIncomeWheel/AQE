"""AQEv2 -- plain English for text inherited from v1's frozen files (Market read section).

The PM's writing rule (30 Nov 2026) bans trading shorthand on the desk: no dealer gamma, no "Stage 3",
no distribution days, no ATR multiples, no sizing advice. v1's files (aegis/output/*.json) still write that
way, so every v1 sentence the Market read tabs show passes through plain() first. Numbers are kept; only
the words change. Sizing sentences are dropped: AQE makes no decisions and sets no size.
"""
from __future__ import annotations

import re

STAGE_WORD = {"1": "basing", "2": "rising", "3": "topping", "4": "falling"}

# Whole sentences that give sizing or trade instructions: removed, never reworded.
_DROP = [
    r"\s*Cut size, tighten stops\.?",
    r"\s*Size at [\d.]+x your normal risk\.?",
    r"\s*Doctrine:[^.]*\.",
]

# (pattern, replacement), applied in order; longest phrases first.
_SUBS = [
    (r"dealers are short gamma and amplify moves", "option dealers' hedging adds to moves"),
    (r"dealers are long gamma and (?:damp|dampen) moves", "option dealers' hedging calms moves"),
    (r"dealers are short gamma", "option dealers' hedging adds to moves"),
    (r"dealers are long gamma", "option dealers' hedging calms moves"),
    (r"short gamma", "hedging that adds to moves"),
    (r"long gamma", "hedging that calms moves"),
    (r"gamma positive", "dealer hedging calms moves"),
    (r"(SPY|QQQ) gamma flip", r"\1 swing line (above it moves calm, below they grow)"),
    (r"^([\w&/ .-]{1,30}) flip$", r"\1: trend-fund turning point"),
    (r"\bBelow flip\b", "Below the swing line"),
    (r"\bAbove flip\b", "Above the swing line"),
    (r"is in Stage ([1-4]) \(\w+\): the distribution phase of the cycle,", lambda m: "is " + STAGE_WORD[m.group(1)] + ":"),
    (r"is in Stage ([1-4]) \(\w+\)", lambda m: "is " + STAGE_WORD[m.group(1)]),
    (r"the distribution phase of the cycle", "the phase where a rise stalls"),
    (r"Distribution days \(down closes on heavier volume\)", "Down days on heavier volume"),
    (r"distribution days \(down closes on heavier volume\)", "down days on heavier volume"),
    (r"at the canon's market-top reading on distribution days", "at the count of heavy-volume down days that has marked past tops"),
    (r"O'Neil's canon reads 4 or more as a market top", "4 or more in 25 sessions has marked past market tops"),
    (r"at or above the canon's top signal \((\d+)\)", r"at or above the level that has marked past tops (\1)"),
    (r"[Dd]istribution days", "heavy-volume down days"),
    (r"Stage 3 is distribution:\s*", "Topping means "),
    (r"Stage ([1-4]) \((?:Basing|Advancing|Topping|Declining)\)", lambda m: STAGE_WORD[m.group(1)]),
    (r"Stage [1-4] means", "This phase means"),
    (r"in Stage ([1-4])", lambda m: STAGE_WORD[m.group(1)]),
    (r"Stage ([1-4])", lambda m: STAGE_WORD[m.group(1)]),
    (r"(\d+(?:\.\d+)?) ATRs (below|above) its 50-day line", r"\1 typical daily moves \2 its 50-day average"),
    (r"VIX/VIX3M is ([\d.]+), above 1\.00", r"One-month option prices are above three-month ones (ratio \1)"),
    (r"VIX/VIX3M is ([\d.]+), below 1\.00", r"One-month option prices are below three-month ones (ratio \1)"),
    (r"^Stance:\s*", "Reading: "),
]


def plain(text):
    """One string in plain English. Non-strings pass through unchanged."""
    if not isinstance(text, str) or not text:
        return text
    t = text
    for p in _DROP:
        t = re.sub(p, "", t)
    for p, r in _SUBS:
        t = re.sub(p, r, t)
    return t.strip()


def deep(obj):
    """plain() over every string in a dict / list (v1 read_me_first blocks)."""
    if isinstance(obj, dict):
        return {k: deep(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [deep(v) for v in obj]
    return plain(obj)


def stage_name(s):
    """'Stage 3 (Topping)' -> 'Topping'. Used in the Technicals and Sector tables."""
    if not isinstance(s, str):
        return s
    m = re.search(r"([1-4])", s)
    return STAGE_WORD[m.group(1)].capitalize() if m and "stage" in s.lower() else s
