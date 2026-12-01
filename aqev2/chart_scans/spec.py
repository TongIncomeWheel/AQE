"""AQEv2 Chart scans -- the frozen rules (PM-approved plan, 1 Dec 2026).

A weekly run: twelve chart and valuation scans across the AQEv2 stock list, each a list of ideas with its
levels drawn on the chart. Every price scan is measured on our own price history (research/measure.py ->
odds.json): the chance of a 15% rise and of a 10% drop within 60 trading days of buying at the next open,
against the same chance for every stock on the same dates. Rules here are frozen between yearly re-measures,
exactly like the Daily Scan ladder; never tuned to make a number look better.

The chart scans never change the Daily Scan, its ranks or its odds. A name on both carries an "also on" tag.
Readings and levels only: AQEv2 makes no decision and sets no size.
"""

HORIZON = 60          # trading days measured forward (about three months: fits a weekly run)
HORIZON_SHORT = 20    # also recorded, to line up with the Daily Scan's 20-day odds
RISE, DROP = 0.15, 0.10
MIN_PRICE = 5.0
RECENT_DAYS = 5       # a daily-chart event counts if it happened in the last 5 sessions (this week)
RECENT_WEEKS = 2      # a weekly-chart break counts if it happened this week or last

# ---- pivots and lines
PIV_D, PIV_W = 5, 2           # a swing high/low is the extreme of k bars either side
TOL_ATR = 0.35                # a pivot "touches" a line if within 0.35 ATR of it
BREACH_ATR = 0.5              # bars may poke through a line by at most 0.5 ATR before it is broken
FLAT_D, FLAT_W = 0.02, 0.03   # line slope (ATRs per bar) treated as flat

# ---- 1 leader pullback to the 50-week
L50_RS_MAX = 85               # a leader: 12-month strength in the top 15% at some point in the last 6 months
L50_STRETCH = 1.30            # ran at least 30% above its 50-week average in the last 6 months
L50_TOUCH_WATR = 0.5          # this week's low within 0.5 weekly ATR of the average
L50_HOLD_WATR = 1.0           # and the close no more than 1 weekly ATR below it
# ---- 2 anchored VWAP first test
AV_GAP, AV_GAP_VOL = 0.04, 2.0   # an earnings-style gap: opens 4%+ higher on 2x the 50-day volume
AV_MIN_AGE = 30               # anchor at least 30 sessions old
AV_TOUCH_ATR = 0.25
AV_CLEAR_ATR, AV_QUIET = 2.0, 30   # price had pulled 2+ ATR above the line, and had not touched it for 30 sessions
# ---- 4 downtrend-line break
TL_LOOKBACK, TL_MIN_SPAN, TL_VOL = 150, 15, 1.3
# ---- 5 triangles and wedges
TRI_LOOK_D, TRI_LOOK_W = 120, 78
TRI_MIN_LEN_D, TRI_MIN_LEN_W = 25, 12
TRI_SQUEEZE = 0.50            # width now at most half the width at the start
TRI_MIN_TOUCHES = 6           # at least 6 touches, 3+ on one of the two lines
TRI_LATE = 0.60               # a pattern still forming must be at least 60% of the way to where its lines meet
# ---- 6 thin-volume zone above
VG_BINS, VG_THIN, VG_MIN_ATR = 40, 0.40, 2.0
VG_WINDOW = 252              # volume-by-price over the last year of sessions
# ---- 7 weekly squeeze near the 50-week
SQ_KC, SQ_WEEKS, SQ_NEAR_WATR = 1.5, 3, 1.5
# ---- 8 weekly bullish divergence
DV_LOOK_W, DV_RSI_GAIN, DV_RSI_MAX, DV_FRESH_W = 40, 3.0, 40.0, 6
# ---- 9 strength lists
TT_RS = 70
Q90 = 90
# ---- 10 floor break (risk)
FB_LOOK_W, FB_MIN_TOUCH, FB_MIN_SPAN_W = 104, 3, 26
# ---- 11 valuation at its own low
VAL_PCTL = 0.10
VAL_MIN_DAYS = 250
# ---- 12 revenue acceleration
RA_MIN_GROWTH = 0.05
RA_FRESH_DAYS = 100

# key, title, chart timeframe, family, what it finds (plain), measured on price history?
SCANS = [
    ("leader_50w", "Leader back at its 50-week average", "Weekly", "Pullback",
     "A stock that led the market (12-month strength in the top 15%, ran 30%+ above its 50-week average) "
     "pulling back to touch that rising average for the first time in six months.", True),
    ("avwap_test", "First test of an anchored VWAP", "Daily", "Pullback",
     "The average price paid since a key day (the 52-week low, the 3-year low, or an earnings-style gap) "
     "is being tested from above for the first time since price pulled 2+ ATRs clear of it, and is holding.", True),
    ("stage2_reentry", "Back into a rising trend (Stage 2)", "Weekly", "Breakout",
     "The weekly chart has just turned back to Stage 2 (close above a rising 30-week average) after a "
     "topping pause (Stage 3) or a base (Stage 1).", True),
    ("stage4_breakdown", "Fell into a falling trend (Stage 4) (risk list)", "Weekly", "Risk",
     "The weekly chart has just turned to Stage 4 (close below a falling 30-week average) after a topping pause "
     "(Stage 3) or a failed base (Stage 1). Names you hold are flagged first.", True),
    ("trendline_break", "Downtrend line broken", "Daily", "Breakout",
     "A falling line through at least two swing highs is broken this week by a close above it on at least "
     "1.3 times the normal volume.", True),
    ("triangle_d", "Triangle or wedge (daily chart)", "Daily", "Pattern",
     "Converging lines through at least six swing highs and lows, the range at most half its starting "
     "width: still forming, or broken this week.", True),
    ("triangle_w", "Triangle or wedge (weekly chart)", "Weekly", "Pattern",
     "The same pattern on the weekly chart: still forming, or broken in the last two weeks.", True),
    ("volume_gap", "Thin-volume zone overhead", "Daily", "Breakout",
     "Rising price heading into a band where little stock changed hands over the last year (at least 2 ATRs "
     "tall): price often travels through such a band quickly.", True),
    ("squeeze_50w", "Weekly squeeze near the 50-week average", "Weekly", "Pattern",
     "Weekly price swings have narrowed (Bollinger bands inside the Keltner channel for 3+ weeks) right at "
     "a rising 50-week average.", True),
    ("weekly_div", "Weekly bullish divergence", "Weekly", "Pullback",
     "Price made a lower weekly low but weekly RSI made a higher low (from below 40): selling is losing force.", True),
    ("trend_template", "Trend template (strength list)", "Daily", "Strength",
     "All eight trend checks pass (price above its 50/150/200-day averages in that order, the 200-day "
     "rising, 30%+ off the low, within 25% of the high) and 12-month strength in the top 30%.", True),
    ("quarter_top10", "Top 10% over the last quarter (strength list)", "Daily", "Strength",
     "Price gain over the last 63 trading days in the top 10% of the stock list.", True),
    ("rs_new_high", "Relative strength at a 30-day high (strength list)", "Daily", "Strength",
     "The stock against the S&P 500 made a new 30-day high this week while above its 50-day average.", True),
    ("floor_break", "Floor broken (risk list)", "Weekly", "Risk",
     "A price floor that held three or more times over at least six months gave way this week or last. "
     "Names you hold (stock, or options on it) are flagged first.", True),
    ("value_low", "Valuation at the bottom of its own 3-year range", "Weekly", "Value",
     "Trailing P/E in the lowest 10% of its own last three years, while revenue is still growing on a year "
     "ago and analysts expect next year's earnings per share above the last twelve months'.", True),
    ("revenue_accel", "Revenue growth speeding up", "Weekly", "Value",
     "Revenue growth on a year ago has risen three quarters running, to at least 5%, with the latest "
     "quarter reported in the last 100 days.", True),
]
SCAN = {s[0]: s for s in SCANS}

VERDICT = {
    "held": "Edge held every year",
    "mixed": "Mixed: helped in some years, not others",
    "none": "No edge: no better than any stock",
    "worse": "Worse than any stock every year",
    "few": "Too few past cases to judge",
    "untested": "Not measured yet",
}

LIMITS = [
    "Measured on today's stock list over our ~3 years of prices: names that shrank below $2B or delisted are missing, "
    "which flatters every number a little (the base rate carries the same lift, so the comparison is fairer than the level).",
    "The window is short: roughly two full years can be judged once a year of warm-up and three months of outcome are "
    "taken off. 'Held every year' means both years, not a decade.",
    "Outcomes overlap: the same stock can appear in consecutive weeks, so past cases are not all independent.",
    "The analyst-forecast check in the valuation scan cannot be measured (we hold today's forecasts, not past ones); "
    "its measured odds cover the P/E and revenue checks only.",
]

# How to read a past record where the list's idea runs against "better than any stock"
READ_NOTE = {
    "stage4_breakdown": "This is a risk list: read the record the other way round. A negative number means names that fell into "
                        "Stage 4 did worse than a random stock afterwards, which is what the stage model predicts; a positive one "
                        "means the break more often reversed.",
    "floor_break": "This is a risk list, so read the record the other way round: a positive number means names that broke a "
                   "floor did BETTER than any stock over the next three months. On our history a floor break was more often a "
                   "washout than the start of a fall. Use it to check a held name, not as a sell signal on its own.",
}

# Look-backs. Each was set by convention BEFORE any measurement; research/measure.py also measures the alternatives
# below so the PM can see whether the choice matters. The frozen rule changes only if an alternative holds up
# in every year AND the PM approves it at the yearly re-measure.
LOOKBACK_WHY = {
    "trendline_break": "The line is searched for in the last 150 sessions (about 7 months), starting from the highest swing high "
                       "in that window: long enough to hold a proper intermediate downtrend with several touches, short enough "
                       "that the line still matters to today's buyers and sellers.",
    "avwap_test": "No fixed look-back: the line starts at a day that mattered. Three anchors, in this order: the latest "
                  "earnings-style gap (4%+ on 2x volume) 20 to 126 sessions ago, the 52-week low, and the 3-year low (only if "
                  "it is at least 60 sessions before the 52-week low). The line must be 30+ sessions old, and price must "
                  "have pulled 2+ ATRs clear of it with no touch in the 30 sessions before this week.",
    "volume_gap": "Volume traded at each price over the last 252 sessions (one year), in 40 price bands: one year holds "
                  "every holder still sitting on a gain or loss that matters to them.",
}
VARIANTS = {   # alternatives measured, never used live
    "trendline_break": [("lookback", 100, "100 sessions"), ("lookback", 250, "250 sessions")],
    "volume_gap": [("window", 126, "126 sessions"), ("window", 504, "504 sessions")],
}
SUB_TITLE = {"trendline_break": "By touches on the line", "avwap_test": "By anchor",
             "triangle_d": "By status", "triangle_w": "By status"}
