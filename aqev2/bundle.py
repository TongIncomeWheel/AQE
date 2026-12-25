"""AQEv2 -- pack the desk into ONE file that opens inside the Claude app.

    python aqev2/bundle.py        (repo root; no arguments; also run at the end of build.py)

Reads dist/index.html and inlines the data scripts it would otherwise load from beside it
(data.js, house_view.js, cs_view.js and insights.js when present), writing dist/AQEv2.html. Nothing else changes:
the page code is the same, so the one file and the folder version can never disagree.

dist/AQEv2.html is a build product (about 1 MB, changes every build), so it is gitignored and rebuilt on demand.
A missing data file is LOUD: the bundle refuses to write without data.js.
"""
from __future__ import annotations

import sys
from pathlib import Path

DIST = Path(__file__).resolve().parent / "dist"
OUT = DIST / "AQEv2.html"
SCRIPTS = ("data.js", "house_view.js", "cs_view.js", "insights.js", "ev_finder.js", "scan.js", "chart_scans.js", "entry_scanner.js", "entry_scanner_ma.js", "sector_query.js", "stage_weather.js", "aic.js", "triggers.js", "money_live_ref.js", "fear_greed.js", "leadership.js", "mission.js")


def bundle() -> Path:
    html = (DIST / "index.html").read_text(encoding="utf-8")
    if not (DIST / "data.js").exists():
        raise SystemExit("bundle: dist/data.js missing -- run build.py first; nothing written")
    for name in SCRIPTS:
        tag = f'<script src="{name}" onerror="this.remove()"></script>'
        if tag not in html:
            raise SystemExit(f"bundle: index.html no longer loads {name} the expected way; nothing written")
        p = DIST / name
        # Escape "</" so no string inside a data file can close the tag early.
        if p.exists():
            body = p.read_text(encoding="utf-8").replace("</", "<\\/")
            inline = "<script>\n" + body + "</script>"
        else:
            inline = f"<!-- {name}: not present on this machine -->"
        html = html.replace(tag, inline)
    OUT.write_text(html, encoding="utf-8")
    return OUT


if __name__ == "__main__":
    out = bundle()
    print(f"wrote {out} ({out.stat().st_size // 1024} KB): the whole desk in one file")
    sys.exit(0)
