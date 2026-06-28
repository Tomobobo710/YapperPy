@echo off
REM YapperPy startup script for Windows

REM Check if venv exists, create if not
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
)

REM Activate venv
call venv\Scripts\activate.bat

REM Run the app
python main.py

REM Clean up any lingering llama-server processes
taskkill /F /IM llama-server.exe /T >nul 2>&1
