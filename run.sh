#!/bin/bash

# ARGUS Deployer - Interactive run script

set -e

echo "🎯 ARGUS Deployer"
echo "================"
echo ""

cd "$(dirname "$0")"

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

# Ask for public IP if not already configured in .env
if [ ! -f .env ]; then
    touch .env
fi

if ! grep -q "^PUBLIC_IP=" .env 2>/dev/null; then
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
else
    PUBLIC_IP=$(grep "^PUBLIC_IP=" .env | tail -1 | cut -d'=' -f2)
    echo "✅ Using IP from .env: $PUBLIC_IP"
fi

# Export so the Python process sees it immediately regardless of .env loading
export PUBLIC_IP

echo ""
echo "════════════════════════════════════════════════════════════════════════"
echo "🚀 Starting ARGUS Deployer"
echo "════════════════════════════════════════════════════════════════════════"
echo ""
echo "📊 Configuration:"
echo "   Dashboard: http://$PUBLIC_IP:4000"
echo "   Lab URLs:  http://$PUBLIC_IP:30XX"
echo ""
echo "Press Ctrl+C to stop"
echo "════════════════════════════════════════════════════════════════════════"
echo ""

export PYTHONPATH="${PYTHONPATH}:$(pwd)"

# Must be run as a module (python -m deployer) - running app.py directly
# breaks its package-relative imports.
exec python3 -m deployer
