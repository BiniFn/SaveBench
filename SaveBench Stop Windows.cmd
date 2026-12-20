@echo off
setlocal
py -3 "%~dp0savebench_portable.py" stop
if errorlevel 1 pause
