@echo off
setlocal
cd /d "%~dp0"
echo [1/3] Creating Python virtual environment...
if not exist .venv py -3.12 -m venv .venv
if errorlevel 1 (
  echo Python 3.12 was not found. Install Python 3.12 and retry.
  exit /b 1
)
echo [2/3] Installing backend dependencies...
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 exit /b 1
echo [3/3] Installing frontend dependencies...
cd frontend
call npm ci
if errorlevel 1 (
  echo npm ci failed. Check your internet connection and Node.js 22 installation.
  exit /b 1
)
cd ..
echo Setup complete.
echo Start the app with run_local.bat
endlocal
