@echo off
chcp 65001 >nul
title Jarvis
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist "venv\Scripts\python.exe" (
  echo Primero corre "1 INSTALAR JARVIS.bat"
  pause
  exit /b 1
)
"venv\Scripts\python.exe" abrir.py
echo.
echo Jarvis se apago.
pause
