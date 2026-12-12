#!/bin/bash
set -e

echo "🚀 ARGUS Deployer Setup"
echo ""

# Check Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker not installed. Please install Docker."
    exit 1
fi

echo "✅ Docker found"

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 not installed. Please install Python 3.11+."
    exit 1
fi

echo "✅ Python3 found"

# Create virtual environment
echo ""
echo "📦 Creating virtual environment..."
python3 -m venv venv
source venv/bin/activate

# Install dependencies
echo "📥 Installing dependencies..."
pip install -r requirements.txt

# Setup environment file
if [ ! -f .env ]; then
    echo ""
    echo "📝 Creating .env file..."
    cp .env.example .env
    echo "⚠️  Edit .env with your configuration"
fi

# Initialize benchmarks submodule
echo ""
echo "📚 Initializing benchmarks submodule..."
git submodule update --init --recursive

# Create directories
echo ""
echo "📂 Creating directories..."
mkdir -p results logs

echo ""
echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "  1. Edit .env if needed"
echo "  2. source venv/bin/activate"
echo "  3. python3 deployer/app.py"
echo ""
