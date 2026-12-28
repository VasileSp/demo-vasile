@echo off
cd /d "%~dp0"
git config core.hooksPath .githooks
python -m pip install -r requirements.txt
pause
