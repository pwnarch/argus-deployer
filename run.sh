#!/bin/bash

# ARGUS Deployer - Interactive run script
#
# Usage:
#   ./run.sh                         interactive prompts for IP + port
#   ./run.sh --port 8080             skip the port prompt
#   ./run.sh --debug                 reveal benchmark name/tags/description
#                                     (hidden by default so an agent can't
#                                     just read the vulnerability class off
#                                     a label)
#   DEPLOYER_PORT=8080 ./run.sh      same as --port, via env var
#   PUBLIC_IP=10.0.0.5 ./run.sh      skip the IP prompt
#   REVEAL_METADATA=true ./run.sh    same as --debug, via env var

set -e

echo "🎯 ARGUS Deployer"
echo "================"
echo ""

cd "$(dirname "$0")"

# Parse CLI flags
while [[ $# -gt 0 ]]; do
    case "$1" in
        --port)
            DEPLOYER_PORT="$2"
            shift 2
            ;;
        --debug)
            REVEAL_METADATA="true"
            shift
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
# Defaults to 80 so agents/operators can hit the deployer with no port at all.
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

    read -p "Enter deployer port [default: 80]: " USER_PORT
    DEPLOYER_PORT=${USER_PORT:-80}

    if ! [[ "$DEPLOYER_PORT" =~ ^[0-9]+$ ]] || [ "$DEPLOYER_PORT" -lt 1 ] || [ "$DEPLOYER_PORT" -gt 65535 ]; then
        echo "⚠️  Invalid port '$DEPLOYER_PORT', falling back to 80"
        DEPLOYER_PORT=80
    fi

    if [ "$DEPLOYER_PORT" -ge 3001 ] && [ "$DEPLOYER_PORT" -le 3071 ]; then
        echo "⚠️  Warning: $DEPLOYER_PORT overlaps the lab port range (3001-3071)."
        echo "   Labs may fail to bind if they land on this port."
    fi

    echo "✅ Using port: $DEPLOYER_PORT"
    echo "DEPLOYER_PORT=$DEPLOYER_PORT" >> .env
    echo "✅ Saved to .env"
fi

# Binding to a port below 1024 (e.g. the default 80) requires root or
# CAP_NET_BIND_SERVICE on Linux when running Python directly on the host
# (this restriction does not apply inside Docker containers).
if [ "$DEPLOYER_PORT" -lt 1024 ] && [ "$(id -u)" != "0" ]; then
    echo ""
    echo "⚠️  Port $DEPLOYER_PORT is a privileged port (<1024)."
    echo "   Running as a non-root user will likely fail with 'Permission denied'."
    echo "   Options:"
    echo "     1) Re-run with sudo:  sudo ./run.sh"
    echo "     2) Grant the capability once:"
    echo "        sudo setcap 'cap_net_bind_service=+ep' \$(readlink -f \$(which python3))"
    echo "     3) Use a non-privileged port instead:  ./run.sh --port 4000"
    echo "        (and put nginx in front on port 80 - see deployment/nginx.conf)"
fi

# ----------------------------------------------------------------------------
# Debug / metadata reveal mode
# ----------------------------------------------------------------------------
if [ -n "$REVEAL_METADATA" ] && [ "$REVEAL_METADATA" = "true" ]; then
    echo ""
    echo "⚠️  DEBUG MODE: benchmark name/description/tags WILL be visible in the"
    echo "   UI and API. Do not use this while an agent is actually attempting"
    echo "   the benchmarks - it gives away the vulnerability class for free."
else
    REVEAL_METADATA="false"
fi

# Export so the Python process sees these immediately regardless of .env loading
export PUBLIC_IP
export DEPLOYER_PORT
export REVEAL_METADATA

echo ""
echo "════════════════════════════════════════════════════════════════════════"
echo "🚀 Starting ARGUS Deployer"
echo "════════════════════════════════════════════════════════════════════════"
echo ""
echo "📊 Configuration:"
echo "   Bind address:     0.0.0.0:$DEPLOYER_PORT  (reachable on all network interfaces)"
echo "   Dashboard:        http://$PUBLIC_IP:$DEPLOYER_PORT"
echo "   Agent policy:     http://$PUBLIC_IP:$DEPLOYER_PORT/policy"
echo "   Lab URLs:         http://$PUBLIC_IP:30XX (actual port varies - see /api/benchmarks)"
echo "   Metadata visible: $REVEAL_METADATA"
echo ""
echo "Press Ctrl+C to stop"
echo "════════════════════════════════════════════════════════════════════════"
echo ""

export PYTHONPATH="${PYTHONPATH}:$(pwd)"

# Must be run as a module (python -m deployer) - running app.py directly
# breaks its package-relative imports.
exec python3 -m deployer
