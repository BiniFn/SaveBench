@echo off
setlocal
cd /d "%~dp0SaveBench-core" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" engine\main.py --open
if errorlevel 1 goto failed
exit /b 0
:failed
echo SaveBench could not start. Check the message above.
pause
exit /b 1
