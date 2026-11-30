# Playbook (`/playbook`): public page

Screens: `dark_01_hero`, `dark_02_six_layers_overview`, `dark_03_layer1_breadth`,
`dark_04_layer5_setup_header_lowres`. DOM: `valen_playbook_page.html` with its own stylesheet
`valen_playbook_styles.css` (not the app CSS).

v1 (`valen_ui/dist/index.html`, Playbook tab) already follows this page's structure. Nothing new
from the members area here: the in-app rail item just opens this page in a new tab.

**Do not reproduce its text.** It is long-form writing by Valen. Use it for structure only.

## Layout
- **Sticky top nav**: "VIV PLAYBOOK" gold wordmark, a horizontally scrolling row of section links,
  each with a coloured dot (Routine gold, Market breadth blue, Theme and sectors purple, Leaders gold,
  Catalyst teal, Setup salmon, Risk management pink, …), a `Dark | Light` segmented toggle and a
  gold `Join ↗` pill. Under it, a small gold breadcrumb of the current section ("LAYER 1 OF 6 ·
  MARKET BREADTH · 1 OF 6") and a thin gold reading-progress bar.
- **Hero**: kicker "VIV PLAYBOOK · VERSION 2", huge two-line headline, intro paragraphs; right side
  an auto-playing "reel" card cycling the six layers, with `Pause` and six layer chips.
  Gold primary button + gold-outlined secondary button.
- **Your week** section: cards for Sunday / every day / …, each with a gold time badge (1 hour, 30
  minutes).
- **Six layers overview**: six equal cards in a row, each with a coloured numbered circle, layer
  name, a coloured one-line metaphor, and a short paragraph. Colours: 1 blue, 2 purple, 3 gold,
  4 teal, 5 salmon, 6 pink.
- **Each layer**: a large banner card tinted in the layer colour with a coloured left bar: kicker
  "LAYER n OF 6 · THINK OF IT AS …", huge title, one-line question, "The tool I use." line, "↑ All
  six layers" link, and a giant faint layer number at the right. Then an "IN THIS LAYER · n PARTS"
  card with numbered part tiles (2-column grid), then two-column content: text left, annotated app
  screenshots right, and left-bordered "how I read …" callout boxes.
- Tables throughout (setups, stops, indicators, loss-streak sizing, a T+0…T+n example timeline).
  Headers are in the saved HTML.
- Sections fade in on scroll (IntersectionObserver), which is why jump-scroll screenshots were blank.

## Colours
Same family as the app: near-black background, gold accent, plus one colour per layer (above).
Five market tiers: Green, Yellow, Amber, Orange, Red.
