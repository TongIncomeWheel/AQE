@echo off
REM Chart scans (weekly): rerun all fifteen chart, strength and valuation scans now, on the prices already on this PC,
REM then rebuild the one-file desk. The Build data & refresh button runs this by itself on Friday's close.
cd /d "%~dp0.."
python aqev2\chart_scans\run.py --force
python aqev2\bundle.py
echo.
echo Done. Open aqev2\dist\index.html (or AQEv2.html) and go to Daily Scan, Chart scans (weekly).
pause
