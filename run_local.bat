@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\activate.bat (
  echo Run setup_windows.bat first.
  exit /b 1
)
if not exist frontend\node_modules (
  echo Frontend dependencies missing. Run setup_windows.bat first.
  exit /b 1
)

start "Yubi FastAPI Backend" cmd /k "cd /d %~dp0 && call .venv\Scripts\activate.bat && python -m uvicorn src.backend.main:app --reload --host 127.0.0.1 --port 8000"

echo Waiting for FastAPI backend to become ready...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$deadline=(Get-Date).AddSeconds(60); do { try { $r=Invoke-WebRequest -UseBasicParsing 'http://127.0.0.1:8000/api/health' -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch {}; Start-Sleep -Seconds 1 } while ((Get-Date) -lt $deadline); exit 1"
if errorlevel 1 (
  echo ERROR: Backend did not become ready within 60 seconds.
  echo Check the Yubi FastAPI Backend window for the Python error.
  exit /b 1
)

start "Yubi React Frontend" cmd /k "cd /d %~dp0frontend && npm run dev -- --host 127.0.0.1"
echo.
echo Yubi is starting successfully.
echo Backend:  http://127.0.0.1:8000
 echo API docs: http://127.0.0.1:8000/docs
 echo Frontend: http://127.0.0.1:5173
endlocal
