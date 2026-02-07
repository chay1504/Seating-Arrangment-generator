@echo off
cd /d "%~dp0"

echo ===================================================
echo      ExamSeating.AI - Startup Script
echo ===================================================

:: Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo Python is not installed or not in PATH.
    echo Please install Python 3.8+ and try again.
    pause
    exit /b
)

echo.
echo [1/3] Checking dependencies...
pip install fastapi uvicorn sqlalchemy pydantic passlib[bcrypt] python-jose python-multipart openpyxl reportlab >nul 2>&1
if %errorlevel% neq 0 (
    echo Error installing dependencies.
    pause
    exit /b
)
echo Dependencies are ready.

echo.
echo [2/3] Opening Landing Page in default browser...
timeout /t 2 /nobreak >nul
start "" "frontend\landing.html"

echo.
echo [3/3] Starting backend server...
echo.
echo ===================================================
echo   Backend API running at: http://127.0.0.1:8000
echo   Landing page opened in your browser
echo   Press Ctrl+C to stop the server
echo ===================================================
echo.
python -m uvicorn backend.main:app --reload

pause
