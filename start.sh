#!/bin/bash
# YapperPy startup script for Linux/Mac

# Check if venv exists, create if not
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate venv
source venv/bin/activate

# Run the app
python main.py
