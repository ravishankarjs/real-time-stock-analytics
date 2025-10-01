#!/bin/bash

# Real-Time Stock Analytics Pipeline - Startup Script

echo "=========================================="
echo "Starting Real-Time Stock Analytics System"
echo "=========================================="
echo ""

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo -e "${RED}Virtual environment not found. Run ./setup.sh first${NC}"
    exit 1
fi

# Activate virtual environment
source venv/bin/activate

# Check if Redis is running
if ! pgrep -x "redis-server" > /dev/null; then
    echo "Starting Redis server..."
    redis-server --daemonize yes
    sleep 2
fi

# Test Redis connection
redis-cli ping > /dev/null 2>&1
if [ $? -ne 0 ]; then
    echo -e "${RED}Cannot connect to Redis. Please start Redis server.${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Redis is running${NC}"
echo ""

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "Shutting down services..."
    kill $PRODUCER_PID $CONSUMER_PID $DASHBOARD_PID 2>/dev/null
    echo "Services stopped"
    exit 0
}

trap cleanup SIGINT SIGTERM

# Start Producer
echo "Starting Data Producer..."
python -m src.producer > logs/producer.log 2>&1 &
PRODUCER_PID=$!
echo -e "${GREEN}✓ Producer started (PID: $PRODUCER_PID)${NC}"

# Wait a bit for producer to initialize
sleep 3

# Start Consumer
echo "Starting Stream Consumer..."
python -m src.consumer > logs/consumer.log 2>&1 &
CONSUMER_PID=$!
echo -e "${GREEN}✓ Consumer started (PID: $CONSUMER_PID)${NC}"

# Wait a bit for consumer to initialize
sleep 3

# Start Dashboard
echo "Starting Dashboard..."
streamlit run dashboard/app.py --server.headless true > logs/dashboard.log 2>&1 &
DASHBOARD_PID=$!
echo -e "${GREEN}✓ Dashboard started (PID: $DASHBOARD_PID)${NC}"

echo ""
echo "=========================================="
echo -e "${GREEN}All services are running!${NC}"
echo "=========================================="
echo ""
echo "Services:"
echo "  - Producer: PID $PRODUCER_PID (logs/producer.log)"
echo "  - Consumer: PID $CONSUMER_PID (logs/consumer.log)"
echo "  - Dashboard: PID $DASHBOARD_PID (logs/dashboard.log)"
echo ""
echo "Dashboard URL: http://localhost:8501"
echo ""
echo "Press Ctrl+C to stop all services"
echo ""

# Wait for all processes
wait