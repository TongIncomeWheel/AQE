# Journal: Open Positions, Dashboard, Reports, Day View, Trade View, Progress Tracker

Screens: `dark_01`…`dark_08`. DOM: `valen_journal_*_page.html` (one per screen +
`add_trade_form`). Notebook skipped (out of scope).

**The PM's journal on the site is empty**, so every screen shows its empty state. Layout and
columns are complete; populated charts are not. (A "demo book" switch exists in the app but changes
an account setting, so it was not used.)

## Shared toolbar (Dashboard, Reports, Day View, Trade View, Progress Tracker)
Kicker "Tracking" (gold) + page title; right: `Filters | All dates | 🔒 Privacy | %` buttons.
Under the title: "Last import: —", `Resync`, `Import CSV`. Trades also arrive from IBKR
automatically ("IBKR rows arrive on their own").

## Open Positions (`#journal/positions`, `dark_01`)
- Title, "0 open positions", right: gold `Save` + outlined `+ Add Position`.
- **Equity** block: label + ⓘ + 👁 (hide) + `⚙ Configure` + "Trail-locked · ON" chip; huge
  "$10,000"; "+$0 (+0.00%) open P/L · 0 positions"; "Base $10,000 + $0 realized".
- 5 metric tiles in a row, each with a small gauge or sparkline at right: `Open P/L` (green sparkline)
  · `Risk in Market` (half-ring gauge) · `Risk Budget` ($200, `⚙ Configure`, ring) · `Current ROTE`
  (target 2.00%) · `Total Exposure`.
- **Open Positions** card: count chip, ⓘ, `All columns` and `Refresh Prices` buttons; a **Risk
  Allocation** bar ("0% deployed") with legend dots (● At Risk orange, ● Available green, ●
  Risk-Free blue, ● Exposure white) and "$0 of $200 budget deployed".
- Columns: `Status | Symbol | Days | Shares | Avg Cost | Commission | Position size | Realized | Stop
  | Risk | Risk to stop | R | P/L $ % | Peak R | Kept | Setup | Group`.
- Empty state + dashed full-width `+ Add Position` row.

## Dashboard (`#journal/dash`, `dark_02`, `dark_03`)
- 6 KPI tiles: `Net P&L ($)` (count at right, big blue $0.00, "gross · fees"), `Trade win % ($)`
  (with three small count badges green/blue/red, "0 won · 0 lost"), `BE rate ($)`, `Profit factor
  ($)`, `Day win % ($)` (badges, "0 green · 0 red days"), `Avg win / avg loss ($)` (green/red values).
- **Avg gain/loss & hold** card, two columns: SIZE OF THE MOVES (Avg gain %, Avg loss %, Avg gain ÷
  avg loss, Adjusted gain ÷ loss, Largest win %, Largest loss %) and HOLDING (Avg hold winners
  days, Avg hold losers days, Hold ratio). Label left with ⓘ, value right.
- **Performance** card with `Overview | Review` toggle.
- **Cumulative P&L** (pills `WTD MTD QTD YTD All` + `$ %`) and **Net daily P&L** (`$ / day | R / day
  | R / trade`) side by side.
- A recent-trades list (`Close Date | Symbol | Net P&L`) with "View More", a calendar strip.
- **Drawdown** and **Return distribution** (`% | $`) side by side.
- **Trade time** with `Trade time | Trade duration | Win % by day` toggle (dot plot by entry hour).
- **Progress tracker** heatmap (GitHub-style, Mon–Fri rows × weeks, Less → More gold scale) +
  `Open tracker`.

## Reports (`#journal/reports`, `dark_04`)
Tabs: `Monthly review | Sharpe & R | Excursion | Summary | Breakdowns | Your stats | More ▾`;
`Export PDF` at right; "0 trades · 0 trading days · (All dates)"; empty card.

## Day View (`#journal/day`, `dark_05`)
`Day | Week` toggle, "0 trading days in range", `Start my day` button; per-day cards (trades +
morning and after-close notes) when populated.

## Trade View (`#journal/trades`, `dark_06`)
- 5 tiles: `Net cumulative P&L`, `Profit factor` (ring), `Trade win %` (half-gauge with badges), `BE
  rate` (ring), `Avg win/loss trade`.
- Wide horizontally scrolling table with a checkbox column. **Columns (exact):**
  `Open date | Symbol | Status | Reviewed | Entry price | Close date ↓ | Volume | Exit price |
  Realized R | Past stop | Net P&L | Net ROI | Held | Setup | Grade | Emotions | Logic over emotion |
  Idea source | Conviction | In my playbook | Entry execution | Entry tactic | Sizing decision | Stop
  discipline | Exit decision | Root cause | Cause of error | Exit quality | VIX | Other tags | Cause |
  Source`
  The review-tag columns (Emotions … Exit quality) are the trade-review taxonomy.

## Progress Tracker (`#journal/progress`, `dark_07`)
- 3 tiles: `Today's progress` (0/6), `Current streak` (0 days), `Current period score`.
- Heatmap "Progress tracker · 0 days journaled" (lit when the Notebook has an entry).
- **Rules** table: `Rule | Rule streak | Average | Follow rate`, a checkbox per rule, `View this day`
  and `Edit rules`. Six default rules (pre-market prep, ETF review, game plan, pre-market and
  end-of-session psychology notes, review yesterday's trades).

## Add trade drawer (`dark_08`)
Slides in from the right over a dimmed page; "Add trade · manual entry · IBKR rows arrive on their
own"; `Close`.
- `Symbol` (gold-focused input) · `Side: Long | Short` · `Asset: STK | OPT`.
- `Open date` (defaults to today) · `Open time` (US Eastern, optional) · `Entry price` · `Shares` ·
  `Original stop` ("locked once saved, trails go elsewhere") · `Commission & fees`.
- `Close date` (blank = still open) · `Close time` · `Exit price` · `Exit reason` (stop · target ·
  plan).
- `Setup` select: `— / Momentum breakout / Episodic pivot / Delayed episodic pivot / Undercut &
  rally / CSP` · `Tags` (comma separated) · `Notes` textarea.
- Live preview strip: Gross P&L · Net P&L · Net ROI · Realized R ("Net is gross minus commission and
  fees").
- `Cancel` + gold `Save trade`.

## For our build
v1's Journal tab (34 closed trades from AEGIS files) maps to Dashboard + Trade View. Bring over: the
KPI tile row, Avg gain/loss & hold block, cumulative / daily P&L toggles, drawdown and return
distribution, the progress heatmap, Trade View's column set (fill what AEGIS journals hold, mark the
rest "—"; never invent), and the Add-trade drawer layout (v1's entry form). Open Positions' risk
tiles need a risk budget; AQE makes no sizing decisions, so show readings only.
