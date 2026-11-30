@echo off
REM Rebuild the AQEv2 data (aqev2\dist\data.json) from the latest AQE outputs.
cd /d "%~dp0.."
python aqev2\build.py
pause
