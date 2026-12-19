@echo off
setlocal
title PPT Manager
cd /d "%~dp0"

echo ================================================
echo   PPT Collaboration Manager
echo   Local address: http://127.0.0.1:9000
echo   Close this window to stop the server.
echo ================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [Error] Python 3.10 through 3.12 was not found on PATH.
    echo Install Python from https://www.python.org/downloads/
    pause
    exit /b 1
)

python -c "import sys; sys.exit(0 if (3, 10) <= sys.version_info[:2] <= (3, 12) else 1)" >nul 2>nul
if errorlevel 1 (
    echo [Error] Use Python 3.10, 3.11, or 3.12 to install backend dependencies.
    pause
    exit /b 1
)

if not exist "backend\.venv\Scripts\python.exe" (
    echo [First run] Creating an isolated Python environment...
    python -m venv "backend\.venv"
    if errorlevel 1 goto :setup_failed
)
set "BACKEND_PYTHON=%~dp0backend\.venv\Scripts\python.exe"

echo Checking Python dependencies...
"%BACKEND_PYTHON%" -m pip install --disable-pip-version-check -r "backend\requirements.txt"
if errorlevel 1 goto :setup_failed

where node >nul 2>nul
if errorlevel 1 (
    echo [Error] Node.js 20.19+ or 22.12+ was not found on PATH.
    echo Install the current LTS version from https://nodejs.org/
    pause
    exit /b 1
)

node -e "const [major, minor] = process.versions.node.split('.').map(Number); process.exit(major > 22 || (major === 22 && minor >= 12) || (major === 20 && minor >= 19) ? 0 : 1)" >nul 2>nul
if errorlevel 1 (
    echo [Error] Install Node.js 20.19+ or 22.12+ to build the frontend.
    pause
    exit /b 1
)

if not exist "frontend\node_modules\vite\bin\vite.js" goto :npm_install
fc /b "frontend\package-lock.json" "frontend\node_modules\.installed-lock.json" >nul 2>nul
if errorlevel 1 goto :npm_install
goto :build

:npm_install
    echo [First run] Installing frontend dependencies...
    call npm.cmd ci --prefix "%~dp0frontend"
    if errorlevel 1 goto :setup_failed
    copy /y "frontend\package-lock.json" "frontend\node_modules\.installed-lock.json" >nul

:build
echo Building the frontend...
call npm.cmd run build --prefix "%~dp0frontend"
if errorlevel 1 goto :setup_failed

echo.
echo Starting the server on http://127.0.0.1:9000
cd /d "%~dp0backend"
"%BACKEND_PYTHON%" -m uvicorn app.main:app --host 127.0.0.1 --port 9000
if errorlevel 1 goto :server_failed
goto :end

:server_failed
echo.
echo [Error] The server stopped because it encountered an error.
pause
exit /b 1

:setup_failed
echo.
echo [Error] Setup did not complete. Check the error above and try again.
pause
exit /b 1

:end
endlocal
