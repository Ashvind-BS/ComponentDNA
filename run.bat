@echo off
setlocal
cd /d "%~dp0"

echo ========================================
echo          COMPONENTDNA STARTUP
echo ========================================

if not exist ".venv\Scripts\python.exe" (
    echo Creating a clean Python environment...
    where py >nul 2>nul
    if not errorlevel 1 (
        py -3 -m venv .venv
    ) else (
        python -m venv .venv
    )
    if errorlevel 1 (
        echo ERROR: Python 3.10 or newer is required. Install Python and try again.
        pause
        exit /b 1
    )
)

.venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo ERROR: Could not install the required Python package.
    pause
    exit /b 1
)

echo.
echo Starting ComponentDNA. Keep this window open while using the website.
echo Press Ctrl+C here to stop the backend.
echo.
.venv\Scripts\python.exe -m backend.app
pause
