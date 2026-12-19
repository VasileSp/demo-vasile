# Stanta Studio - note pentru dezvoltare

- Aplicatie Qt (PySide6) + 3D (pyvista / pyvistaqt). Creata 19.12.2026 din modulul stanta al DXF Manager
  (scos complet din DXF Manager la v4.95; acolo ramane doar Forta de stantare).
- FARA diacritice in cod, interfata si documente.
- Fisiere: `geom.py` (citire DXF, lanturi exacte, independent de dxf_manager), `stanta_calc.py` (calcul: piesa,
  recunoasterea operatiilor `build_ops`, optimizarea pasilor `optimize_steps`, `proiect`, `constructie`, desene,
  `draw_doc` / `doc_png` = randator DXF rapid propriu, export, fisa PDF, simulare), `tole.py` (stator + rotor,
  E / I), `crestare.py` (crestare cu divizare), `vizual3d.py` (piesele 3D, ciclul de simulare), `gui.py`
  (fereastra), `stanta_studio.py` (versiune, proiect .stanta, baza DXF Manager, `--autotest`).
- Versiunea: `VERSIUNE` / `DATA_VERSIUNE` in stanta_studio.py.
- Dupa modificari: `python -m py_compile *.py`; `python stanta_studio.py --autotest raport.txt` (TOTAL OK);
  manualul: `python manual/make_manual.py` (`--imagini` reface capturile prin manual/imagini.py, invizibil).
  Manualul descrie doar ce functioneaza (fara istoric).
- Jocul: z = k% x s, k din MATERIALE (coloana 4; tabla electrotehnica 10%: s 0,5 -> z 0,05, j 0,025), cerinta
  utilizatorului 19.12.2026 (la 0,5 mm jocul total e cel mult 0,06). Placile active: implicit HD_PRACTIC = 30 mm
  (practica atelierului), auto = cbrt(0,1 F). fisa_calcul.pdf contine si documentatia de executie (o plansa A4
  orizontala cu cartus pentru fiecare desen); planurile placilor au suruburi (A) si stifturi (B), sectiunea le arata.
- Valori de referinta: exemplu -> p 31,2, B 69,5, F 131,44 kN, 2 pasi; tola stator 200/125 Z36 + rotor Z28 ->
  75 operatii, 5 pasi, ~792 kN; tola E -> 3 pasi.
- Nu folosi Frontend-ul ezdxf pentru imagini (o colectie matplotlib pe entitate = minute la stantele mari):
  foloseste `sc.draw_doc` + `sc.draw_doc_texts`.
- Git: ramura `stanta-studio` din repo-ul PUBLIC VasileSp/demo-vasile (publicata 19.12.2026, la cererea
  utilizatorului). Dupa modificari: commit + `git push`. Nu pune in repo date private: fara capturi ale bazei
  de desene (desene.db) sau desene ale firmei.
