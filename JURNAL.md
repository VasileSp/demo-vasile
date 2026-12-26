# modelare3d - jurnal

Cele mai noi sus. La fiecare sesiune: ce a cerut utilizatorul, ce s-a facut, ce s-a hotarat, unde s-a ramas.

## 26.12.2026 - v0.1 (inceputul)

**Cerinta:** program de modelare 3D special pentru partea tehnologica, numit modelare3d; importul unuia sau mai
multor DXF, in XY daca nu e specificat alt plan; primul buton Extrude, care extrudeaza numai profilul ales, restul
desenelor raman 2D la Z0; butoanele sus, arborele cu operatii in stanga; totul notat si sincronizat cu fabrica.

**Facut:**
- Import DXF (mai multe deodata, si prin tragere in fereastra); sageata de langa buton = import in XZ sau YZ. Planul,
  cota lui si mutarea desenului se pot schimba si dupa import.
- Extrude: alegere cu clic pe linie sau in interior, distanta, directia (Z+, Z-, simetric), previzualizare.
- Arbore: bifa vizibil, dublu-clic modifica, redenumire, stergere. Anuleaza / Refa. Fisiere .m3d, export STEP.
- Vederi: Sus, Fata, Dreapta, Izometric, Incadreaza.

**Hotarat (de confirmat de utilizator la folosire):**
- Fiecare Extrude face un corp separat; corpurile inca nu se unesc si nu se scad intre ele.
- Desenele se vad sters si prin corpuri, ca profilele din interior sa poata fi alese.
- Tehnologie: Python + PySide6 + VTK + OpenCASCADE (corpuri exacte, nu plase de triunghiuri).

**Verificat:** autotest; toate profilele din 15 desene reale au dat corpuri valide, cu volumul = aria x inaltimea.

**Unde s-a ramas:** utilizatorul incearca v0.1; urmatoarele operatii le spune el.
