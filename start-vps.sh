#!/bin/bash
# Fxcloud VPS Startup Script
# Linux/macOS
# Usage: bash start-vps.sh

set -euo pipefail

# Configuration
APP_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_EXE="${PYTHON_EXE:-python3.14}"
BACKEND_SCRIPT="$APP_ROOT/backend/fxcloud_server.py"
PORT="${FXCLOUD_PORT:-8080}"
LOG_FILE="$APP_ROOT/fxcloud-server.log"

echo "[Fxcloud] Starting VPS server"
echo "[Fxcloud] App root: $APP_ROOT"
echo "[Fxcloud] Backend script: $BACKEND_SCRIPT"
echo "[Fxcloud] Port: $PORT"
echo "[Fxcloud] Log file: $LOG_FILE"

# Check if Python is available
if ! command -v "$PYTHON_EXE" &> /dev/null; then
    echo "ERROR: $PYTHON_EXE not found in PATH"
    exit 1
fi

# Check if backend script exists
if [[ ! -f "$BACKEND_SCRIPT" ]]; then
    echo "ERROR: Backend script not found at $BACKEND_SCRIPT"
    exit 1
fi

# Kill any existing process on the port
echo "[Fxcloud] Checking for existing processes on port $PORT..."
PID=$(lsof -t -i :$PORT 2>/dev/null || true)
if [[ -n "$PID" ]]; then
    echo "[Fxcloud] Stopping existing process on port $PORT (PID: $PID)"
    kill $PID 2>/dev/null || true
    sleep 2
fi

# Ensure .env file exists
ENV_FILE="$APP_ROOT/.env"
if [[ ! -f "$ENV_FILE" ]]; then
    echo "[Fxcloud] Creating .env file template..."
    cat > "$ENV_FILE" << 'EOF'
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
EOF
    echo "[Fxcloud] .env template created at $ENV_FILE"
fi

# Start the server
cat << "EOF"
┌─────────────────────────────────────────────┐
│ Fxcloud VPS Server Starting                 │
│ Listening on http://0.0.0.0:PORT            │
│ Dashboard: http://localhost:PORT            │
│ Accounts:  http://localhost:PORT/#accounts  │
│ Press Ctrl+C to stop the server             │
└─────────────────────────────────────────────┘

EOF

cd "$APP_ROOT"
exec "$PYTHON_EXE" "$BACKEND_SCRIPT" 2>&1 | tee -a "$LOG_FILE"
