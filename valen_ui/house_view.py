"""Publish the house view written by Claude: checks valen_ui/dist/house_view.json and writes
house_view.js next to it (the page loads it as a script, so it also works opened from the folder).

    python valen_ui/house_view.py
"""
import json
import sys
from pathlib import Path

DIST = Path(__file__).resolve().parent / "dist"
REQUIRED = {"written_at", "for_session", "weekly", "daily"}


def main():
    src = DIST / "house_view.json"
    j = json.loads(src.read_text(encoding="utf-8"))
    missing = REQUIRED - set(j)
    if missing:
        sys.exit(f"house_view.json is missing {sorted(missing)}")
    for mode in ("weekly", "daily"):
        v = j[mode]
        if not v.get("headline") or not v.get("points"):
            sys.exit(f"house_view.json: '{mode}' needs a headline and points")
    body = json.dumps(j, ensure_ascii=False).replace("</", "<\\/")
    (DIST / "house_view.js").write_text("window.VALEN_HOUSE=" + body + ";\n", encoding="utf-8")
    print(f"house view for {j['for_session']} published ({len(j['weekly']['points'])} weekly, {len(j['daily']['points'])} daily points)")


if __name__ == "__main__":
    main()
