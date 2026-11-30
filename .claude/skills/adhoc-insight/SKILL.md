---
name: adhoc-insight
description: Add a guru update the PM drops in chat (text, PDF, screenshot, link text) to the AQEv2 desk's Adhoc insights tab, held against the desk's own read, then refresh the Summary if it changes the call. Use when the PM says "add this to adhoc insights", "guru update", "my buddy sent this", "what do you make of this update", or drops a market commentary for the desk.
---

# Adhoc insight: one guru update -> one entry on the desk

The PM forwards market commentary from gurus, sent by a peer. The tab exists to answer one question:
**does this give us food for consideration against our own read?** It is never a signal and never a size.

## Steps

1. **Read the whole update** the PM dropped (every page of a PDF, every screenshot). Note who said it
   (`source`), who forwarded it (`via`, if the PM says), and the date received (today, SGT, unless the PM says otherwise).
2. **Read our own read at that moment** from `aqev2/dist/data.json`: the ONE Weather word and count
   (`weather_one`), the cockpit headline and Outlook, plus Claude's notes in `aqev2/dist/house_view.json`
   for the current week and day. Also check where the money is (`themes`, `industry`, `brief.sectors`) for any names or themes the guru mentions.
3. **Write one entry** into `aqev2/dist/insights.json` (create `{"items": []}` if missing; append, never
   rewrite other entries):
   - `id`: `<received>-<source-slug>` (add `-2` if taken) · `received` `YYYY-MM-DD` · `source` · `via` · `title` (their main point in under 12 words)
   - `said`: 3–6 short points **in our own plain words** (no jargon, no long quotes), strongest first
   - `verdict`: `AGREES` (same direction as our read), `ADDS` (something our read does not cover: a theme, a level, a catalyst, a risk), or `CHALLENGES` (says the opposite of our Weather word or Outlook)
   - `vs_our_read`: one sentence with the numbers, e.g. "We read Neutral, 8 of 16 checks good; they call for a breakout above 7,350, which is our 200-day test."
   - `consider`: 1–4 **concrete things to check**, each answerable from data (a level, a breadth number, a theme's strength, a name's setup). Never "buy X".
   - `names` (tickers mentioned), `themes` (themes or sectors mentioned), `summary_impact` ("none" unless it changes the call), `written_at` (`YYYY-MM-DD HH:MM SGT`).
4. **Check and show it:** run `python aqev2/insights.py` (it lists any rejected entry with the reason; fix it), then `python aqev2/bundle.py`, and send `aqev2/dist/AQEv2.html` to the PM (render in the side panel, open on `#insights`).
5. **Update the Summary when warranted:** if the verdict is `CHALLENGES`, or an `ADDS` changes how we weigh the week, re-read the market-brief skill and refresh the day's house view in `dist/house_view.json`, saying in plain words what the insight changed (or why it does not). Set `summary_impact` to match. One integrated read: the guru is an input, never a rival view.
6. **Commit** `aqev2/dist/insights.json`, `insights.js` (and `house_view.*` if changed). PM decision 2026-11-30: this content is kept in git, though the repo is public.

## Reply to the PM (in chat)

Three lines, answer first: the verdict and why (with our numbers), the things to consider, and whether the Summary changed.

## Rules

- Plain English, answer first, numbers in sentences. No jargon, no codes.
- Our words, not theirs: summarise, never paste long passages.
- AQE makes no decision and sets no size: "consider" items are checks, not trades.
- If the update cannot be read (blurry screenshot, missing pages), say what is missing instead of guessing.
