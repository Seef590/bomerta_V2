@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
  echo Environnement virtuel absent. Lancez INSTALLER_DEPENDANCES.bat.
  pause
  exit /b 1
)

venv\Scripts\python.exe main.py
set EXIT_CODE=%ERRORLEVEL%
if not "%EXIT_CODE%"=="0" echo L'application s'est arretee avec le code %EXIT_CODE%.
pause
exit /b %EXIT_CODE%
