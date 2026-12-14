@echo off
rem Simulator 3D Fidia - server local (necesar pentru exemplu si modelul 3D) + browser.
rem Din DXF Manager: tab-ul Postprocesor, butonul Simulator 3D (trimite programul direct).
cd /d "%~dp0"
start "" http://localhost:8615/index.html
python -m http.server 8615 --bind 127.0.0.1
