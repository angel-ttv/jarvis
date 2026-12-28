@echo off
REM Cierra solo la oficina y la vuelve a abrir. KING y Jarvis siguen prendidos.
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
title Reiniciar oficina
".venv\Scripts\python.exe" -m oficina.reiniciar
if errorlevel 1 pause
