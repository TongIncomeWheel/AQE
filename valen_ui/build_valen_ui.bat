@echo off
REM Rebuild the VALEN dashboard data (valen_ui\dist\data.json) from the latest AQE outputs.
cd /d "%~dp0.."
python valen_ui\build.py
pause
