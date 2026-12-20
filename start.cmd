@echo off
setlocal
cd /d "%~dp0"
if "%PORT%"=="" set PORT=4173
py -3 app-fenetre.py %PORT% 2>nul || python app-fenetre.py %PORT%
endlocal
