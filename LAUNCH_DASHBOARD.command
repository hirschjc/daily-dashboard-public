#!/bin/bash
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Check if already running
if pgrep -f "electron.*daily-dashboard" > /dev/null; then
    echo "Dashboard is already running!"
    sleep 2
    exit 0
fi

# Check if node_modules exists
if [ ! -d "node_modules" ]; then
    echo "Installing dependencies..."
    npm install
fi

# Launch the app in background
echo "Launching dashboard..."
nohup npm start > /dev/null 2>&1 &

sleep 2
echo "Dashboard launched! This window will close in 3 seconds..."
sleep 3
