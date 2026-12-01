@echo off
REM Daily Scan: rerun the scan, Top picks, the Model book and the Playbook on the prices already on this PC, then rebuild the one-file desk.
REM (The Build data & refresh button does this too, after pulling fresh prices.)
cd /d "%~dp0.."
python aqev2\daily_scan\scan.py
python aqev2\daily_scan\model_book.py
python aqev2\bundle.py
echo.
echo Done. Open aqev2\dist\index.html (or AQEv2.html) and go to Daily Scan: Playbook, Daily Scan or Model book.
pause
