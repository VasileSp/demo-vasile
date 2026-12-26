@echo off
cd /d "%~dp0"
git pull --rebase --autostash
if errorlevel 1 goto gata
git push
git status --short --branch
:gata
pause
