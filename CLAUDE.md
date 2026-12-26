# Stanta Studio - note pentru dezvoltare

- Aplicatie Qt (PySide6) + 3D (pyvista / pyvistaqt). Creata 19.12.2026 din modulul stanta al DXF Manager
  (scos complet din DXF Manager la v4.95; acolo ramane doar Forta de stantare).
- FARA diacritice in cod, interfata si documente.
- Fisiere: `geom.py` (citire DXF, lanturi exacte, independent de dxf_manager), `stanta_calc.py` (calcul: piesa,
  recunoasterea operatiilor `build_ops`, optimizarea pasilor `optimize_steps`, `proiect`, `constructie`, desene,
  `draw_doc` / `doc_png` = randator DXF rapid propriu, export, fisa PDF, simulare), `freecad_proiect.py` +
  `fc_stanta.py` (proiectul FreeCAD), `tole.py` (stator + rotor, E / I), `crestare.py` (crestare cu divizare), `vizual3d.py` (piesele 3D, ciclul de simulare), `gui.py`
  (fereastra), `stanta_studio.py` (versiune, proiect .stanta, baza DXF Manager, `--autotest`).
- Versiunea: `VERSIUNE` / `DATA_VERSIUNE` in stanta_studio.py.
- Dupa modificari: `python -m py_compile *.py`; `python stanta_studio.py --autotest raport.txt` (TOTAL OK);
  manualul: `python manual/make_manual.py` (`--imagini` reface capturile prin manual/imagini.py, invizibil).
  Manualul descrie doar ce functioneaza (fara istoric).
- Jocul: z = k% x s, k din MATERIALE (coloana 4; tabla electrotehnica 10%: s 0,5 -> z 0,05, j 0,025), cerinta
  utilizatorului 19.12.2026 (la 0,5 mm jocul total e cel mult 0,06). Placile active: implicit HD_PRACTIC = 30 mm
  (practica atelierului), auto = cbrt(0,1 F). fisa_calcul.pdf contine si documentatia de executie (o plansa A4
  orizontala cu cartus pentru fiecare desen); planurile placilor au suruburi (A) si stifturi (B), sectiunea le arata.
- Proiectul FreeCAD (v1.2, 19.12.2026, cerinta: "desenele in FreeCAD, proiect complet cu aruncatoare"):
  `freecad_proiect.py` (in aplicatie: `build_model` -> JSON cu piesele ca extrudari de contururi exacte + gauri,
  elementele de asamblare `con["hw"]`, lista de componenta; `generate` porneste `freecadcmd.exe fc_stanta.py`
  (consola, fara fereastra), citeste starea din `_freecad_stare.txt`, aplica culorile cu `fc_culori.py` (GUI
  minimizat, se inchide singur) si uneste plansele SVG intr-un PDF cu PyMuPDF) si `fc_stanta.py` (ruleaza IN
  FreeCAD 1.1: Part + TechDraw, sablon ISO5457 minimal cu etichete in romana, un strat SVG pe toata pagina pentru
  texte / tabele / literele gaurilor; `page_svg` compune plansa din geometria TechDraw: `getVisibleEdges` /
  `getHiddenEdges` sunt la scara hartiei, centrate, cu Y IN JOS; hasura din `Shape.slice` in coordonatele
  modelului; cotele si linia A-A desenate de noi). De ce nu GUI: FreeCAD GUI calculeaza vederile TechDraw de
  7-30 ori mai incet (stanta de tole: ore), iar exportPageAsPdf exista numai in GUI. Sectiunea de ansamblu: felii
  de 2 mm din piesele taiate, cu vederea de baza pe o plansa ajutatoare (cu baza = vederea de sus a ansamblului
  intreg, sectiunea nu se termina). Contururile din poligoane (crestaturi, banda) se refac din linii + arce
  (`_fit_arcs`), altfel mii de fete minuscule. Python 3.11 (fara `\` in expresiile f-string);
  `optimalBoundingBox` pentru gabarite exacte. Aruncatoare cu arc in poansoane: `punch_ejectors` (EJ_OUT, EJ_POCKET).
  `--autotest raport.txt --freecad` ruleaza si FreeCAD real (~35 s; stanta de tole ~5 min).
- Prinderea si executia (v1.3, 20.12.2026, cerinta: "placile au prea putine elemente de prindere, nu exista desene
  de executie pentru poansoane si placile active, placa activa dintr-o bucata e imposibil de facut"):
  suruburi pe tot conturul (`ring_targets`, pas `SCREW_PITCH` dupa M, `place_ring(maxd=)` ramane langa tinta);
  marginea de langa canalul benzii incape randul de suruburi; placa taietoare > `LSEG` (300, `prm["lseg"]`) ->
  segmente `pt1..ptN` (`seg_cuts`: imbinari x = c prin material plin, perete `SEG_WALL`), fiecare cu 2 suruburi
  de jos + 2 stifturi oarbe proprii; `bkey(pl)` = cheia de baza ('pt'). Contururi cotate: `fp.contour_types`
  (tipuri identice prin translatie + rotatie, tabel de elemente fata de centrul de greutate O, pozitii X; Y;
  unghi); poansoanele grupate pe tip de contur (36 crestaturi = un reper); `fc_stanta.sheet_contours` =
  planse numai SVG (rapide), dupa fiecare placa din `CONTUR_PL` si plansele comune POANSOANE - CONTUR.
- Workbench-ul FreeCAD "Stante" (v1.4, 20.12.2026, cerinta: "program de proiectare complet cu meniuri" in
  FreeCAD, fara sa modificam sursele FreeCAD): `freecad_wb/Stante` (InitGui.py - in corpul clasei nu se vad
  functiile modulului, totul pe loc; `stante_wb.py` = comenzile, panoul `StantaPanel`, `Bridge` = QProcess catre
  `wb_calc.py` cu Python-ul sistemului, fara PYTHONHOME/PYTHONPATH ale FreeCAD; FreeCAD nu are ezdxf). Modelul 3D
  se face in GUI cu `fc_stanta.build_3d(doc, parent)` (fc_stanta e importabil: ruleaza main numai cu
  STANTA_JSON; `load_model`); plansele prin `fp.generate(..., colors=False)` pe consola. Parametrii stau in
  grupul "Stanta" (StantaParametri / StantaRezumat JSON). Instalare: `instaleaza_workbench.py` (copiaza in
  %APPDATA%/FreeCAD/v1-x/Mod/Stante + stante_cfg.json cu studio + python). Panoul lateral al FreeCAD poate fi in
  modul overlay (latimea nu se poate impune): formularul are etichetele deasupra campurilor. Test real: FreeCAD
  cu un script care activeaza workbench-ul si apasa Construieste 3D (exemplu ~6 s, tole ~40 s).
- Stante proiectate separat (v2.3, 26.12.2026, cerinta: "model pentru simulare in workbenchul de la freecad" pentru o
  stanta combinata facuta cu scripturi proprii): `stante_extern.py` = `construieste(model.json, doc)` (piese cu ops ca la
  `fc.build_part`, verifica volumul si validitatea), `Sim` (tot ce se misca vine din tabele unghi -> valoare, deci starea
  depinde numai de (cursa, unghi)) si `ExternPanel`. Documentul are `StantaSimulare` (JSON) pe grupul Stanta;
  `wb.show_panel` / `auto_panel` deschid atunci panoul acesta in locul celui pe etape. Sectiunea = SoClipPlane + fetele
  taiate calculate cu `Shape.slice`. Taierile deschise spre margine se dau pe straturi (booleanul OCC greseste volumul).
  Test: `test_wb.py extern` cu `exemplu_extern.py`. Modelele clientilor raman in afara repo-ului (e public).
- Tutorial_DXF_FreeCAD.pdf (20.12.2026): `manual/make_tutorial_dxf.py`, capturi reale FreeCAD 1.1 `manual/img/dxf_*.png`
  cu `manual/exemple/placa_exemplu.dxf` (generic); denumirile meniurilor verificate in FreeCAD 1.1.
- Valori de referinta: exemplu -> p 31,2, B 69,5, F 131,44 kN, 2 pasi; tola stator 200/125 Z36 + rotor Z28 ->
  75 operatii, 5 pasi, ~792 kN; tola E -> 3 pasi.
- Nu folosi Frontend-ul ezdxf pentru imagini (o colectie matplotlib pe entitate = minute la stantele mari):
  foloseste `sc.draw_doc` + `sc.draw_doc_texts`.
- Git: ramura `stanta-studio` din repo-ul PUBLIC VasileSp/demo-vasile (publicata 19.12.2026, la cererea
  utilizatorului). Dupa modificari: commit + `git push`. Nu pune in repo date private: fara capturi ale bazei
  de desene (desene.db) sau desene ale firmei.
