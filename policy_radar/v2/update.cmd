@echo off
setlocal
set "PYTHONUTF8=1"
set "RADAR_PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%RADAR_PY%" set "RADAR_PY=python.exe"
"%RADAR_PY%" -B "%~dp0..\radar.py"
set "RESULT=%ERRORLEVEL%"
if exist "%~dp0index.html" start "" "%~dp0index.html"
if not "%RESULT%"=="0" (
  echo Check the timestamp and data status before reading predictions.
  pause
)
exit /b %RESULT%
