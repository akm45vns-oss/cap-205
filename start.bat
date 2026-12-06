@echo off
setlocal
cd /d "%~dp0"

echo ========================================================================
echo   Adaptive Learning System (CAP205) - Local Launcher
echo ========================================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Python virtual environment (.venv) was not found.
    echo Please run setup.bat first to create .venv and install dependencies.
    pause
    exit /b 1
)

if not exist "backend\app\main.py" (
    echo [ERROR] backend\app\main.py not found in %cd%.
    echo Please run start.bat from the project root folder.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -c "import fastapi, uvicorn, sqlalchemy, joblib, sklearn" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Required Python packages are missing in .venv.
    echo Please run setup.bat to install dependencies from backend\requirements.txt.
    pause
    exit /b 1
)

if not exist "ml\artifacts\oulad_risk_model.joblib" (
    echo [WARNING] ml\artifacts\oulad_risk_model.joblib not found.
    echo The web app will still run, but OULAD ML risk predictions will show an unavailable notice.
    echo.
)

if not exist "adaptive_learning.db" (
    echo [INFO] adaptive_learning.db not found. Seeding initial demo database...
    set "PYTHONPATH=backend"
    ".venv\Scripts\python.exe" -m app.seed
    echo.
)

set "PYTHONPATH=backend"

echo Starting FastAPI + SQLite server...
echo   - Application URL : http://127.0.0.1:8000/
echo   - Swagger API Docs: http://127.0.0.1:8000/docs
echo.
echo Press Ctrl+C in this window to stop the server.
echo.

start "" cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:8000/"
".venv\Scripts\uvicorn.exe" app.main:app --host 127.0.0.1 --port 8000

if errorlevel 1 (
    echo.
    echo [ERROR] Server exited unexpectedly. Check the message above.
    pause
    exit /b 1
)
