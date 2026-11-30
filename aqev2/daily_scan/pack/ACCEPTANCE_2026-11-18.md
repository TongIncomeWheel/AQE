# AQEv2 Daily Scan — acceptance vs the review session's sample (18 Nov 2026 close)

Run: `python aqev2/daily_scan/scan.py 2026-11-18` on the AQEv2 feed (1,957 NYSE/Nasdaq stocks over $2B), against
`AQEv2_sample_scan_2026-11-18.csv` (review session, 1,618-ticker research universe).

| Check | Result |
|---|---|
| Frozen odds in `scan_spec.py` vs `AQEv2_odds.csv` ("shown at this rank" rows): rise15, drop10, typical best, typical worst, cases | identical on all 12 ranks |
| Names | sample 78, ours 83; 76 in both |
| Same rank on the 76 shared names | 74 |
| The 2 rank differences | KNSA 12→11, PRCH 11→12 (Momentum high Watch vs Building): industry rank is a percentile across the universe, so it moves with the wider stock list. Close, ATR %, RSI and divergence count agree. |
| In the sample, not ours | LILA (12), MRVI (7): not in the AQEv2 stock list (under $2B) |
| Ours, not in the sample | AAMI, AMG, ECPG, GFF, KC (rank 1), PLSE, TOP: names in the wider stock list |

Verdict: the rules reproduce the reference on the same names; every difference is explained by the universe.
The odds were measured on the research universe and have not been re-measured on the wider one (review session note).
