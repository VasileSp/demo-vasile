# modelare3d - note pentru dezvoltare

Program de modelare 3D special pentru partea TEHNOLOGICA, cerut de utilizator pe 26.12.2026. Se lucreaza in multe
sesiuni, pe doua calculatoare (acasa si la fabrica).

## La fiecare sesiune
1. `git pull` la inceput. Se citesc acest fisier si `JURNAL.md` (cerintele utilizatorului, deciziile, unde s-a ramas).
2. Dupa fiecare schimbare terminata si verificata: nota in `JURNAL.md`, commit si `git push`, fara sa mai intrebi
   (sincronizarea cu fabrica este ceruta de utilizator).
3. Verificarea (obligatoriu `TOTAL OK` la amandoua; se pot rula deodata):
   `python modelare3d.py --autotest r1.txt --calcul` (~6 s) si `python modelare3d.py --autotest r2.txt --fereastra`
   (~13 s, fereastra in afara ecranului; `--capturi` scrie imaginile in `capturi/` langa raport - de privit la orice
   schimbare de aspect).
4. Versiunea: `VERSIUNE` / `DATA_VERSIUNE` in `m3d/__init__.py`.

Git: ramura `modelare3d` din repo-ul PUBLIC VasileSp/demo-vasile. Nu se pun desene, piese sau date ale firmei
(`.gitignore` lasa numai `exemple/`). Celelalte ramuri sunt alte programe: nu se ating.

## Reguli cerute de utilizator
- Programul incepe cu importul unuia sau mai multor DXF. Importul este in planul XY daca nu e specificat alt plan.
- Primul buton dupa Import este Extrude: se alege profilul si se extrudeaza NUMAI acel profil. Desenele din interiorul
  sau din afara lui nu se scad si nu se extrudeaza: raman forme 2D in XY, la Z0, ca la import.
- Daca exista deja corpuri, Extrude cere baza (suprafata sau plan) si intreaba daca noul corp se uneste cu cele atinse.
- Culoarea se alege pe corp.
- Meniul Ansamblu: corpurile se monteaza dupa reguli (centre de cerc, muchii...); piesa pleaca din locul ei din plansa.
- Butoanele in partea de sus a ecranului; in stanga, arborele cu operatiile.
- Interfata si documentele fara diacritice (ca in celelalte programe); numerele cu virgula.
- Doua incercari 3D mai vechi in DXF Manager nu i-au placut: functiile noi se fac dupa cerintele lui, pe rand,
  nu din proprie initiativa.

## Structura
- `modelare3d.py` - pornire, erorile neprevazute in `erori.log`.
- `m3d/dxf.py` - DXF -> elemente exacte in mm (L, A, C, S). $INSUNITS lipsa = mm. Straturile AXE, COTE, CONSTRUCTIE...
  si liniile CENTER / HIDDEN se vad, dar nu intra in profile (`aux`). Textele, cotele, hasurile nu se importa.
- `m3d/profile.py` - capete unite la 0,01 mm, dubluri eliminate, regiunile grafului plan -> `Profil` (independent,
  fara goluri). Un profil este identificat prin indicii elementelor (`cheie`), deci NU schimba ordinea elementelor
  la citire. Liniile care se taie fara capat comun nu se despart.
- `m3d/solid.py` - OpenCASCADE prin OCP 8 (`OCP.collections` in loc de TColgp): `Plan`, extrudare, triangulare, STEP.
  Integrarea volumului greseste ~0,3% la curbele rationale (elipse), corpul e corect: volumul afisat vine din arie.
- `m3d/document.py` - lista de operatii (parametrica), anuleaza / refa, fisierul `.m3d` (JSON, contine desenele).
  `evalueaza(pana)` = corpurile dupa operatii; un corp are id-ul primei lui extrudari si `membri`. Suprafetele se tin
  minte parametric (`baza`: extrudarea + "start" / "sfarsit" / linia din profil), nu prin fetele OpenCASCADE, care se
  schimba la fiecare unire. Orice operatie noua care face suprafete trebuie sa le dea in `fete_op`.
  `stare(pana, proba)` da si `st`: unde a dus montajul fiecare extrudare (`T`); operatiile de dupa montaj lucreaza pe
  pozitia noua. Orice loc care foloseste geometria unei extrudari trece prin `_geo(oid, st)`.
- `m3d/montaj.py` - regulile si rezolvarea lor (Gauss-Newton pe miscarea rigida, 24 de pozitii de pornire);
  `m3d/ansamblu.py` - comanda din fereastra. O regula noua: `FELURI`, `ELEMENTE`, `PERECHI`, `variante`, `_ecuatii`.
- `m3d/vedere.py` - VTK / pyvistaqt: stratul de sus arata desenele prin corpuri; alegerea profilului cu mouse-ul.
- `m3d/fereastra.py`, `panouri.py`, `iconite.py` - fereastra. `m3d/autotest.py`, `exemple.py` - verificarea.

O operatie noua: tipul ei in `document.py` (calcul + fisier), panoul in `panouri.py`, butonul in `fereastra.py`,
teste in `autotest.py`.
