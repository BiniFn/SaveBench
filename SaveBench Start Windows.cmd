@echo off
setlocal
py -3 "%~dp0savebench_portable.py" start windows
if errorlevel 1 pause
