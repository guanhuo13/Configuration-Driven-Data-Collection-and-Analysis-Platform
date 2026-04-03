@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1"
set "EXITCODE=%ERRORLEVEL%"
if not "%EXITCODE%"=="0" (
  echo.
  echo Start script finished with errors. Press any key to close.
  pause >nul
)
endlocal & exit /b %EXITCODE%
