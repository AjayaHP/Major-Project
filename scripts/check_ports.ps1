# check_ports.ps1 - Audit active ports and processes for the Rural Connectivity Platform
$ErrorActionPreference = "SilentlyContinue"

Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "  RURAL CONNECTIVITY PLATFORM - SERVICE & PORT STATUS AUDIT      " -ForegroundColor Cyan
Write-Host "=================================================================" -ForegroundColor Cyan

$services = @(
    @{ Name = "FastAPI Backend"; Port = 8000; Expected = "Python Uvicorn API" },
    @{ Name = "Admin Dashboard"; Port = 5173; Expected = "Vite React Monitoring Portal" },
    @{ Name = "Technician Portal"; Port = 5174; Expected = "Vite React Field Maintenance Portal" },
    @{ Name = "Local LLM (Ollama)"; Port = 11434; Expected = "Optional Local GenAI Fallback" }
)

foreach ($svc in $services) {
    $port = $svc.Port
    $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($conn) {
        $pidNum = $conn.OwningProcess
        $proc = Get-Process -Id $pidNum -ErrorAction SilentlyContinue
        $procName = if ($proc) { $proc.ProcessName } else { "Unknown" }
        Write-Host " [ONLINE] " -ForegroundColor Green -NoNewline
        Write-Host "$($svc.Name.PadRight(22)) Port $port -> PID: $pidNum ($procName)" -ForegroundColor White
    } else {
        $color = if ($port -eq 11434) { "DarkGray" } else { "Yellow" }
        $msg = if ($port -eq 11434) { "[OPTIONAL]" } else { "[STOPPED]" }
        Write-Host " $msg " -ForegroundColor $color -NoNewline
        Write-Host "$($svc.Name.PadRight(22)) Port $port -> Not listening" -ForegroundColor Gray
    }
}

Write-Host "-----------------------------------------------------------------" -ForegroundColor DarkGray

# Check backend health if port 8000 is listening
try {
    $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" -TimeoutSec 3 -ErrorAction Stop
    Write-Host " Backend Health Status : $($resp.status.ToUpper())" -ForegroundColor Green
    Write-Host " Database Connectivity : $($resp.database.status)" -ForegroundColor Green
    Write-Host " ML Active Model       : $($resp.ml_engine.active_model)" -ForegroundColor Green
    Write-Host " Simulation Pipeline   : $($resp.simulation_pipeline.status) ($($resp.simulation_pipeline.ticks) ticks)" -ForegroundColor Green
} catch {
    Write-Host " Backend API Check     : Not responding on /api/health" -ForegroundColor Gray
}

Write-Host "=================================================================" -ForegroundColor Cyan
