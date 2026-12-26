# modelare3d - jurnal

Cele mai noi sus. La fiecare sesiune: ce a cerut utilizatorul, ce s-a facut, ce s-a hotarat, unde s-a ramas.

## 26.12.2026 - v0.2 (baza extrudarii, unirea, culori)

**Cerinta:** "Butonul functioneaza bine" (Extrude). De adaugat: daca exista deja corpuri, sa ceara suprafata sau planul
de baza fata de care se face extrudarea si sa se precizeze daca noul corp se uneste cu cele cu care e in contact.
Apoi: alegerea culorii corpurilor.

**Facut:**
- Baza: clic pe o suprafata plana a unui corp, sau din lista: planul desenului / plan la o cota scrisa. Fara corpuri
  vizibile baza este planul desenului, fara intrebare. Dupa clic, directia porneste din corp in afara.
- Baza pe o suprafata este legata de ea: daca se modifica extrudarea de dedesubt, corpul de deasupra se muta odata.
- Daca noul corp atinge altele, panoul le numeste si intreaba: "Se uneste cu ele" (implicit) sau "Ramane corp separat".
- Culoare: butonul de sus sau clic dreapta in arbore; zece culori sau alta la alegere. Un corp unit are o singura culoare.
- La modificarea unei operatii se vad numai corpurile dinaintea ei.

**Hotarat:** contact = suprafata comuna sau suprapunere; numai o muchie sau un punct comun nu uneste. Suprafata de baza
trebuie sa fie plana si paralela cu planul desenului. Desenele raman la Z0. Culorile nu se scriu in STEP.

**Verificat:** autotest; pe 11 desene reale, profilele din interior asezate pe suprafata si unite dau un singur corp valid.

**Unde s-a ramas:** utilizatorul incearca v0.2. Inca nu exista scaderea unui corp din altul (gauri, buzunare).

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
- Desenele se vad sters si prin corpuri, ca profilele din interior sa poata fi alese.
- Tehnologie: Python + PySide6 + VTK + OpenCASCADE (corpuri exacte, nu plase de triunghiuri).

**Verificat:** autotest; toate profilele din 15 desene reale au dat corpuri valide, cu volumul = aria x inaltimea.

**Unde s-a ramas:** utilizatorul incearca v0.1; urmatoarele operatii le spune el.
