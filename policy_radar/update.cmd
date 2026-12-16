@echo off
setlocal
set "PYTHONUTF8=1"
set "RADAR_PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%RADAR_PY%" set "RADAR_PY=python.exe"
"%RADAR_PY%" -B "%~dp0radar.py" %*
set "RESULT=%ERRORLEVEL%"
if not "%~1"=="" exit /b %RESULT%
if exist "%~dp0index.html" start "" "%~dp0index.html"
if not "%RESULT%"=="0" (
  echo Check the status and the timestamp of the report.
  pause
)
exit /b %RESULT%
