@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "LABPY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%LABPY%" set "LABPY=python"
"%LABPY%" -B -m v2.serve --open
if errorlevel 1 pause
