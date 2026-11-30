"""AQEv2 Daily Scan -- FROZEN spec. Every number here comes from AQEv2_build_spec.md (AQE Backtest and Scoring
Review session, approved by the PM 2026-11-30). Do NOT tune between annual re-measurements (spec section 6.6).
Same discipline as v1 qs_spec.py: one module, no runtime fitting.
"""
SPEC_SOURCE = "AQEv2_build_spec.md (AQE Backtest and Scoring Review, PM-approved 2026-11-30)"

# Step 1-2: eligible, movers
MIN_PRICE = 5.0
ATR_PCT_FLOOR, ATR_PCT_CAP = 1.5, 15.0
MOVER_ATR_PCT = 4.0
# Retrace
RETRACE_PULLBACK_ATR = 2.0
RETRACE_LEADER_12M = 1.00
RETRACE_VOL_DRY = 0.80
RETRACE_OVERSOLD_RSI = 40.0
# Momentum high
MH_12M = 0.50
MH_NEAR_HIGH = 0.10
MH_INDUSTRY_RANK = 0.80
MH_SHAKEOUT_DAY = -0.03
MF_ATR_PCT, MF_CMF, MF_MFI = 7.0, 0.10, 60.0
# Flush
FLUSH_ATR_PCT, FLUSH_RSI = 7.0, 30.0
FLUSH_READY_ADX, FLUSH_READY_DAY = 35.0, -0.03
# Coil
COIL_ATR100_PCT, COIL_ATR_RATIO, COIL_VOL_RATIO, COIL_NEAR_HIGH = 4.0, 0.85, 0.90, 0.15
# Step 4 removals
TOP_FIFTH, BOTTOM_FIFTH = 0.80, 0.20
STEEP_30WK_SLOPE = 9.0
DIVERGENCE_MIN = 2

# Step 5: the ladder and the frozen odds for names SHOWN at that rank (spec table, section 2).
# (rank, set-up, list, chance of +15% within 20 sessions, chance of -10%, typical best rise %, typical worst dip %,
#  names a day, past cases)
LADDER = [
    (1, "Flush, with bullish divergence", "Main", 66, 45, 20.8, -8.8, 0.6, 672),
    (2, "Flush Ready", "Main", 62, 46, 19.3, -9.1, 0.9, 1113),
    (3, "Retrace Ready, with divergence or accumulation", "Main", 56, 49, 16.9, -9.7, 0.6, 664),
    (4, "Retrace Ready oversold", "Main", 52, 50, 15.6, -10.0, 0.5, 581),
    (5, "Momentum high Money flow", "Main", 61, 61, 20.2, -13.1, 1.3, 1590),
    (6, "Flush Building", "Main", 50, 52, 15.2, -10.6, 4.7, 5702),
    (7, "Retrace Ready", "Main", 47, 53, 13.7, -10.7, 1.7, 2075),
    (8, "Momentum high Ready", "Watch", 42, 49, 12.3, -9.8, 1.7, 2031),
    (9, "Coil", "Watch", 33, 41, 10.0, -7.6, 2.4, 2830),
    (10, "Retrace Building", "Watch", 45, 54, 13.2, -10.9, 12.3, 14820),
    (11, "Momentum high Building", "Watch", 38, 49, 11.5, -9.8, 16.9, 20356),
    (12, "Momentum high Watch", "Watch", 31, 44, 9.8, -8.8, 13.0, 15615),
]
BASELINE = {"setup": "Any stock passing Step 2", "rise15": 36, "drop10": 46, "best": 10.9, "worst": -9.2, "cases": 59074}

ODDS_MEANING = {
    "rise15": "Of 100 past cases, how many traded at least 15% above the next day's open within 20 trading days",
    "drop10": "Of 100 past cases, how many traded at least 10% below the next day's open within the same 20 days",
    "best": "Typical best rise: half of past cases got at least this far up within 20 days",
    "worst": "Typical worst dip: half of past cases dipped at least this far within 20 days",
}
LIMITS = [
    "The stock list behind the odds is today's list: names that failed before today are missing, flattering every row by about a point.",
    "Ranks 1 and 3 and the weak-name removal rules were chosen after seeing all five years; expect the live gap to be smaller, perhaps half.",
    "Ranks 1, 3 and 4 rest on roughly 580 to 670 past cases each: treat their exact order as approximate.",
    "The Coil has no dependable lean (it failed in 2022 and 2026).",
    "Momentum high Watch, at its own rank, is no better than any stock.",
    "Entry is the next day's open; no stops, costs or sizing were modelled.",
]
ENTRY_NOTE = ("When to buy (review session): the next morning's open. If it opens 2% or more higher overnight the odds are "
              "worse; if it opens lower they are better. If it has not closed above the signal day's high within 5 days, "
              "the set-up has probably failed (not yet tested as an exit rule).")
