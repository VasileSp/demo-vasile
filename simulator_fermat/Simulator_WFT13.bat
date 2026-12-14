@echo off
rem Simulator 3D Fermat WFT 13 - porneste un server local (necesar pentru modelul masinii) si deschide browserul
cd /d "%~dp0"
start "" http://localhost:8613/index.html
python -m http.server 8613 --bind 127.0.0.1
