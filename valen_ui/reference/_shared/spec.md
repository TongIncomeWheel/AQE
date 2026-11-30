# Shared shell and design tokens

Source: `valen_tokens.json`, `valen_shared_styles.css`, every in-app screenshot.

## App shell
- **Top bar**, 56 px (`--vc-top`): hamburger (toggles the rail), logo mark + "VIV Swing Trading"
  wordmark (gold "Swing"), right side: notifications bell (gold dot when unread), account avatar.
- **Left rail**, 236 px (`--vc-rail`), collapsible (`body.viv-rail-open`):
  - Full-width gold **+ Add trade** button at the top (opens the Add-trade drawer from the right).
  - Section labels in small gold caps: THEME LEADERS · PLAYBOOK & MODEL BOOK · JOURNAL · MEMBERS.
  - Items: icon + label; active item has a darker pill background and a 3 px gold bar at the left edge.
  - Sub-items (Charts / List / Timeline under Theme Baskets) are indented with a small dot; a green dot
    at the right edge marks items with fresh data.
  - "↗" marks an item that opens in a new tab (Playbook); "BETA" is a small gold-outlined badge.
- **Page banner** under the top bar on most pages: a dark card with a gold left border text block,
  bold page name + one-line gold "what this page answers", and a gold-outlined **ⓘ How to use** pill
  on the right.
- **Data stamp block** at the top of data pages: "Data to the US close of …", "Last update … · Next
  update …" (dates in gold), a gold-outlined monospace countdown chip (`in 1d 01h 55m 03s`), a
  one-line refresh note, and a timezone `<select>` (US Eastern).
- Content max width ≈ 1020 px, centred in the space right of the rail.
- Routing: hash routes. `#dashboard` (Industry Rank), `#baskets`, `#baskets/charts`,
  `#baskets/list`, `#baskets/timeline`, `#modelbook`, `#journal/positions`, `#journal/dash`,
  `#journal/reports`, `#journal/day`, `#journal/trades`, `#journal/progress`. Playbook is a separate
  page, `/playbook`.

## Typography
- `--font`: `'Geist','Plus Jakarta Sans',-apple-system,BlinkMacSystemFont,sans-serif`. Base 16 px.
- `--mono`: `'Geist Mono',ui-monospace,SFMono-Regular,Menlo,monospace`: countdown chips, some
  numbers.
- Table headers: 0.7 rem, weight 500, `--muted`, sticky, 28 px tall. Page titles ~28 px bold white.
- Section numbering: a small gold filled circle with a dark digit (1, 2, 3) before a bold section
  title, then a muted one-line question.

## Colour tokens (dark is default; light under `body.theme-light`)
| Role | Dark | Light |
|---|---|---|
| Page bg `--bg` / `--bg2` | `#000000` / `#0b0c0e` | `#ffffff` / `#f7f8f8` |
| Card `--card` / hover `--cardHi` | `#1e2124` / `#30363a` | `#f7f8f8` / `#eff1f1` |
| Sheet / overlay `--sheet` | `#16181a` | `#ffffff` |
| Text / muted / faint | `#fff` / `rgba(255,255,255,.65)` / `.45` | `#0b0d0e` / `rgba(0,0,0,.62)` / `.42` |
| Border / hairline | `rgba(255,255,255,.13)` / `.11` | `rgba(0,0,0,.08)` |
| Gold (accent) `--gold` / bright | `#c9982a` / `#f0c050` | `#a67c1e` |
| Gold pill gradient | `#f0c050` → `#b8820a` → `#a67300`, text `#0a0a0a` | same |
| Green (up) `--green` / fg / dim | `#00c805` / `#8ff59a` / `#2b3502` | `#008a06` / `#04670a` |
| Red (down) `--red` / fg / dim | `#ff5000` / `#ffb497` / `#351111` | `#d94300` / `#a83500` |
| Blue `--blue` | `#3b9eff` | `#1a72d6` |
| Orange `--orange` | `#ffaa05` | `#9a6600` |
| Purple `--purple` | `#a78bfa` | `#6d4bd8` |
| Fill green / red (cell tints) | `rgba(0,200,5,.40)` / `rgba(255,80,0,.36)` | `.20` / `.18` |
| Chart gridline / axis | `rgba(255,255,255,.05)` / `.45` | `rgba(0,0,0,.06)` / `.45` |
| Tooltip bg / border | `#1e2124` / `rgba(255,255,255,.10)` | `#fff` / `rgba(0,0,0,.10)` |

Colour-blind mode (`body.theme-cb`) swaps only red: dark `#ff5a87`, light `#d61e56`.

Up = green, down = red-orange (`#ff5000`), not pure red. Positive numbers in table cells are green
text `#8ff59a`-ish; negative are salmon `#ffb497`-ish.

## Common components
- **Card**: `--card` background, 1 px `--border`, radius ~12 px, 16–20 px padding, small muted
  title top-left, icon buttons top-right (ⓘ info, 📷 snapshot, 𝕏 share).
- **Pill buttons / segmented controls**: dark rounded rectangles; the active one is lighter grey
  (`--cardHi`) or gold-filled for the primary state (e.g. `YTD`, `$ / day`).
- **KPI tiles**: a row of 6 equal tiles: small muted label, big coloured number (arrow ▲/▼ after
  it), a small breakdown line underneath with coloured sub-values.
- **Info tooltips**: ⓘ next to headers; hover shows a white (light) or `#1e2124` (dark) rounded
  box with 1–2 lines (see `industry_rank/tooltip_thrust_header.png`).
- **Sort markers in headers**: `▾¹ ▾² ▾³` show multi-key sort order (click = sort, again = flip,
  shift-click = add a second key).
- Transitions: 120 ms fast, 300 ms medium, ease-in-out.
