@echo off
REM EV Finder: rerun the peer's growth method on the latest close (weekly, Saturdays).
REM Takes 35 min to 2 hours (FMP allowance is shared). Leave the window open until it says Done.
cd /d "%~dp0.."
python aqev2\ev_finder.py
python aqev2\ev_view.py
python aqev2\bundle.py
echo.
echo Done. Open aqev2\dist\index.html, Where the money is, EV Finder.
pause
