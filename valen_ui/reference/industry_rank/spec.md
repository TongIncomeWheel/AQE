# Industry Rank (`#dashboard`): his landing page

Screens: `dark_01`…`dark_08`, `light_01`, `light_04`, `light_08`, `tooltip_thrust_header.png`.
DOM: `valen_industry_rank_page.html`, `valen_industry_rank_fulltable_page.html` (overlay open).

"Industry Rank" in his app is the whole **market read** page, in three numbered steps, top to bottom.
Header: "Market Overview" + the data stamp block (see `_shared/spec.md`).

## Step 1 · Market Breadth + Positioning
**Situational Awareness card** (`dark_01`)
- Title row: "Situational Awareness", tier pill (e.g. `● ORANGE`: dot + caps text, coloured border
  and tint in the tier colour), ⓘ, 📷, 𝕏.
- **Tier history · last 60 sessions**: three month calendars side by side (Mon–Fri columns, M T W T
  F). Each session is a filled rounded cell in its tier colour with the day number; future/non-session
  days are faint numbers. Today's cell has a white outline. Top-right: "● Orange for 2 sessions ·
  since 25 Nov". Below: "Latest: Fri 27 Nov · Orange · score 2" (Latest in tier colour) and a
  one-line streak note.
  - Tier colours seen: Orange `rgb(255,122,26)`, Red `rgb(255,92,92)`, Amber `rgb(232,150,58)`.
    The Playbook defines five: Green, Yellow, Amber, Orange, Red.
- **Market score** sub-card: title + ⓘ, muted subtitle, close date at right, and a
  **Show what's behind it ▾** pill that expands the checklist (not opened in this capture).
- Footer chips (rounded, dark): "Strong and near highs **BUG · BBH · PHO**", "Top-ranked but far
  below highs **3**" (count in gold), "Themes this week **A · B · C**".

**Market Breadth card** (left, `dark_02`)
- Three tiles: "4% today", "25% month", "25% quarter", each with Up/Down counts (Up green, Down
  salmon). The tile background tints green or red by which side wins.
- "Tradeable list · 2,856 stocks", then a two-line verdict with one word highlighted red (LESS).
- **Washed-out lines**: 5 rows, label left, value right, threshold ("under 20") muted; header "0 of 5
  under".
- **Day table**: columns `Day | Up 4% | Down 4% | 5-day | 10-day | >50-day`. Cells are heat-filled:
  green block for a big Up 4% day, red-orange blocks for Down 4% spikes and ratios under 1.0 (deeper
  orange = worse). Footer link "Tap for the full table and the charts".

**COT Positioning card** (right)
- "Positions as of 17 Nov 2026". Columns `Market | Large specs | Large | Comm | Small`.
- Grouped by "Equities" and "Metals" (bold group rows). Market name + small muted "Net short 94.0k".
- Large specs = a pill: grey "Normal", gold-tinted "Low" (presumably red/green at extremes). Large
  value bold; Comm and Small muted.
- Footnote: scores 0–100 over 3 years, green = speculators near most long, red = near most short.

## Step 2 · Indexes + ETFs (`dark_02`, `dark_03`)
**Indexes table**, grouped headers:
- `PRICE → Close` · `CHANGE → Since open | Today | Week | Month` · `ABOVE OR BELOW ITS AVERAGE →
  10 SMA | 21 EMA | 50 SMA | 200 SMA` · `21 SESSIONS → Avg open to close` (this group has a lighter
  header background).
- Rows: SPY, QQQ, IWM, ARKK, RSP, QQQE, DIA, VIX. Ticker bold + muted name.
- Changes in monospace, green/salmon. MA columns show ▲ (green, closed above) or ▼ (salmon, below).
- **Row tint**: green row = above all four averages; red-brown row = below the 50-day; VIX untinted.
- Footnote explains sorting: click column to sort, again to flip, shift-click for a second key.

**Trading Pattern card**: for QQQ and SPY, two histograms side by side over 09:30–16:00 ET in
15-minute steps (last 21 sessions): "Low of the day" bars in salmon (left) and "High of the day" bars
in green (right). Dashed baseline.

## Step 3 · Themes + Industry Groups (`dark_04`)
**Sector Group Rotation card**
- Subtitle in gold: what the strips show + "★ QQQE and RSP stay on top".
- Controls: universe pills `Industry groups | Index | Segment | EW Sector | SPDR Sector`, view pills
  `Ribbon | Lines`, range pills `3M | 6M | All`, and **Full table** (opens the overlay).
- Table: `# | Ticker · Group | Thrust % | 1M RS % | Days 80+` then a **ribbon**: one small square
  per session across Oct/Nov, coloured by the 1M RS band. Two pinned benchmark rows (★, gold ticker)
  above the ranked list. Scrolls inside the card.
- Ribbon band colours: 80–100 `#4ade80`, 60–79 `#16a34a`, 40–59 `#eab308`, 20–39 `#f97316`,
  0–19 `#dc2626`. Legend under the table; right side: counts of leading+accelerating / fresh surge /
  cooling / off-floor flags.
- Thrust % and 1M RS % numbers are coloured by band (green high, orange low).

## Full table overlay: "Rotation: sector groups & top-down view" (`dark_05`–`dark_08`)
Full-screen dark sheet with ✕ top-right.
- Header card: kicker "Rotation", title, a two-line description, 📷, the data stamp and "universe:
  116 groups" at right.
- **How to read this** collapsible card: a two-column glossary (term bold left, meaning right):
  1M RS%, Thrust%, the four states with their emoji dots (🟢 Leading + accelerating, 🟡 Fresh week
  surge, 🟠 Strong month cool week, ⚠ Percentile illusion, 🪂 Off the floor), Price change %, etc.
- Tabs (pills): `Industry Groups | Top-Down View | Liquid Leaders`.
- **Preset auto-filters** pills with counts: `All (116) | 🟢 Leading + accelerating (1) | 🟡 Fresh
  week surge (16) | 🟠 Strong month, cool week (2) | ⚠🪂 Flags (18)`.
- **Industry Groups table** columns:
  `▸ | # | Ticker ⓘ | Group ⓘ | Thrust % ▾² ⓘ | 1M RS % ▾¹ ⓘ | 1M Price ⓘ | 1M RS ⓘ | Intra % |
  1D % | 1W % | 1M % | 3M % | 6M % | YTD % | Off 52W % ▾³ | State`
  - Thrust % and 1M RS % cells are **solid green fills whose opacity scales with the value**
    (`rgba(0,200,5,a)`, a ≈ 0.06–0.42), number right-aligned white.
  - 1M Price = sparkline (green if up over the month, orange if down). 1M RS = mini bar chart (green
    bars).
  - 1M % has a small inline bar behind the number (green/red tint).
  - Off 52W % cells are red-orange tinted (`rgba(255,80,0,.16)`), deeper when further off.
  - Ticker cell: bold underlined ticker; some tickers sit on a gold-tinted block (gold = flagged or
    in a highlighted set, e.g. biotech names IBB/XBI/CIBR).
  - State column: emoji dots / ⚠ / 🪂 icons, "—" when none.
  - Top-right of the table: "📷 Top 20" (snapshot of the top 20).
  - **▸ expands a row** to list the ETF's holdings: ticker bold, company name, weight % (`dark_06`).
- **Top-Down View** (`dark_07`): the same columns in stacked sections, "Index" (RSP benchmark row
  shows "benchmark" in italics in the Thrust/RS cells; QQQ/SPY/QQQE rows green-highlighted), then
  "Segment" (size/style ETFs), then sector ladders. Each section has its own header and 📷.
- **Liquid Leaders** (`dark_08`, `light_08`): individual stocks. Pills `All (72) | Leading (2) |
  Fresh surge (5) | Cooling (2) | Flagged (10)`. Columns:
  `# | Ticker | Industry | Thrust % | 1M RS % | 1M Price | Intra % | 1D % | 1M % | Off 52W % | State
  | Long ETF | Short ETF`. Long/Short ETF cells are small outlined ticker chips (e.g. TSLL TSLR /
  TSLQ TSLS TSLZ). Ticker cells are gold text on a gold-tinted block.

## Interactions
- Column header click sorts; again flips; shift-click adds a secondary key (superscripts show order).
- ⓘ on every header: hover tooltip (one line).
- Row ▸ expands holdings inline. 📷 snapshots a card. 𝕏 shares.
- Range/universe/view pills swap the ribbon in place.
- Light mode: same layout; heat fills become pastel (green `rgba(0,200,5,.2)` etc.), gold becomes
  `#a67c1e`.
