@echo off
cd /d "%~dp0"
set "MENU_PY=C:\Users\rozti\Documents\Codex\fx3-open-gate-test-main\windows\.venv\Scripts\python.exe"
if not exist "%MENU_PY%" set "MENU_PY=%~dp0..\..\work\firmware-venv\Scripts\python.exe"
if not exist "%MENU_PY%" (
  echo Python environment missing. Stop and report this message.
  pause
  exit /b 1
)
"%MENU_PY%" -I -B "%~dp0run_guarded_og_test.py" install --go
set "MENU_EXIT=%ERRORLEVEL%"
echo.
if not "%MENU_EXIT%"=="0" echo STOP: preserve logs; do not repeat automatically.
pause
exit /b %MENU_EXIT%

