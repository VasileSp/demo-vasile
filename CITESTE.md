# Stanta Studio

Proiectarea si simularea stantelor de decupare plana (aplicatie separata, desprinsa din DXF Manager la v4.95).

- Pornire: dublu-click pe `Stanta_Studio.bat` (sau `python stanta_studio.py [piesa.dxf | proiect.stanta]`).
- Manual: `Manual_Stanta_Studio.pdf` (butonul Manual din program).
- Verificare: `python stanta_studio.py --autotest raport.txt` (trebuie sa scrie TOTAL OK).
- Biblioteci: `pip install -r requirements.txt`.
- Proiectul FreeCAD (modelul 3D complet + plansele de executie TechDraw, PDF / DXF / STEP): FreeCAD 1.x
  instalat in Program Files (sau calea lui `freecad.exe` in variabila `STANTA_FREECAD`).

Ce face: primeste desenul de produs (DXF, baza de desene DXF Manager, tole generate din parametri),
recunoaste operatiile (perforari, crestaturi, decupari interioare, decupare), propune numarul minim de pasi,
construieste stanta (placi, poansoane, coloane, suruburi, stifturi, arcuri, aruncatoare), modelul 3D cu
simularea cursei, desenele DXF de executie, fisa de calcul PDF si proiectul complet in FreeCAD. Tole de motoare (stator + rotor) si E / I, crestare cu divizare.
