@echo off
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python is not installed. Install it from https://www.python.org/downloads/
  echo IMPORTANT: tick "Add Python to PATH" during setup, then run this file again.
  pause
  exit /b 1
)
if not exist .venv (
  echo Creating virtual environment...
  python -m venv .venv
)
call .venv\Scripts\activate.bat
echo Installing packages (first run takes a minute)...
python -m pip install -q -r requirements.txt
if not exist .env copy .env.example .env >nul
echo Starting BlastRadius AI... your browser will open shortly.
python -m streamlit run app.py
pause
