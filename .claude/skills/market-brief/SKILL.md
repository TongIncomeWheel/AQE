---
name: market-brief
description: Write the AQEv2's house view (daily + weekly Market Brief) from the latest build. Use when the PM says "write the market brief", "write the house view", "refresh the brief", "daily brief", "weekly brief", or after a Build data & refresh when the house view is older than the data.
---

# Market brief: the house view

The AQEv2's **Weekly brief** and **Daily brief** modules (and the Market read **Summary**) have two layers:
- **Mechanical view**: computed by `aqev2/build.py` → `aqev2/brief.py` into `aqev2/dist/data.json["brief"]`
  (plus the CS Weekly facts in `data.json["cs_view"]`). Numbers only, readings only.
- **House view**: written by Claude in this session (the PM's subscription; no API key, no script calls a model)
  into `aqev2/dist/house_view.json`, then published to the page with `python aqev2/house_view.py`.

**Layout (PM 2026-11-30).** Weekly brief = Outlook + headline + `exec` (the 30-second read: 4-6 plain bullets,
the last one saying what changes the outlook), levels (S&P 20/50/100/200-day and the stage of the market), `unpriced`
risks, then the numbers. Daily brief (macro) = Weather today (the one 16-signal reading) + the table against the weekly brief + the day in numbers + next sessions; Daily market action = what moved (market action table, sectors, theme movers) + leadership; the latest day's `exec`, outlook and sharp turns lead the Market read Summary module (no standing cockpit card on any tab). `exec`
is REQUIRED (house_view.py refuses an entry without it); `points` and `wrong_if` are optional background.

**Where the money is: Summary** (PM 2026-11-30). With each daily note, also write `money["<session>"]` in
house_view.json: `{"for_session","written_at","headline","points":[{"b","t"}]}`, 5-6 points on where money is going
in and coming out, from the strongest/weakest sectors (share of stocks above the 50-day), industry groups and themes
(rank score = rs_1m + thrust; `data.json` industry.groups / themes.baskets). Name the common thread (e.g. rate-
sensitive, AI hardware, crypto) and give the numbers; end with what it means.

**One report, not two views (PM 2026-11-30).** The brief is ONE integrated report: AQE's measurements and the CS
Weekly's facts are both inputs to a single call. Never write "ours vs CS". Where they disagree (direction, a sector
label, a line), the call settles it in one of its points and says why. The page opens on the Final assessment
(the call, what would make us wrong, not yet priced) and puts the evidence below it.

**The cockpit data** (shown in the Market read Summary module, `data.json["cockpit"]`, from `aqev2/cockpit.py`) compares the latest session
with its week's weekly brief and lists the sharp turns by fixed thresholds. The day's house entry feeds it:
its `headline`, plus optional `exec` (3-5 bullets: the 30-second read, replacing the mechanical one) and optional
`surprises` (strings: turns the thresholds cannot see, e.g. a release that moved one sector).

## Writing rule (PM, 30 Nov 2026): every daily and weekly note
Write every note the way the Crown-letter comparison was written. Model: the 30 Nov weekly in `dist/house_view.json`.
1. **Bottom line first:** `exec` = 3-4 short bullets, the call in **bold** (`**...**` renders bold; nothing else is markup).
2. **Plain headers that say what the section is for** ("Where the market stands", "Stocks against lenders: what each
   side is waiting for", "The levels that matter", "The week ahead"). Weekly: put them in `sections` (below).
3. **When two things are compared, use a table, not a paragraph** (us vs a letter, stocks vs lenders, level vs action).
4. **After every number, say what it means** ("377bp, the widest in a year: lenders want more pay to fund risky companies").
5. **No trading shorthand.** Not "distribution days", "Stage 3", "realised vol percentile", fund tickers without a
   name, scenario codes (DOLLAR_SQUEEZE). Say "heavy-volume down days", "the index is under its 30-week average",
   "options are cheap compared with how much prices are actually moving", "chips beating the S&P", "a dollar squeeze".
6. **Explain a disagreement as what each side is waiting for** (a table: side | what it shows | what it is waiting for).
7. **End with what would change the call:** `wrong_if`, each line starting with a bold outcome ("**Turns bullish:** ...").
Outside letters (Crown, CS, gurus) are inputs to the one call: a comparison table "Our read against the <letter>"
with a "Where it settles" column. Leave out any idea the letter raises that our own data has not confirmed yet
(PM 30 Nov: refiners stay out until our data confirms them).

Weekly entry fields for this layout (validated by `house_view.py`):
- `sections`: `[{"h": "Header", "sub": "optional one line", "text": "optional", "bullets": ["optional"],
  "table": {"cols": [...], "rows": [[...]]}, "after": "optional closing line"}]`, rendered in order after the Bottom line.
- `unpriced`: `[{"status": "ESCALATED|DEVELOPING|STANDING", "title": "Plain name of the risk", "text": "..."}]`.
- `wrong_if`: shown as "What would change the call" after the risks.
Daily notes follow the same rules inside `exec` and `points` (3-5 points; a table only where the page supports it).

## Steps
1. **Fresh data first.** If `data.json`'s `brief.as_of` is older than the last US close, ask the PM to press
   **Build data & refresh** on the desk (or run `python aqev2/build.py` after the price refresh). Never write a
   house view on stale data without saying so.
2. **Read the build**, all of it that matters: `brief.scorecard`, `brief.confirmation` (the 8 cross-asset checks),
   `brief.lines`, `brief.breadth` (+ `days`), `brief.pairs`, `brief.sentiment` (VIX vs realised, put/call,
   positioning), `brief.rates_credit` (curve, junk-bond spread, breakevens), `brief.assets`, `brief.sectors`,
   `brief.technicals` (with each index's stage), `brief.calendar`, `brief.stage_read` (the market's stage, v2),
   `data.json["weather"]` (trend + breadth checks from `market_v2.py`) and `data.json["weather_one"]` (the ONE 16-signal reading).
   Everything is v2 (PM 30 Nov): there is no Crown macro engine, scenario file, option walls or v1 stage file any more. Read `data.json["cs_view"]` for the CS Weekly's facts.
3. **Know which read you are writing.** The tab is organised by week (`data.json["week"]`):
   - **Weekly brief** for the week starting Monday M: written from the snapshot of the previous week's last
     session (`week.current.weekly.brief`), reviewing that week and setting the week's lines. Write it once per
     week, after the Friday close (or on the weekend).
   - **Daily read** for each session S of the week: from that session's snapshot in `week.current.days`
     (`brief` + `desk_daily`: weather checks, leading themes/groups, live setups). It is the CS-style daily and the
     trend-and-themes daily in one: what the session did, how the week's lines held, what the trend-and-themes side changed.
4. **Edit `aqev2/dist/house_view.json`** (keep earlier entries; add or replace only the one you write):
   ```json
   {"written_by": "Claude (Claude Code session, PM's subscription)",
    "weeks": {"<Monday M>": {"for_session": "<previous week's last session>", "written_at": "YYYY-MM-DD HH:MM SGT",
              "outlook": "BULLISH | MILDLY BULLISH | NEUTRAL | MILDLY BEARISH | BEARISH",
              "outlook_why": "One plain sentence: what the rating means this week and which level changes it.",
              "headline": "...",
              "points": [{"b": "Bold lead.", "t": "Sentence with the numbers."}],
              "wrong_if": ["..."], "unpriced": [{"status": "ESCALATED|DEVELOPING|STANDING", "text": "..."}]}},
    "days":  {"<session S>": {"for_session": "<S>", "written_at": "...", "outlook": "...", "outlook_why": "...", "headline": "...",
              "points": [{"b": "...", "t": "..."}],
              "exec": ["30-second read, 3-5 bullets"], "surprises": ["optional"]}}}
   ```
   Weekly: 5-7 points; daily: 3-5 points, and say how the day sits against the weekly lines and outlook. Then run
   `python aqev2/house_view.py` (validates and writes `house_view.js`, which the page loads).
5. Tell the PM the outlook and the headline in two lines; offer to publish the desk artifact.

## How to write it (the house view is judgement, the mechanical view is not)
- **Lead with what the data disagrees about**, not a list of numbers: e.g. breadth repairing while credit widens.
  That tension is the intelligence; the tables already show the data.
- **Every claim carries its number and its source field** (3.3 points, 377bp, 52.5% of 1,702 names). Never a number
  that is not in the build. If a source is UNAVAILABLE, say what is missing instead of guessing.
- **The rating is the Outlook**, one of five plain words (Bullish, Mildly bullish, Neutral, Mildly bearish, Bearish),
  with `outlook_why` saying in one plain sentence what it means and which level changes it, plus `wrong_if`.
  Never trader jargon ("flat", "no lean", "risk-on tilt"): PM 2026-11-30. AQE's mechanical layer still makes no decision and no sizing; the house view is labelled as Claude's.
- **Our words, not the CS report's.** The CS Weekly's facts (his read, levels, sector labels) are inputs to the one
  call; cite them as "CS's line" etc., settle any disagreement inside the call, never copy his prose.
- Plain English, short sentences, no jargon without its meaning (see the writing rule above).
- Timestamps in SGT; market times in ET.
