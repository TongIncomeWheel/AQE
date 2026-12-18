# The AQEv2 funnel: one written spec (DRAFT for the PM's signature)

Status: **DRAFT, 18 Dec 2026, 23:30 SGT.** Written by the conductor after the PM's ruling of 22:56 SGT ("Chief, you need to take over and
orchestrate ... You're seemingly very random in your reasons why and how things make it out of the funnel").

**Until the PM signs this file:**
- No agent adds or changes a gate, hold or cap in `aqev2/triggers/` (`tier.py`, `stages.py`, `book.py`, `check.py`, `review.py`, `funnel.py`) or in `aqev2/pilot/watch.py`.
- The monitor keeps running on the code as it stands on 18 Dec.
- After the PM rules, the code changes ONCE, in one PR, to match this file. From then on a gate exists only if it is in this file.

**How to read a source:**
- A source is the PM's own words with the date, quoted.
- "PM merge" means the PM said merge on a PR whose description carried the rule. The PM did not set the number.
- "None" means an agent (usually the conductor) wrote it in. A gate with source "None" is marked **your call**.

## The stages, in order (every name's line uses these five words, in this order, and names the ONE stage that stopped it)

| # | Stage | The question it answers |
|---|---|---|
| 1 | **Weather** | Is the market backdrop risk-on or risk-off? Context only: PM ruled 19 Dec, the Weather never blocks. |
| 2 | **Money** | Is the stock in a sector or theme where money is going? |
| 3 | **Set-up** | Does a scanner give it a named set-up with its own buy point and stop? |
| 4 | **Committee** | Has the AI Committee not rejected it? |
| 5 | **Trigger** | Has the price crossed the set-up's buy point, live, cleanly? |

A name that passes 1-4 is **armed (can GO)**. A name that passes all five is **GO**. Anything else is **Watch**, with the stage that stopped it.

## Audit: every rule in the code against the PM's words

| # | Stage | Rule as coded (number) | Where in the code | PM's words (date) | Recommendation |
|---|---|---|---|---|---|
| 1 | Weather | **PM ruled 19 Dec: the Weather never blocks; context only.** ("Drop weather as block, that's always been the Origi ask".) The word (risk-off when fewer than half the weather signals are good) is said on every line and in every push; it holds nothing and narrows nothing at Money. Removed as holds: the Entry Scanner's no-buy "the market reads risk off" (Set-up), the Weather narrowing Money (`stages.money_for`, live `base_ok`, the page's trFunnelHold), the Entry Scanner's Weather gate (Playbook funnel step), the GO review's market check. The labelled what-if of phase 2 is now the desk's read | `stages.py` WEATHER_HOLD_RE, `is_weather_hold`, `money_for` | PM, 19 Dec (supersedes "weather narrows", 18 Dec) | **PM ruled** |
| 2 | Money | Strong sector = all three of: half its stocks above the 50-day, the fund in a rising trend, strength against the S&P rising | `stages.money_table` (long test) | "All of 1 2 and 3 are the funnel to find strong. That is the funnel top so that is the definition of strong to be used in downstream assessments" (5 Dec); "arm everything that is in a strong Sector" (10 Dec) | **Keep** |
| 3 | Money | Short-term lead: the sector ranks among the leaders over 3 and 5 sessions, with the rotation flag | `leadership.py`, `stages.money_for` | PM merge of #224 (17 Dec), after "Tech and cyber has been running and position for days" | **Keep** |
| 4 | Money | Live: the fund in the bottom 3 of 11 today AND 1+ point behind the S&P fails; top 3 and ahead counts as leading now | `stages.py` LIVE_TOP 3; `review.py` SECTOR_LIVE_LOW 3, SECTOR_LAG_PTS 1.0 | PM merge of #226 / #227 (18 Dec); the numbers 3 and 1 point are ours | **Your call** on the numbers |
| 5 | Money | Theme or strong group, AND RS leader (RS 80+ of 100) | `tier.gate_hold`, `book.py` gate, `pilot/config.json` rs_min 80 | "Actually I respect the relative strength a lot" (4 Dec); "Strong (top 8) Theme, Sectors, and RS leaders" (4 Dec). The cut-off 80 is ours | **Keep** the gate; **your call** on 80 |
| 6 | Set-up | Only named set-ups count: Daily Scan Main; Entry Scanner set-up; TrendScan triangle or wedge (close above) | `stages.setups` | "No setup, no funnel process ... Fix it!" (17 Dec); "for Entry Scanner, scan things in the funnel which has the right Setup and in the strong sectors" (4 Dec) | **Keep** |
| 7 | Set-up | TrendScan counts ONLY triangle or wedge. Your 4 Dec list also named Test of anchored VWAP, Stage 2 rising trend and Pattern broke up | `stages._src_kind`, `setups` | 4 Dec: "from Trend Scan, monitor all stocks in Test of Anchored VWAP, Weekly triangle or wedge, stage 2 rising trend, Pattern status broke up that are in a leading theme" | **Your call**: add the other three as set-ups, or keep triangle/wedge only |
| 8 | Set-up | Daily Scan Watch counts only if its +15% odds beat its -10% odds | `stages.setups` (rise15 > drop10) | None (conductor, #227) | **Your call** |
| 9 | Set-up | Desk standard levels (20-day high, 50-day, 21-day pullback) are context only, never a GO | `stages.STD_LINE`, `review.py` source check | Standard levels came from you on ticked names (7 Dec); "no setup" (17 Dec) | **Keep** |
| 10 | Set-up | Committee voices' own levels are context only, never a GO | `stages.setups` | None (conductor, #227). 4 Dec you asked to monitor every name a voice put on ADVANCE | **Your call**: an ADVANCE voice's level as a set-up? |
| 11 | Set-up | The set-up's stop must sit under its buy point | `stages.setups` | None (arithmetic: a stop above the buy is not a stop) | **Keep** (not a judgement) |
| 12 | Committee | No AIC skip majority (4+ of 7 skip) | `stages.committee` | None. 4 Dec you asked to monitor the ADVANCE and Watch names; you never said a skip blocks | **Your call** |
| 13 | Data | A stock whose last close is older than the session is never armed (STALE) | `book.refresh_charts`, `stages` | "stale data. All wtf" (17 Dec) | **Keep** |
| 14 | Trigger | GO intraday, as it happens; the close is not required | `tier._stock_state` | "intra day triggers occur for a reason. We take The momentum and swing setup as it happens" (18 Dec, 00:18) | **Keep** |
| 15 | Trigger | Volume is reported, never a gate | `tier.py` volume check (warning only) | "Drop #2, that is for me to assess. Just report the volume" (18 Dec, 00:19) | **Keep** |
| 16 | Trigger | **Stop within 8% of the price**, checked at every live check | `tier.py` GO_STOP_CAP 8.0, labelled "(PM, 4 Dec night)" | **None.** The conductor proposed "a stop of 8% or less" on 4 Dec. You said "Merge and go" to a bundle whose list included it. You never set 8%. On 14 Dec: "I don't agree to hard caps." **The label in the code is wrong.** | **Your call.** Recommendation below |
| 17 | Trigger | Not more than 3% past the buy point ("extended") | `tier.py` EXTENDED_PCT 3.0 | None for the number (conductor, 4 Dec). Kept by "keep the holds" (18 Dec) | **Your call** on 3% |
| 18 | Trigger | Not past the scan's own do-not-chase line | `tier.py` chase | The scan's own level (the backtested spec) | **Keep** |
| 19 | Trigger | A buy point the stock had already closed above before today is "already through": never GO until it closes back under | `book._finish`, `check.py` ALREADY_THROUGH; labelled "(PM, 4 Dec)" | None found in the conductor's record (conductor proposal, 4 Dec, 15:37 UTC) | **Your call** |
| 20 | Trigger | A pullback buy (touch of the 21-day) while the Market read is Bearish or Mildly bearish: said on the check as context, never a hold | `tier.py` BEARISH_CALLS (checks.pullback_market, ok) | Removed as a hold 19 Dec under the PM's "Drop weather as block" (the market call is a market-backdrop read like the Weather; conductor's instruction to remove every weather-derived hold) | **PM ruled** (by extension: PM to confirm) |
| 21 | Trigger | The level must come from a scanner, or from an advancing voice ("firm source") | `tier.py` FIRM | None (superseded by rule 6) | **Remove** (rule 6 covers it) |
| 22 | Trigger | Entry Scanner stop over its daily-range limit flags the stop | `tier.py` stop_ok (stop_atr vs stop_limit) | The Entry Scanner's own rule (Valen playbook port) | **Keep** as reported, not as a gate |
| 23 | Trigger | A met house-view macro line that moves the read bearish: said on the check as context, never a hold | `tier.macro_contradicts` (checks.market, ok) | Removed as a hold 19 Dec under the PM's "Drop weather as block" (a macro backdrop read) | **PM ruled** (by extension: PM to confirm) |
| 24 | Trigger | No GO without a live price check | `tier.py` live | None (common sense: a GO on a stale price is wrong) | **Keep** |
| 25 | Trigger | A broken name re-arms on a reclaim: back above, up on the day, volume 1.0x+ pace | `tier.py` RECLAIM_PACE 1.0, RECLAIM_DAYS 14 | PM merge of #226 (17-18 Dec); the numbers are ours | **Keep**; numbers **your call** |
| 26 | Lane | Open-rebound lane: watched only from the day's open; skipped on a +2% open; held by an AIC hold/skip or by odds leaning down | `funnel.py` open_gap, `tier.lane_block`; labelled "(PM, 4 Dec)" | None found for the numbers or the committee/odds hold | **Your call** |
| 27 | Lane | Undercut-and-rally set-ups watched only in a strong sector | `tier.watched` unwatched; labelled "PM 4 Dec" | 4 Dec: "Scan things in the funnel which has the right Setup and in the strong sectors" (applies to every Entry Scanner set-up, not only this one) | **Keep**, as part of rule 5 |
| 28 | Review | The GO review grade (ACTION-READY / REVIEW): a live AIC 3 of 7, volume pace 1.0x, weather half good, sector open risk 2R, book open risk 6R, not already held | `review.py` CONVICTION_ADVANCE 3, VOLUME_PACE 1.0, SECTOR_CAP_R 2.0, BOOK_CAP_R 6.0 | None for the numbers ("PM may change" in the code). The risk caps are what your 14 Dec "I don't agree to hard caps" most likely addressed | **Your call**: report the book's risk, never grade on caps |
| 29 | Held | A held name is never scored as an entry; it gets a management read | Held-book build (in progress, draft PR) | "Yes send the held-book build" (18 Dec, 22:37) | **Keep** |
| 30 | Held | Trail rule: stop to breakeven at +1R on the trade's own risk, then the 21-day average | `paper.py` | "Agree to trail stop rule and run time" (11 Dec). 18 Dec you asked whether a fixed 1R is the right yardstick: test proposed, not approved | **Keep** until you rule on the test |
| 31 | Money / Set-up | The gate (strong group or leading theme, AND RS leader), buy levels from one place (Entry Scanner set-ups and ADVANCE voices), the open-rebound lane, evidence dots that only rank | `funnel.py`, `book.py` | No quote. The Triggers memory records, 4 Dec night: "the PM said YES to the tighter design". The design and its numbers are the conductor's | Desk default, no PM ruling on the parts (added 19 Dec when the "(PM design, 4 Dec night)" label was checked) |
| 32 | Committee | An AIC ADVANCE needs 3 of 7 voices | `funnel.py` AIC_ADVANCE_NEEDS 3 | No quote. The AIC memory records: "PM set ADVANCE at 3 of 7 on 2 Dec 2026" (run 1 used 4 of 7 and advanced nothing) | **Keep** (a PM setting on record; added 19 Dec) |
| 33 | Trigger | A pullback level (the 21-day) is GO on the bounce back above it, not on the touch | `check.py` pullback branch | The PM asked, 11 Dec: "clean up the stray GOs" (Triggers memory). This rule is the desk's answer; he did not rule on it | Desk default, no PM ruling (added 19 Dec) |
| 34 | Money (pilot list) | A pilot RS leader is no more than 20% above its 50-day ("not stretched") | `pilot/config.json` rs_leader.max_above_50d 20 | 10 Dec: "includes RS leaders in the identified areas, where the trend is in different stages and legs to run". No number from the PM | Desk default, no PM ruling (added 19 Dec) |
| 35 | Money (pilot list) | A pilot RS leader is within 25% of its 52-week high | `pilot/config.json` rs_leader.max_below_high 25 | Same 10 Dec words; no number from the PM | Desk default, no PM ruling (added 19 Dec) |
| 36 | Trigger (tactics) | His 5-minute tactics are the Trigger stage of a signal: a 5-minute high breaks the base top, the flag trendline or yesterday's high; or a candle closes back above a support it undercut (yesterday's low, the gap, the swing low, the EMA 9 or 21) AND above VWAP. Stop = the day's low so far. From the 09:30 candle to the close. **One signal per level and tactic** (PM 19 Dec: "One push per stock is not right"): PANW through three levels in one candle is three signals; the same level and tactic twice in one bar is one; a re-cross is -2, -3 | `tactics.py` read, `monitor.signals_block` | PM 19 Dec 00:38 SGT ("notify on every signal"); PM 19 Dec (one push per stock is not right) | **PM ruled** |
| 37 | Trigger (tactics) | The stretch (4+ daily ranges above the EMA 50), the stop distance and the 5%-past limit are DECIDED at the signal's own price (the level it broke or took back). Where the price is at the push is said; a limit passed only there is a flag ("GO at 11.81 (stretch 3.8, stop 0.93 ranges). Now 12.09: 4.2 stretched, past his limit at this price"). The same at a board cross (tier.py and the page: the level crossed) | `tactics.read`, `tier._stock_state` | **Desk reading of PB 986, PM to confirm** (the PM: "orders wise it's the same"). Reverses phase 3 (push price decided) | **PM to confirm** |
| 38 | Trigger (tactics) | Volume is reported on every signal, never a gate (his text gates at 20% of a normal day by 09:35, 40% by 10:00) | `tactics.py` VOL_GATE (report only) | Conductor 19 Dec: "volume is report-only; say his text gates on it" (PB 345, 654) | Desk default, no PM ruling |
| 39 | Data (tactics) | **The Execution List** (his name, PB 22, 220, 658; ONE list, the only one the tactics read): (1) his Momentum Breakout READY names, READY but for the stretch at the close included and labelled (the stretch at the close is a preview, row 40: desk reading of PB 986, PM to confirm; BB 17 Dec, 4.05 on the 50-day); (2) also every name the trigger book reads able to GO at the close. The Entry Scanner WATCH / broken-out / Undercut and rally widening of phase 2 is gone | `tactics.execution_feed`, `book.py` book["execution_list"], `execution_list.build` | PM 19 Dec: "wtf is a night list" (one list, one name) | **PM ruled** |
| 40 | Set-up / Trigger | The Entry Scanner's "N daily ranges stretched above its 50-day" and "N% past the buy point", read at the close, are a PREVIEW (on the card, on the signal's line), never a Set-up hold. At a level cross the stretch is decided at the level on the EMA 50 (Trigger, row 37); at the close a name whose buy level itself reads 4+ is held at Trigger (a cross there would be). Every other scanner no-buy still holds at Set-up; the weather no-buy is gone (row 1, PM ruled 19 Dec) | `tactics.is_preview`, `book.py` preview / stretch_ref, `tier.py` STRETCH_LIMIT | Bug fix, conductor 19 Dec: the close's value used the close and the simple 50-day; his text runs it at the entry on the EMA 50 (PB 979, 986, 387) | **Keep** (his rule at the right moment) |
| 41 | Trigger (tactics) | A break (or a take-back) whose price at the push is back under its level is not a break: held, "closed back under X" (in the hourly held digest, row 43); a later re-cross is a new signal (id ...-2). A signal whose stop is at or above its own price is never GO: "no room for a stop under the price" | `tactics.read` | Bug fix, conductor 19 Dec (PAY 18 Dec was pushed GO with the candle closed back under the line at its own low) | **Keep** (arithmetic) |
| 42 | Trigger (tactics) | **No usable stop yet**: a break whose day's low so far is at or above the level (a gap open: the low is the break price, PANW 18 Dec 479.69 stop 479.69) is held at Trigger, "no usable stop yet", and read again each bar; when a later candle's low goes under the level and it closes back over it, that is the signal (at the level, the new low the stop) | `tactics.read` (wait_low) | Conductor 19 Dec (phase 4); his text has no rule for this case that we found | Desk default, not his |
| 43 | Push | **Pushed, digest or logged.** A GO on an Execution List name is pushed at once. A held signal on an Execution List name is not pushed one by one: PM 19 Dec "Same as alerts!": held signals are not pushed one by one; an hourly digest is built (`signals.held_digest`: hour, items, text under 200 characters, new_count), and whether it is pushed is the PM's call. Anything else is logged | `tactics.judge` (pushed, digest), `tactics.held_digest` | PM 19 Dec "Same as alerts!" | **PM ruled**; the digest push is the PM's call |
| 44 | Money / Set-up | **One funnel.** The signal's data, money, set-up and committee read, the Execution List's clean read, the book's and the arm's stopping stage are ONE function (`tactics.close_read` on the book's funnel; `stages.stopped_at`). CVLT 18 Dec: the book's Money (Technology 1st of 11, a leading sector on the short-term read) is the read; the Entry Scanner's slower strong-group layer is kept as the night read, context | `tactics.close_read`, `execution_list.status_block(reads=)` | Conductor 19 Dec (phase 4) | Desk default (consistency) |
| 45 | Data (Execution List) | "Closed more than 2 daily ranges under the line" is a flag, "desk default, not his", never a reason the name is not clean (OC 17 Dec). His premarket skip floor (PB 985) stays his | `execution_list.REACH_ATR` | Conductor 19 Dec (phase 4) | Desk default, not his |

## What gets built now (PM, 18 Dec 23:10 SGT: "Chief please work on the changes, test and deploy the logic and consistency, ensure alerts are set up appropriately and not add noise")

The PM did not rule on the "your call" rows one by one. The conductor applies one principle, stated here so no rule is ever badged as the PM's again:
- **Change a rule only where the PM's own words reject it.** That is two rules:
  - **Rule 16, the 8% stop limit**: "This 8% limit keeps coming up and is bullshit bingo. I never recalled 8% rule" (18 Dec, 22:56). It stops being a gate. The trigger reports the stop and its distance, as with volume.
  - **Rule 28, the review's risk caps**: "I don't agree to hard caps" (14 Dec). The review reports the sector's and the book's open risk, and never grades on them.
- **Every other "your call" row keeps its current behaviour.** Its code label changes to "desk default, no PM ruling" until the PM rules. That covers rows 4, 5 (the cut-off 80), 7, 8, 10, 12, 17, 19, 25 and 26. Changing them would add GOs (noise) without a ruling.
- **Row 20 (pullback while bearish)** stays, labelled "kept by 'keep the holds' (18 Dec)", until its original words are found.
- **Row 21 (firm source)** is removed: rule 6 covers it exactly.
- **Consistency:** every name's line shows the five stages in one order and names the one stage that stopped it. The page, the monitor and the alerts read the same line.
- **Tested before deploy:** the full test suite, a replay of 16 and 17 Dec through the new code (counts by stopping stage), node --check and a browser look. It merges on the PM's word.

## Rule 16 (the 8%), the conductor's recommendation

The 8% figure is not yours and it should not stand as a hard cap. But dropping it alone would let pattern names GO with a stop 20-60% away. On 17 Dec, 50 of the 59 "can GO" names had a stop that far.

The fix is the stop, not the cap:
- Every set-up carries a **structure stop**: under the latest higher low, or under the breakout day's low. The leader-breakout research measures exactly this.
- The trigger **reports** the stop's distance and the trade's risk in R, and never blocks on a percentage. The size at your 1R is your call.

Proposed wording: "Trigger: the stop is the set-up's own structure stop; its distance is reported (e.g. 'stop 451.73, 3.1% away'); no percentage cap."

## Proposed additions: detection, not gates (nothing built or armed until the PM sees the research results)

| # | Proposal | PM's words (date) | State |
|---|---|---|---|
| P1 | **Premarket plan at 08:00 ET (21:00 SGT in winter)**, read off the prior close. It lists the leaders coiled within about 2% of their pivot (the flag high) after a technical thrust: higher lows, range tightening, volume on up days, strength line at a new high ahead of price, all 8 trend-template checks, leading theme. Each name carries its pivot, an anticipation-buy stop under the latest higher low, and an add stop under the pivot day's low. | "how this was detected before the breakout. Look he bought and added since premarket" (18 Dec, 23:00); "It's nothing to do with news, Valen doesn't use news" (23:02); "I'm more focused on premarket, I typically don't trade in first 30mins anyway" (23:05) | Research running (Daily Scan agent, branch `claude/leader-breakout`, draft PR): purely technical, both entries measured separately on the panel's full history |
| P2 | **Premarket confirm cards for held names**: last close, current stop, the stop the existing trail rule proposes, flags (giveback, close under the 21-day, stalled breakout, stop within 1.5%), "Confirm stop X for <ticker>?" | "make sure it's implemented on our daily process and we have premarket alerts for me to confirm" (18 Dec, 22:41) | In the held-book build (draft PR); nothing changes a stop without the PM's confirmation |

## Signature

PM ruling per row (Keep / Remove / number): ____________________ Date: ________
