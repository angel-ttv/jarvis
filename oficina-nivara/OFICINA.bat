@echo off
REM Abre la oficina: ves a tu equipo y el encargado levanta al que se cae.
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
title Oficina Nivara - no cerrar
".venv\Scripts\python.exe" -m oficina.encargado %*
if errorlevel 1 pause
