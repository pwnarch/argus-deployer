#!/bin/bash

# ARGUS Deployer - Interactive run script
#
# Usage:
#   ./run.sh                         interactive prompts for IP + port
#   ./run.sh --port 8080             skip the port prompt
#   DEPLOYER_PORT=8080 ./run.sh      same, via env var
#   PUBLIC_IP=10.0.0.5 ./run.sh      skip the IP prompt

set -e

echo "🎯 ARGUS Deployer"
echo "================"
echo ""

cd "$(dirname "$0")"

# Allow --port <N> on the command line
while [[ $# -gt 0 ]]; do
    case "$1" in
        --port)
            DEPLOYER_PORT="$2"
            shift 2
            ;;
        *)
            shift
            ;;
    esac
done

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
echo "✓ Python version: $PYTHON_VERSION"

if [ ! -d "venv" ]; then
    echo "⚠️  Virtual environment not found!"
    echo "Run: ./setup.sh"
    exit 1
fi

source venv/bin/activate

# Python 3.14 compatibility for pydantic-core / PyO3
export PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1

if [ ! -f .env ]; then
    touch .env
fi

# ----------------------------------------------------------------------------
# Public IP/hostname used to build lab URLs returned to agents
# ----------------------------------------------------------------------------
if [ -n "$PUBLIC_IP" ]; then
    echo "✅ Using IP from environment: $PUBLIC_IP"
elif grep -q "^PUBLIC_IP=" .env 2>/dev/null; then
    PUBLIC_IP=$(grep "^PUBLIC_IP=" .env | tail -1 | cut -d'=' -f2)
    echo "✅ Using IP from .env: $PUBLIC_IP"
else
    echo ""
    echo "🌐 Lab URL Configuration:"
    echo ""
    echo "What IP/hostname should labs use?"
    echo "  Examples: 127.0.0.1, 10.0.0.5, your.server.com"
    echo ""

    read -p "Enter IP/hostname (or press Enter for auto-detect): " USER_IP

    if [ -z "$USER_IP" ]; then
        echo "🔍 Auto-detecting public IP..."
        PUBLIC_IP=$(curl -s --max-time 5 https://api.ipify.org 2>/dev/null || echo "127.0.0.1")
        echo "✅ Detected: $PUBLIC_IP"
    else
        PUBLIC_IP=$USER_IP
        echo "✅ Using: $PUBLIC_IP"
    fi

    echo "PUBLIC_IP=$PUBLIC_IP" >> .env
    echo "✅ Saved to .env"
fi

# ----------------------------------------------------------------------------
# Deployer port (the dashboard/API port, NOT the 3001-3071 lab ports)
# ----------------------------------------------------------------------------
if [ -n "$DEPLOYER_PORT" ]; then
    echo "✅ Using deployer port from environment: $DEPLOYER_PORT"
elif grep -q "^DEPLOYER_PORT=" .env 2>/dev/null; then
    DEPLOYER_PORT=$(grep "^DEPLOYER_PORT=" .env | tail -1 | cut -d'=' -f2)
    echo "✅ Using deployer port from .env: $DEPLOYER_PORT"
else
    echo ""
    echo "🔌 Deployer Port Configuration:"
    echo ""
    echo "This is the port the dashboard/REST API listens on"
    echo "(separate from the 3001-3071 range used by deployed labs)."
    echo ""

    read -p "Enter deployer port [default: 4000]: " USER_PORT
    DEPLOYER_PORT=${USER_PORT:-4000}

    if ! [[ "$DEPLOYER_PORT" =~ ^[0-9]+$ ]] || [ "$DEPLOYER_PORT" -lt 1 ] || [ "$DEPLOYER_PORT" -gt 65535 ]; then
        echo "⚠️  Invalid port '$DEPLOYER_PORT', falling back to 4000"
        DEPLOYER_PORT=4000
    fi

    if [ "$DEPLOYER_PORT" -ge 3001 ] && [ "$DEPLOYER_PORT" -le 3071 ]; then
        echo "⚠️  Warning: $DEPLOYER_PORT overlaps the lab port range (3001-3071)."
        echo "   Labs may fail to bind if they land on this port."
    fi

    echo "✅ Using port: $DEPLOYER_PORT"
    echo "DEPLOYER_PORT=$DEPLOYER_PORT" >> .env
    echo "✅ Saved to .env"
fi

# Export so the Python process sees these immediately regardless of .env loading
export PUBLIC_IP
export DEPLOYER_PORT

echo ""
echo "════════════════════════════════════════════════════════════════════════"
echo "🚀 Starting ARGUS Deployer"
echo "════════════════════════════════════════════════════════════════════════"
echo ""
echo "📊 Configuration:"
echo "   Bind address: 0.0.0.0:$DEPLOYER_PORT  (reachable on all network interfaces)"
echo "   Dashboard:    http://$PUBLIC_IP:$DEPLOYER_PORT"
echo "   Lab URLs:     http://$PUBLIC_IP:30XX"
echo ""
echo "Press Ctrl+C to stop"
echo "════════════════════════════════════════════════════════════════════════"
echo ""

export PYTHONPATH="${PYTHONPATH}:$(pwd)"

# Must be run as a module (python -m deployer) - running app.py directly
# breaks its package-relative imports.
exec python3 -m deployer
