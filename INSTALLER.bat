@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Installation de Jarvis

echo.
echo ============================================
echo   INSTALLATION DE JARVIS - assistant local
echo ============================================
echo.

where py >nul 2>nul
if errorlevel 1 goto NOPY

py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
if errorlevel 1 goto PYVERSION

where npm >nul 2>nul
if errorlevel 1 goto NONODE

if not exist ".venv\Scripts\python.exe" (
  echo [1/4] Creation de l'environnement Python...
  py -3 -m venv .venv
  if errorlevel 1 goto ERROR
) else (
  echo [1/4] Environnement Python deja present.
)

echo [2/4] Installation des composants Python...
".\.venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto ERROR
".\.venv\Scripts\python.exe" -m pip install -e ".[desktop,monitor,secrets,dev]"
if errorlevel 1 goto ERROR

echo [3/4] Preparation de l'interface...
cd ui
call npm ci --no-audit --no-fund
if errorlevel 1 (
  echo npm ci a echoue. Nouvel essai avec npm install...
  call npm install --no-audit --no-fund
)
if errorlevel 1 goto ERROR
call npm run build
if errorlevel 1 goto ERROR
cd ..

echo [4/4] Verification rapide...
".\.venv\Scripts\python.exe" -m pytest -q
if errorlevel 1 goto TESTS_FAILED

echo.
echo Installation terminee. Lancement de Jarvis...
call "%~dp0DEMARRER.bat"
exit /b 0

:NOPY
echo.
echo Python n'est pas installe ou n'est pas dans le PATH.
echo 1. Telecharge Python 3.11 ou plus recent :
echo    https://www.python.org/downloads/
echo 2. Pendant l'installation, coche "Add Python to PATH".
echo 3. Relance INSTALLER.bat.
start "" "https://www.python.org/downloads/"
pause
exit /b 1

:PYVERSION
echo.
echo Python 3.11 ou plus recent est necessaire.
echo Telecharge la derniere version puis relance INSTALLER.bat.
start "" "https://www.python.org/downloads/"
pause
exit /b 1

:NONODE
echo.
echo Node.js n'est pas installe ou n'est pas dans le PATH.
echo 1. Telecharge la version LTS (22 ou plus recente) :
echo    https://nodejs.org/
echo 2. Installe-la avec les options par defaut.
echo 3. Relance INSTALLER.bat.
start "" "https://nodejs.org/"
pause
exit /b 1

:TESTS_FAILED
echo.
echo L'installation est faite mais les tests ne passent pas.
echo Note le message affiche ci-dessus et demande de l'aide.
pause
exit /b 1

:ERROR
echo.
echo Une etape a echoue. Relance INSTALLER.bat une fois.
echo Si le probleme revient, note le dernier message affiche.
pause
exit /b 1
