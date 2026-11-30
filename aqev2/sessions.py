"""The last COMPLETED US session, by New York time (shared by feed.py, build.py, brief.py and the Daily Scan).

During New York hours FMP's daily history carries a part-day bar dated today. Every AQEv2 builder caps its data
at last_closed_session(), so a build run while the market is open never mixes a part-day price into a closed
session (found and designed by the Market read session, 30 Nov 2026).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

SETTLED_ET_HOUR = 18  # a US day's bar counts as final from 18:00 New York time (close 16:00, plus settling)


def last_closed_session(now: datetime | None = None) -> date:
    """Latest weekday whose US close has settled. Holidays need no list: the data simply has no bar that day."""
    now = now or datetime.now(ZoneInfo("America/New_York"))
    d = now.date()
    if d.weekday() >= 5 or now.hour < SETTLED_ET_HOUR:
        d -= timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def cap(df, col: str = "date"):
    """Drop rows dated after the last completed session."""
    import pandas as pd
    return df[pd.to_datetime(df[col]) <= pd.Timestamp(last_closed_session())]
