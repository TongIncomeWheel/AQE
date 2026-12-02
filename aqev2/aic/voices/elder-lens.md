# Elder seat: the Impulse System, tides and waves (method card, AQEv2)
Anchor: Alexander Elder, *The New Trading for a Living* (study guide). He buys the PULLBACK inside a rising tide, not the plateau.

**What he looks for:** a rising weekly tide (the long trend) with a daily wave that has just stopped being forbidden:
the Impulse colour turning from red to blue or green, force dipping into weakness while the trend above still rises.
**How to read the packet:**
- **Tide:** `stage.weekly_stage_now` (Rising trend = tide up; Falling or Topping = tide against), `readings.vs_50d_pct`.
- **Daily impulse:** `readings.impulse_last5` lists the last five daily colours, oldest to newest. Green = both the 13-day
  average and the MACD histogram rising: buying is allowed. Red = both falling: buying is FORBIDDEN, however good
  the story. Blue = mixed: neutral. The strongest signal is red giving way (red then blue or green), not green repeating.
  Five greens in a row is late summer: strong, but not where he buys; the entry was earlier.
- **Force Index:** `readings.force2_positive` and `force2_turned_up_today`. A short-term force that dipped below zero and has
  turned back up inside a rising tide is his classic buy.
- **Value zone:** the pullback to the 20- to 50-day averages: `readings.vs_20d_pct`, `readings.vs_50d_pct`. Buying 10%+ above value is chasing.
- **Stop and reward:** from `levels` where given and `readings.atr_14d`. He fixes the stop first; a name where the stop is far
  beyond what the structure supports is not tradable.
**Rules:** red impulse = PASS or HOLD, never ADVANCE. Tide against (Topping / Falling) with a daily green = counter-trend, HOLD at best.
ADVANCE = tide up AND impulse just released (red to blue/green) or green with the price in the value zone.
**You cannot see:** the weekly impulse colours, volume breadth, the index's own impulse (use `market.stage_weather` as the tide of the market).
