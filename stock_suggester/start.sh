#!/usr/bin/env bash
# Start the Stock Suggester backend
# Usage: ./start.sh
# Optional env vars: RH_USERNAME, RH_PASSWORD, ANTHROPIC_API_KEY

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# Install dependencies if needed
if ! python3 -c "import fastapi" 2>/dev/null; then
    echo "Installing dependencies..."
    pip3 install -r requirements.txt
fi

mkdir -p data

echo "Starting Stock Suggester on http://localhost:8001"
python3 -m uvicorn main:app --host 0.0.0.0 --port 8001 --reload
