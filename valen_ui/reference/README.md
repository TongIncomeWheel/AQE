# Valen VIV dashboard: reference capture (2026-11-30)

Captured from the PM's logged-in members area (valensontrades.com) on 2026-11-30, data as of the
27 Nov 2026 US close. **Read and capture only**: nothing was saved, posted or changed on the site.

Purpose: a layout and interaction reference for restyling `valen_ui/dist/index.html`. **Copy layout,
column structure, colour roles and interaction only.** Do not copy his prose, help text, charts,
images, articles or branding into our page. AQE keeps its own data and wording.

> **Where the raw files are.** The AQE repo is public, so only the written specs (`*.md`) are in git.
> The screenshots, saved page code, stylesheet and data schema are on the PM's laptop only, in
> `Documents/Valen Dashboard/valen_ui/reference/` (and the same folder inside the local AQE clone).
> `reference/.gitignore` keeps them out of commits.

| Folder | What is in it |
|---|---|
| `_shared/` | `valen_shared_styles.css` (the whole app's CSS, 336 KB, one file for every in-app module), `valen_tokens.json` (the CSS custom properties: dark `:root`, `body.theme-light`, colour-blind `theme-cb`). |
| `industry_rank/` | His landing page (`#dashboard`): market tier calendar, breadth, COT, indexes, trading pattern, sector rotation ribbon, and the full rotation overlay (Industry Groups / Top-Down / Liquid Leaders). |
| `theme_leaders/` | Theme Baskets (`#baskets`) plus the Charts, List and Timeline sub-views and the basket detail window. |
| `playbook/` | The public `/playbook` page (own stylesheet). v1 already follows it. |
| `model_book/` | `#modelbook`: the reading shelf plus the personal "Your Book" and its add-entry form with setup checklists. |
| `journal/` | Open Positions, Dashboard, Reports, Day View, Trade View, Progress Tracker, and the Add-trade drawer. **The PM's journal on the site is empty**, so these show empty states only. |

**Start with `DATA_SOURCES.md`**: how Valen's site gets its data, how ours must (AQE → FMP upstream
→ `build.py` → `data.json`), and a field-by-field source map with gaps.

## Files in each folder
- `dark_NN_*.jpg` / `light_NN_*.jpg`: screenshots at 1288×952. `*_lowres` ones are 0.6-scale.
- `valen_*_page.html`: the rendered DOM with scripts removed; charts (canvas) were frozen to images.
  Each links `../_shared/valen_shared_styles.css` (Playbook links its own CSS). Open in a browser to
  inspect markup and inline styles; it is not interactive.
- `spec.md`: layout, exact column headers, colours, interactions.

## How light mode was captured
By adding `theme-light` to `<body>` in the page for the screenshot (the app's own class). No account
setting was changed.

## Not captured
- Notebook and Members (out of scope), Mentor Mode (skipped as asked), Premium Tools.
- Journal with real trades: the site's journal is empty. The app offers a "demo book" switch
  (practice positions) that would populate these screens, but that changes an account setting, so it
  was **not** used. Ask the PM before doing it.
- The Playbook page fades sections in on scroll, so only four screenshots came out usable; the saved
  HTML has the full content.
