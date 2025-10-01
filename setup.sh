#!/bin/bash

echo "=========================================="
echo "Real-Time Stock Analytics Pipeline Setup"
echo "=========================================="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check Python version
echo "Checking Python version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}')
required_version="3.9"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" = "$required_version" ]; then 
    echo -e "${GREEN}✓ Python $python_version found${NC}"
else
    echo -e "${RED}✗ Python 3.9+ required. Found: $python_version${NC}"
    exit 1
fi

# Check if Redis is installed
echo ""
echo "Checking Redis..."
if command -v redis-server &> /dev/null; then
    redis_version=$(redis-server --version | awk '{print $3}')
    echo -e "${GREEN}✓ Redis $redis_version found${NC}"
else
    echo -e "${YELLOW}⚠ Redis not found. Installing...${NC}"
    
    # Detect OS and install Redis
    if [[ "$OSTYPE" == "linux-gnu"* ]]; then
        sudo apt-get update
        sudo apt-get install -y redis-server
    elif [[ "$OSTYPE" == "darwin"* ]]; then
        brew install redis
    else
        echo -e "${RED}✗ Please install Redis manually${NC}"
        exit 1
    fi
fi

# Create virtual environment
echo ""
echo "Creating virtual environment..."
if [ -d "venv" ]; then
    echo -e "${YELLOW}Virtual environment already exists${NC}"
else
    python3 -m venv venv
    echo -e "${GREEN}✓ Virtual environment created${NC}"
fi

# Activate virtual environment
echo ""
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo ""
echo "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo ""
echo "Installing Python dependencies..."
pip install -r requirements.txt

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ Dependencies installed successfully${NC}"
else
    echo -e "${RED}✗ Failed to install dependencies${NC}"
    exit 1
fi

# Create necessary directories
echo ""
echo "Creating project directories..."
mkdir -p data
mkdir -p logs
mkdir -p docs/screenshots
mkdir -p src
mkdir -p dashboard
mkdir -p tests
echo -e "${GREEN}✓ Directories created${NC}"

# Copy environment file
echo ""
if [ ! -f ".env" ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo -e "${GREEN}✓ .env file created${NC}"
    echo -e "${YELLOW}⚠ Please edit .env file with your configuration${NC}"
else
    echo -e "${YELLOW}.env file already exists${NC}"
fi

# Start Redis server
echo ""
echo "Starting Redis server..."
if pgrep -x "redis-server" > /dev/null; then
    echo -e "${YELLOW}Redis server already running${NC}"
else
    redis-server --daemonize yes
    sleep 2
    if pgrep -x "redis-server" > /dev/null; then
        echo -e "${GREEN}✓ Redis server started${NC}"
    else
        echo -e "${RED}✗ Failed to start Redis server${NC}"
        exit 1
    fi
fi

# Test Redis connection
echo ""
echo "Testing Redis connection..."
redis-cli ping > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ Redis connection successful${NC}"
else
    echo -e "${RED}✗ Cannot connect to Redis${NC}"
    exit 1
fi

# Create __init__.py files
echo ""
echo "Setting up Python package structure..."
touch src/__init__.py
touch tests/__init__.py
echo -e "${GREEN}✓ Package structure created${NC}"

echo ""
echo "=========================================="
echo -e "${GREEN}Setup completed successfully!${NC}"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Activate virtual environment: source venv/bin/activate"
echo "2. Edit .env file if needed"
echo "3. Run producer: python -m src.producer"
echo "4. Run consumer (in another terminal): python -m src.consumer"
echo "5. Run dashboard (in another terminal): streamlit run dashboard/app.py"
echo ""
echo "For more information, see README.md"