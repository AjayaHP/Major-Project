# start_all.ps1 - Single unified command to start the entire Rural Connectivity Platform
$ErrorActionPreference = "SilentlyContinue"

$rootDir = Split-Path -Parent $PSScriptRoot
if (-not $rootDir) {
    $rootDir = (Get-Location).Path
}

Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "  RURAL CONNECTIVITY PLATFORM - STARTING ALL SERVICES            " -ForegroundColor Cyan
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host " Root Directory: $rootDir" -ForegroundColor Gray

# Step 1: Pre-flight check & cleanup to prevent port conflicts
Write-Host ""
Write-Host "[STEP 1/4] Checking and freeing platform ports (8000, 5173, 5174)..." -ForegroundColor Yellow
& "$PSScriptRoot\stop_all.ps1" | Out-Null
Start-Sleep -Seconds 1

# Step 2: Launch FastAPI Backend on Port 8000
Write-Host ""
Write-Host "[STEP 2/4] Starting Backend (FastAPI, Simulation Pipeline, ML)..." -ForegroundColor Yellow
$pythonPath = "$rootDir\backend\venv\Scripts\python.exe"
if (-not (Test-Path $pythonPath)) {
    $pythonPath = "python"
}

# Start backend in a dedicated background window
Start-Process "cmd.exe" -ArgumentList @("/c", "start", "`"RuralConnect-Backend`"", "/min", "`"$pythonPath`"", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "`"$rootDir\backend`"") -WindowStyle Hidden

# Wait for Backend to become healthy
$backendReady = $false
$maxRetries = 30
$retryCount = 0

Write-Host " Waiting for backend health check at http://127.0.0.1:8000/api/health" -NoNewline -ForegroundColor Gray
while (-not $backendReady -and $retryCount -lt $maxRetries) {
    Start-Sleep -Seconds 1
    $retryCount++
    Write-Host "." -NoNewline -ForegroundColor Gray
    try {
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" -TimeoutSec 2 -ErrorAction Stop
        if ($health -and $health.status -in @("healthy", "degraded")) {
            $backendReady = $true
        }
    } catch {
        # Retry
    }
}
Write-Host ""

if ($backendReady) {
    Write-Host " [ONLINE] Backend is healthy on Port 8000" -ForegroundColor Green
} else {
    Write-Host " [WARN] Backend took longer than expected. Continuing startup..." -ForegroundColor Yellow
}

# Step 3: Launch Admin Dashboard Frontend on Port 5173
Write-Host ""
Write-Host "[STEP 3/4] Starting Admin Dashboard (Port 5173)..." -ForegroundColor Yellow
Start-Process "cmd.exe" -ArgumentList @("/c", "start", "`"RuralConnect-Admin`"", "/min", "cmd.exe", "/c", "cd /d `"$rootDir\frontend`" && npm run dev") -WindowStyle Hidden
Write-Host " [STARTED] Admin Dashboard process launched" -ForegroundColor Green

# Step 4: Launch Field Technician Portal Frontend on Port 5174
Write-Host ""
Write-Host "[STEP 4/4] Starting Technician Portal (Port 5174)..." -ForegroundColor Yellow
Start-Process "cmd.exe" -ArgumentList @("/c", "start", "`"RuralConnect-Technician`"", "/min", "cmd.exe", "/c", "cd /d `"$rootDir\frontend-technician`" && npm run dev") -WindowStyle Hidden
Write-Host " [STARTED] Technician Portal process launched" -ForegroundColor Green

Start-Sleep -Seconds 3

# Final Verification
Write-Host ""
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "  SERVICES ARE RUNNING                                          " -ForegroundColor Cyan
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host " Admin Monitoring Dashboard : http://localhost:5173" -ForegroundColor Green
Write-Host " Field Technician Portal    : http://localhost:5174" -ForegroundColor Green
Write-Host " FastAPI Backend API         : http://localhost:8000" -ForegroundColor Green
Write-Host " Health Check Endpoint      : http://localhost:8000/api/health" -ForegroundColor Green
Write-Host " Swagger API Docs           : http://localhost:8000/docs" -ForegroundColor Green
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host " To stop all services at any time, run: .\scripts\stop_all.ps1 or .\stop_all.bat" -ForegroundColor Gray
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host ""
