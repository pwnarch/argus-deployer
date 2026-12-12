#!/bin/bash

# ARGUS Deployer - Simple run script

set -e

echo "🎯 ARGUS Deployer"
echo "================"
echo ""

# Check Python version
PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
echo "✓ Python version: $PYTHON_VERSION"

# Check if venv exists
if [ ! -d "venv" ]; then
    echo "⚠️  Virtual environment not found!"
    echo "Run: ./setup.sh"
    exit 1
fi

# Activate venv
source venv/bin/activate

# Set compatibility flag for Python 3.14
export PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1

# Ask for public IP if not in .env
if ! grep -q "^PUBLIC_IP=" .env 2>/dev/null; then
    echo ""
    echo "🌐 Lab URL Configuration:"
    echo ""
    echo "What IP/hostname should labs use?"
    echo "  Examples: 127.0.0.1, 10.0.0.5, your.server.com"
    echo ""
    
    read -p "Enter IP/hostname (or press Enter for auto-detect): " USER_IP
    
    if [ -z "$USER_IP" ]; then
        # Try to detect public IP
        echo "🔍 Auto-detecting public IP..."
        PUBLIC_IP=$(curl -s https://api.ipify.org 2>/dev/null || echo "127.0.0.1")
        echo "✅ Detected: $PUBLIC_IP"
    else
        PUBLIC_IP=$USER_IP
        echo "✅ Using: $PUBLIC_IP"
    fi
    
    # Add to .env
    echo "" >> .env
    echo "PUBLIC_IP=$PUBLIC_IP" >> .env
    echo "✅ Saved to .env"
else
    PUBLIC_IP=$(grep "^PUBLIC_IP=" .env | cut -d'=' -f2)
    echo "✅ Using IP from .env: $PUBLIC_IP"
fi

echo ""
echo "════════════════════════════════════════════════════════════════════════"
echo "🚀 Starting ARGUS Deployer"
echo "════════════════════════════════════════════════════════════════════════"
echo ""
echo "📊 Configuration:"
echo "   Dashboard: http://$PUBLIC_IP:4000"
echo "   Lab URLs: http://$PUBLIC_IP:30XX"
echo ""
echo "Press Ctrl+C to stop"
echo "════════════════════════════════════════════════════════════════════════"
echo ""

# Run the app as a module from the parent directory
cd "$(dirname "$0")"
export PYTHONPATH="${PYTHONPATH}:$(pwd)"

# Run using python -m to execute as module
python3 -m deployer.app
