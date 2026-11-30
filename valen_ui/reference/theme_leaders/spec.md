# Theme Leaders: Theme Baskets (`#baskets`) and sub-views

Screens: `dark_01`…`dark_13`, `light_01`, `light_02`.
DOM: `valen_theme_baskets_page.html`, `valen_theme_basket_detail_page.html` (detail window open),
`valen_theme_basket_list_page.html`, `valen_theme_basket_timeline_page.html`.
Charts view was not saved as HTML (page is ~73,000 px of charts); see `dark_09`, `dark_10`.

## Common header (all four views)
Big card: title ("Theme Baskets" / "Theme Basket Charts" / "… List" / "… Timeline"), "96 theme
baskets", the data stamp block, a two-line gold description, **How to use** pill top-right, then a
row of **6 KPI tiles**:
`Bullish baskets` (26% ▲, "25 of 96 baskets") · `Above 9 EMA · 21 EMA` (46% · 27%, sub-line 50 SMA
22% · 200 SMA 31% coloured) · `Baskets up today` (98%, sub-line 1W/1M/3M coloured) · `At lower
Bollinger Band` (0% ▼ 59%, "daily · weekly 53% · tap") · `Reclaimed today` (33, "crossed above an
average · tap") · `Lost today` (0). Big numbers are coloured by state (orange/green/red).

## Main view (`#baskets`)
1. **Find the baskets a stock is in**: card with a ticker input at right ("Ticker, e.g. NVDA").
2. Two cards side by side:
   - **By sector** (left): legend chips for the % bands (under 25% red, 25–40% orange, 40–55% yellow,
     55–80% light green, 80%+ green) and "▲▼ vs yesterday". Table with grouped headers:
     `SECTOR | BREADTH → BULL % | ABOVE MA → 9 EMA, 21 EMA, 50 SMA, 200 SMA | ADVANCE/DECLINE % → 1D ↑,
     1W ↑, 1M ↑, 3M ↑`. Rows: Overall (96, in a pill), Growth (43), Commodities (20), Defensive (11),
     Interest Sensitive (9), Healthcare (12). Sector names are in their sector colour; % values
     coloured by band with a small ▲/▼ for change vs yesterday.
   - **Trend shifts · today** (right): rows `9 EMA | 21 EMA | 50 SMA | 200 SMA`, columns `▲ RECLAIMED`
     (comma list of basket names, each name in its sector colour) and `▼ LOST` ("—" if none).
3. **Bullish theme baskets, share per sector · since …**: line chart (0–100, dashed 50% line), one
   line per sector in sector colour plus white "All"; checkbox toggles per sector in the header;
   last-value labels as coloured chips on the right axis; 📷 Share.
4. **Legend card**: Row colour (sector swatches) · Daily/Weekly dots (Bullish green, Neutral to
   bullish blue, Neutral amber, Neutral to bearish purple, Bearish orange-red) · D A/D · W A/D dots ·
   Cells (▲ line above that average, ▼ below it, gold = changed today, ● 11 = bullish flag on for N
   sessions, ○ 4 = flag off for N sessions) · Sector % bands.
5. **All theme baskets** table:
   - Filter pills: `All | ● Growth | ● Commodities | ● Defensive | ● Interest Sensitive | ● Healthcare
     | ● Index` and a "Basket or ticker" search box.
   - Columns: `▸ | BASKET | ATR% | 1D | ATRX | 1W | 1M ↓ | 3M | 9 EMA | 21 EMA | 50 SMA | 200 SMA |
     DAILY | D A/D | WEEKLY | W A/D | BULL`.
   - Default sort 1M descending. Basket names in bold caps; a small gold "ours" tag marks a custom
     basket.
   - **Whole row tinted by sector** (`rgba(colour,.15)`): Growth `74,222,128`, Commodities
     `250,204,21`, Defensive `248,113,113`, Interest Sensitive `168,85,247`, Healthcare `59,130,246`,
     Index `156,163,175`, Custom `212,175,55`.
   - MA cells: ▲ green / ▼ salmon; a cell that changed today gets a gold box
     (`rgba(212,175,55,.22)`).
   - DAILY/WEEKLY/D A/D/W A/D: coloured dots: green `#00c805`, amber `rgb(245,158,11)`, red
     `#ff5000`, purple `rgb(168,85,247)`, blue `rgb(59,130,246)`.
   - BULL: "● 28 sessions" (green dot, bullish) or "○ 7 sessions" (hollow, flag off).
   - Numbers: % green/salmon; ATR% and ATRX plain.
   - **▸ expands** to a strip of ticker chips ("10 tickers · strongest 1-month first") with a copy
     icon (`dark_07`).
   - **Click the basket name** opens the **detail window** (`dark_08`).

## Basket detail window (`dark_08`)
Centred modal over a dimmed page.
- Header: sector dot + basket name + "Interest Sensitive · 10 stocks"; buttons `Daily | Weekly`
  (segmented), `Invert (short side)`, ✕.
- Status chips: "● Bullish (daily)", "● Weekly bullish", "● D A/D · Breadth above its average", "● W
  A/D …", "● Bullish · 28 sessions", "● Above the 9 / 21 EMA".
- 10 stat tiles: 1 day · 1 week · 1 month · 3 months · ATR % · ATRX · Adv / Dec · % above 21 EMA ·
  % above 50 SMA · Breadth RSI.
- Chart stack (lightweight-charts 4.1.3, loaded from unpkg): legend rows for each panel; **price
  panel** (candles green/orange, 9 EMA orange-red, 21 EMA cyan, 50 SMA orange, 200 SMA white,
  Bollinger 20,2 dashed grey, volume bars green/brown, a thin green/grey strip under = bullish flag),
  **breadth panel** (A/D summation white vs 4-period average red, background green/brown by
  rising/falling), **breadth RSI panel** (magenta line, dashed 85 and 15 guides, last values as
  magenta chips).
- **Holdings** table: "strongest 1-month move first · tap a ticker for its chart", buttons `Charts ↗`
  and `Copy tickers`. Columns `Ticker | Close | 1D | 1W | 1M | 21 EMA | 50 SMA | Turnover 20d`
  (MA columns ▲/▼; ticker has a dotted underline).

## Charts view (`#baskets/charts`, `dark_09`, `dark_10`)
Same header + sector filter pills, the chart legend, then **one card per basket**, A→Z: sector dot +
name, sector, stock count, 1M %, status dots, `↻ Refresh` and `Holdings` buttons, ticker chips +
`Copy`; a 2×2 grid: **Weekly** and **Daily** on top, **Weekly · Inverted** and **Daily · Inverted**
underneath (for reading the short side). Each chart = price + breadth + breadth RSI panels as in the
detail window. Card border/tint in sector colour.

## List view (`#baskets/list`, `dark_11`)
"Sector map · which basket sits in which sector": one row per sector (coloured dot, sector name,
"43 baskets") with a wrap of **basket chips**, each with its daily-state dot and 1M % (green/salmon),
strongest first. Tap a chip to open the basket.

## Timeline view (`#baskets/timeline`, `dark_12`, `dark_13`)
1. **Market · QQQE … since 26 Jun** chart: candles + 10 SMA, 21 EMA, 50 SMA, 200 SMA, volume, a
   bottom strip marking bullish/bearish turns and market flag.
2. **Who is bullish, since when, and for how long**: toggle `List | Strips`. Strips = a Gantt-style
   chart, month axis on top; rows grouped **CURRENTLY BULLISH · 25** (longest current stretch on
   top) then **CURRENTLY BEARISH · 71**. Each bar is a bullish stretch in the sector colour: full
   brightness = bullish now, dimmed = a past stretch. Basket names coloured by sector. Hover a row
   for dates.

## Light mode (`light_01`, `light_02`)
Same layout; sector row tints become pastel (lavender, mint, pink, pale blue); dots keep their hues.
