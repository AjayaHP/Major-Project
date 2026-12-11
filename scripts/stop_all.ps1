# stop_all.ps1 - Gracefully and safely stop all services on assigned ports (8000, 5173, 5174)
$ErrorActionPreference = "SilentlyContinue"

Write-Host "=================================================================" -ForegroundColor Yellow
Write-Host "  RURAL CONNECTIVITY PLATFORM - STOPPING ALL SERVICES            " -ForegroundColor Yellow
Write-Host "=================================================================" -ForegroundColor Yellow

$targetPorts = @(8000, 5173, 5174)
$killedPids = @()

foreach ($port in $targetPorts) {
    $connections = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($connections) {
        foreach ($conn in $connections) {
            $pidNum = $conn.OwningProcess
            if ($pidNum -and $pidNum -ne 0 -and $killedPids -notcontains $pidNum) {
                $proc = Get-Process -Id $pidNum -ErrorAction SilentlyContinue
                $procName = if ($proc) { $proc.ProcessName } else { "PID $pidNum" }
                Write-Host " [STOPPING] Terminating $procName on Port $port (PID: $pidNum)..." -ForegroundColor Yellow
                Stop-Process -Id $pidNum -Force -ErrorAction SilentlyContinue
                $killedPids += $pidNum
            }
        }
    } else {
        Write-Host " [OK]       Port $port is already free." -ForegroundColor Gray
    }
}

Start-Sleep -Seconds 1

# Verification check
$allFree = $true
foreach ($port in $targetPorts) {
    $remaining = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($remaining) {
        $allFree = $false
        Write-Host " [WARN]     Port $port is still in use by PID: $($remaining.OwningProcess)" -ForegroundColor Red
    }
}

if ($allFree) {
    Write-Host "-----------------------------------------------------------------" -ForegroundColor Green
    Write-Host " [SUCCESS]  All platform services cleanly stopped. All ports are free!" -ForegroundColor Green
} else {
    Write-Host "-----------------------------------------------------------------" -ForegroundColor Red
    Write-Host " [NOTICE]   Some ports could not be freed immediately." -ForegroundColor Red
}
Write-Host "=================================================================" -ForegroundColor Yellow

