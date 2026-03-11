@echo off
title Python Music Bot (High Fidelity)
color 0B

echo ============================================
echo   High Fidelity Discord Music Bot
echo   (Native Python Edition)
echo ============================================
echo.

:: ---- Check Python ----
echo [1/3] Checking Python installation...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    color 0C
    echo [ERROR] Python not found. Please install Python 3.10+ from python.org
    pause
    exit /b 1
)
echo [OK] Python found.

:: ---- Check FFmpeg ----
echo.
echo [2/3] Checking FFmpeg installation...
ffmpeg -version >nul 2>&1
if %errorlevel% neq 0 (
    color 0C
    echo [ERROR] FFmpeg not found!
    echo Follow the output to install it...
    echo You can install it via winget:
    echo    winget install ffmpeg
    pause
    exit /b 1
)
echo [OK] FFmpeg found.

:: ---- Create and Use Python venv ----
echo.
echo [3/3] Setting up Python Environment...
if not exist ".venv" (
    echo [INFO] Creating Python virtual environment, this may take a minute...
    python -m venv .venv
)

echo [INFO] Activating virtual environment...
if exist ".venv\Scripts\activate.bat" (
    call .venv\Scripts\activate.bat
) else (
    echo [ERROR] Virtual environment corrupted. Please delete .venv folder.
    pause
    exit /b 1
)

echo [INFO] Installing / Checking dependencies...
pip install -r requirements.txt --quiet
if %errorlevel% neq 0 (
    color 0C
    echo [ERROR] Failed to install Python dependencies.
    pause
    exit /b 1
)
echo [OK] Dependencies installed.

echo.
echo ============================================
echo  Starting High Fidelity Discord Bot...
echo ============================================
echo.
python main.py

pause
