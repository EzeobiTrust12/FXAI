# Fxcloud VPS Startup Script
# Windows PowerShell 5.1+
# Usage: powershell -ExecutionPolicy Bypass -File start-vps.ps1

$ErrorActionPreference = "Stop"
$VerbosePreference = "Continue"

# Configuration
$appRoot = Split-Path -Parent (Get-Item $PSCommandPath).FullName
$pythonExe = "C:/Users/HomePC/.local/bin/python3.14.exe"
$backendScript = Join-Path $appRoot "backend\fxcloud_server.py"
$port = 8080
$logFile = Join-Path $appRoot "fxcloud-server.log"

Write-Verbose "[Fxcloud] Starting VPS server"
Write-Verbose "[Fxcloud] App root: $appRoot"
Write-Verbose "[Fxcloud] Backend script: $backendScript"
Write-Verbose "[Fxcloud] Port: $port"
Write-Verbose "[Fxcloud] Log file: $logFile"

# Check if Python is available
if (-not (Test-Path $pythonExe)) {
    Write-Error "Python3.14 not found at $pythonExe`nInstall Python or update the path in start-vps.ps1"
    exit 1
}

# Check if backend script exists
if (-not (Test-Path $backendScript)) {
    Write-Error "Backend script not found at $backendScript"
    exit 1
}

# Kill any existing process on the port
Write-Verbose "[Fxcloud] Checking for existing processes on port $port..."
$existing = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
if ($existing) {
    $process = Get-Process -Id $existing.OwningProcess -ErrorAction SilentlyContinue
    if ($process) {
        Write-Verbose "[Fxcloud] Stopping existing process: $($process.ProcessName) (PID: $($process.Id))"
        Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2
    }
}

# Ensure .env file exists
$envFile = Join-Path $appRoot ".env"
if (-not (Test-Path $envFile)) {
    Write-Verbose "[Fxcloud] Creating .env file template..."
    @"
# Fxcloud Configuration

# Dashboard & Server
FXCLOUD_USERNAME=fxpicher
FXCLOUD_OWNER_NAME=Trust
FXCLOUD_PASSWORD=skilleddem
FXCLOUD_PASSWORD_SALT=fxpicher-salt
DEEPCEAI_BRAND=DeepceAI
FXCLOUD_PORT=8080
FXCLOUD_MODE=paper
FXCLOUD_SYMBOL=EUR_USD
FXCLOUD_DATA_SOURCE=oanda

# Market Data - Free Currency API
FREECURRENCYAPI_KEY=fca_live_gvJkhJqYaC8kg8maYzQfYhpT8ha4Yh8LYdS2nmVH

# Broker Balance Endpoints (configure for your broker)
# MT5 Endpoint
MT5_BALANCE_ENDPOINT=
MT5_BALANCE_TOKEN=
MT5_BALANCE_USERNAME=
MT5_BALANCE_PASSWORD=
MT5_BALANCE_SECRET=

# Exness Endpoint (example: https://api.exnessapi.com/account/balance)
EXNESS_BALANCE_ENDPOINT=
EXNESS_BALANCE_TOKEN=
EXNESS_BALANCE_USERNAME=
EXNESS_BALANCE_PASSWORD=
EXNESS_BALANCE_SECRET=

# OANDA Configuration
OANDA_ACCOUNT_ID=
OANDA_TOKEN=
OANDA_ENV=practice
"@ | Set-Content $envFile -Encoding UTF8
    Write-Verbose "[Fxcloud] .env template created at $envFile"
}

# Start the server and log output
Write-Host "┌─────────────────────────────────────────────┐"
Write-Host "│ Fxcloud VPS Server Starting                 │"
Write-Host "│ Listening on http://0.0.0.0:$port          │"
Write-Host "│ Dashboard: http://localhost:$port           │"
Write-Host "│ Accounts:  http://localhost:$port/#accounts │"
Write-Host "│ Press Ctrl+C to stop the server             │"
Write-Host "└─────────────────────────────────────────────┘"
Write-Host ""

# Start the backend process
Push-Location $appRoot
try {
    & $pythonExe $backendScript 2>&1 | Tee-Object -FilePath $logFile -Append
} catch {
    Write-Error "Failed to start Fxcloud: $_"
    exit 1
} finally {
    Pop-Location
}
