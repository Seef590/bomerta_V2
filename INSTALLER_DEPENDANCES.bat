@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>&1
if errorlevel 1 (
  echo Python 3.10 ou plus recent est requis.
  pause
  exit /b 1
)
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 (
  echo Python 3.10 ou plus recent est requis. Version detectee:
  python --version
  pause
  exit /b 1
)

echo Cette operation cree ou met a jour l'environnement local venv.
echo Les paquets declares dans requirements.lock.txt seront telecharges.
choice /C ON /M "Continuer"
if errorlevel 2 exit /b 2

if not exist "venv\Scripts\python.exe" (
  python -m venv venv
  if errorlevel 1 goto :error
)

venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto :error
venv\Scripts\python.exe -m pip install -r requirements.lock.txt
if errorlevel 1 goto :error

echo.
echo Installation terminee. Diagnostic local:
venv\Scripts\python.exe main.py --health-check
pause
exit /b %ERRORLEVEL%

:error
echo.
echo ECHEC. Verifiez la connexion, l'espace disque et les permissions.
pause
exit /b 1
