@echo off
rem Instaleaza workbench-ul "Stante" in FreeCAD: bibliotecile Python + fisierele din folderul Mod al utilizatorului
setlocal
title Instalare Stante in FreeCAD
cd /d "%~dp0"
echo.
echo   STANTE pentru FreeCAD - instalare
echo   ---------------------------------
echo.
set "PY="
if defined STANTE_PYTHON set "PY="%STANTE_PYTHON%""
if not defined PY (
  py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
)
if not defined PY (
  python -c "import sys" >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo   LIPSESTE PYTHON.
  echo   Instalati-l de la https://www.python.org/downloads/ si bifati "Add python.exe to PATH",
  echo   apoi porniti din nou acest fisier.
  goto sfarsit
)
echo   1 / 2  Bibliotecile de calcul (prima data se descarca de pe internet, cateva minute) ...
%PY% -m pip install --disable-pip-version-check -q -r requirements_freecad.txt
if errorlevel 1 (
  echo.
  echo   NU A REUSIT descarcarea bibliotecilor. Verificati internetul si porniti din nou acest fisier.
  goto sfarsit
)
echo   2 / 2  Workbench-ul Stante ...
%PY% instaleaza_workbench.py
if errorlevel 1 (
  echo.
  echo   NU A REUSIT. Inchideti FreeCAD si porniti din nou acest fisier.
  goto sfarsit
)
echo.
echo   GATA. Porniti FreeCAD si alegeti "Stante" din lista de workbench-uri.
:sfarsit
echo.
if not defined STANTE_FARA_PAUZA pause
