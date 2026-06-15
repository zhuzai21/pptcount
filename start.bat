@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ========================================
echo   PPT Countdown Tool
echo ========================================
echo.

rem ==========================================
rem 1. Detect Python or pre-built executable
rem ==========================================
set "USE_BUILT=false"
set "PYTHON_CMD="

if exist "dist\pptcount-server.exe" (
    set "USE_BUILT=true"
    echo [Info] Found standalone exe, no Python needed.
    echo.
) else (
    rem Try to find Python
    for %%p in (py python python3) do (
        where %%p >nul 2>&1
        if !errorlevel! equ 0 if "!PYTHON_CMD!"=="" set "PYTHON_CMD=%%p"
    )
    if "!PYTHON_CMD!"=="" (
        echo [Error] Python not found and dist\pptcount-server.exe missing.
        echo.
        echo   Please install Python 3 from https://python.org
        echo   Or run: python build.py to create standalone exe.
        echo.
        pause
        exit /b 1
    )
    echo [OK] Python found: !PYTHON_CMD!
    echo.
)

rem ==========================================
rem 2. Kill old process on port 3456
rem ==========================================
echo [Setup] Freeing port 3456...
set "FOUND_PID="
for /f "tokens=5" %%a in ('netstat -ano ^| findstr /R ":3456[ ]" ^| findstr "LISTENING" 2^>nul') do (
    set "FOUND_PID=%%a"
)
if defined FOUND_PID (
    echo   Killing old process !FOUND_PID! ...
    taskkill /f /pid !FOUND_PID! >nul 2>&1
    timeout /t 2 /nobreak >nul
)

rem ==========================================
rem 3. Start backend server
rem ==========================================
echo [Start] Launching backend server...

if "!USE_BUILT!"=="true" (
    start /B "" "%~dp0dist\pptcount-server.exe"
) else (
    start /B "" "!PYTHON_CMD!" "%~dp0server.py"
)

echo [Wait] Waiting for server to be ready...
set "SERVER_OK=false"
for /L %%i in (1,1,5) do (
    timeout /t 2 /nobreak >nul

    if "!USE_BUILT!"=="true" (
        powershell -NoProfile -Command "try {$r=Invoke-WebRequest -Uri 'http://localhost:3456/api/state' -TimeoutSec 3; exit 0} catch {exit 1}" >nul 2>&1
    ) else (
        "!PYTHON_CMD!" -c "import urllib.request; urllib.request.urlopen('http://localhost:3456/api/state', timeout=3)" >nul 2>&1
    )

    if !errorlevel! equ 0 (
        set "SERVER_OK=true"
        goto :server_ready
    )
    echo   Retry %%i/5 ...
)
:server_ready

if "!SERVER_OK!"=="false" (
    echo [Error] Backend server failed to start.
    echo   Please check if port 3456 is available.
    echo.
    pause
    exit /b 1
)

echo [OK] Backend server is running on port 3456.
echo.

rem ==========================================
rem 4. Get local IP (PowerShell, always available)
rem ==========================================
set "LOCAL_IP=127.0.0.1"
for /f "delims=" %%a in ('powershell -NoProfile -Command "(Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.IPAddress -ne '127.0.0.1'}).IPAddress | Select-Object -First 1" 2^>nul') do set "LOCAL_IP=%%a"
if "!LOCAL_IP!"=="" set "LOCAL_IP=127.0.0.1"

echo [Info] Local IP: !LOCAL_IP!
echo.

rem ==========================================
rem 5. Open browser control panel
rem ==========================================
echo [Open] Opening control panel in browser...
start http://localhost:3456/control

rem ==========================================
rem 6. Launch countdown overlay window
rem ==========================================
if "!USE_BUILT!"=="true" (
    if exist "%~dp0dist\pptcount-overlay.exe" (
        echo [Start] Launching countdown overlay...
        start "" "%~dp0dist\pptcount-overlay.exe"
    ) else (
        echo [Skip] pptcount-overlay.exe not found.
    )
) else (
    if exist "%~dp0countdown_overlay_win.py" (
        echo [Start] Launching countdown overlay...
        start "" "!PYTHON_CMD!" "%~dp0countdown_overlay_win.py"
    ) else (
        echo [Skip] countdown_overlay_win.py not found.
    )
)

echo.
echo ========================================
echo   Countdown Tool is Ready!
echo ========================================
echo.
if "!USE_BUILT!"=="true" echo   Mode:     Standalone exe (no Python required)
if "!USE_BUILT!"=="false"  echo   Mode:     Python source
echo   Control:  http://localhost:3456/control
echo   Remote:   http://!LOCAL_IP!:3456/control
echo.
echo ========================================
echo   Press any key to stop all services...
echo ========================================
pause >nul

echo.
echo Stopping services...

for /f "tokens=5" %%a in ('netstat -ano ^| findstr /R ":3456[ ]" ^| findstr "LISTENING" 2^>nul') do (
    taskkill /f /pid %%a >nul 2>&1
)

echo Services stopped.
echo.
pause
