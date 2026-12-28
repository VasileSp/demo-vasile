@echo off
cd /d "%~dp0"
if not exist biblioteci\index.sqlite call Instaleaza.bat /tacut
if not exist biblioteci\index.sqlite (
  pause
  exit /b 1
)
if exist .venv\Scripts\pythonw.exe (
  start "" .venv\Scripts\pythonw.exe simulator_circuite.py %*
) else (
  start "" pythonw simulator_circuite.py %*
)
