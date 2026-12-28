@echo off
cd /d "%~dp0"
echo Pregatesc Simulatorul de circuite (o singura data, circa 90 MB biblioteci + pachetele Python)...
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv 2>nul || python -m venv .venv
)
if not exist .venv\Scripts\python.exe (
  echo Lipseste Python 3.10 sau mai nou. Instaleaza-l de la python.org, apoi porneste din nou.
  pause
  exit /b 1
)
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r cerinte.txt || goto rau
.venv\Scripts\python instaleaza.py || goto rau
echo.
echo Gata. Porneste programul cu Simulator_Circuite.bat
if not "%1"=="/tacut" pause
exit /b 0
:rau
echo.
echo Instalarea nu s-a terminat. Verifica internetul si porneste din nou.
if not "%1"=="/tacut" pause
exit /b 1
