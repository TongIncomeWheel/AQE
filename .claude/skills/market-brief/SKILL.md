---
name: market-brief
description: Write the VALEN desk's house view (daily + weekly Market Brief) from the latest build. Use when the PM says "write the market brief", "write the house view", "refresh the brief", "daily brief", "weekly brief", or after a Build data & refresh when the house view is older than the data.
---

# Market brief: the house view

The VALEN desk's **Market brief** tab has two layers:
- **Mechanical view**: computed by `valen_ui/build.py` → `valen_ui/brief.py` into `valen_ui/dist/data.json["brief"]`
  (plus the CS Weekly facts in `data.json["cs_view"]`). Numbers only, readings only.
- **House view**: written by Claude in this session (the PM's subscription; no API key, no script calls a model)
  into `valen_ui/dist/house_view.json`, then published to the page with `python valen_ui/house_view.py`.

## Steps
1. **Fresh data first.** If `data.json`'s `brief.as_of` is older than the last US close, ask the PM to press
   **Build data & refresh** on the desk (or run `python valen_ui/build.py` after the price refresh). Never write a
   house view on stale data without saying so.
2. **Read the build**, all of it that matters: `brief.scorecard`, `brief.confirmation` (the 8 cross-asset checks),
   `brief.lines`, `brief.breadth` (+ `days`), `brief.pairs`, `brief.sentiment` (VIX vs realised, put/call,
   positioning), `brief.rates_credit` (curve, junk-bond spread, breakevens), `brief.assets`, `brief.sectors`,
   `brief.technicals`, `brief.key_levels`, `brief.calendar`, `brief.crown`, `brief.stage_read`, `brief.scenarios`,
   and `data.json["weather"]` (the 8-check stance). Read `data.json["cs_view"]` for the CS Weekly's facts.
3. **Write `valen_ui/dist/house_view.json`** in this shape:
   ```json
   {"written_by": "Claude (Claude Code session, PM's subscription)",
    "written_at": "YYYY-MM-DD HH:MM SGT", "for_session": "<brief.as_of>",
    "inputs": "data.json built <meta.built_at>",
    "weekly": {"lean": "FLAT: no lean | UP: ... | DOWN: ...", "headline": "...",
               "points": [{"b": "Bold lead.", "t": "Sentence with the numbers."}],
               "wrong_if": ["..."], "unpriced": [{"status": "ESCALATED|DEVELOPING|STANDING", "text": "..."}]},
    "daily":  {"lean": "...", "headline": "...", "points": [{"b": "...", "t": "..."}]}}
   ```
   Weekly: 5-7 points; daily: 3-5 points. Then run `python valen_ui/house_view.py` (validates and writes
   `house_view.js`, which the page loads).
4. Tell the PM the lean and the headline in two lines; offer to publish the desk artifact.

## How to write it (the house view is judgement, the mechanical view is not)
- **Lead with what the data disagrees about**, not a list of numbers: e.g. breadth repairing while credit widens.
  That tension is the intelligence; the tables already show the data.
- **Every claim carries its number and its source field** (3.3 points, 377bp, 52.5% of 1,702 names). Never a number
  that is not in the build. If a source is UNAVAILABLE, say what is missing instead of guessing.
- **A lean is allowed** (PM decision 2026-11-30: mechanical view + house view), with the lines that would change it
  (`wrong_if`). AQE's mechanical layer still makes no decision and no sizing; the house view is labelled as Claude's.
- **Our words, not the CS report's.** The CS Weekly is a separate source: compare with it (agree/differ), never copy
  its prose. Facts like his levels may be cited as "CS's line".
- Plain English, short sentences, no jargon without its meaning (same voice as Crown's `explain.py`).
- Timestamps in SGT; market times in ET.
