@echo off
setlocal
rem PLAYMIND - abre la interfaz en el navegador. Cierra esta ventana para salir.
cd /d "%~dp0prototype"
where py.exe >nul 2>nul
if errorlevel 1 (set "PLAYMIND_PYTHON=python") else (set "PLAYMIND_PYTHON=py -3")
%PLAYMIND_PYTHON% ui.py --sync
pause
