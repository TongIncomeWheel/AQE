@echo off
rem AQEv2: double-click to open the dashboard with its "Build data & refresh" button.
rem Opens http://127.0.0.1:8765/ in your browser. Keep this window open while you use it.
cd /d "%~dp0.."
python -c "import pandas, pyarrow, requests, dotenv" 2>nul || (
  echo First run: installing the Python packages the build needs...
  python -m pip install --user --quiet pandas numpy pyarrow requests python-dotenv tzdata
)
python aqev2\server.py
if errorlevel 1 pause
