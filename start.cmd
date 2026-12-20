@echo off
setlocal
cd /d "%~dp0"
if "%PORT%"=="" set PORT=4173
start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Milliseconds 900; Start-Process 'http://127.0.0.1:%PORT%/'"
py -3 serve.py %PORT% 2>nul || python serve.py %PORT%
endlocal
