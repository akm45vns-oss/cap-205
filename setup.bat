@echo off
setlocal
cd /d "%~dp0"

echo ========================================================================
echo   Adaptive Learning System (CAP205) - First-Time Windows Setup
echo ========================================================================
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.11+ from https://www.python.org/downloads/
    echo and check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Creating Python virtual environment in .venv ...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
) else (
    echo [1/4] Virtual environment .venv already exists. Skipping creation.
)

echo [2/4] Installing backend dependencies from backend\requirements.txt ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\pip.exe" install -r backend\requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install Python packages.
    pause
    exit /b 1
)

if not exist ".env" (
    if exist ".env.example" (
        echo [3/4] Creating default .env from .env.example ...
        copy /Y ".env.example" ".env" >nul
    )
) else (
    echo [3/4] .env file already present. Keeping existing settings.
)

echo [4/4] Initializing SQLite database and seeding sample courses (idempotent)...
set "PYTHONPATH=backend"
".venv\Scripts\python.exe" -m app.seed
if errorlevel 1 (
    echo [ERROR] Database initialization/seeding failed.
    pause
    exit /b 1
)

echo.
echo ========================================================================
echo   Setup complete!
echo   Run start.bat to launch the Adaptive Learning System.
echo   Note: No PostgreSQL, Docker, or Node.js installation is required.
echo ========================================================================
pause

