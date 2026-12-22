"""The two buy-range numbers shared by the set-up graders and the Execution List.

Plain Python on purpose: the live monitor runs on GitHub with no numpy or pandas, and it reads these through execution_list.py."""
MB_PAST_LOOKBACK = 10         # ours: after a base's line is crossed, how many sessions the grade keeps naming that base
MB_PAST_BUY_PCT = 5.0         # PB 979 no-buy: "or more than 5% past the buy point"
