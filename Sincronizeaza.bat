@echo off
cd /d "%~dp0"
git config core.hooksPath .githooks
git pull --rebase --autostash
if errorlevel 1 goto gata
git push
git status --short --branch
:gata
pause
