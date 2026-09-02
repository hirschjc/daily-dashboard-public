#!/bin/bash

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Check if already running
if pgrep -f "electron.*daily-dashboard" > /dev/null; then
    echo "Dashboard is already running"
    exit 0
fi

# Check if node_modules exists
if [ ! -d "node_modules" ]; then
    echo "Installing dependencies..."
    npm install
fi

# Launch the app in the background, detached from terminal
nohup npm start > /dev/null 2>&1 &

# Give it a moment to start
sleep 2

echo "Dashboard launched in background"
