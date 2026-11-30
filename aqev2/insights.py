"""AQEv2 -- Adhoc Insights: guru updates forwarded by a peer, summarised by Claude.

    python aqev2/insights.py      (also run by build.py)

Claude writes each update into dist/insights.json (the `adhoc-insight` skill); this script checks
every entry and writes dist/insights.js for the page. Both files are committed (PM 2026-11-30: private
content, not under copyright, keep it in git; note the repo is public).

Entry shape (newest first is not required; the page sorts):
  id, received (YYYY-MM-DD), source (who said it), via (who forwarded it), title,
  said [points, our words, short], verdict AGREES | ADDS | CHALLENGES,
  vs_our_read (one sentence: against the desk's Weather word and Outlook at the time),
  consider [concrete things to check], names [tickers], themes [names],
  summary_impact (what it changed in the Summary call, or "none"), written_at.
A bad entry is LOUD: it is listed in `rejected` with the reason, never silently dropped.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

DIST = Path(__file__).resolve().parent / "dist"
SRC, OUT = DIST / "insights.json", DIST / "insights.js"
VERDICTS = ("AGREES", "ADDS", "CHALLENGES")
REQUIRED = ("id", "received", "source", "title", "said", "verdict", "vs_our_read", "consider")


def check(item: dict) -> str | None:
    miss = [k for k in REQUIRED if not item.get(k)]
    if miss:
        return "missing " + ", ".join(miss)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(item["received"])):
        return "received must be YYYY-MM-DD"
    if item["verdict"] not in VERDICTS:
        return f"verdict must be one of {', '.join(VERDICTS)}"
    if not isinstance(item["said"], list) or not isinstance(item["consider"], list):
        return "said and consider must be lists"
    return None


def build() -> dict:
    if not SRC.exists():
        doc = {"status": "EMPTY", "reason": "no insights on this machine yet", "items": [], "rejected": []}
    else:
        try:
            raw = json.loads(SRC.read_text(encoding="utf-8"))
            items, rejected = [], []
            for it in raw.get("items") or []:
                why = check(it)
                (rejected.append({"id": it.get("id"), "reason": why}) if why else items.append(it))
            items.sort(key=lambda x: (x["received"], x.get("written_at") or ""), reverse=True)
            doc = {"status": "OK" if items else "EMPTY", "reason": None if items else "no valid insights",
                   "items": items, "rejected": rejected}
        except Exception as exc:  # noqa: BLE001
            doc = {"status": "UNAVAILABLE", "reason": f"insights.json unreadable: {type(exc).__name__}: {exc}",
                   "items": [], "rejected": []}
    body = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    OUT.write_text("window.AQE_INSIGHTS=" + body.replace("</", "<\\/") + ";\n", encoding="utf-8")
    return doc


if __name__ == "__main__":
    d = build()
    print(f"insights: {d['status']} · {len(d['items'])} kept · {len(d['rejected'])} rejected"
          + "".join(f"\n  rejected {r['id']}: {r['reason']}" for r in d["rejected"]))
