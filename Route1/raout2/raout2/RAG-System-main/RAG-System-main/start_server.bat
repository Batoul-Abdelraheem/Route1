@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    python -m venv --system-site-packages .venv
    if errorlevel 1 exit /b 1
    .venv\Scripts\python -m pip install -r requirements-lite.txt
    if errorlevel 1 exit /b 1
)

set "PORT=8001"
if exist ".env" for /f "tokens=1,* delims==" %%A in ('findstr /B "PORT=" .env') do set "PORT=%%B"
start "" powershell -NoProfile -WindowStyle Hidden -Command "for ($i = 0; $i -lt 60; $i++) { try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:%PORT%/health' -UseBasicParsing -TimeoutSec 1; if ($r.StatusCode -eq 200) { Start-Process -FilePath (Join-Path (Get-Location) 'test_ui\index.html'); break } } catch {}; Start-Sleep -Milliseconds 500 }"
.venv\Scripts\python -m app.api
