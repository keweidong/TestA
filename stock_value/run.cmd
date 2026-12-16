@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%PY%" (
    "%PY%" -B -X utf8 "%~dp0daily.py" %*
) else (
    where py.exe >nul 2>&1
    if errorlevel 1 (
        python.exe -B -X utf8 "%~dp0daily.py" %*
    ) else (
        py.exe -3 -B -X utf8 "%~dp0daily.py" %*
    )
)
exit /b %errorlevel%
