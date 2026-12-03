"""Copies the desk's shortlist (artifact database collection "shortlist") into dist/shortlist.json for the book.

The page mirrors every tick to the database. A cloud session reads that collection with the ArtifactData tool (action "list",
collection "shortlist"), saves the rows as JSON, then:

    python aqev2/triggers/shortlist_sync.py rows.json

rows.json is the list of documents (each {t, name, src, why, ses, at}) or {"items": [...]} or the tool's own {"docs": [{"data": {...}}]}.
An EMPTY list is written as status OK with 0 names (the PM really has none); a missing or unreadable file is never turned into an empty list.
"""
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

DIST = Path(__file__).resolve().parents[1] / "dist"


def main(path: str) -> None:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = raw if isinstance(raw, list) else raw.get("items") or raw.get("docs") or raw.get("documents") or []
    items = []
    for r in rows:
        r = r.get("data", r) if isinstance(r, dict) else {}
        if r.get("t"):
            items.append({k: r.get(k) for k in ("t", "name", "src", "why", "ses", "at")})
    out = {"status": "OK", "reason": None, "updated": datetime.now(ZoneInfo("Asia/Singapore")).strftime("%a %d %b %H:%M SGT"), "items": items}
    (DIST / "shortlist.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"shortlist.json: {len(items)} names")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: shortlist_sync.py rows.json")
    main(sys.argv[1])
