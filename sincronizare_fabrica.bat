@echo off
rem Dublu-click o singura data pe calculatorul din fabrica: activeaza sincronizarea automata cu GitHub.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0sincronizare_fabrica.ps1"
pause
