@echo off
title EduVerify 2.0 - Flask Server
color 0A

echo ============================================================
echo   EduVerify 2.0 - Python Flask + Blockchain Server
echo ============================================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not found in PATH!
    echo Please install Python 3.10+ from python.org and add it to PATH.
    pause
    exit /b
)

echo [*] Starting EduVerify 2.0 server on http://localhost:5000 ...
echo [*] Press Ctrl+C anytime to stop the server.
echo.

REM Start browser after 2 seconds
start "" http://localhost:5000

REM Run the Flask Application
python app.py

pause
