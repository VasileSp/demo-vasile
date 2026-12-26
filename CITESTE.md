# Stanta Studio

Proiectarea si simularea stantelor de decupare plana (aplicatie separata, desprinsa din DXF Manager la v4.95).

- Pornire: dublu-click pe `Stanta_Studio.bat` (sau `python stanta_studio.py [piesa.dxf | proiect.stanta]`).
- Manual: `Manual_Stanta_Studio.pdf` (butonul Manual din program).
- Prezentari (PowerPoint): `Prezentare_Stante_FreeCAD.pptx` (instalare, pornire, prima stanta in FreeCAD) si
  `Prezentare_Stanta_Studio.pptx` (aplicatia separata). Se refac cu `python prezentare/make_prezentare_freecad.py` si
  `python prezentare/make_prezentare.py`.
- Tutorial: `Tutorial_DXF_FreeCAD.pdf` - importul desenelor DXF in FreeCAD 1.1 (de la contur la schita si piesa 3D);
  exemplul `manual/exemple/placa_exemplu.dxf`, generat cu `python manual/make_tutorial_dxf.py`.
- Verificare: `python stanta_studio.py --autotest raport.txt` (trebuie sa scrie TOTAL OK);
  workbench-ul in FreeCAD real, invizibil: `python test_wb.py` (`--capturi` reface imaginile din manual / prezentare).
- Biblioteci: `pip install -r requirements.txt`.
- Proiectul FreeCAD (modelul 3D complet + plansele de executie TechDraw, PDF / DXF / STEP): FreeCAD 1.x
  instalat in Program Files (sau calea lui `freecad.exe` in variabila `STANTA_FREECAD`).
- Workbench-ul FreeCAD "Stante" (proiectarea stantei direct din FreeCAD): dublu-click pe
  `Instaleaza_FreeCAD.bat` (sau meniul Fisier din aplicatie), apoi reporniti FreeCAD si alegeti workbench-ul Stante.

- Stante proiectate separat: workbench-ul simuleaza si un document .FCStd care are simularea scrisa in el; formatul
  modelului este in `freecad_wb/Stante/stante_extern.py`, exemplul in `exemplu_extern.py`.

Lucrul merge pe 5 etape (Piesa, Banda, Pasii, Stanta 3D, Desene); poansoanele se muta intre pasi cu mouse-ul.

Ce face: primeste desenul de produs (DXF, baza de desene DXF Manager, tole generate din parametri),
recunoaste operatiile (perforari, crestaturi, decupari interioare, decupare), propune numarul minim de pasi,
construieste stanta (placi, poansoane, coloane, suruburi, stifturi, arcuri, aruncatoare), modelul 3D cu
simularea cursei (piese si deseuri tinute in gura activa, apoi cazute), verificarea sagetii placilor si a flambajului, desenele DXF de executie, fisa de calcul PDF si proiectul complet in FreeCAD. Tole de motoare (stator + rotor) si E / I, crestare cu divizare.
