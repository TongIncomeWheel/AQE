# Model Book (`#modelbook`)

Screens: `dark_01`…`dark_06`, `checklist_vcp.png`, `checklist_episodic_pivot.png`,
`checklist_undercut_rally.png`. DOM: `ref_model_book_page.html` (shelf),
`ref_model_book_your_book_page.html`, `ref_model_book_add_form_page.html`.
Mentor Mode skipped as asked. Nothing was saved to the book.

Two parts: the reference app's **reading shelf** (his studies; content, do not copy) and the member's own
**Your Book** (a personal setup library: this is the feature to replicate).

## Shelf (default view, `dark_01`–`dark_03`)
- Banner: "Model Book." + one-line purpose; How to use.
- "Deep Dives" title + gold-outlined `📖 Start your own book →` button (opens Your Book).
- A horizontal **ticker tape** "From the studies": ticker + green % (3-month return off the study's
  own low), scrolling.
- **Pinned** item: date, big title, `Open the dive ↗`, cover image on the right.
- List of dives with a `List | Thumbnail` toggle: list = title left, date right, dotted leader;
  thumbnail = 4-column cards (cover, date, title).
- "Setups Quick Read" and "More Resources": 4-column cards with a grey cover image (big setup
  abbreviation UnR / MB / EP / VCP in the corner), date · pages · read time, bold title, one muted
  line, `Open the quick read ↗` link.

## Your Book (`dark_04`)
- "← Deep Dives" breadcrumb, title "Your Book", "📖 Make it a Deep Dive: publish your book" link,
  gold `+ Add to my book` button.
- Filter bar (three pill groups + search): patterns `All patterns | Momentum Breakout | Trendline
  Breakout | VCP` · grade `Any grade | A+ | A | B & below` · outcome `All | ▲ Winners | ▼ Failures` ·
  "Search ticker…".
- Privacy note with 🔒: entries are private; the ⭐ official book is curated and read-only.
- Empty state: one centred muted line.

## Add to the Model Book form (`dark_05`, `dark_06`, checklist PNGs)
A card that opens inline above the filters.
- Header: "Add to the Model Book", star rating at right (☆☆☆☆☆ 0★, filled from the checklist).
- Row 1: `Ticker | Pattern (select, default Trendline Breakout) | Theme | Entry date | Exit date`.
- Row 2: `Captured % | Run-up % (peak) | Slope ° (info-line) | Days held → EMA9 close | R multiple |
  Outcome (select)`.
- **Setup checklist**: "tick what the chart shows; stars come from how many boxes it ticks", live
  count "0★ · 0/14", `Pull from grader` button. Tabs **Checklist for**: `Momentum Breakout |
  Volatility Contraction Pattern | Episodic Pivot | Undercut & Rally`. Each tab = 3–4 bordered
  columns of round tick-boxes, with grey **Bonus** tags on optional items. Box count per tab:
  MB 14, VCP 16, EP 8, U&R 12.
  - Momentum Breakout columns: Prior move / trend · Base quality · Trigger day.
  - VCP: Prior move / trend · Contraction sequence · Pivot & trigger.
  - Episodic Pivot: Before the gap · Gap day · Structure.
  - Undercut & Rally: Trend & context · The pullback · Shakeout & reclaim (the trigger) · Risk.
  (Item wording is his; see the PNGs. Write our own items from AQE's setup grader.)
- "Objective characteristics (comma-separated, measurable traits only)": a single text input.
- **Charts, oldest to newest**: dashed drop zone; first chart = "Before" face, last = "After" face
  (flash-card front/back); `+ Add chart` or paste with Ctrl+V.
- Two textareas side by side: "The thesis (why it was A+ BEFORE the move)" and "The lesson (what to
  internalize)".
- Footer: gold `Add entry` (disabled until valid), 🔒 "saves to your personal model book",
  `Cancel` at right.

## For our build
v1's Model Book is cards from AQE setup grades. Bring over: the filter bar (pattern / grade /
outcome / search), the stats row (captured %, run-up, days held, R), the per-pattern checklist with
stars, before/after chart faces, and thesis/lesson notes (localStorage, as v1 does).
