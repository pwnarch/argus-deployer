#!/bin/bash

set -e

echo "🚀 ARGUS Deployer Setup"
echo "======================="

# Check Python version
PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
echo "✓ Python version: $PYTHON_VERSION"

# Create virtual environment
echo "📦 Creating virtual environment..."
python3 -m venv venv
source venv/bin/activate

# Upgrade pip
echo "📦 Upgrading pip..."
pip install --upgrade pip setuptools wheel

# Install requirements with Python 3.14 compatibility
echo "📦 Installing dependencies..."
export PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1
pip install -r requirements.txt

# The benchmark suite ships vendored inside this repo (benchmarks/benchmarks/),
# so no separate clone/submodule step is needed. This is just a safety net in
# case it's ever missing (e.g. a shallow/partial checkout).
if [ ! -d "benchmarks/benchmarks" ] || [ -z "$(ls -A benchmarks/benchmarks 2>/dev/null)" ]; then
    echo "📚 benchmarks/benchmarks/ is missing or empty, cloning it now..."
    rm -rf benchmarks
    git clone --depth 1 https://github.com/pensarai/argus-validation-benchmarks.git benchmarks
    rm -rf benchmarks/.git benchmarks/.github
else
    echo "✓ Benchmark suite already present ($(ls benchmarks/benchmarks | wc -l | tr -d ' ') benchmarks)"
fi

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p logs
mkdir -p results
mkdir -p deployer/static/css
mkdir -p deployer/static/js
mkdir -p deployer/templates

# Copy .env if not exists
if [ ! -f .env ]; then
    echo "⚙️  Creating .env file..."
    cp .env.example .env
    # Add Python 3.14 compatibility flag
    echo "" >> .env
    echo "# Python 3.14 compatibility" >> .env
    echo "PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1" >> .env
fi

echo ""
echo "✅ Setup complete!"
echo ""
echo "🚀 To start the deployer:"
echo "   source venv/bin/activate"
echo "   ./run.sh    (or: python3 -m deployer)"
echo ""
echo "📖 Documentation:"
echo "   - README.md"
echo "   - QUICK_START.md"
echo "   - FRONTEND_GUIDE.md"
echo ""
