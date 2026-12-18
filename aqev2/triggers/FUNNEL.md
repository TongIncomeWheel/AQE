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
| 1 | **Weather** | Is the market backdrop risk-on or risk-off? (It narrows the field; it never blocks on its own.) |
| 2 | **Money** | Is the stock in a sector or theme where money is going? |
| 3 | **Set-up** | Does a scanner give it a named set-up with its own buy point and stop? |
| 4 | **Committee** | Has the AI Committee not rejected it? |
| 5 | **Trigger** | Has the price crossed the set-up's buy point, live, cleanly? |

A name that passes 1-4 is **armed (can GO)**. A name that passes all five is **GO**. Anything else is **Watch**, with the stage that stopped it.

## Audit: every rule in the code against the PM's words

| # | Stage | Rule as coded (number) | Where in the code | PM's words (date) | Recommendation |
|---|---|---|---|---|---|
| 1 | Weather | Risk-off when fewer than half the weather signals are good; then only short-term leading groups count at Money | `stages.py` WEATHER_SHARE 0.5, `money_for` | "Merge #227, keep the holds, weather narrows" (18 Dec) | **Keep** |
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
| 20 | Trigger | A pullback buy (touch of the 21-day) is not GO while the Market read is Bearish or Mildly bearish | `tier.py` BEARISH_CALLS; labelled "(PM, 11 Dec)" | Not found in the conductor's record; it may be in the alerts session's. Kept by "keep the holds" (18 Dec) | **Verify**, then keep or remove |
| 21 | Trigger | The level must come from a scanner, or from an advancing voice ("firm source") | `tier.py` FIRM | None (superseded by rule 6) | **Remove** (rule 6 covers it) |
| 22 | Trigger | Entry Scanner stop over its daily-range limit flags the stop | `tier.py` stop_ok (stop_atr vs stop_limit) | The Entry Scanner's own rule (Valen playbook port) | **Keep** as reported, not as a gate |
| 23 | Trigger | Macro "wrong-if" market level hit = the backdrop contradicts | `tier.macro_contradicts` | Weather card (4 Dec: "only major levels ... bullish, turned bullish, U turn, bearish") | **Keep** as reported |
| 24 | Trigger | No GO without a live price check | `tier.py` live | None (common sense: a GO on a stale price is wrong) | **Keep** |
| 25 | Trigger | A broken name re-arms on a reclaim: back above, up on the day, volume 1.0x+ pace | `tier.py` RECLAIM_PACE 1.0, RECLAIM_DAYS 14 | PM merge of #226 (17-18 Dec); the numbers are ours | **Keep**; numbers **your call** |
| 26 | Lane | Open-rebound lane: watched only from the day's open; skipped on a +2% open; held by an AIC hold/skip or by odds leaning down | `funnel.py` open_gap, `tier.lane_block`; labelled "(PM, 4 Dec)" | None found for the numbers or the committee/odds hold | **Your call** |
| 27 | Lane | Undercut-and-rally set-ups watched only in a strong sector | `tier.watched` unwatched; labelled "PM 4 Dec" | 4 Dec: "Scan things in the funnel which has the right Setup and in the strong sectors" (applies to every Entry Scanner set-up, not only this one) | **Keep**, as part of rule 5 |
| 28 | Review | The GO review grade (ACTION-READY / REVIEW): a live AIC 3 of 7, volume pace 1.0x, weather half good, sector open risk 2R, book open risk 6R, not already held | `review.py` CONVICTION_ADVANCE 3, VOLUME_PACE 1.0, SECTOR_CAP_R 2.0, BOOK_CAP_R 6.0 | None for the numbers ("PM may change" in the code). The risk caps are what your 14 Dec "I don't agree to hard caps" most likely addressed | **Your call**: report the book's risk, never grade on caps |
| 29 | Held | A held name is never scored as an entry; it gets a management read | Held-book build (in progress, draft PR) | "Yes send the held-book build" (18 Dec, 22:37) | **Keep** |
| 30 | Held | Trail rule: stop to breakeven at +1R on the trade's own risk, then the 21-day average | `paper.py` | "Agree to trail stop rule and run time" (11 Dec). 18 Dec you asked whether a fixed 1R is the right yardstick: test proposed, not approved | **Keep** until you rule on the test |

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
