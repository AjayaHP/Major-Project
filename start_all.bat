@echo off
title Rural Connectivity Platform - Service Launcher
cd /d "%~dp0"

echo =================================================================
echo   RURAL CONNECTIVITY PLATFORM - STARTING ALL SERVICES
echo =================================================================
echo.

:: Step 1: Pre-flight check and stop any dangling processes on 8000, 5173, 5174
echo [STEP 1/4] Checking and freeing assigned ports (8000, 5173, 5174)...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop_all.ps1"
echo.

:: Step 2: Start Backend (Port 8000)
echo [STEP 2/4] Starting FastAPI Backend on Port 8000...
start "RuralConnect - Backend (8000)" /min "%~dp0backend\venv\Scripts\python.exe" -m uvicorn main:app --host 0.0.0.0 --port 8000 --app-dir "%~dp0backend"

:: Wait for Backend API to become healthy
echo Waiting for Backend Health Check at http://127.0.0.1:8000/api/health...
powershell.exe -NoProfile -Command "for ($i=0; $i -lt 30; $i++) { try { $h = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 1 -ErrorAction Stop; if ($h) { Write-Host ' [ONLINE] Backend is healthy!'; exit 0 } } catch {} Write-Host -NoNewline '.'; Start-Sleep -Seconds 1 }; exit 1"

:: Step 3: Start Admin Frontend (Port 5173)
echo.
echo [STEP 3/4] Starting Admin Dashboard on Port 5173...
start "RuralConnect - Admin Dashboard (5173)" /min cmd.exe /c "cd /d "%~dp0frontend" && npm run dev"

:: Step 4: Start Technician Frontend (Port 5174)
echo.
echo [STEP 4/4] Starting Technician Portal on Port 5174...
start "RuralConnect - Technician Portal (5174)" /min cmd.exe /c "cd /d "%~dp0frontend-technician" && npm run dev"

timeout /t 3 /nobreak >nul

echo.
echo =================================================================
echo   ALL SERVICES ARE RUNNING!
echo =================================================================
echo   Admin Monitoring Dashboard : http://localhost:5173
echo   Field Technician Portal    : http://localhost:5174
echo   FastAPI Backend API        : http://localhost:8000
echo   Health Check Endpoint      : http://localhost:8000/api/health
echo   Interactive API Docs       : http://localhost:8000/docs
echo =================================================================
echo   To stop all services at any time, run: stop_all.bat
echo =================================================================
echo.
pause
