"""Shared bits for the Triggers module: the sessions calendar and the sentence-to-level reader.

A trigger is only ever built from a number the sources already wrote (a level in a scan row, a scanner row, a voice's own
sentence, a house-view line). Nothing is invented here. A sentence with no level in it is not turned into a guess.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

SGT = ZoneInfo("Asia/Singapore")
NY = ZoneInfo("America/New_York")
NEAR_PCT = 1.5  # PM 3 Dec 2026: "Near" = within 1.5% of the level

# NYSE full-closure days (weekday holidays). Early closes are read live from FMP's holiday table by the monitor.
HOLIDAYS = {
    "2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05",
    "2027-09-06", "2027-11-25", "2027-12-24",
}

# Days the market closes at 13:00 New York (the published NYSE calendar: the day before Christmas 2026, the day after Thanksgiving 2027).
# FMP's holiday table ended on 27 Nov 2026 when this was written (21 Dec 2026), so these two were not machine-checked: confirm when it is extended.
EARLY_CLOSES = {"2026-12-24": "13:00", "2027-11-26": "13:00"}
CALENDAR_UNTIL = "2027-12-31"   # the last day HOLIDAYS and EARLY_CLOSES cover: past it, anything that needs the calendar refuses (the Cockpit's engine)


def is_session(d: date) -> bool:
    return d.weekday() < 5 and d.isoformat() not in HOLIDAYS


def add_sessions(start: str, n: int) -> str:
    """The date n trading sessions after `start` (YYYY-MM-DD)."""
    d = date.fromisoformat(start)
    while n > 0:
        d += timedelta(days=1)
        if is_session(d):
            n -= 1
    return d.isoformat()


def sgt_stamp(dt: datetime | None = None) -> str:
    dt = (dt or datetime.now(SGT)).astimezone(SGT)
    return dt.strftime("%a %d %b %H:%M SGT")


_NUM = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\d])")
# a number followed by these is a count or a measure, never a price level
_NOT_LEVEL = re.compile(r"^\s*(%|-day|-week|-month|-session|\s*days?\b|\s*weeks?\b|\s*sessions?\b|\s*times\b|x\b|bp\b|\s*bp\b|\s*daily\b|\s*per\b)", re.I)
_CLOSE = re.compile(r"\bclos(?:e|es|ed|ing)\s+(?:back\s+|firmly\s+|decisively\s+)?(above|over|through|under|below)\b", re.I)
_FALL = re.compile(r"\b(?:falls?|drops?|dips?|slips?|slides?|breaks?|loses?|trades?)\s+(?:back\s+)?(under|below)\b", re.I)
_VOL = re.compile(r"volume[^.;]{0,30}?(\d+(?:\.\d+)?)\s*(?:times|x)\b", re.I)
_WINDOW = re.compile(r"within\s+(\d+)\s+sessions?", re.I)


def _first_level(tail: str) -> float | None:
    for m in _NUM.finditer(tail):
        if _NOT_LEVEL.match(tail[m.end():m.end() + 12]):
            continue
        if m.start() > 0 and tail[m.start() - 1] == "-":  # "-100" is an indicator reading, never a price
            continue
        return float(m.group(1).replace(",", ""))
    return None


def read_levels(text: str) -> list[dict]:
    """Every checkable price level in one sentence: [{kind, level, vol_mult, window}].

    kind is close_above / close_below (a daily close) or price_below (it trades under). Only these phrasings are read:
    "close above N", "closes back under N", "falls under N". "Tightens under N" or "a pullback to ..." are not
    levels to break, so they are left for the caller to show as a judgement (manual) line.
    """
    out: list[dict] = []
    text = text or ""
    vol = _VOL.search(text)
    win = _WINDOW.search(text)
    for rx, closing in ((_CLOSE, True), (_FALL, False)):
        for m in rx.finditer(text):
            tail = re.split(r"\s+or\s+|;|\.\s", text[m.end():m.end() + 140])[0]
            lv = _first_level(tail)
            if lv is None:
                continue
            up = m.group(1).lower() in ("above", "over", "through")
            if not closing and up:
                continue
            kind = ("close_" if closing else "price_") + ("above" if up else "below")
            out.append({"kind": kind, "level": lv,
                        "vol_mult": float(vol.group(1)) if (vol and up) else None,
                        "window": int(win.group(1)) if win else None})
    return out
