# ============================================================
# HARMOS Q-DECK — Unified Launcher v2 (auto-kill + fresh start)
# USPTO Patent #63/915,788 · Three sovereigns. One quorum.
# ============================================================
$ErrorActionPreference = "Continue"
$Root = $PSScriptRoot

Write-Host ""
Write-Host "===============================================================================" -ForegroundColor Cyan
Write-Host "        HARMOS Q-DECK // QUANTUM COMMAND // UNIFIED LAUNCHER" -ForegroundColor Cyan
Write-Host "        USPTO Patent #63/915,788 -- Architect: Wali Ahmad" -ForegroundColor Cyan
Write-Host "===============================================================================" -ForegroundColor Cyan
Write-Host ""

# --- STEP 0: Kill any old processes on our ports ---
Write-Host "[0/4] Cleaning up old processes..." -ForegroundColor DarkGray
foreach ($port in @(3000, 8002)) {
    $conn = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
    if ($conn) {
        $conn | ForEach-Object {
            Write-Host "  Killing PID $($_.OwningProcess) on port ${port}" -ForegroundColor Yellow
            Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
        }
        Start-Sleep -Milliseconds 500
    }
}
pm2 delete harmos-gateway harmos-qdeck 2>$null
Write-Host "  Ports clear."

# --- STEP 1: Clear caches ---
Write-Host "[1/4] Clearing caches..." -ForegroundColor DarkGray
if (Test-Path "$Root\harmos-frontend-v2\node_modules\.vite") {
    Remove-Item "$Root\harmos-frontend-v2\node_modules\.vite" -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "  Vite cache cleared."
}
Get-ChildItem $Root -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue |
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "  Python caches cleared."

# --- STEP 2: Preflight checks ---
if (-not (Test-Path "$Root\apps\gateway\main.py")) {
    Write-Host "[FATAL] Gateway not found at apps\gateway\main.py" -ForegroundColor Red
    exit 1
}
$Frontend = "$Root\harmos-frontend-v2"
if (-not (Test-Path "$Frontend\node_modules")) {
    Write-Host "[SETUP] Installing Q-DECK dependencies..." -ForegroundColor Yellow
    Push-Location $Frontend; npm install; Pop-Location
}

# --- STEP 3: Start gateway ---
Write-Host "[2/4] Starting gateway on http://127.0.0.1:8002 ..." -ForegroundColor Green
Start-Process python -ArgumentList "-m", "uvicorn", "apps.gateway.main:app", "--host", "127.0.0.1", "--port", "8002", "--reload" -WorkingDirectory $Root -WindowStyle Normal
Start-Sleep -Seconds 3

# --- STEP 4: Start Q-DECK ---
Write-Host "[3/4] Starting Q-DECK on http://localhost:3000 ..." -ForegroundColor Yellow
Start-Process cmd -ArgumentList "/c", "cd /d `"$Frontend`" && npm run dev" -WindowStyle Normal
Start-Sleep -Seconds 5

# --- OPEN ---
Write-Host "[4/4] Opening HARMOS Q-DECK..." -ForegroundColor Green
Start-Process "http://localhost:3000"

Write-Host ""
Write-Host "Q-DECK      : http://localhost:3000" -ForegroundColor Gray
Write-Host "Gateway API : http://127.0.0.1:8002" -ForegroundColor Gray
Write-Host "Stop        : close both child windows" -ForegroundColor Gray
Write-Host ""
Write-Host "If you see GATEWAY UNREACHABLE, wait 10s then refresh." -ForegroundColor Yellow
Write-Host "The gateway takes a few seconds to boot after the frontend starts." -ForegroundColor DarkGray