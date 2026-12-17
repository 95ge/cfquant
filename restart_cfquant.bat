@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"

rem Hidden automation callers can explicitly skip the final display delay.
for %%A in (%*) do if /i "%%~A"=="--no-pause" set "CFQUANT_RESTART_NO_PAUSE=1"
rem Obtain administrator privileges before stopping the existing service.
set "CFQUANT_ADMIN_LAUNCH_MODE=background"
if /i "%~1"=="--foreground" set "CFQUANT_ADMIN_LAUNCH_MODE=foreground"
if /i "%~1"=="--debug" set "CFQUANT_ADMIN_LAUNCH_MODE=debug"
powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%~dp0cfquant\launcher\cfquant_admin.ps1" -ScriptPath "%~f0" -LaunchMode "%CFQUANT_ADMIN_LAUNCH_MODE%"
if not errorlevel 0 (
    call :pause_on_error
    endlocal
    exit /b 1
)
if errorlevel 201 (
    endlocal
    exit /b 1
)
if errorlevel 200 (
    endlocal
    exit /b 0
)
if errorlevel 1 (
    call :pause_on_error
    endlocal
    exit /b 1
)
set "CFQUANT_ADMIN_LAUNCH_MODE="
echo [STEP] Restart operation started. Please wait...

set "LOG_DIR=%~dp0log"
if defined CFQUANT_LOG_DIR set "LOG_DIR=%CFQUANT_LOG_DIR%"
set "STARTUP_LOG_DIR=%LOG_DIR%\startup"
set "START_LOG=%STARTUP_LOG_DIR%\cfquant_startup.log"
if not exist "%STARTUP_LOG_DIR%" mkdir "%STARTUP_LOG_DIR%" >nul 2>nul
call :log "restart_cfquant.bat invoked"

set "WEB_PORT=8765"
set "CFQUANT_RESTART_ROOT=%~dp0"
for /f "usebackq delims=" %%P in (`powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "$p=8765; $root=$env:CFQUANT_RESTART_ROOT; $files=@((Join-Path $root 'runtime\config\cfquant_web_config.json'), (Join-Path $root 'cfquant_web_config.json')); foreach ($f in $files) { if (Test-Path -LiteralPath $f) { try { $c=Get-Content -Raw -LiteralPath $f | ConvertFrom-Json; if ($c.web_port) { $p=[int]$c.web_port } elseif ($c.web_server -and $c.web_server.port) { $p=[int]$c.web_server.port }; break } catch {} } }; Write-Output $p"`) do set "WEB_PORT=%%P"
set "CFQUANT_RESTART_ROOT="
if not defined WEB_PORT set "WEB_PORT=8765"
if defined CFQUANT_WEB_PORT set "WEB_PORT=%CFQUANT_WEB_PORT%"
if defined CFQUANT_START_WEB_PORT set "WEB_PORT=%CFQUANT_START_WEB_PORT%"

echo Restarting cfquant center A and its application worker...
set "CFQUANT_STOP_NO_PAUSE=1"
call "%~dp0stop_cfquant.bat"
set "STOP_CODE=0"
if errorlevel 1 set "STOP_CODE=1"
if not "%STOP_CODE%"=="0" (
    echo cfquant stop returned %STOP_CODE%. Restart aborted because old services may still be running.
    call :log "restart aborted because stop failed code=%STOP_CODE%"
    call :pause_on_error
    endlocal
    exit /b 1
)

set "CFQUANT_RESTART_WAIT_SECONDS=20"
call :wait_for_port_release %WEB_PORT% %CFQUANT_RESTART_WAIT_SECONDS%
set "WAIT_CODE=0"
if errorlevel 1 set "WAIT_CODE=1"
set "CFQUANT_RESTART_WAIT_SECONDS="

if not "%WAIT_CODE%"=="0" (
    echo Web port %WEB_PORT% is still listening. Restart aborted to avoid duplicate services.
    call :log "restart aborted because port still listening port=%WEB_PORT%"
    call :pause_on_error
    endlocal
    exit /b 1
)

powershell -NoProfile -NonInteractive -Command "Start-Sleep -Seconds 1"
set "CFQUANT_RESTART_PREV_START_NO_PAUSE=%CFQUANT_START_NO_PAUSE%"
set "CFQUANT_START_NO_PAUSE=1"
call "%~dp0start_cfquant.bat" %*
set "START_CODE=0"
if errorlevel 1 set "START_CODE=1"
if defined CFQUANT_RESTART_PREV_START_NO_PAUSE (
    set "CFQUANT_START_NO_PAUSE=%CFQUANT_RESTART_PREV_START_NO_PAUSE%"
) else (
    set "CFQUANT_START_NO_PAUSE="
)
set "CFQUANT_RESTART_PREV_START_NO_PAUSE="
if "%START_CODE%"=="0" (
    echo cfquant restart completed.
    call :log "restart completed port=%WEB_PORT%"
    call :pause_on_success
) else (
    echo cfquant restart failed with code %START_CODE%.
    call :log "restart failed code=%START_CODE%"
    call :pause_on_error
)
endlocal & exit /b %START_CODE%

:wait_for_port_release
set "CFQUANT_RESTART_PORT=%~1"
set "CFQUANT_RESTART_WAIT=%~2"
powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "$port=[int]$env:CFQUANT_RESTART_PORT; $wait=[int]$env:CFQUANT_RESTART_WAIT; $deadline=(Get-Date).AddSeconds($wait); while ((Get-Date) -lt $deadline) { try { $client=[Net.Sockets.TcpClient]::new(); $iar=$client.BeginConnect('127.0.0.1',$port,$null,$null); if ($iar.AsyncWaitHandle.WaitOne(500,$false)) { $client.EndConnect($iar); $client.Close() } else { $client.Close(); exit 0 } } catch { exit 0 }; Start-Sleep -Milliseconds 500 }; exit 1"
set "WAIT_RESULT=0"
if errorlevel 1 set "WAIT_RESULT=1"
set "CFQUANT_RESTART_PORT="
set "CFQUANT_RESTART_WAIT="
exit /b %WAIT_RESULT%

:pause_on_error
if "%CFQUANT_RESTART_NO_PAUSE%"=="1" exit /b 0
if "%CFQUANT_START_NO_PAUSE%"=="1" exit /b 0
echo.
echo Restart failed. Closing in 5 seconds...
powershell -NoProfile -NonInteractive -Command "Start-Sleep -Seconds 5"
exit /b 0

:pause_on_success
if "%CFQUANT_RESTART_NO_PAUSE%"=="1" exit /b 0
if "%CFQUANT_START_NO_PAUSE%"=="1" exit /b 0
echo Restart completed. Closing in 5 seconds...
powershell -NoProfile -NonInteractive -Command "Start-Sleep -Seconds 5"
exit /b 0

:log
set "CFQUANT_LOG_TS="
for /f "usebackq delims=" %%T in (`powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "Get-Date -Format 'yyyy-MM-ddTHH:mm:ss'"`) do set "CFQUANT_LOG_TS=%%T"
if not defined CFQUANT_LOG_TS set "CFQUANT_LOG_TS=%time%"
>>"%START_LOG%" echo [%CFQUANT_LOG_TS%] %~1
set "CFQUANT_LOG_TS="
exit /b 0
