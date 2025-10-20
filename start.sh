#!/bin/bash

# AI Knowledge Assistant Startup Script
echo "🚀 Starting AI Knowledge Assistant..."

# Check if Python 3 is available
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is required but not installed"
    exit 1
fi

# Check if Node.js is available
if ! command -v node &> /dev/null; then
    echo "❌ Node.js is required but not installed"
    exit 1
fi

# Check if npm is available
if ! command -v npm &> /dev/null; then
    echo "❌ npm is required but not installed"
    exit 1
fi

echo "✅ Prerequisites check passed"

# Install dependencies if needed
if [ ! -d "apps/api/venv" ]; then
    echo "📦 Installing Python dependencies..."
    cd apps/api
    pip3 install -r requirements-minimal.txt
    cd ../..
fi

if [ ! -d "apps/web/node_modules" ]; then
    echo "📦 Installing Node.js dependencies..."
    cd apps/web
    npm install
    cd ../..
fi

echo "✅ Dependencies installed"

# Start the API server
echo "🔧 Starting API server..."
cd apps/api
python3 main-demo.py &
API_PID=$!
cd ../..

# Wait a moment for API to start
sleep 3

# Start the web application
echo "🌐 Starting web application..."
cd apps/web
npm run dev &
WEB_PID=$!
cd ../..

echo ""
echo "🎉 AI Knowledge Assistant is running!"
echo ""
echo "📱 Web UI: http://localhost:3000"
echo "🔌 API: http://localhost:8080"
echo "❤️  Health Check: http://localhost:8080/health"
echo ""
echo "Press Ctrl+C to stop all services"

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "🛑 Stopping services..."
    kill $API_PID 2>/dev/null
    kill $WEB_PID 2>/dev/null
    pkill -f "python3 main-demo.py" 2>/dev/null
    pkill -f "next dev" 2>/dev/null
    echo "✅ Services stopped"
    exit 0
}

# Set up signal handlers
trap cleanup SIGINT SIGTERM

# Wait for processes
wait
