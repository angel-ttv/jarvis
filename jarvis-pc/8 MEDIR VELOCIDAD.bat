@echo off
chcp 65001 >nul
title Medir velocidad de Jarvis
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist "venv\Scripts\python.exe" (
  echo Primero corre "1 INSTALAR JARVIS.bat"
  pause
  exit /b 1
)
"venv\Scripts\python.exe" entrenar\medir.py
pause
