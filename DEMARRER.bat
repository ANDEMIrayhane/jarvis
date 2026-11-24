@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Jarvis

if not exist ".venv\Scripts\python.exe" (
  echo.
  echo Jarvis n'est pas encore installe.
  echo Double-clique d'abord sur INSTALLER.bat.
  pause
  exit /b 1
)

if exist ".\.venv\Scripts\pythonw.exe" (
  start "" ".\.venv\Scripts\pythonw.exe" -m jarvis.desktop
) else (
  start "" ".\.venv\Scripts\python.exe" -m jarvis.desktop
)
exit /b 0
