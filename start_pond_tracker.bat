@echo off
setlocal
cd /d "%~dp0"

REM Ensure uv installed via Astral's installer is on PATH
if exist "%USERPROFILE%\.local\bin\uv.exe" (
    set "PATH=%USERPROFILE%\.local\bin;%PATH%"
)

where uv >nul 2>nul
if errorlevel 1 (
    echo [Koi Pond Tracker] 'uv' was not found on this PC.
    echo.
    echo Install uv once in PowerShell with:
    echo   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    echo.
    echo Then double-click start_pond_tracker.bat again.
    pause
    exit /b 1
)

if not exist ".venv" (
    echo [Koi Pond Tracker] First run on this PC — syncing Python environment with uv...
    uv sync
    if errorlevel 1 (
        echo.
        echo Failed to sync environment. Check your internet connection and try again.
        pause
        exit /b 1
    )
)

echo.
echo ============================================================
echo   Koi Pond Tracker is starting...
echo   Local URL:  http://localhost:8080
echo   Close this window or press Ctrl+C to stop the server.
echo ============================================================
echo.

uv run python -m app.main
if errorlevel 1 (
    echo.
    echo Server exited with an error.
    pause
)
