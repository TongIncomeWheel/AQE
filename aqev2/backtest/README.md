# Backtest Analyst: the gate

The PM, 23 Dec 2026 (relayed by the conductor): "You need to stop flip flopping. It's good your finding your errors, it's horrific you're serving these errors before checking".

**No test result goes to the PM until all four hold:**
1. The rules tested are confirmed against the live code.
2. The comparison is like for like: matched for how much the stocks move, and nothing used that was not known at the time.
3. Failed companies are in. If they are not, it is not reported as a finding.
4. This agent and the conductor have each reproduced it with separate code, and agree.

Until then a result goes to the conductor only, marked "unchecked". The PM gets one combined result, not instalments.

| Where | What | State |
|---|---|---|
| `AUDIT.md` | First audit of the daily process | Done; corrections at the top |
| `checks/EDGE_PAGE.md` | Check of the page "Where is our edge" | Done |
| `scan_edge/` | Do the scan's Main names beat similar stocks, failed companies included? | Reproduced, mark not met: `RESULTS.md` |
| `in_process/` | Do scanner names improve the Execution List, and does the GO entry and stop help? | Reproduced, mark not met: `RESULTS.md`, one line per stock-day in `ip_trades_B.csv` |
| `funnel/` | Does the whole daily process, list to exit, make money after costs and beat the S&P 500? | Reproduced, mark not met: `funnel/DECIDING.md`. Stage readings to follow, description only. Four sessions in five are reserved: `funnel/PLAN.md` |
