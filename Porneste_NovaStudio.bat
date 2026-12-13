@echo off
rem Porneste NOVA Studio (mediu Arduino cu simulare electrica)
cd /d "%~dp0"
start "" pythonw nova_studio.py %*
