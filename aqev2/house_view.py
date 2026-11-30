"""Publish the house view written by Claude: checks aqev2/dist/house_view.json and writes
house_view.js next to it (the page loads it as a script, so it also works opened from the folder).

    python aqev2/house_view.py

Shape (one entry per week, keyed by the week's Monday; one per session, keyed by its date):
  {"written_by": "...",
   "weeks": {"2026-11-30": {"for_session": "2026-11-27", "written_at": "...", "outlook": "NEUTRAL", "outlook_why": "...", "headline": "...",
                            "points": [{"b": "...", "t": "..."}], "wrong_if": ["..."],
                            "unpriced": [{"status": "...", "text": "..."}]}},
   "days":  {"2026-11-30": {"for_session": "2026-11-30", "written_at": "...", "outlook": "NEUTRAL", "outlook_why": "...", "headline": "...",
                            "points": [{"b": "...", "t": "..."}]}}}
"""
import json
import sys
from datetime import date
from pathlib import Path

DIST = Path(__file__).resolve().parent / "dist"
# The rating, in plain words (PM 2026-11-30: no trader jargon like "flat: no lean").
OUTLOOKS = ("BULLISH", "MILDLY BULLISH", "NEUTRAL", "MILDLY BEARISH", "BEARISH")


def main():
    j = json.loads((DIST / "house_view.json").read_text(encoding="utf-8"))
    for group in ("weeks", "days"):
        if not isinstance(j.get(group), dict):
            sys.exit(f"house_view.json needs a '{group}' object")
        for key, v in j[group].items():
            try:
                d = date.fromisoformat(key)
            except ValueError:
                sys.exit(f"{group}: key {key!r} is not a date")
            if group == "weeks" and d.weekday() != 0:
                sys.exit(f"weeks: {key} is not a Monday (key each week by its Monday)")
            for f in ("for_session", "written_at", "headline", "outlook", "outlook_why", "exec"):
                if not v.get(f):
                    sys.exit(f"{group}[{key}] is missing '{f}'")
            if v["outlook"] not in OUTLOOKS:
                sys.exit(f"{group}[{key}]: outlook must be one of {', '.join(OUTLOOKS)}")
            for i, sec in enumerate(v.get("sections") or []):  # PM writing rule 30 Nov: plain headers, tables
                if not sec.get("h") or not any(sec.get(k) for k in ("text", "bullets", "table")):
                    sys.exit(f"{group}[{key}].sections[{i}] needs 'h' and one of text / bullets / table")
                t = sec.get("table")
                if t and any(len(r) != len(t.get("cols") or []) for r in t.get("rows") or []):
                    sys.exit(f"{group}[{key}].sections[{i}]: every table row needs one cell per column")
            if len(v["exec"]) > 6:
                sys.exit(f"{group}[{key}]: 'exec' is the bottom line: 3-4 bullets (6 at most)")
    for key, v in (j.get("money") or {}).items():  # Where the money is: summary write-up, keyed by session
        date.fromisoformat(key)
        for f in ("for_session", "written_at", "headline", "points"):
            if not v.get(f):
                sys.exit(f"money[{key}] is missing '{f}'")
    body = json.dumps(j, ensure_ascii=False).replace("</", "<\\/")
    (DIST / "house_view.js").write_text("window.AQE_HOUSE=" + body + ";\n", encoding="utf-8")
    print(f"house view published: weeks {sorted(j['weeks'])}, days {sorted(j['days'])}")


if __name__ == "__main__":
    main()
