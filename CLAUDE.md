# DXF Manager - reguli si stare (citit automat de Claude Code)

Program pentru desene DXF: vizualizare, mini-CAD (desenare, modificare, cotare parametrica), baza de desene
SQLite, PDF, nota de comanda, tabel gauri + Excel CNC, export profil pentru masina, pocket cu insule.
Utilizatorul scrie in romana. Proiectul se dezvolta pe doua calculatoare (acasa + fabrica) prin GitHub:
depozitul `https://github.com/VasileSp/demo-vasile.git`, **ramura `dxf-manager`** (celelalte ramuri
din depozit nu tin de acest proiect - nu le atinge).

## Reguli obligatorii
- **Sincronizare automata intre calculatoare (cerinta utilizatorului)** - program SI desene:
  - la INCEPUTUL fiecarei sesiuni: `python sincronizare.py` (pull + impacarea desenelor + push);
  - dupa FIECARE modificare terminata si verificata: `git add -A`, `git commit -m "..."`, apoi
    `python sincronizare.py` (impaca desenele si face push) - fara sa mai ceri voie;
  - daca pull/push esueaza (fara retea / conflict) sau apare un CONFLICT de desene, spune-i imediat.
  - Desenele (`desene.db`, `desene/`) sunt in git. Acasa copia de lucru a utilizatorului este
    `~/Desktop/DXF_Manager` (programul + desenele lui); `sincronizare.py` copiaza programul acolo si impaca
    desenele in ambele sensuri (cu starea in `.sincronizare_stare.json`). La fabrica se lucreaza direct in clona.
- **Fara diacritice** nicaieri: interfata, mesaje, manual, comentarii noi.
- **Manualul PDF se actualizeaza la FIECARE schimbare a programului**:
  - textul in `manual/make_manual.py` (sectiunea potrivita), `VERSIUNE` crescuta, `DATA` la zi, rand nou in `ISTORIC`;
  - ISTORIC NU mai intra in PDF (cerinta utilizatorului): `make_manual.py` scrie `manual/Istoric_modificari.txt`
    (si il copiaza pe Desktop; `python make_manual.py --istoric` = doar istoricul, fara ecran);
  - daca s-a schimbat comportamentul: exemplu / verificare in `manual/imagini.py` (conduce programul real,
    verifica numeric si face capturile in `manual/img/`);
  - rulare: `cd manual` apoi `python make_manual.py --imagini` -> toate verificarile trebuie sa fie corecte;
    PDF-ul se copiaza si in `~/Desktop/DXF_Manager/` daca folderul exista.
- **Lista procedurilor (PDF) se actualizeaza la FIECARE schimbare** (cerinta 06.12.2026):
  `cd manual` apoi `python make_proceduri.py` -> `manual/Proceduri_DXF_Manager.pdf` (+ copie pe Desktop). Procedurile
  si parametrii se citesc automat din `dxf_manager.py`; descrierea = docstring, altfel `DESC` din
  `manual/proceduri_text.py`; explicatiile parametrilor = `SPECIAL` / `GENERIC` din acelasi fisier. Scriptul afiseaza
  ce lipseste ("Fara descriere" / "Parametri fara explicatie") -> completeaza in `proceduri_text.py` pana nu mai
  afiseaza nimic (sau scrie docstring-uri la procedurile noi).
- **Prezentarea PowerPoint se actualizeaza la FIECARE schimbare** (cerinta 06.12.2026), dupa manual:
  `python prezentare/make_prezentare.py` -> `prezentare/Prezentare_DXF_Manager.pptx` (in git, se sincronizeaza)
  + copie in `~/Desktop/DXF_Manager/`. Citeste singura VERSIUNE / DATA din `manual/make_manual.py`,
  nr. de tutoriale, DXF_CHECKS si linii din `dxf_manager.py` si capturile din `manual/img/`. Pentru o functie noua importanta:
  adauga / modifica slide-ul potrivit in `make_prezentare.py` (animatii cu `prezentare/anim.py`, XML direct;
  tranzitiile noi au rezerva pentru PowerPoint 2007). Nu edita .pptx de mana. Verificare: export PNG prin COM
  PowerPoint (`Presentations.Open(..., WithWindow=False)`, `Slides.Item(i).Export`).
- **Manualul si prezentarea arata doar ce functioneaza** (cerinta 06.12.2026): fara istoric / noutati /
  "ce s-a schimbat" in textul lor. Istoricul ramane doar in `ISTORIC` -> `Istoric_modificari.txt`.
- Programul se extinde, nu se rescrie (un singur fisier `dxf_manager.py`).
- **Stanta a fost SCOASA din DXF Manager la v4.95 (19.12.2026)**: a devenit aplicatia separata **Stanta Studio**
  (`Motor\Stanta_Studio`, Qt + 3D, manualul ei). In DXF Manager nu mai exista stanta.py, butonul Stanta,
  load_stanta, manualul / prezentarea stantei. Ramane DOAR Forta de stantare. Notele "Stanta v1.x" de mai jos
  sunt istorie (codul lor e acum in Stanta_Studio/stanta_calc.py). exemplu_stanta.dxf ramane (verificari_atelier3d).
- Versiunea: `VERSIUNE` / `DATA_VERSIUNE` din dxf_manager.py (fereastra Despre) = `VERSIUNE` / `DATA` din
  manual/make_manual.py - cresteti-le impreuna.
- Dupa modificari: `python -m py_compile dxf_manager.py`; copia de pe Desktop se actualizeaza prin
  `sincronizare.py` (nu mai e nevoie de copiere manuala).
- Bara de instrumente are 4 randuri si trebuie sa incapa in ~1500 px (verifica `manual/img/bara.png`).
- **NU reconstrui varianta portabila fara acordul utilizatorului** (o testeaza; cerinta 01.12.2026).
- Varianta portabila are DOUA variante din acelasi cod: `python portabil/build_portabil.py`
  (= `--doar-dxf` -> Desktop\DXF_Manager_Portabil) si `--complet` (+ simulatorul Fermat ->
  Desktop\DXF_Manager_Portabil_Complet). De la v4.95 niciuna nu mai are stanta.
  Varianta DOAR DXF reconstruita la v4.62 pe 11.12.2026 (DESKTOP-E07CDQ5, la cererea utilizatorului, cu Forta stantare si Ordonare cote): autotest exe TOTAL OK,
  stanta neinclusa; datele vechi din date\ pastrate. Varianta --complet NEconstruita.
  Varianta DOAR DXF reconstruita la v4.74 pe 15.12.2026 (DESKTOP-E07CDQ5, la cererea utilizatorului: fara stanta, fara
  simulatorul Fermat, CU simulator_fidia\ = index.html + exemplu.json/.nc copiate de build_portabil.py; simulator_fermat\
  doar la --complet): autotest exe TOTAL OK ("simulator 3D prezent", stanta neinclusa), simulatorul Fidia verificat in
  browser din folderul portabil; datele din date\ pastrate; zip 177 MB.
- **Varianta portabila (.exe, fara Python) - FACUTA (v4.13), reconstruita la v4.48 pe 07.12.2026 (la fabrica, autotest exe TOTAL OK)**: `python portabil/build_portabil.py` -> PyInstaller
  onedir (`--contents-directory biblioteci`, `--collect-data/-submodules ezdxf`, intermediare in `..\_build_portabil`)
  -> `Desktop\DXF_Manager_Portabil\` (DXF_Manager.exe, biblioteci\, date\desene.db + date\desene\, export\, manual\,
  exemple\, CITESTE.txt) + .zip; datele existente din folderul portabil NU se suprascriu. In program: `FROZEN`,
  `BASE` = folderul exe-ului, `DATA_DIR` = BASE\date (doar la exe). Verificare fara ecran:
  `DXF_Manager.exe --autotest raport.txt` (si `python dxf_manager.py --autotest ...`). Doar dependinte care se pot
  impacheta (vezi `requirements.txt`). La o schimbare importanta: reconstruiti varianta portabila.

## Testare
- Testele GUI se fac simuland evenimente matplotlib (`MouseEvent` pe `app.canvas.callbacks.process`) si
  `app.cmd.set(..); app.on_input()` pentru scrierea clasica (sau campurile `app.di.fields` + `app.di.commit()`);
  `messagebox` si `app.confirm_discard` se inlocuiesc in teste (altfel apare intrebarea pe ecranul utilizatorului).
- Inainte de click-uri simulate: asteapta ca fereastra sa-si fixeze dimensiunea si alege o vedere care
  contine punctele (aspect "equal" schimba limitele Y) - altfel click-urile cad in afara.

## Particularitati tehnice
- ezdxf: `MatplotlibBackend` cu `adjust_figure=False`; stilul EZDXF are dimlfac=100 si dimrnd salvat ->
  se suprascriu (`dim_override`). Cota unghiulara cu `add_angular_dim_3p` (2l alege sectorul gresit).
- Cote impuse: XDATA appid `DXFMGR`, (1000, "IMPUSA").
- Primitive: ("L", p1, p2), ("A", centru, r, a1, a2, full) cu arce CCW in grade.
- Pocket / trocoidal: shapely; traseele pe straturile `POCKET` / `TROCOIDAL` (ignorate ca profile),
  rezerva 0.003 mm fata de pereti; pocket: minim POCKET_MIN_GAP = 0,1 mm intre portiuni (cerinta).

## Stare (actualizati la sfarsitul fiecarei sesiuni)
- v4.33 (05.12.2026): Copiere cu fereastra - mod `wincopy` (in PICK_TOOLS) din ▾ Coincidenta (`set_win_copy`, `coinc_btn` "⬚ Copiere"). `self.wc` = {ents, base, last, n, px, py}: fereastra prin `_jbox` (on_press cand `wc is None`) -> on_release `box_entities` / click = `pick_entity` -> `wincopy_select` (evidentiate in `self.sel`); apoi on_press cu `snap_point` -> `wincopy_click` (baza, `_wc_outline` pentru previzualizare) -> `wincopy_to(T, nrep)` (copii `e.copy()` + `Matrix44.translate`, undo ("replace", [], added); @ = fata de ultima copie). `wincopy_input` (on_input inainte de verificarea DRAW_MODES): T, X;Y, @dX;dY, @dX;dY*N, Enter gol = gata. `cancel_pick`: Esc dupa copii = gata (ramane in mod), altfel renunta. Tutorialele headless: vederea trebuie sa aiba proportia ferestrei (altfel aspectul egal muta limitele si click-urile cad in afara axelor).
- v4.34 (05.12.2026): Postprocesor Fidia - Frezare contur / pocket (`MillDialog`, `app.open_mill`, `app.mill_dialog`, buton in PostTab). Geometria dupa `fidia_program`: `mill_offset(segs, side, d, obstacles)` (traseul CENTRULUI, fara G41/G42; ext = CW, int = CCW, materialul in dreapta frezei = concordant cu M03; colt convex = arc R=d in jurul varfului, colt concav = intersectie; validare shapely: poligon valid + distanta >= d - MILL_TOL), `mill_start` (mijlocul celei mai lungi linii), `mill_leads` (sfert de cerc CCW pe partea libera), `mill_levels`, `mill_cut_data` (MILL_VC), `exact_contours`, `pocket_climb` (inele din `pocket_paths` orientate cu `orient(p,1.0)`, DFS cu legaturi dus-intors, elice polylabel, simplify 0.001), `mill_plan(kind, [(segs, 'outer'/'island')], D, stock, step, lead)`, `nc_path` / `nc_points` / `fidia_mill_blocks`. Op frezare: cheia `kind` in MILL_KIND (fara `pts`/`cycle`: folositi `op.get`), plus o (originea), ra, zs, vs, depth, S, F, FA, ramp, stock_r, plan. `s["ij_incr"]` din caseta "I J incrementale" (SWCNC1 IC). G00 scris in fiecare bloc rapid; G00 coboara doar pana la R deasupra nivelului deja golit. Atentie: in heredoc-urile Bash `\n` devine `\n` - pentru texte cu \n folositi Edit.
- v4.35 (05.12.2026): Frezare contur exterior - punct de pornire (`start_pt`, `path_start_at` imparte elementul cel mai apropiat), semifabricat (`blank_kind` none/rect/cont, `get_blank` -> poligon shapely) si max 4 zone de restrictie (`self.zones`, in coordonatele desenului). `mill_plan(..., start, blank, zones)`: ext fara semifabricat = o singura trecere (adaosul ignorat); cu semifabricat -> `mill_ext_stock`: inele la d = r + adaos + k*pas (de la margine spre piesa) pana cand piesa.buffer(d + r) acopera semifabricatul, exacte prin `mill_offset` sau din `part.buffer` (`ext_rings`, orient -1 = exterior CW, goluri CCW = concordant); zonele extinse cu r. G-code `_mill_ext_stock_blocks`: `split_by_rects` (linii + arce taiate de marginile dreptunghiurilor) -> in zona G00 Z zr, apoi G00 X Y + G00 Z (nivel anterior + R) + G01 Z FA; legaturile la adancime doar daca segmentul e la >= r de piesa si nu taie zone. op["zr"] (Z retragere, z0+R < zr <= zs). In heredoc-urile Bash `\` devine `\`: folositi r-stringuri sau Write.
- v4.36 (05.12.2026): Contur exterior refacut in `mill_ext` (inlocuieste `mill_ext_stock`; si fara semifabricat): `start` = punctul de INTRARE `plan["S"]` (validat: >= r + adaos de piesa, nu in zona); traseul pe contur incepe in punctul cel mai apropiat de S. Cu semifabricat inelele sunt taiate cu `clip_path(elems, E)` (E = blank.buffer(0.95 r, mitre); `_elem_seg_ts` intersectii linie/arc cu segmente), bucatile in `plan["seq"]` (ordonate de la margine spre piesa, fiecare inel incepe cel mai aproape de pozitia curenta); verificare de acoperire -> avertisment. G-code `_mill_ext_blocks`: pe fiecare nivel `go(S)` = coborare in S; legatura la adancime directa daca e sigura, altfel prin S, altfel ridicare si coborare in S (dupa o zona de restrictie: la iesirea din zona).
- v4.37 (05.12.2026): Retrageri optimizate la contur exterior: `mill_order(pieces, S, part, mat, boxes, r, check, stepover, ways)` ordoneaza greedy bucatile (dict el, k = inel, `loop` = functie(pos) pentru inele intregi / contur care pot incepe oriunde, `last` = conturul final, dupa toata degrosarea); dependente: inelul interior dupa bucatile inelului exterior aflate la <= 2r. Legaturi la adancime: din A sau inapoi pe trecerea facuta (chain_reverse), direct / prin S / prin 1-2 colturi `ways` (dreptunghiul zonei de lucru, in aer); un segment e permis daca e la >= r de piesa, nu taie zone (atingerea marginii e permisa) si nu taie material negolit (buffer 0.9r; pasul lateral <= 1.5 x pas e permis). Retragere = cost MILL_LIFT_COST (100 mm). `split_loop_by_rects` pastreaza intreaga bucata care trece prin inceputul buclei. Plan: `steps` (pe nivel), `fsteps` (finisare dupa niveluri, cand adaos > 0), `lifts`. G-code: `enter` revine in S la adancime (`back_to_S` prin colturile dreptunghiului din jurul piesei) si coboara acolo.
- v4.38 (05.12.2026): Frezare - originea cu mouse-ul: buton `Alege pe desen` -> `MillDialog.pick_origin` (app.pick_origin_cb = set_picked, cu agatare); `draw_origin` marcheaza X0 Y0 pe desen (`_orig_art`, sters la close). Sincronizare automata: `.githooks/post-commit` ruleaza sincronizare.py dupa fiecare commit (core.hooksPath setat de sincronizare.py).
- v4.39 (05.12.2026): Sincronizare la inchiderea programului: `App.on_close` -> `sync_on_exit()` (modul; nu la FROZEN sau cu env DXF_NO_SYNC; `sync_script()` = sincronizare.py langa program sau calea din Sincronizeaza.bat al copiei de lucru) porneste `python.exe sincronizare.py --la-inchidere` in consola noua (CREATE_NEW_CONSOLE); sincronizare.py --la-inchidere: la succes se inchide dupa 3 s, la eroare asteapta Enter. `destroy()` NU sincronizeaza (testele il folosesc).
- v4.40 (05.12.2026): Semifabricat dreptunghiular pe desen: `MillDialog.draw_blank_rect` (fill + contur + 8 manere, `_brect_art`), implicit `default_blank_rect` = gabarit + BLANK_MARGIN 10 mm (`_rect_auto` = urmeaza conturul ales pana la o modificare manuala; `set_blank_vals` cu `_rect_quiet`, `on_bv_change`). Tragere: App.on_press `md.rect_hit(px, py)` (7 px, in ORICE mod) -> `self._rdrag` -> on_motion `rect_drag` (snap_point, altfel rotunjit la 0,1; min 1 mm) -> on_release `rect_drop` (compute). `_rect_cursor`: sizing / sb_h/sb_v_double_arrow.
- v4.41 (05.12.2026): Zonele de restrictie trase cu mouse-ul: `draw_blank_rect` deseneaza si zonele (`zones_shown`, rosu + manere); `rect_hit` -> dict(t = 'blank' / indice zona, hx, hy, move, p0, rc0), zonele au prioritate; interiorul zonei = mutare (pas 0,1, cursor fleur); `rect_drag` actualizeaza `self.zones` + lista. Zonele nu se mai deseneaza in draw_preview.
- v4.42 (05.12.2026): Agatare - `snap_point`: daca agatarea e pornita si |cursor| <= px_tol(12) -> (0, 0, True) cu `_snap_kind = "Orig"` inaintea oricarui punct al desenului (cerinta utilizatorului). "Orig" in SNAP_PRIO/NAME/MARK, CO_PTS si listele de tipuri-punct (`_co_element`, ~12579). Testul Etichete agatare: centrul cercului din 0;0 da acum "Orig".
- v4.43 (05.12.2026): Proprietati la mouse: `collect_geometry` pastreaza `self.hover_arcs` (primitivele "A" reale, si din polilinii) + `self._ha` (numpy cx, cy, r); `hover_arc(x, y, px=8)` verifica si unghiul arcului; `hover_props` -> `self._prop_lbl` (annotate albastru, creat in `_ensure_overlay`) "Cerc/Arc   Centru X = .. Y = ../Ø .. (R ..)" cu zecimalele programului fara zerourile de la coada. Apelat in on_motion in orice mod (fara mod: si in bara de stare).
- v4.44 (05.12.2026): Coincidenta din Punct izolat: in `_co_element`, punct agatat (End/Int/Nod/Cen/Orig) fara element CO_GEO la 14 px -> `_co_contour_at(sx, sy, excl)` (cel mai mic contur inchis care cuprinde punctul) -> ("pt", P, entitate contur); `coinc_piece` extinde apoi ca de obicei la cel mai mare contur (un cadru in jurul piesei se muta si el).
- v4.45 (05.12.2026): Paralel - `_par_group(e, piece)` = lantul `join_group(e, 0.01)` (si deschis) + ce e in infasuratoarea lui convexa (None daca aria ~0, ex. o linie). Faza 1: dupa `coinc_piece`, daca grupul e mai mic decat piesa -> se roteste doar el (centrul = arcul cel mai mare sau centroidul). Faza 2: `_par_ref_co` accepta si latura altui profil din piesa (grup propriu, fara `co["eid"]`); la rotire tot grupul referintei ramane pe loc (`keep`). Cauza: lacrima utilizatorului cu gol in dreptunghi -> latura dreptunghiului refuzata / profilul rupt (tangenta "libera" ramanea pe loc).
- v4.46 (06.12.2026): Proprietati linie la mouse: `collect_geometry` -> `self.hover_lines` / `self._hl` (segmentele "L", si din polilinii); `hover_line(x, y, px=8)` vectorizat; `hover_props` alege cel mai apropiat dintre arc si linie: "Linie   Inceput X Y/Sfarsit X Y/Unghi fata de OX = a°   L = ..". Perpendicular: mod `perp` (in PICK_TOOLS), `paral_btn` + ▾ `paral_menu` / `set_paral_kind(kind)` / `perp_on`; `self.pp` = {e, seg}; `perp_click` (1: LINE prin `pick_entity`, 2: `_par_ref` excl linia), `perp_plan(S, T)` -> (unghi minim, intersectia dreptelor infinite) sau None la paralele, `move_entities([e])` (entitatea se INLOCUIESTE cu o copie - testele trebuie sa reciteasca linia din msp); `on_mode` pastreaza `pre_sel`: o LINIE selectata inainte devine linia de rotit. Panoul din stanga: butoanele `panel_btns` ("db"/"post") pe randul de deasupra desenului, `self.pw`, `toggle_panel` / `show_panel` / `hide_panel` / `panel_current` (pw.forget / pw.insert(0)); `left_nb.select(post_tab)` inlocuit peste tot cu `show_panel("post")`. Butonul "Alezaj+pana" fara pictograma -> randul 1 = 1495 px (PLIN). Manual PDF REGENERAT complet 06.12.2026 (152/152, 55 pagini; capturi noi frezare_dialog.png / frezare_traseu.png).
- Prezentare (06.12.2026): `prezentare/make_prezentare.py` (python-pptx + `anim.py` copiat din Prezentare_Motor_Asincron) -> 19 slide-uri animate: titlu, ce face, fereastra (regiuni numerotate), bara, desenare, modificare, proprietati la mouse, cotare, pozitionare, macro, tehnologie, baza desene, verificare / curatare DXF (din DXF_CHECKS), desene PLD (desenul exemplului facut cu matplotlib in `_lucru`), postprocesor gaurire, frezare, tutoriale (cifre automate), sincronizare, final. Fara slide de istoric. `prezentare/_lucru/` ignorat.
- v4.47 (06.12.2026): Verificare DXF / Curatare DXF (butoane in antetul de deasupra desenului, dreapta; `open_dxf_check(clean)`, `open_dxf_clean`, `self.dxf_dialog`, inchis in `_post_doc_changed`). Sectiunea "# ==== verificare / curatare DXF importat": `DXF_CHECKS` (cheie, titlu, se repara, bifat implicit, de ce, ce face), `dxf_check(doc, gap)` -> {cheie: dict(n, ents, pts, info)}, `dxf_clean(doc, keys, gap)` -> (removed, added, raport) cu `_DxfEdit` (undo ("replace", removed, added)); ordinea: blocks, flat, zero, pvert, dup, overlap, noise, spline, other, gaps. `create_item(doc, P, a)` la nivel de modul (App._create_item il foloseste). Viteza: `_fast_prims` (LWPOLYLINE din `lwpoints.values` reshape(-1,5), cache `_PC`), `_pkey` cu intregi. ATENTIE: `_move_end` exista deja (prelungire) - helper-ul curatarii e `_dxf_move_end`. `DxfCheckDialog` (Treeview, coloana Repara ☑/☐, marcaje rosu + cercuri albastre, Arata pe desen). `demo_bad_dxf` + tutorial. imagini.py: 155/155. Manual regenerat cu --imagini 06.12.2026 (capturi verificare_dxf.png / verificare_dxf_desen.png).
- v4.48 (06.12.2026): Import PLD (Kovoprog / AGIEVision, electroeroziune cu fir; format MFC "KWD Version 4.0x"). Sectiunea "# ==== import PLD": `pld_parse(data)` -> contururi {start, segs: ["L", S, E] / ["A", S, E, C, ccw]} (antet contur `02 [ X>=0x80 09`; clasa de start votata; segment `02 [ T 0A` + punct `02 [ P` + `_PLD_PH` + x, y; arce: forma AR (centru, raza cu semn, flag >180), AC (centru + 01 00 = CCW), AS (centru + unghi), topologic (centru + punct colt Q; sens din tangente, `_pld_guess_dir`), tesitura = LINIE; centru definit in alta parte -> `_pld_global_center`), `pld_aux` (cercuri / arce auxiliare -> strat `PLD_AUX_LAYER` AUXILIAR punctat), `pld_doc(path)` -> (doc R2000, info), `pld_out_name`, `pld_convert_folder(folder, progress)` (os.walk; nume.dxf exista -> nume_pld.dxf, ambele -> sarit; raport dict). `read_dxf` accepta .pld; `load_file` pune `doc_path` = nume.dxf (pld-ul nu se scrie); `save_as` propune numele din `doc_path`. Meniul ▾ Salveaza: "Conversie PLD -> DXF" -> `App.convert_pld_folder(folder=None, ask=True)` (raport `conversie_pld_raport.txt` in folder). `demo_pld` + tutorial; exemplul `exemplu_kovoprog.pld` in radacina. Validat pe 6705 fisiere din E:\electroeroziune (28/32 perechi PLD-DXF identice la 0,0002 mm; ~4% fisiere cu intreruperi). NU s-a folosit / instalat emulatorul HASP (refuzat: ocolire licenta + driver nesemnat). imagini.py: 159/159 (invizibil). Manual PDF fara --imagini (sectiunea noua nu are capturi).
- v4.49 (07.12.2026, la fabrica): Separare profil - mod `brk` (in EDIT_ROW / PICK_TOOLS) din ▾ langa Trim (`trim_btn`, `trim_menu`, `set_trim_kind('trim'|'brk')`, `set_trim_kind_brk` pentru tutorial). `brk_click`: faza 1 `pick_entity` -> `self.brk` = `chain_of` (tot conturul legat, evidentiat in `self.sel`); faza 2: punct agatat pe profil sau click pe profil (`prim_closest`) = un punct; click pe alt element = intersectiile (`inter_prims`; alt profil = lantul lui fara elementele profilului; XLINE/RAY prin `inf_prim`). Geometria: `break_entity(e, pts)` -> (items, nota): cerc = arce (minim 2 puncte), linie/arc/polilinie prin lanturi orientate `prims_to_chains` + `_split_oriented` (bulge pe sensul de mers), taiere si in varfuri; inelul inchis (steagul poliliniei, nu geometria) se deschide in punctele alese (`pieces[0] = pieces.pop() + pieces[0]`); `_oriented_item` -> polilinie DESCHISA. Undo prin `replace_entities`; profilul ramane ales (bucatile noi). `self.brk` resetat in on_mode / cancel_pick. Bara: "↶ Anuleaza" -> doar "↶" (randul 3 = 1460 px cu Trim, 1475 cu Separare). Tutorial nou (43). imagini.py 160/160 (invizibil, scratchpad `run_checks.py`). Proceduri regenerate. Manual PDF si prezentarea refacute acasa la v4.50.
- v4.50 (08.12.2026): Separare profil - punctele de separare se pastreaza: XDATA `SEP_APPID` "DXFMGR_SEP" (1010 = punct) pe fiecare bucata, `sep_points(e)`, `sep_mark(doc, e, pts)` (marcheaza capetele `_raw_ends` aflate in pts; si cand inceputul = sfarsitul, inel deschis intr-un punct). `chain_of(start, cand, nd, stop=False)`: stop=True se opreste in punctele marcate - folosit DOAR in `select_click` (Selectare = doar bucata); celelalte apeluri (Separare, Coincidenta...) iau tot conturul. `brk_click`: elementele neschimbate cu un capat in punctul ales (colt intre 2 linii) sunt copiate + marcate (`touch`, undo ("replace", removed + touch, added) construit manual, nu prin `replace_entities`). Inchidere profil: mod `sepjoin` (EDIT_ROW / PICK_TOOLS, ▾ Trim, `set_trim_kind('sepjoin')` -> "⊂ Inchidere", `set_trim_kind_sepjoin`), `sepjoin_click` -> `sep_join_plan(chain)`: grupuri legate prin puncte marcate, `join_many` -> un lant, `_merge_oriented` contopeste in punctele marcate liniile coliniare / arcele de pe acelasi cerc (sweep 2π -> CERC), cu polilinie in grup -> polilinie (inchisa daca inelul se inchide), altfel linii / arce separate. Tutorial nou (44). LATENTA: elementele care urmaresc mouse-ul (`_overlay_arts`: _marker, _tc_art, _snap_lbl, _preview, _prop_lbl) sunt `animated`; `draw_event` -> `_on_full_draw` pastreaza `self._bg` (copy_from_bbox) si le deseneaza; `on_motion` foloseste `_blit_overlay` (restore_region + draw_artist + blit) in loc de draw_idle -> 32-52 ms -> 12-20 ms pe miscare. `render`: `self.ax._update_patch_limits` inlocuit cu no-op in timpul Frontend (bezier axis_aligned_extrema era ~60% din timp), apoi `update_datalim` din `bbox.extents(fast=True)` -> render 0,67 s -> 0,26 s (PolP1P3.dxf). Elementele animated NU apar in savefig (corect: sunt doar de ecran). imagini.py 166/166 (invizibil). Manual PDF (fara --imagini), proceduri, prezentare refacute.
- v4.51 (08.12.2026): Modul **Stanta** `stanta.py` (stante progresive de decupare plana, max 6 pasi, fara indoire), buton
  "⚒ Stanta" in antetul de deasupra desenului (`App.open_stanta`, `self.stanta_dialog`, `demo_stanta`), pornire si separat
  `python stanta.py piesa.dxf`. Alegerile utilizatorului: materiale = tabel fix `MATERIALE` (tau_f, densitate) + "Alt material"
  (tau_f manual); joc z = 0,01·c·s·sqrt(tau_f) bilateral (j = z/2; decupare: placa = piesa, poanson -j; perforare: poanson =
  gaura, placa +j); pasi automat + mutare manuala; cutit de pas + piloti. Functii: `piece_from_entities` (exact_contours; cel
  mai mare contur = exterior, aria exacta chain_area), `strip_pitch` (linii orizontale prin piesa.buffer(a/2) -> intervale
  interzise, verificat shapely pentru 1-3 pasi, rotunjit in sus la 0,1), `best_angle` (0-175 din 5 in 5, min p·B),
  `auto_steps` (perete minim dmin = max(2s, 3) intre deschiderile din placa), `proiect(piece, prm, steps)` -> dict (ops cu
  cut/die/punch segs, F, cp = centrul muchiilor, placa H = cbrt(0,1F) din PLATE_STD, margine max(1,5H, 20), centrata pe cp),
  `export_all` (banda / placa_taietoare / placa_ghidare / poansoane .dxf + fisa_calcul.pdf; originea placilor = cep),
  `StantaWindow` (Toplevel, `v` dict pentru tutorial, `apply`, `move(d, oid)`: perforarea ajunsa la decupare impinge decuparea).
  Exemplu: `exemplu_stanta.dxf` (= `demo_doc()`): pas 31,2, B 69,5, F 131,44 kN. Autotest: "stanta progresiva".
  verificari_stanta.py 9/9 (si varianta doar DXF), imagini.py 172/172 (inainte de mutarea sectiunii stanta).
- Stanta v1.1 (08.12.2026, manual / prezentare proprii): `prm["posturi"]` (None = auto, 1-6; >1: decuparea pe ultimul
  post, eroare daca nst > N), 1 = stanta COMBINATA (`res["comb"]`: matrita sus, poanson-matrita jos, aruncator; fara cutit /
  piloti; perete minim max(1,5s, 2) in poanson-matrita). `prm["presa"]` = "automata" (banda, Mossini 300/500: piesa ramane in
  matrita, tijele de ejectie lovesc aruncatorul RIGID -> banda transportoare; Fa = ke·F_dec NU se aduna) / "manuala"
  (`res["blank"]`: semifabricat = gabarit + 2b rotunjit la 1 mm, unghiul cu aria minima, 3 stifturi Ø6, aruncator ELASTIC ->
  Fa se aduna la Fpresa). `prm["Fnom"]` -> avertisment. Export comb: banda|semifabricat, matrita, poanson_matrita, aruncator,
  poansoane .dxf. Simulare: `sim_stroke`, `sim_strip`, `draw_sim`, `sim_png`, `SimWindow` (buton Simulare). verificari_stanta.py
  16/16 (invizibil); Manual_Stanta.pdf v1.1, Prezentare_Stanta.pptx 7 slide-uri. Portabilele NEconstruite.
- Stanta v1.2 (08.12.2026): sectiunea "constructia stantei" in stanta.py - `constructie(res)` (apelat la sfarsitul
  `proiect`, rezultat in `res["con"]`, erorile ei devin avertisment): prindere cu BRIDE (fara cep; texte "axa presei");
  `prm` nou: `coloane` ("diag"/"spate"/"4"), `h`, `alfa` (None = `land_auto`/`alfa_auto` dupa s). Degajarea NUMAI in placa
  taietoare (combinata: gaurile poansonului-matrita, con pe Hpm; matrita dreapta); poansoanele DREPTE (cerinta), retinute
  cu surub de sus (polylabel, M <= raza inscrisa, altfel presat + avertisment comasat). Placi: dict(key, file, title, mat,
  H, z (la PMI, z=0 = fata placii de baza inf.), outlines, items (segs, strat, linetype), feats (`_H`: tap/cb/thru/dowel/
  col/bush/pocket/mark), notes, sec). Gauri: `place_ring` (contur interior la e de margine, evita `forb`) si
  `place_region` (cel mai departat punct). Desene: `plate_doc` (litere A1.., tabel pozitii, detaliu degajare),
  `section_doc` (A-A la `_sec_y`, hasuri ANSI31, coloane / suruburi rabatute), `doc_png`. Fereastra: grupul "4. Constructie".
  Export: progresiva 11 fisiere, combinata 12. verificari_stanta.py 19/19; autotest DXF Manager asteapta 11 fisiere.
  Manual_Stanta v1.2 (capitol Constructia stantei, imagini stanta_placa / stanta_sectiune / stanta_sectiune_comb),
  prezentare 8 slide-uri.
- Stanta v1.3 (09.12.2026): OPRIREA BENZII - treapta din rigla de spate (rigle.dxf si canalul din placa de ghidare veche)
  e la X = +p/2 - cx (capatul de IESIRE al cutitului de pas; umarul taiat ramane la -p/2 si avanseaza un pas). Era la -p/2
  si bloca banda (utilizatorul: "cine opreste avansul foii de tabla?"). `stop_text(res)` -> randul "Oprirea benzii" in fisa;
  `draw_plan` deseneaza opritorul. Fara cutit / combinata cu banda: pasul il da alimentatorul presei. verificari 20/20.
- v4.52 (09.12.2026): CASETA DE LANGA CURSOR (introducere dinamica, cerinta: fara linia de comanda din bara, valorile
  elementului langa cursor, captate din mouse sau tastate cu Tab). `DynInput` (`self.di`, Frame pus cu place() peste widgetul
  canvas-ului; stil inchis BG/ACC cyan, camp fixat LOCK_BG/LOCK_FG portocaliu). `di_spec(m, n, xphase)` -> (titlu, tip):
  `DI_FIELDS` xy / la (L, unghi) / wh / r (R, Ø legate) / w (latimea canalului) / s (unghi parcurs la slotarc); "gen" = un
  camp liber cu textvariable `app.cmd` (= `self.cmd_entry`, pentru DI_GENERIC + SEL_TOOLS); None = ascunsa (PICK_TOOLS
  doar cu click). `sync()` reface campurile cand se schimba (mod, len(picks), xphase); `update_live` (campurile nefixate
  din mouse), `apply(x, y)` (punctul ajustat cu valorile fixate: on_motion -> `self._cursor`, si la click in `_on_press`),
  `commit` (Enter: text clasic @;< / C / d20 / ne-numar -> `cmd` + `on_input`; altfel `add_point`), `type_char` (tasta pe
  desen -> campul curent, `_no_sel`), `follow_mouse(ev)` (pozitia din guiEvent / ev.x,ev.y). Wrapper-e: `on_press` ->
  `_on_press` + reset/sync, `on_input` -> `_on_input` + sync, `cancel_pick` -> `_cancel_pick` + reset; `on_mode` reseteaza.
  Canvas: <Enter> nu mai fura focusul cand caseta il are, <Tab> = caseta. Bara de stare = indicatia (font 11, fond crem).
  Randul 4 fara "Comanda:"; `self.tool_bar` = bara (imagini.py o foloseste pentru bara.png). Tutorialele: actiunea
  ("di", {camp: text}); tutorial nou "Caseta de langa cursor". Verificari: `manual/verificari_caseta.py` (invizibil).
  VOCE in tutoriale: `VOICE_DIR` = BASEoce, `voice_file(text)` = sha1(text)[:16].mp3, `vorbire(text)` (semne -> cuvinte,
  `_DIACR` diacritice pentru voce), `tutorial_texts(t)`, `VoicePlayer` (winmm MCI, alias dxfvoce). TutorialDialog: bifa
  "🔊 Voce", `say()`, demonstratia asteapta max(viteza, durata + 500 ms). Fisierele: `python tutoriale_voce.py`
  (edge_tts, ro-RO-EmilNeural, internet doar la generare; refaceti dupa schimbarea textelor de tutorial - se fac doar
  cele noi, cele vechi se sterg). build_portabil copiaza voce\ (portabilele NEreconstruite).
- v4.53 (09.12.2026): INTINDERE / COMPRIMARE cu mouse-ul + PUNCTE FIXE. Puncte fixe = POINT pe stratul `FIX_LAYER`
  "PUNCTE_FIXE" (in NON_PROFILE_LAYERS) + XDATA `FIX_APPID` "DXFMGR_FIX"; `is_fix_point`, `fixed_points(doc)`,
  `geom_nodes`; nu trec prin Frontend (filter_func), `draw_fixed` = triunghi portocaliu. Mod `fixpt` din ▾ langa Editeaza
  cota (`dimedit_btn`, `dimedit_menu`, `set_dimedit_kind`, `set_dimedit_kind_edit/_fix` pentru tutorial); `fix_click`
  (click pe punct fix = scos; altfel doar punct agatat; undo ("replace", [], [e])). `edit_dimension` liniar: `fixp` =
  punctele fixe de pe geometria intinsa, candidatii care le muta sunt respinsi (`fix_block` -> mesaj); la final
  `_fix_violations(removed, added)` = plasa de siguranta (ridica ValueError, sterge ce a adaugat). Tragere: in `dimedit`
  click la <= 10 px de p1/p2 al unei cote liniare (`dim_end_at`) -> `stretch_start` (`self._sd` dict: dim, side, pf, u,
  s0, cur, applied, carry, job); on_motion -> `stretch_motion` (valoare pe u, rotunjita la `_stretch_step` dupa zoom sau
  agatata; dupa 220 ms `stretch_preview` aplica real `edit_dimension`, anulat cu `_stretch_undo` = undo_dim); on_release:
  tras >= 5 px = `stretch_finish`, altfel `carry` (al doilea click = gata). Caseta: tip "v" (campul Valoare, `commit` ->
  `stretch_finish`). Esc/`on_mode` -> `stretch_cancel`. Tutorial "Intindere cu puncte fixe" (Cotare) + voce.
  Verificari: `manual/verificari_intindere.py` 18/18 (invizibil). Prezentare: slide 8b (desen matplotlib in _lucru).
- v4.54 (09.12.2026): punctele fixe raman pe loc la ORICE operatie (cerinta: "pina cind le sterg"). `self.added_dims` e
  acum proprietate -> `UndoList` (append la ("replace", scoase, adaugate) -> `_fix_watch`: `_fix_violations` + POINT-uri
  fixe mutate -> `after_idle(_fix_rollback)` = undo_dim + mesaj). `fix_on(ents)`, `fix_moved(ents, mtx)`; `move_entities`
  refuza inainte (intoarce False). Paralel: piesa cu 1 punct fix se roteste in jurul lui (`co["fixc"]`), cu 2+ refuzat;
  Perpendicular: pivot la capatul fix. `fix_click` pune / scoate cu `_fix_skip`. verificari_intindere 23/23.
- v4.55 (09.12.2026): EDITAREA COTEI PE DESEN (cerinta: fara fereastra la dublu-click). `DimInline` (`self.dim_inline`,
  Frame pus cu place() peste textul cotei = text_midpoint; stil DynInput): Entry cu valoarea + sageti `a_neg`/`a_pos`
  (◀ ▶ la cote orizontale / aliniate, ▲ ▼ la verticale, ↺ ↻ la unghiulare cu varf; `ends` = {"neg"/"pos": "1"/"2"} dupa
  pozitia capetelor pe X sau Y), `side` implicit "sym"; `toggle(k)`, `cycle` (Tab), `mark` (cerc portocaliu pe capetele
  care se muta, artist propriu), `apply` -> `edit_dimension(dim, v, side)`, `full` (⋯) -> `open_dim_editor` (fereastra
  veche DimEditDialog, pastrata pentru toleranta / text / format), `close` (Esc, click pe desen in on_press, on_mode).
  `_on_full_draw` repune editorul dupa zoom. Tutorial "Editarea cotei pe desen" (actiunea ("dimin", "pos"/"neg"/valoare)).
  Verificari: `manual/verificari_cota_desen.py` 20/20 (invizibil). Manual: tabel nou; fara captura noua (editare_cota.png
  = fereastra ⋯).
- v4.56 (09.12.2026): bug "cifrele vechi raman la tastare": `update_live` rescria campul cu focus (var.set sterge selectia).
  Acum: `update_live` sare campul cu focus; `DynInput.focus` goleste campul nefixat (Tab) si pune `fresh`; `fresh_key(ev,
  var, holder)` (modul, <Key> pe campuri si pe `DimInline.e`) = prima tasta inlocuieste valoarea (sagetile = corectare);
  `type_char` goleste la prima tasta (`self._typed`); canvas <Enter> nu mai fura focusul editorului cotei.
  verificari_caseta 38/38 (taste reale prin event_generate).
- v4.57 (09.12.2026): `DynInput.side` (+1/-1 pe x si y: unde e caseta fata de cursor, setat in `place`); `hover_props`
  pune `_prop_lbl` pe partea opusa (`xyann`, ha/va); fara caseta ramane dreapta-jos. verificari_caseta 40/40 (suprapunere
  masurata in pixeli, la mijloc si langa margine).
- v4.58 (10.12.2026, DESKTOP-E07CDQ5): caz real pc_FI_220_STANTA_s9.dxf - profil "DESCHIS (0 capete libere)": polilinia
  avea un VARF DUBLAT (segment de lungime zero) -> 4 capete intr-un punct -> `order_segments` il lua drept ramificatie.
  Acum `order_segments` sare segmentele cu K(s) == K(e) si `_prim_len` <= 1e-3; `chain_items` scoate segmentele de
  lungime zero din polilinii (operatiile nu mai creeaza varfuri dublate). Inchidere profil: daca lantul nu are puncte de
  separare -> `whole_join_plan(chain)` (join_many tol 1e-4 -> O polilinie, inchisa daca inelul se inchide, tipul si
  atributele primei polilinii din lant, altfel LWPOLYLINE cu atributele primului element). Offset pe axe:
  `is_axis_line(e)` (LINE pe AXES_LAYER) acceptat in `offset_plan` -> linie pe stratul 0 (atribute {}), toata lungimea
  axei; s5 = doua linii. Verificare DXF "pvert" gaseste varfurile dublate (2 pe desenul de mai sus). Verificari:
  `manual/verificari_profil.py` 10/10 (invizibil). Manual + proceduri refacute; PREZENTAREA NErefacuta (python-pptx
  lipseste pe DESKTOP-E07CDQ5).
- v4.59 (10.12.2026): PRECIZIE - `_Snap(nd)` = cheie de punct toleranta (puncte la <= 0,5*10^-nd pe x si y -> aceeasi
  cheie, grila cu vecini; cheia = `_key` al primului punct). Inlocuieste `_key` / `lambda q: _key(q, nd)` in `chain_of`,
  `order_segments`, `open_ends`, `profile_props`, `sep_join_plan` si cele 3 functii de editare a cotei unghiulare (nd=6).
  Cauza: rotunjirea simpla rupea colturi cu goluri de 2e-11 mm la pragul de rotunjire (3/2000 colturi cu zgomot 1e-7).
  Un obiect _Snap per functie: cheile a doua obiecte nu se compara. Ramase cu `_key`: abuck (arce dublate, 5393).
  imagini.py 168/168 invizibil (scratchpad run_checks.py: IMG redirectat, ImageGrab fals, alpha 0), verificari_profil 13/13,
  intindere 23/23, caseta 40/40, cota_desen 20/20, stanta 20/20, autotest TOTAL OK. Viteza neschimbata.
- v4.60 (10.12.2026): COTE FATA DE AXE / LINII. In `_on_press` la DIM_LINEAR, click neagatat (sau "Mid") ->
  `dim_line_click(m, x, y)`: `dim_ref_line` (LINE / latura de polilinie / XLINE / RAY sub click -> (a, b, ref), ref = axa sau
  constructie). Primul click pe axa / constructie -> `self._dim_ref` (resetat in on_mode, _cancel_pick); pe latura de
  profil -> `dim_on_segment` ca inainte. Al doilea click pe orice linie -> `dim_foot(m, p, line)` (modul: horiz = acelasi Y,
  vert = acelasi X, aliniata = perpendiculara; None la paralele). `add_point` cu `_dim_ref` -> picks = [picior, punct].
  Cauza: primul click pe axa lua capetele axei (cota 0), al doilea masura pana la locul click-ului. `_dim_fixed_side(g,
  side)`: la editarea simetrica a unei cote liniare, capatul care nu sta pe profil (axa, origine, gol) ramane fix ->
  side "1"/"2" (era 30 -> 35 sym = 32,5). verificari_profil 27/27, imagini.py 168/168 invizibil, restul neschimbate.
- v4.61 (11.12.2026): FORTA DE STANTARE in DXF Manager (merge si fara stanta.py). Buton "⚖ Forta stantare" in antetul de
  deasupra desenului (`hdr_btns_`, HELP["force"]) -> `App.open_force` (trece pe Selectare, `self.force_dialog`) ->
  `ForceDialog` (nemodala; `v` = {"mat", "s"} pentru tutorial; `refresh` din `app.sel`: `profile_props` pe contururi,
  `cut_length(ents)` = suma `_prim_len` din `profile_prims`, `cut_force(L, s, tau)`; `result` dict, `text`, `copy`).
  `draw_selection` si `_post_doc_changed` apeleaza `force_dialog.refresh()`. `FORCE_MATERIALS` (cerinta utilizatorului:
  tabla electrotehnica 360, otel moale 300, tabla decapata 320 N/mm2 - primele doua ca in stanta.MATERIALE),
  `FORCE_PRESS_K` 1,3. Tutorial "Forta de stantare" (Tehnologie) + voce. verificari_forta.py 14/14 (invizibil).
- v4.62 (11.12.2026): ORDONARE COTE + text cote mai mare. Buton "☰ Ordonare cote" in antet (`hdr_btns_`, HELP["dimarr"])
  -> `App.arrange_dims()`: cotele liniare (dimtype 0/1) din `self.sel` sau toate; piesele = contururile exterioare
  (`closed_contours`, poligoane neincluse in altele), fiecare cota -> piesa care contine punctele masurate; grup (piesa,
  directie, parte) - partea dupa pozitia actuala a liniei de cota fata de mijlocul piesei; `dim_tiers(spans, gap)` (modul:
  cele mai scurte langa piesa, suprapuse -> rand nou; span include latimea estimata a textului); linia la
  DIM_ARR_FIRST 3 x h + k x DIM_ARR_STEP 3 x h (2 x era prea strans pe ecran); copii + defpoint mutat + bitul 128 sters,
  un undo "replace". `demo_dim_arrange` + tutorial (Cotare). Text cote: desen nou 5 mm (era 3,5), `auto_text_height`
  diag / 50 (era / 70). verificari_ordonare.py 20/20; imagini.py 168/168 (Tutoriale 50/50), restul neschimbate.
- v4.63 (11.12.2026): FORTA DE STANTARE refacuta (cerinta: "tabelul e urit, fa-l profesional, sub forma tabelara, calculeaza
  si indica grafic centrul de presiune"; venita prin sesiunea principala). `cut_center(prims)` (modul) = centrul liniilor
  taiate ponderat cu lungimea (linie = mijloc, arc = c + r sin(t/2)/(t/2) pe bisectoare, cerc = centru) -> (x, y, L).
  `profile_props` pune si `prims` pe fiecare bucla. `ForceDialog`: antet inchis, LabelFrame Date (mat, s, ke = `FORCE_KE`
  0,07), Treeview "Force.Treeview" contururi (Nr, Contur = `loop_kind`: Exterior / Gaura Ø / Gaura / decupare / Insula /
  DESCHIS, L, Xc, Yc, F) + rand TOTAL (tag "tot"), Treeview rezultate (Marime, Relatia, Valoare; `result["rows2"]`), Fe =
  ke F, Fpresa = 1,3 (F + Fe) (era 1,3 F), `result` cu cx, cy, Fe, ke; `draw_cp(cp)` = cerc + cruce + eticheta (`_cp_arts`,
  doar ecran; `render` le reface dupa ax.clear), bifa `v["cp"]`; `text()` cu Tab (Excel). verificari_forta 23/23
  (fereastra de forta alpha 0 in test). Prezentare: slide 8c (desen_forta, matplotlib). Stanta (stanta.py) NEschimbata.
- v4.64 (14.12.2026, DESKTOP-E07CDQ5): POSTPROCESOR FERMAT WFT 13 (masina orizontala de alezat-frezat, Heidenhain TNC 640,
  documentatia in D:\operative\Maintenance Linex\Documentatie Fermat). Sectiunea "# ==== postprocesor Fermat WFT 13" dupa
  `fidia_mill_blocks`: `MACHINES` / `MACHINE`, `FERMAT_SMAX` (ax 3400, uhm 3000), `FERMAT_FMAX` 8000, `tnc_num` (+15 / -23.5),
  `tnc_cycle(op, z0)` -> (ciclu, Q ordonati): G82 -> 200, G83 H=0 -> 200 (Q202 = pas), G83 H>0 -> 203 (Q213 99, Q256 0,2),
  G84 rigid -> 207 (Q239 = P), G84 -> 206, G85 -> 201, G86 -> 202; `heidenhain_program(ops, s)` (s + machine, B, head):
  BEGIN PGM / blocuri numerotate de la 0 / Q fara numar / `L X Y R0 FMAX M99` / M30 / END PGM; frezarea = `fidia_mill_blocks`
  (ij_incr=False) tradus de `g2tnc` (G00 -> L R0 FMAX, G01 -> L R0 F, G02/G03 -> CC + C DR-/DR+, G23 -> CC + CP IPA IZ DR+).
  PostTab: Combobox Masina (`machine`, `machine_key`, `set_machine(key)`, `on_machine`: titlu, `fermat_f` = Masa B + cap,
  S max 3400/3000 <-> 8000), coloana ciclu "203 (G83)", salvare .H. Postprocesorul GibbsCAM (F:\Postprocessor\...zip) e
  criptat - formatul urmeaza manualele TNC. Autotest "frezare contur / pocket (Fidia + Fermat)". imagini.py 171/171
  (invizibil). Manual: text nou (sectiunea 7d) in make_manual.py, dar PDF-ul NU e refacut: pe DESKTOP-E07CDQ5 lipsesc
  capturile din manual/img (PDF fara imagini -> pastrat cel vechi); prezentarea NErefacuta (acelasi motiv). Refaceti acasa:
  `cd manual && python make_manual.py --imagini`, apoi `python prezentare/make_prezentare.py`. Proceduri refacute.
- v4.65 (14.12.2026): SIMULATOR 3D FIDIA = pagina web `simulator_fidia/index.html` (three.js de pe CDN, un singur fisier;
  `exemplu.json` / `exemplu.nc` facute cu `python simulator_fidia/make_exemplu.py` din postprocesorul real; pornire
  separata `Simulator_Fidia.bat` port 8615). In program: sectiunea "# ==== simulator 3D" inaintea PostTab - `SIM_DIRS`,
  `SIM_PORT` 8614, `fidia_sim_data(ops, s, extents)` (nc + tools {T: D, type drill/tap/ream/bore/mill, P} + stock in
  coordonatele programului = gabaritul profilelor - originea primei op cu `o`; contur ext -> +0,8 D si grosimea = adancimea
  conturului, altfel ceil(adancime max) + 5), `sim_server()` (ThreadingHTTPServer 127.0.0.1, daemon, serveste DOAR
  /simulator_fidia/, /simulator_fermat/ si /program.json din `_SIM["data"]`). Op de gaurire au acum si `o` (originea, din
  randurile tabelului). PostTab: buton "🧊 Simulator 3D" -> `sim3d(open_browser=True)` (Fermat -> simulator_fermat fara
  date), `sim_data()`. Pagina: `parseNC`, `headerInfo` (scule / CLFINCR / IC din comentariile programului cand se deschide
  un .nc), `interpret` (segmente r/f/w cu timp; arce impartite la 5°; G23 = elice CCW cu P grade; ciclurile modale ca in
  manualul Fidia: G83 H=0 retragere la R + revenire la 1,5 mm), `HMap` (harta de inaltimi, max 320 celule pe latura,
  burghiu con 118°), trecere completa la incarcare pentru alarme, apoi `advanceTo(t)` incremental (inapoi = de la zero);
  3D: lant masa X / sanie Y / cap Z (masina GENERICA - cursele reale Fidia necunoscute, in Setari), paralele (`parW`),
  piesa = grila cu fusta si celulele strapunse scoase din index. URL `?timp=0..1&vedere=part` (captura manualului
  `manual/img/simulator_fidia.png` facuta cu Edge headless --use-angle=swiftshader, NU de imagini.py).
  sincronizare.py copiaza simulator_fidia/ si simulator_fermat/ pe Desktop. Verificare imagini.py (server + program.json
  = programul din fereastra + sursa NEservita), autotest (fidia_sim_data). Prezentare: slide 14b.
- v4.66 (14.12.2026): Fidia = masina PORTAL (cerinta utilizatorului): `buildMachine` - masa fixa (N.mach), grinzi de ghidaj X
  pe stalpi la y = +-yW, portal `N.gan` (x = ox + px), carucior `N.car` (y = oy + py), berbec `N.head` (z); cursele
  implicite 2000/1500/800, cheia localStorage `fidiaSim2.`. Captura `manual/img/simulator_fidia_masina.png` (vedere iso).
- v4.67 (14.12.2026): cursele REALE Fidia (de la utilizator): X 3000, Y 2000, Z 1100 mm -> `defaults()` in
  simulator_fidia/index.html, cheia localStorage `fidiaSim3.`; trecute si in ..\CNC_Fidia\DATE_PROIECT.md.
- v4.68 (14.12.2026): Fidia redesenata GANTRY (cerinta: "arata rau, fa-o tip gantry"): batiuri cu ghidaje la SOL la y = +-yL,
  picioare tesite (`taper`) + traversa `RoundedBoxGeometry` (`rbox`), carucior albastru pe fata -X a traversei, berbec cu
  muchii inchise; podea + grila; `RoomEnvironment` (PMREM) + umbre PCFSoft + ACES. Importuri noi din three/addons. Vederi:
  iso din (-X,-Y) sus, fata din -X.
- v4.69 (14.12.2026): FERMAT SIMULABIL IMEDIAT (cerinta: "lipseste BLK FORM; cand se postproceseaza trebuie sa poata fi
  simulat imediat"). `heidenhain_program` scrie `BLK FORM 0.1 Z` / `0.2` dupa BEGIN PGM: `s["stock"]` sau `sim_stock(ops, s,
  s["extents"])` (PostTab.settings pune `extents` = `prog_extents()`), fara gabarit -> din X/Y ale traseului + D. Functii noi:
  `sim_tools`, `sim_thickness`, `sim_stock` (scoase din `fidia_sim_data`), `fermat_sim_data` (nc, tools, B, head, zend).
  `sim3d` trimite date si la Fermat. simulator_fermat/index.html MODIFICAT LOCAL (nu mai e copia identica a artifactului):
  `genNC` (L / CC / C / CP / CYCL DEF + Q + M99 -> `genDrill`), cicluri 201 / 202 / 206 adaugate in `genDrill`, `parseH`
  (operatii kind 'nc' taiate la "* - OP" / TOOL CALL, BLK FORM -> S.stock, scule din program.json sau din comentarii),
  `loadH`, fetch('program.json') la pornire, buton "Deschide program .H" (Setare); ncCode scrie liniile operatiilor nc.
  Captura `manual/img/simulator_fermat.png` (Edge headless, server cu exemplul make_exemplu.ops()). imagini.py 173/173.
- v4.70 (14.12.2026): DIRECTIVE 3D (cerinta: "directive 3D extrude / pocket / gauri ca postprocesorul sa genereze un
  program real si simularea sa fie cat mai aproape de realitate"; alegeri utilizator: PE DESENUL 2D (nu fereastra 3D -
  vezi modulul 3D sters), operatii automate cu tabel de scule, toate directivele, piesa tinta + abateri). CONVENTIA
  utilizatorului: desenul = fata de sus a piesei = Z0, toate operatiile spre Z- (adaosul de planare e deasupra Z0).
  Sectiunea "# ==== directive 3D" inainte de simulator: XDATA `FEAT_APPID` "DXFMGR_3D" (1000 "DIR3D" + JSON) pe fiecare
  element al conturului: extr {th, m, zf}, pock {d}, gaura {tip str/inf, d, fil, fd, h7, lam, ld, tes}; `feat_get/set`,
  `feat_entities`, `feat_blank` (semifabricat + zt), `feat_collect` (insule = contururi fara directiva din buzunar),
  `feat_target` (top, bot, outline, pockets{ring, holes, z}, holes{x, y, e=[(r, z, k)]}: z(dist) = min(z - k(r - dist))),
  `tool_lib` (scule_3d.json in DATA_DIR, `tool_lib_default`), `feat_ops` (planare kind "face" -> `_mill_face_blocks`,
  pocket cu `_pick_mill`, centruire simtype "center", G82/G83, G85 dupa `_h7_pre`, lamaj / gauri fara burghiu = pocket
  pe cerc, G84 rigid, contur ext cu blank; operatii identice comasate). Ferestre: `FeatureDialog` (app.feat_dialog,
  v["kind"], d_pock; dupa Pune pe selectie app.sel = []), `FeatOpsDialog` (app.feat_ops_dialog, ops_, add),
  `ToolLibDialog`. App: buton antet "⬒ Directive 3D" (`open_feat`, HELP["feat3d"]), `feat_apply`, `feat_ops_open`,
  `draw_feats` in render, `show_feat`. PostTab: settings()["blank3d"], sim_data -> target3d, `preview3d` (?tinta=1).
  sim_stock: blank3d are prioritate; BLK FORM Z max = Z0 + zt. Simulator Fidia: TG, `tgtZ`, `tgtMap` (celule de
  margine sarite), `deviations` -> alarme line -1 (lvl ok/w/e), bife Tinta (TGMODE, curH) / Abateri (HM.dev, la final),
  ?tinta=1 / ?abateri=1, stock top = z0 + zt. Fermat: `tgtCheck` -> mesaje PIESA TINTA in ultima operatie, culori in
  hmImage la final (fundul sub bot = bot). Verificari: manual/verificari_directive.py 18/18; tutorial nou (Tehnologie).
- v4.71 (14.12.2026): SECTIUNE PE TRASEU (cerinta: "desenul tehnic pentru comanda si pdf-ul sa poata avea si o sectiune pe
  un traseu ales") + Export profil la Z0 (era deja; scris in fereastra / manual) + adancimile cu minus acceptate (abs).
  Sectiunea "# ==== sectiune pe traseu" dupa `_mill_face_blocks`: `_line_seg_ts` (traseu x element exact L/A), `sec_zfun`
  (z(x, y) al piesei tinte + elementele exacte ale marginilor), `section_profile(doc, pts)` (breakpoints = intersectii
  exacte, conuri esantionate n_cone; runs + levels = funduri plate + partea cilindrica a gaurilor), `sec_polys`, `sec_orient`
  (privirea = stanga sensului, implicit spre +Y), `build_section` (GEOMETRIE REALA in DXF pe stratul SECTIUNE: LWPOLYLINE
  contur lw50, hasura = LINE la 45° (shapely), TEXT A-A, cote verticale pe COTE, traseul -> strat SECTIUNE + linetype
  SECTIUNE_LP creat, capete groase, sageti SOLID, litere), XDATA `SEC_APPID` (litera, rol path/geo, flip, origine).
  `SectionDialog` (app.sec_dialog, `open_section`, `sec_apply`; Pune / Reface toate / Sterge; undo "replace"; cotele cu
  dim_override(..., strip_zeros=True)). `undo_dim` reimprospateaza sec_dialog / feat_dialog. Asa apare si in make_sheet (PDF,
  nota de comanda). SECTIUNE in NON_PROFILE_LAYERS.
- v4.72 (15.12.2026): BRIDE (cerinta: "buton de Brida definita ca dreptunghi si plasata pe piesa; masinile sa tina cont de
  zona de interdictie la avansuri rapide si frezari"). Directiva "brida" {L, W, H} pe LWPOLYLINE inchisa pe stratul `BRIDE_LAYER`
  (in NON_PROFILE_LAYERS; `feat_entities` o include); `feat_clamps(doc, z0)` (zona = gabaritul), `clamp_rect`, FeatureDialog:
  radio Brida, `place_clamp` (app.pick_origin_cb), remove sterge bridele (undo). `feat_ops`: zs = max(zs, varf + CLAMP_SAFE 5),
  gauri sub brida (raza + CLAMP_CLEAR 1) scoase cu nota, op["clamps"] = [(x0, y0, x1, y1, top)] pe toate operatiile.
  `_clamp_guard(op, s, blk)` = filtru pe blocurile din `fidia_mill_blocks` (deci si g2tnc / Fermat): miscari sub varf care
  intra in zona (+ r + 1) -> split_by_rects, G00 Z zr, G00 X Y, G00 Z max(nivel + ra, fata + ra), G01 Z FA; G23 in zona sarit.
  `sim_clamps(ops)` -> program.json "clamps". Simulator Fidia: CL, boxe rosii mat.clamp, alarma "COLIZIUNE cu BRIDA";
  Fermat: verificare in ctx.add -> mesaj in lista operatiei. verificari_directive.py 37/37 (cu verificare independenta a
  programului si test negativ fara ocolire). Tutoriale "Bride (zone de interdictie)", "Sectiune pe traseu".
- v4.73 (15.12.2026): VIZUALIZARE 3D in FeatureDialog (cerinta: "directivele 3D sa-mi dea si o vizualizare acolo"):
  coloana din dreapta `build_view` (Figure 3D + FigureCanvasTkAgg, `vax`, `vinfo`), `view3d` (programat din `refresh` cu
  after 150 ms, pastreaza elev/azim) pe `feat_zgrid(doc, n)` (grila vectorizata cu shapely.contains_xy, aceeasi geometrie ca
  sec_zfun / simulatoarele); celulele plane vecine unite pe rand (max 6) intr-un Poly3DCollection (0,2 s; plot_surface
  era 1-1,8 s), bride = bar3d rosu. BUZUNAR DESCHIS (cerinta: "perete de grosime zero -> freza poate iesi din semifabricat
  daca nu loveste o brida"): `pocket_open_flags(segs, part)` (latura pe conturul piesei de Extrudare), `pocket_open_ext(segs,
  part, e)` (laturile libere mutate in afara cu e = R + 1, peretii exacti; rezerva poligon shapely), in `feat_ops` incercat
  pe fiecare freza (mare -> mica), nota "Buzunar k DESCHIS"; `_sharp_corners(..., part)` numara doar colturile din piesa.
  `sim_server`: `allow_reuse_address = False` (pe Windows al doilea program se lega pe acelasi port 8614 si primea datele
  primului). verificari_directive 40/40 (verificare independenta a buzunarului deschis).
- v4.74 (15.12.2026): 3D SCOS DIN DXF MANAGER (cerinta: "nu arata bine; pastreaza calculele 3D pentru un program separat si
  sterge totul 3D"; alegere: doar directivele - postprocesorul 2D si simulatoarele raman). Sterse: FeatureDialog,
  FeatOpsDialog, ToolLibDialog, SectionDialog, butonul Directive 3D, draw_feats, preview3d, tutorialele Directive / Bride /
  Sectiune, capitolul din manual, slide-urile 14c/14c2/14d, verificari_directive.py. RAMAN in dxf_manager (postprocesor):
  `_clamp_guard`, `_mill_face_blocks`, BRIDE_LAYER / CLAMP_*, sim_stock cu s["blank3d"], fidia/fermat_sim_data cu
  s["target3d"] / clamps, simulatoarele cu Tinta / Abateri / bride. Calculele (feat_*, tool_lib, pocket_open_*, sectiune,
  feat_zgrid) sunt in `calc3d.py`.
- ATELIER 3D (15.12.2026, aplicatie separata in acelasi folder / depozit; cerinta: "aplicatie care preia DXF-uri si le
  proceseaza 3D, piesa vazuta in timp real, gen FreeCAD dar mai simplu ca meniu; apoi postprocesare si simulare; axata STRICT
  pe prelucrari: Fidia vertical 3 axe, Fermat orizontal 4 axe = doar indexarea mesei; pornesti de la un paralelipiped de
  metal"). `calc3d.py` (fara interfata; `from dxf_manager import *`): proiect dict (bloc L W H, masina, material, B pe fete,
  schite, ops), fete `FACES` / `MACHINE_FACES` (fidia: sus; fermat: fata/dreapta/spate/stanga), `face_frame` (originea =
  colt stanga-jos al fetei FINITE vazute din afara, n spre afara), `finished_box` (dupa planari), `raw_face_box`,
  `rect_segs` / `slot_segs` / `segs_move` / `seg_circle`, `sketch_from_dxf`, `op_contours` / `op_holes` / `op_hole_dir`,
  `face_doc` (desen ezdxf al fetei cu directivele XDATA + `doc.a3d_blank` citit de feat_blank) -> `face_ops` (feat_ops; fara
  contur exterior cand fata = dreptunghiul blocului), solid build123d: `build_solid`, `_b3d_prism`, `_b3d_hole`
  (feat_hole_elems), `solid_mesh`, `solid_edges`. `atelier3d.py` (PySide6 + pyvistaqt QtInteractor): meniu Fisier / Operatii /
  CAM / Vedere, bara, arbore (Bloc -> Fete -> schite + operatii; fata nepermisa = rosu), proprietati (FIELDS, refacere cu
  QTimer 350 ms), panoul Program CNC (cam_generate / cam_save / cam_simulate: UN PROGRAM PE FATA, Fermat cu B-ul fetei),
  proiect .a3d (JSON, folderul piese3d\), Export STEP / STL. Muchiile vizibile: polygon offset pe mapper. Pornire
  `Atelier3D.bat`; `requirements_atelier3d.txt`. Verificari `manual/verificari_atelier3d.py` 17/17. Fara manual / prezentare
  proprii inca. Prima incercare 3D (piesa3d.py in Tk, 10.12) a fost respinsa: arata captura devreme, intreaba.
- v4.75 (15.12.2026, DESKTOP-E07CDQ5): VARIANTA PORTABILA DXF LASER (cerinta: "portabil numit dxf_laser fara simulatoare si
  postprocesor si fara stanta"). In program: `post_enabled()` (False cu modulul compilat `dxf_varianta` FARA_POST = True sau
  env DXF_FARA_POST=1), `app_title()` (dxf_varianta.TITLU "DXF Laser"), `_uses_post(obj)`; App: `self.post_on` -> PostTab
  creat dar NEadaugat in left_nb, fara butonul panoului "post", `show_panel("post")` -> "db", open_drill / open_mill ies,
  tutorialele cu ("call", open_drill/open_mill/post_new_program) scoase. Autotest: randul "varianta". build_portabil.py
  `--laser` -> scrie dxf_varianta.py in ..\_build_portabil_laser (--paths + --hidden-import), exe DXF_Laser.exe,
  Desktop\DXF_Laser (+ .zip 178 MB), fara simulatoare, CITESTE propriu. Autotest exe: "DXF Laser: postprocesor NU, panouri 1,
  tutoriale 48", stanta neinclusa, TOTAL OK. Date copiate din clona (Desktop\DXF_Manager lipseste aici). Manual: text nou in
  sectiunea Varianta portabila + ISTORIC, PDF NErefacut (lipsesc capturile pe acest PC); prezentarea NErefacuta.
- v4.76 (15.12.2026, DESKTOP-E07CDQ5): OFFSET PE ELEMENT + CASETA OFFSET (cerinta: "offset si individual fata de elementele
  profilului, sa-mi afiseze elementul, sa aleg dintr-o caseta de langa mouse partea"). `OffsetBox` (`app.off_box`, place() pe
  canvas, stil DynInput): dist, Fata de Profil / Element (`app.off_scope`, resetat la "profil" in on_mode), Partea "+" / "-" /
  "2" (`app.off_side`, nume din `offset_side_names`: Exterior/Interior, Spre exterior/Spre centru, Sus/Jos.., la element de
  profil inchis "Interior (Sus)"), Aplica -> `offset_apply`. `offset_target(x, y, scope)` (element = primitiva cea mai
  apropiata, si dintr-o polilinie), `_hl_art` portocaliu = evidentierea sub mouse (overlay blit). Scrierea veche (distanta +
  Enter -> `off_quick`, click = direct) pastrata; DynInput ascunsa cat e caseta deschisa. Tutorial actiune ("offbox", {...} /
  "apply"). ROATA PENTRU LANT: `CHAIN_ISO606`, `sprocket_data(p, d1, z, b1, k)` (ISO 606: d, da min/max, ri, α, re, MR),
  `sprocket_profile` (numai arce: asezare ri pe α centrata pe cercul de divizare, flanc CONVEX re cu centrul pe dreapta
  rola->T dincolo de T, cap pe da sau dinte ascutit), `SprocketDialog` (app.sprocket_dialog, `open_sprocket`, buton
  "⛓ Roata lant" pe randul 4 dupa separator -> 1285 px, HELP["sprocket"]), alezaj + pana DIN 6885 automata, tabel.
  Tutoriale noi (52) + voce. Autotest "roata pentru lant ISO 606"; imagini.py 176/176 invizibil. Manual: text + ISTORIC,
  PDF NErefacut (lipsesc capturile pe acest PC); prezentarea NErefacuta. Portabilele NEreconstruite.
- v4.77 (15.12.2026, DESKTOP-E07CDQ5): TAB MACRO (cerinta: "grupeaza toate macrourile intr-un singur tab"): `MacroTab`
  (`app.macro_tab`, `ITEMS` = cheie HELP, text, metoda App, descriere) in `left_nb` intre Baza desene si Postprocesor;
  `panel_current` / `show_panel` stiu "macro"; buton "🧩 Macro" in `panel_btns` (deasupra desenului) + `app.macro_btn`
  "🧩 Macro ▸/◂" in bara (randul 1, in locul grupului Macro). SCOASE din bara: Coordonate, Roata, Alezaj+pana, Tabel gauri,
  Poligon, Roata lant -> randuri 1218 / 1402 / 1460 / 1171 px (loc liber pe randurile 1, 2 si 4). Un macro nou = rand nou in
  `MacroTab.ITEMS`. CANELURA INTERIOARA PRIZA DE PUTERE (cerinta: "buton pentru canelura interioara pentru prizele de
  putere"): `PTO_SPLINES` (ISO 500-3 tabelele 4 / 6 / 8, butuc: DEI / DII (nominal, abatere min, max), E (EVmin, Emax),
  DFI, dp), `spline_hub_profile(kind str/inv, z, DEI, DII, E, m, alpha, npts, rot)` (o polilinie: arce exacte pe DII / DEI,
  evolvente prin puncte dese la DII; golul se inchide sub DEI -> avertisment), `spline_mri` (inv φ = E/D + inv α - dp/Db;
  verificat cu MRI din standard: 37,153 / 37,064 / 29,380 / 29,315), `SplineDialog` (app.spline_dialog, `open_spline`,
  `_spline_std` pentru tutorial; valorile la MIJLOCUL tolerantei). Datele ISO citite din textul ISO 500-3:2014 (pdfcoffee);
  razele de racordare din figuri nu erau lizibile -> colturi ascutite. Tutorial nou (53) + voce; autotest "canelura priza
  de putere"; imagini.py 179/179 invizibil. Manual: sectiune noua + tab Macro + ISTORIC, PDF NErefacut; prezentarea:
  text nou pe slide-ul Macro, NErefacuta (lipsesc capturile pe acest PC; si bara.png / fereastra.png trebuie refacute).
- v4.78 (16.12.2026, DESKTOP-E07CDQ5): CANELURA - fereastra refacuta (cerinta: "nu sunt explicati bine parametrii, nu pare
  ca merge corect"; geometria verificata = corecta): `SplineDialog.FIELDS` (cheie, eticheta, implicit, explicatie sub camp),
  figura matplotlib in fereastra (`draw_fig`: stanga profilul + role + MRI, dreapta un gol marit cu DEI / DII / D / Db / E / dp
  notate; `set_focus` -> campul cu focus portocaliu `HI`), la drepte m / α / dp / tol GOALE si blocate. Flancul evolventic din
  ARCE: `spline_hub_profile(..., tol)` + `fit_arcs(f, t0, t1, tol)` / `_arc3_bulge` / `_arc3_dev` (arce prin 3 puncte ale
  curbei, impartire pana la abaterea <= tol); dialogul: campul "Toleranta flanc" 0,001 (0 = 30 puncte) -> tip 2: 126
  elemente (era 1260 puncte), abaterea masurata 0,0002. Tabel: Ø scris %%c. DESPRE: `VERSIUNE` / `DATA_VERSIUNE` / `AUTOR`
  ("By eng Spirea Vasile") in dxf_manager.py (TREBUIE crescute impreuna cu VERSIUNE / DATA din make_manual.py - imagini.py
  verifica), `App.open_about`, buton "ⓘ Despre" pe randul 4 dreapta (`about_btn`), `variant_text()`. VARIANTA LITE (cerinta:
  "versiune care sa poata fi trimisa pe facebook, fara postprocesoare si stantare, minimum posibil"): `minim_enabled()`
  (dxf_varianta.MINIM sau env DXF_MINIM=1): fara Forta stantare (buton + tutorial, `_uses_post(t, names)`), fara butonul
  Manual; bifa Voce doar daca exista voce\. `merge_pdfs` -> pypdf daca lipseste pymupdf. `build_portabil.py --minim` ->
  Desktop\DXF_Manager_Lite (DXF_Manager_Lite.exe, titlu "DXF Manager Lite"): `MINIM_EXCLUDE` (pymupdf, pandas, pyarrow,
  lxml, Qt, ssl...), `MINIM_PRUNE` (PIL avif/webp, sursele ezdxf, fonturi Serif/Mono/cm, OpenSSL), baza GOALA (desenele
  firmei nu pleaca), fara manual / voce / simulatoare, CITESTE propriu -> 90 MB, zip 45 MB (DXF Laser: 341 MB / 178 MB).
  Autotest exe TOTAL OK (baza 0, unire PDF cu pypdf). imagini.py 182/182 invizibil. Manual PDF si prezentarea NErefacute
  (lipsesc capturile pe acest PC). La cererea utilizatorului reconstruite tot pe 16.12.2026 si DOAR DXF
  (Desktop\DXF_Manager_Portabil, zip 180 MB, baza 2 desene pastrata) si DXF Laser (zip 181 MB, baza 9 pastrata):
  autotest exe TOTAL OK la ambele (4.78, cu Despre). Varianta --complet NEconstruita.
- v4.79 (16.12.2026, DESKTOP-E07CDQ5): OPTIMIZARE LATENTA (cerinta: "a capatat o latenta mare"). Masurat pe PolP1P3.dxf:
  deschidere 2,37 s -> 0,97 s, redesenare (render) 227 -> 127 ms, miscarea mouse-ului fara mod 16 -> 2 ms, la desenare
  28 -> 8 ms (mediana). `_fast_fonts()` (la import): fontul de rezerva ezdxf = arial.ttf (era ARIALUNI.TTF, 38917
  caractere, ~0,3 s / incarcare) + `get_ttf_font` cu cache dupa fisier. `_ScreenBackend(MatplotlibBackend)` = backend-ul
  din `render` (DOAR ecran; PDF / doc_png raman pe MatplotlibBackend): liniile / curbele / punctele se strang pe (culoare,
  grosime) in LineCollection / PathCollection / un Line2D, scrise in `_flush` inaintea suprafetelor pline si la finalize
  (verificat pe 10 desene: diferente <= 130 pixeli). `render`: limitele datelor din `_artists_extent(ax)` (varfurile
  cailor) in loc de bbox.extents. Miscare: `_blit_overlay` copiaza pe ecran doar `_overlay_box()` (zona noua + `_ov_box`
  veche; `_on_full_draw` pune `_ov_box` = zona desenata); `_fast_label(ann)` pe `_snap_lbl` / `_prop_lbl`: imaginea
  etichetei pastrata pe continut (matplotlib 3.11 compune fiecare litera la fiecare desenare, 7-27 ms), `ann._fl_box` =
  zona ocupata. Verificat: imagini.py 182/182, verificari caseta / cota_desen / forta / intindere / ordonare / profil /
  stanta toate corecte, autotest TOTAL OK (ATENTIE: autotestul si verificarile scriu in acelasi export\ - nu le rulati in
  paralel), ecranul Tk = imaginea completa dupa miscari (fara urme). Manual PDF / prezentarea NErefacute (doar ISTORIC);
  portabilele NEreconstruite.
- SIMULATOR FIDIA (16.12.2026, tot v4.79; cerinte: "sa pot edita programul in fereastra simulatorului sau sa scriu eu un program";
  "capul de jos al axei Z sa se vada piesa mai bine"): tabul Program are `#pbar` (Editeaza / Program nou / Salveaza .nc) si
  `#edit` (textarea `#edT`, Ctrl+Enter = `editApply`, Esc, Tab = 4 spatii, Ctrl+E pe pagina). `load(data, keep)`: keep =
  {stock, tools} pastreaza semifabricatul si sculele editate la reincarcarea programului modificat; Program nou = `NEW_PROG`
  fara datele programului vechi. `headerInfo` citeste si comentarii scule scrise de mana `(T3 D10 FREZA)` (FREZA / BURGHIU /
  TAROD / ALEZOR / BARA / CENTRUITOR, P pas optional). Capul axei Z: berbec 380 pana la zr=560, apoi `taper` 210 -> 380 si
  conuri subtiri (r 105 -> 80 -> 62, inel 55) in locul flansei 460; materiale proprii mat.hframe / hframe2 / hdark / cblue /
  cdark (+ mat.hold) -> `headSee(on)` (opacity 0,45 corp / 0,2 varful axului NOSE_MATS - 0,14 era prea transparent, fara umbra, piesele `userData.trim` ascunse); bifa "Cap transparent"
  (`#vHead`, localStorage fidiaSim3.head, implicit pornita). Verificat in browser (editare, program nou, vedere Sus / Piesa).
  PORTABILE reconstruite la v4.79 pe 16.12.2026 (la cererea utilizatorului): DOAR DXF (simulatorul nou copiat si in zip), DXF Laser,
  Lite - autotest exe TOTAL OK la toate.
- v4.80 (18.12.2026, DESKTOP-E07CDQ5): POSTPROCESOR SODICK ALC600G (electroeroziune cu fir; cerinta: "program care sa scoata
  codul nc pentru masina sodick alc600g"; alegeri utilizator: in DXF Manager, tehnologia din programele LUI, poanson +
  matrita, treceri de finisare, punte + M00, conicitate). Programele masinii copiate (doar citire de pe HDD-ul masinii F: G: H:)
  in `Desktop\Sodick_programe\H_DISK` (86 .NC) + `cond\` - NU in git (date de firma); manualele in D:\Documentatie Sodick
  (ENG\code.pdf = codurile). Sectiunea "# ==== postprocesor Sodick ALC600G" dupa heidenhain_program: `sodick_parse(text,
  name)` -> tehnologii (una pe figura cu 1ST: kind punch/die, mode all/remain, wire din CSP/100, tt, tp, tn (TP/TN valabile
  de la figura URMATOARE), taper, cond {nr: text}, hv, blocks [name, pre, subs (cA, cC, g, hl, h, m00, tcode, A), post],
  cutoff); `sodick_lib_load` (SODICK_TECH = DATA_DIR\sodick_tehnologii.json, in .gitignore; prima data din SODICK_MODELS),
  `sodick_geometry(op)` (sensul dupa G-ul primei treceri si matrita/poanson; puntea = ultimii op["tab"] mm, B, EB = B + 0,6
  spre fir), `_sod_taper_code` (G51 = firul la STANGA sensului la planul TN; tbig -> verificat pe SA_A075D241: matrita G42
  G51), `sodick_program(ops, s)` -> linii cu ';': ordinea = 1ST la toate figurile, apoi finisarile pe figura (dus-intors:
  remain = din capatul la care e firul; all = dupa G-ul trecerii), apoi CUT OFF (T84, M00 din pre, M00 la final); apropiere
  C pana la 1 mm (SODICK_APPROACH), apoi C taiere; G01 X Y complet dupa G41/G42; CRT( IQ: FIG-n PUNCH/DIE ALL/TP/CP
  LEFT/RIGHT MAX/MIN/BOTH BEG/END ); numerele C/H din model, +10.. la suprapunere, tehnologie identica = aceleasi numere;
  aceeasi gaura de pornire = fara T90/T91; finisarile fara T84. Verificat: PASTILA_S9_OK, GAURA_POANSON, SA_A075D241,
  PT190XX, RD17M5 refacute din geometria lor = identice, exceptand punctul de apropiere (IQ il pune altfel). `WireDialog`
  (app.wire_dialog, `open_wire`, HELP["wire"]): contur (exact_contours), kind, gaura S, intrare P (proiectata pe contur),
  origine, tehnologie (filtru tip), Adauga programe model, TT/TP/TN/punte/A + tbig, previzualizare. PostTab: masina "sodick"
  (b_drill/b_mill ascunse, b_wire, setarile Z ascunse), operatiile filtrate dupa masina, salvare .NC, fara simulator.
  Verificari `manual/verificari_sodick.py` 30/30 (modele INVENTATE in test + un program real daca exista copia locala);
  autotest "taiere cu fir (Sodick)"; imagini.py 182/182 invizibil. Manual: capitol nou (7d2), PDF / prezentarea NErefacute
  (lipsesc capturile pe acest PC); portabilele NEreconstruite (portabilele nu au biblioteca: Adauga programe model).
  DE VERIFICAT PE MASINA: sensul conicitatii, primul program (desenare traseu / proba fara eroziune).
- v4.81 (18.12.2026): Sodick - punctul de start scris de mana (cerinta: "punctul de start trebuie sa poata fi definit
  manual"; "programele vor fi toate pe originea G54"): WireDialog casete X / Y pentru gaura S si intrarea P (`sx/sy/px/py`,
  `_xy_entries`, `_xy_typed` = fata de originea G54 self.o, `typed_S` / `typed_P`, Enter / FocusOut; `on_origin` rescrie
  casetele, punctele raman pe desen); eticheta "Origine G54 (X0 Y0)". Programul ramane G54 G00 + G92 cu aceleasi cote.
  CONICITATE: `op["tup"]` (inlocuieste tbig) = mai mare SUS (G51/G52 = partea de sus a firului, manual SPW; TN poate fi sub TP,
  ex. TN 0 = fata de jos); `on_tech` pune bifa dupa tcode-ul modelului. MACRO PLACA ACTIVA (cerinta: "2 macrouri: partea
  dreapta spre masa si inclinarea in sus / inclinarea spre masa"): cadrul 4 in WireDialog, `plate` none/jos/sus, `pv` h /
  alfa / z, `rtech` (matrite conice), `plate_planes` -> jos: TP = z + h, TN = z + H, sus; sus: TP = z + H - h, TN = z, jos;
  `make_ops` -> [degajarea (tehnologia conica, A = alfa), partea dreapta (tehnologia de la punctul 2, A 0, TN z)], aceeasi
  gaura (ca SA_A075D241: FIG-1 conica TP 7 TN 21, FIG-2 dreapta). `apply` intoarce LISTA operatiilor. verificari_sodick 38/38,
  imagini.py 182/182, autotest TOTAL OK. Fereastra 800x880 (ceruta 757 px).
- v4.82 (18.12.2026): Sodick din BAZELE DE CONDITII ale masinii (cerinta: "postprocesorul e praf"; analiza IQ in Desktop\Sodick_programe\ANALIZA_IQ.md). `SODICK_CONDDB` (copia G:\users\Cond_DB), `sodick_db_dir/_set_dir` (sodick_setari.json), `sodick_db_parse` (cheia menu: mat 0-1, th 2-3, shape 4, noz 5, cnt 6, wire 7-8, dia 9-10, fluid 11, bloc 17-22), `sodick_db_load`, `_sod_vel` (CUTVEL = floor(media*10+0,5)/10), `sodick_db_tech` (1ST ALL/REMAIN, 2ND RECIPROCATE, CUT OFF; CSP = Ø + grosime 6 cifre + shape+1 + noz+1). WireDialog: `src` db/model, `build_db`, `db_refresh` (liste in cascada, th >= TT), `dbtree` = numarul de treceri, `m00`, degajarea = bloc cu 1 trecere. start_block rescrie grosimea din CSP. verificari_sodick 53/53 (baza INVENTATA; GAURA_POANSON din baza reala = identic exceptand apropierea). NErulate: imagini.py, autotest, make_proceduri, manual PDF. De analizat: tutorialul IQ (Downloads\videoplayback.m4v, ~19:45).
- v4.83 (18.12.2026): CANAL TROCOIDAL (postprocesor Fidia; cerinta: "butonul de frezare trocoidala pentru un canal alungit";
  fereastra cere Ø, nr. dinti, materialul sculei). Sectiunea "# ==== canal trocoidal" inainte de PocketDialog: `slot_from_segs`
  (2 centre de arc cu 180°, aceeasi raza, linii paralele la W/2), `tslot_levels` (prima trecere = restul, apoi cate ap),
  `tslot_plan` (r = W/2 - adaos - R, s0 = -W/2 - R - r - TSLOT_SIG = coborare in afara capatului de intrare, s1 = Ls inchis /
  Ls + W/2 strapuns, N par din toleranta de coarda), `tslot_xy`, `tslot_rough_pts`, `tslot_finish_segs` (pereti +-(W/2 - R),
  capat inchis = arc CCW -> G03), `_lin` / `_fx`, `tslot_time`, `_mill_tslot_blocks` (G01 sau FOR %1..%9 / ENDFOR cu
  COS / SIN in grade sau radiani; `s["no_for"]` -> G01: pus de heidenhain_program si fidia_sim_data). Op kind "trslot" in
  MILL_KIND / MILL_SHORT ("Troc.canal"), campuri F (bucla, pe centru = F tais x r/(r+R)), FR, FF, FA, vf, fmt, deg, plan.
  `TslotDialog` (app.tslot_dialog, `open_tslot`, buton "◎ Canal trocoidal…" in PostTab langa Frezare, HELP["tslot"];
  auto_pick = canalul selectat sau singurul din desen; capete A/B pe desen). Tutorial nou (54) + voce. Verificari
  `manual/verificari_canal_trocoidal.py` 22/22 (FOR interpretat = G01 punct cu punct). Autotest TOTAL OK. Manual (cap. 12) +
  proceduri + prezentare refacute. imagini.py NErulat. Generatorul de sine statator: ..\CNC_Fidia\canal_trocoidal.py.
  NECONFIRMAT pe masina: sintaxa ISOGRAPH (atribuirea %n=, X%6, unghi grade/radiani, N la liniile FOR).
- v4.84 (18.12.2026): CONSTRANGERI + tangente + latenta. (1) Tangentele fara constrangeri: `_enforce_tangents` cauta linia
  tangenta si la pozitia NEMUTATA (pred(A), pred(B) sau A, B) - la schimbarea distantei dintre centre (capatul 2 / simetric)
  cercul se muta, linia nu (era tangenta pierduta). (2) Tab "📐 Constrangeri" (`CstrTab`, `app.cstr_tab`, in left_nb dupa
  Macro, buton "cstr" in panel_btns; `panel_current` / `show_panel` stiu "cstr"). Sectiunea "# ==== constrangeri geometrice"
  inainte de MacroTab: XDATA `CID_APPID` "DXFMGR_CID" (identificator stabil, se copiaza cu e.copy()) si `CSTR_APPID`
  "DXFMGR_CSTR" pe primul element ("tip|uid2|seg1|seg2|uidAxa|segAxa|semn"); tipuri tan / par / perp / sym. `cstr_all`,
  `cstr_prim`, `cstr_error`, `cstr_check`, `cstr_carry` (operatiile care refac elemente fara XDATA: uid + lista trec pe
  elementul nou cel mai apropiat - apelat in UndoList.append), `cstr_solve` (variabile = puncte comune o data, centre, raze;
  ecuatii: constrangeri, tangentele existente la imbinari, cote (toate, apoi doar impuse + keep_dims), puncte fixe;
  `_solve_min_move` = Gauss-Newton cu deplasare minima ponderata + pas amortizat; ponderi: active 1e9, `free` 1, restul 1e9 -
  reincercat cu restul liber), `cstr_apply_solution` (copii + unlink, poliliniile cu bulge, cotele Ø/R si cele cu puncte
  mutate le urmeaza). App: `cstr_add` (b se aseaza dupa a), `_cstr_watch` (UndoList.append -> after_idle `_cstr_run`:
  modificarile intra in ACEEASI inregistrare Ctrl+Z; imposibil -> undo + mesaj), `cstr_delete`, `cstr_reapply`,
  `draw_cstr` (simboluri doar ecran), `cstr_tan/par/perp/sym` (tutorial). `_pick_raw` = click-ul neagatat. (3) Latenta:
  `_motion_evt` / `_motion_flush` (miscarile comasate in after_idle, doar ultimul eveniment; flush la press / release /
  scroll / tastare / caseta). Verificari `manual/verificari_constrangeri.py` 26/26; restul verificarilor + autotest corecte.
  Tutorial nou (55) + voce. Manual (8.8) + proceduri + prezentare (slide Cotare) refacute; imagini.py NErulat.
- v4.85 (18.12.2026): cerinta "la perpendicular nu pastreaza punctul de intersectie; daca nu exista, cel imaginar":
  `cstr_solve(..., pivots=True)` adauga la par / perp `_pin_line` (dreapta prin P + capetele la aceeasi distanta de P =
  rotire rigida) pe AMBELE linii; P = `_line_cross` (intersectia dreptelor infinite) la perp, `_line_pivot` (capatul legat
  de alt element, altfel mijlocul) la par / linii paralele; fara solutie -> reincercat cu pivots=False. Pragul de
  "element schimbat" 1e-7 (deriva rezolvitorului ~4e-9 rescria referinta). Caseta Offset: `OffsetBox.open(..., target)` +
  `_fig_box` (pixelii figurii + copiei) -> candidati dreapta / stanga / jos / sus / colturi, cel fara suprapunere si mai
  aproape de cursor. verificari_constrangeri 29/29, caseta 40/40, intindere 23/23, profil 27/27, cota_desen 20/20, autotest OK.
- v4.86 (18.12.2026): cerinta "la un dxf din baza constrangerile nu functioneaza" (PPSP1.dxf: numai POLYLINE 2D, R12;
  click pe contur -> "Nu e niciun element"). POLYLINE acceptat in `CstrTab.ref_at`, `cstr_solve`, `cstr_carry`,
  `_cstr_watch`; scrierea prin `_poly_vertices` / `_poly_new_vertices` (pozitiile din `moved`, bulge din primitiva noua
  potrivita dupa perechea ORDONATA de capete; polilinie-cerc = mutare + scalare rigida). In rezolvitor arcele cu acelasi
  (centru, raza) au variabile comune (`circ`), polilinia inchisa numai din arcele unui cerc = "C" (rigid), raza cu
  pondere 1e9 (se schimba doar prin ecuatii). verificari_constrangeri 31/31.
- v4.87 (18.12.2026): ZONA DE VALORI SUB DESEN (cerinta: "renuntam la casetele care se plimba dupa mouse, o zona jos de casete
  conform elementului ales"). `self.input_zone` (tk.Frame in `right`, intre toolbar si canvas, inaltime fixa 44, fond
  DynInput.BG, `pack_propagate(False)`) + `self.iz_idle` (text de asteptare) + `App.iz_refresh()`. `DynInput(self,
  input_zone)`: un rand (titlu | campuri | indicatie); `place` = pack in zona, `hide` = pack_forget, `follow_mouse` nu
  mai face nimic, `side` ramane (1, 1). `OffsetBox(self, input_zone)`: un rand (DISTANTA, FATA DE, PARTEA, Aplica, ✖,
  info); `open` = pack (fara calcul de pozitie). `DimInline` ramane peste textul cotei. Eticheta proprietatilor:
  dreapta-jos. Testele: desenul e cu 44 px mai scund -> verificari_caseta (move(0, 80), test 12 = caseta in zona),
  verificari_intindere (vedere mai lata), verificari_constrangeri. Slide 5b fara captura veche "caseta" (doar text).
- v4.88 (18.12.2026): TRIM PE POLILINII (PolP1P3: cerc = POLYLINE din 2 arce, canal din 4 segmente). `trim_poly_walk`
  continua taietura peste varfurile fara taietor pe segmentele vecine (gasite geometric, nu dupa index - arcele sunt
  normalizate CCW); bucla completa = o singura taietura -> mesaj "mai trebuie o taietura". `merge_chains` uneste
  lanturile care se ating (altfel conturul inchis redeschis devenea 2 entitati). `_cstr_remap_segs` (din cstr_carry)
  renumeroteaza segmentele din constrangeri dupa Trim (aceeasi structura = neschimbat). Solver: capatul liniei tangente
  ramane pe cerc (`stay_on`). cstr_error intoarce None la tipuri nepotrivite. Teste in verificari_constrangeri (34).
- v4.89 (18.12.2026): TIMPI ESTIMATI in postprocesoare. `MACH_TIME` (rapid, schimbare scula), `fmt_time`,
  `nc_blocks_time` (simuleaza blocurile Fidia G00/G01/G02/G03/G23, I J absolute), `drill_op_time` (G82-G86 analitic),
  `op_time` (frezarea prin `fidia_mill_blocks` cu no_for=True -> si Fermat). Rapid 15 m/min la ambele (spus de
  utilizator). SODICK FARA TIMP (utilizatorul: avansul e adaptiv, timpul nu e liniar - nu-l estima). Comentarii TIMP
  ESTIMAT in fidia_program / heidenhain_program, coloana Timp in lista PostTab (`op_time_text`, gol la fir).
  Teste: verificari_canal_trocoidal (28).
- v4.90 (18.12.2026): PRELUNGIRE LA TANGENTA. `_xsect` (curbe infinite, folosit de extend_to / extend_pair) cerea
  discriminant >= -1e-12 absolut -> la tangenta cu rotunjiri (mai ales R mare) nu gasea punctul. Acum ca seg_arc:
  distanta centru-dreapta h, toleranta 1e-7 x R, la tangenta un singur punct. Cerc-cerc: toleranta 1e-7 x R (si in
  arc_arc). Test in verificari_constrangeri (35).
- v4.91 (19.12.2026): (1) CONSTRANGERI PE LINII DE CONSTRUCTIE: `cstr_ent_prims` (XLINE / RAY = ("L", p, p + 10 d)),
  `CSTR_TYPES` (+ INF_TYPES), `cstr_ent_ok` (profil / constructie / axa); `cstr_solve`: liniile infinite (`inf`) au variabile
  proprii (nu se leaga de capete, nu intra in tangent_links / _pin_line / pivotul intersectiei), in rezolvitor = doua puncte
  la +-D (2 x marimea desenului + 100) fata de piciorul perpendicularei din elementul cu care sunt constranse -> translatia e
  mutarea minima; scrierea inapoi: start = proiectia celui vechi pe linia noua. Ponderi: elementele de constructie 0,01;
  `_cstr_run` incearca intai cu free = elementele de constructie constranse (restul pe loc), apoi ca inainte. CstrTab:
  `_hilite` / `draw_cstr` pe toata vederea la linii infinite. (2) COINCIDENTA in panou: buton "⊙ Coincidenta (2 puncte)"
  (kind "coin", NU e constrangere pastrata), `CstrTab.point_at` (punct agatat + elementul prin el cel mai aproape de click,
  altfel proiectia pe element), `coin_picked`, `App.coin_move(P1, e1, P2, e2)`: constructie / axa = doar elementul, profil =
  `coinc_piece` (refuz daca e1 e in piesa); `cstr_coin`. (3) LINII INFINITE PARALELE CU AXELE: modurile "hxl" / "vxl" (in
  DRAW_ROW, DI_GENERIC), ▾ langa Linie (`line_btn`, `LINE_KINDS`, `line_menu`, `set_line_kind`, `line_hxl/vxl`),
  `add_axis_xlines(m, vals, rel)` (XLINE pe CONS_LAYER, un undo pe Enter, `_xl_last` pentru @), on_input: "10;25;-15",
  "@20"; click = prin punctul agatat; previzualizare in update_preview. Randul 2 = 1432 px. Tutoriale noi (2) + voce.
  verificari_constrangeri 45/45, celelalte verificari + autotest corecte; imagini.py: verificari noi adaugate, NErulat
  (ocupa ecranul). Manual (6.2, 8.8, 8.9, constructie) + proceduri + prezentare refacute. Portabilele NEreconstruite.
- v4.92 (19.12.2026): SELECTIA la Rotire / Rotire-copiere / Translatie / Oglindire (cerinta: "cand dau click pe un profil imi selecteaza doar elementul"): `toggle_select(x, y, single)` = ca `select_click` - click pe profil = `chain_of(..., stop=True)` (tot conturul legat), al doilea click il scoate, Ctrl+click (`ev.key` control) = un element; cote / texte / constructie cate unul. MODE_HINT actualizate. Verificari `manual/verificari_selectie.py` 17/17.
- v4.93 (19.12.2026): PRELUNGIRE / INTERSECTIE pe acelasi cerc / aceeasi dreapta (captura utilizatorului: contur exterior de stator din arce cu goluri; "nu intalneste limita"): `_same_geo(g1, g2)`, `_geo_pts` (capetele limitei in loc de intersectii) in `extend_to`; `_ext_plan` (extend2) -> `extend_to(P1, end1, [P2])` cand curbele coincid (al doilea ramane). Verificari in verificari_constrangeri (47). Segmentul din MIJLOCUL unei polilinii tot nu se prelungeste (doar primul / ultimul).
- v4.94 (19.12.2026): DEFINITIILE utilizatorului: PRELUNGIRE = traiectoria pastrata pana la primul element de desen intalnit (UN click, fara limita aleasa): `App._ext_bound` (toate primitivele GEOM + INF taiate la cons_box, fara COTE/TABEL; cache `_ext_cache` sters in render / collect_geometry), `_ext_auto` -> `extend_to(..., real_only=True)` (doar elemente reale; punctele din capatul curent sarite), `_ext_apply`; previzualizare la mouse fara click. INTERSECTIE = doua traiectorii prelungite pana se intalnesc (extend_pair, neschimbat; acelasi cerc -> primul pana la capatul celui de-al doilea). Tutorialul Prelungire cu un click (voce refacuta), imagini.py Ex2e / Ex11 fara al doilea click. Verificari `manual/verificari_prelungire.py` 10/10.
- v5.02 (02.01.2027): COPIE ROTITA (cerinta: "buton pentru copie a unui profil prin rotatie fata de un punct ales si la un unghi dat; profilul sa se miste cu mouseul, sa fie afisat unghiul, iar jos sa poata fi introdus"). Buton "⟲ Copie rotita" in Pozitionare (randul 1 = 1402 px), mod `rotang` in SEL_TOOLS / PICK_TOOLS / EDIT_ROW: xphase select -> center (`rotang_start`) -> angle; selectia facuta inainte de buton trece direct la punct (on_mode, pre_sel). `self.ra` = {ents, c, a0 = directia spre mijlocul gabaritului original, r, px, py}; `rotang_mouse` (grad in grad; exact pe punct agatat `_ra_snap`; Orto = 90; nodurile grilei ignorate), `rotang_angle` (campul fixat are prioritate), `rotang_put(ang)` (copie + `_import_new_ids`, un undo "replace"), `rotang_preview`, eticheta `_ang_lbl` (in `_overlay_arts`). DynInput: tip nou "rot" (camp "g"), centrul = "xy". GRILA oprita la pornire (`grid_on` False). AXE PE TOT ECRANUL (cerinta): `main_axis(e)` = "x" / "y" pentru liniile de pe AXE prin origine; nu mai trec prin Frontend, `draw_axes` le traseaza de la margine la margine (transform cu axa in fractii); entitatile din DXF / PDF neschimbate; `pick_entity` / `pick_line_prim` = distanta la toata dreapta (`axis_dist`); collect_geometry: intersectii pe axa lunga, fara agatare pe capetele axelor. Verificari: manual/verificari_copie_rotita.py 36/36, verificari_axe_grila.py 14/14. imagini.py se poate rula INVIZIBIL cu capturi reale: alpha 0 + PrintWindow in loc de ImageGrab. Portabilele NEreconstruite.
- v5.01 (28.12.2026): LINIE PARALELA (cerinta: "la linii adauga linie paralela cu o linie data indiferent ca e linie de constructie sau nu"). Mod `parl` in LINE_KINDS / DRAW_ROW / PICK_TOOLS / DI_GENERIC: `parl_pick` (orice linie, si XLINE / RAY / axa) -> `self.plr` = {A, B, t, at}; `parl_click` (al doilea click = punct agatat), `parl_input` (10;20, -10, s10; partea mouse-ului = `parl_side`), `add_parallels(ws)` (un undo "replace"; acelasi strat / culoare; axa -> strat 0), `parl_preview`. `parallel_line`, `line_offset_of` la nivel de modul. Verificari: manual/verificari_paralela.py 18/18. Portabilele NEreconstruite.
- v5.00 (26.12.2026): PREVIZUALIZARE LA DESCHIDE / IMPORTA + CERCURI DIN SEGMENTE (cerinte: "cercurile sint vazute ca polilinii, nu pot determina centrul lor"; "si la import si la open trebuie un preview"). Cauza: DXF-uri exportate cu cercurile ca LWPOLYLINE inchisa din 64 segmente drepte. (1) In sectiunea verificare DXF: `fit_circle`, `_facet_run` (varfuri pe cerc <= FACET_TOL 0,002, pasi egali <= FACET_STEP 15,5 grade, capetele pot fi mai scurte), `unfacet(verts, closed)` -> ("C", c, r) / ("P", varfuri bulge, nr) / None; `_facet_ends` prelungeste arcul pana la intersectia adevarata cu linia vecina (unde linia taia poligonul in mijlocul laturii); `poly_circle` (2 semicercuri), `round_items(e, two_arcs)` (nu atinge elemente cu CID / CSTR / ALEZAJ / SEP). Aplicat la `import_docs(..., arcs=True)` (bifa in ImportDialog, `rep["info"]`) si ca verificare "facet" in DXF_CHECKS (Curatare DXF). La Deschide desenul NU se modifica: bara de stare spune cate contururi sunt asa. (2) `pick_files(app, title, multi, ok, parent)` -> `FilePicker` (inlocuieste filedialog la Deschide / Importa / Adauga; lista, cautare, ordonare, foldere recente in `setari_locale.json` = DATA_DIR, NU in git; "Fereastra Windows" = cea nativa), `PreviewPane` (Canvas tk; `show_path` citeste in fir separat, ramane ultimul fisier cerut; `show_doc`), `preview_data(doc)`. In teste inlocuiti `dm.pick_files` (nu filedialog) si puneti `dm.DATA_DIR` pe un folder temporar. verificari_import 45/45. Captura noua deschide_dialog.png. Portabilele NEreconstruite.
- v4.99 (26.12.2026): IMPORT PE DESENUL CURENT (cerinta: "buton de import dxf sau pld ca sa pot cupla mai multe dxf-uri pe un desen"). Buton "📥 Importa" in grupul Fisier (HELP["import"]; randul 1 = 1302 px) -> `App.import_files` (alegere multipla) -> `ImportDialog` (`app.import_dialog`; `items` = [(cale, doc)], `how` langa / origine, `gap`, `conv`) -> `App.import_docs(items, how, gap, conv)` -> dict ok / err / note; un undo "replace". `import_doc(tdoc, sdoc)` = `ezdxf.xref.load_modelspace` (KEEP), blocurile cu acelasi nume redenumite `_2`, tinta R12 -> sursa trecuta prin `r12export.convert` (altfel LWPOLYLINE / SPLINE se pierd la salvare), nu aduce AXE / TABEL_GAURI / puncte fixe (acestea ar declansa `_fix_rollback`); `_import_new_ids` = CID / CSTR / ALEZAJ / TABEL noi pe fiecare copie. `unit_factor` dupa $INSUNITS. Tutorial nou (`demo_import`). Verificari `manual/verificari_import.py` 22/22 + 17 fisiere reale. imagini.py 194/194, capturile refacute toate (noi: import_dialog.png, import_desen.png); `Driver.grab` ridica fereastra si scoate -topmost dupa captura, iar inainte de tutoriale.png se ascund ferestrele lasate de demonstratii (acopereau captura). Portabilele NEreconstruite.
- v4.98 (24.12.2026, DESKTOP-E07CDQ5): `cstr_solve` refuza solutia cu cerc / arc turtit la raza 0 (linia tangenta mutata prin centru; `_cstr_run` anuleaza operatia cu mesaj). imagini.py: doua verificari vechi puse la punct (Trim peste varfuri din v4.88; Coincidenta + tangenta), capturi noi `elice_dialog.png`, `gauri_profil_dialog.png`. Manual PDF REFACUT cu capturile complete; cele 3 imagini `simulator_*.png` NU se fac din imagini.py (pe acest PC au fost scoase din PDF-ul v4.95 si puse in manual/img).
- v4.97 (24.12.2026, DESKTOP-E07CDQ5): FREZARE ELICOIDALA + GAURI PE PROFIL (cerinta: "foloseste descrierea Isographului pentru a imbunatati dxf_managerul"; manualul Isograph tradus e in `..\Manuale traduse Fidia\`). DrillDialog: `HELIX_OPS` HEL / FRF dupa `FIDIA_CYCLES` (`DRILL_ALL`, `HELIX_KIND`, `helix_op`), operatii `kind` "hel" / "frf" in `MILL_KIND` (campuri `pts`, `dh`, `D0`, `ae`, `fin`, `vs` / `P`, `d`, `Ds`, `npass`, `left`), scrise de `_mill_helix_blocks` (din `fidia_mill_blocks`) numai cu G03 / G23 CCW: merg singure in Klartext (CP IPA), timp si simulator. `helix_radii`, `thread_mill_radii` (treceri radical(k / n)); F = avansul la tais, in program e cel al centrului. `profile_points(segs, closed, mode, val, start, off)` + `ProfileHolesDialog` (`open_profile_holes`, meniul ▾ Cerc, `app.phole_dialog`). Tutoriale + voce noi (actiunea "callin"). Verificari `manual/verificari_elice.py` 69/69 (interpretor G-code propriu). imagini.py invizibil 188/190 (aceleasi 2 greseli vechi ca la v4.96). Manual PDF si prezentarea NErefacute (lipsesc capturile pe acest PC); portabilele NEreconstruite. Neincercat pe masina.
- v4.96 (22.12.2026): OFFSET PROFIL DESCHIS + INCHIDEREA DUPA RACORDARE / TESIRE (cerinta: "la profil deschis offsetul e tot timpul in exterior; dupa tesiri / racordari profilul ramane deschis"). `chain_dist`, `offset_side_of(segs, closed, p)` (compara distanta la doua copii la +-eps), `App.offset_side_at` (None la <= 1,5 px = chiar pe linie), `offset_quick_d` (distanta tastata fara minus -> partea mouse-ului, doar profil deschis), `OffsetBox.auto_side` (partea dupa click; `off_side_prev` = partea de refacut la urmatorul element), `pick_side` (click pe gol cu caseta deschisa = schimba partea, nu mai inchide caseta), `side()` (-5 in caseta = partea opusa). `App.corner_items(groups, extra, V)` comun la apply_fillet / corner_click: lant inchis -> o singura LWPOLYLINE / POLYLINE inchisa (acelasi strat / culoare, fara CID / CSTR / SEP pe elemente), polilinia deschisa ramane polilinie, liniile deschise raman separate, segmentele de lungime zero din colt dispar (varful dublat lasa conturul DESCHIS cu 0 capete). Verificari `manual/verificari_colturi_offset.py` 37/37; imagini.py 185/187 (2 greseli dinainte, la fel in v4.95: "Trim pe dreptunghi", "Coincidenta: punct pe linia infinita"). Manual PDF si prezentarea NErefacute (lipsesc capturile pe DESKTOP-E07CDQ5); portabilele NEreconstruite.
- Lista procedurilor (06.12.2026): `manual/make_proceduri.py` + `manual/proceduri_text.py` -> `Proceduri_DXF_Manager.pdf` (80 pagini: 220 functii, 26 clase, 477 metode, grupate pe sectiunile "# ====" din program; fiecare cu semnatura, linia, descrierea si tabelul parametrilor: nume, implicit, explicatie). Toate procedurile au descriere si toti parametrii explicatie.
- v4.32 (04.12.2026): Tabel gauri editabil - HoleDialog: `dec` Spinbox 0-8, `h` (marime text, A-/A+ = `scale_table(1/1.25 | 1.25)`), `on_format` -> `apply_to_table` (reface tabelul din desen pe loc, undo "replace"). `ovr` {(x, y) round 4: {"d"/"f": text}} = valori scrise de mana; `cell(i, col)`, `set_cell`, `edit_selected` (fereastra `edit_win`), `reset_selected`, dublu click / click dreapta in Treeview. XDATA titlu: dupa cele 6 valori vechi (1040, h) + (1000, "OVR|c|x|y|text"); `load_settings` le citeste. Celulele Ø/Filet se latesc dupa text. App: `hole_table_at(x, y)` - click dreapta (fara mod) pe LINE/TEXT din TABEL_GAURI deschide fereastra, numarul gaurii = randul selectat. Excel neschimbat (valori numerice).
- v4.29 (02.12.2026): `_add_lwpolyline_any` inlocuieste global `BaseLayout.add_lwpolyline` (dupa importuri): in desen R12 (dxfversion <= AC1009) face `add_polyline2d` xyseb (atribute doar `_R12_ATTRIBS`). Cauza: c1jos.dxf (R12) - Dreptunghi dadea "LWPOLYLINE requires DXF R2000". Codul care citeste polilinii trebuie sa trateze si POLYLINE (`points()`, `is_closed`). Detectia canalului (`pl.dxftype() != "LWPOLYLINE"`) nu recunoaste canalele din R12.
- v4.30 (02.12.2026): Filet pe desen - `ThreadDialog.start_place('click'|'box')` seteaza `app.thread_place` (tratat in on_press/on_release/update_preview, oprit de cancel_pick/on_mode/close). `place_points` inlocuieste POINT-ul sau transforma cercul cu centrul acolo; `place_box` ia POINT-urile si cercurile cuprinse complet (dedupe concentrice). `make_holes` sterge la acelasi centru arcul FILET, cercul cu xdata si nota veche (TEXT pe COTE la offsetul asteptat). Teste: `Driver.view` largeste acum si Y cand aspectul taie X (Ex2h pornea fereastra in afara desenului); Ex2d -12 asteapta colturi ascutite (v4.28); tutorialul Sterge cu fereastra face Ctrl+Z la final.
- v4.31 (02.12.2026): `concentric_inner()` in `hole_rows` - la cercuri concentrice (toleranta 1e-4) ramane doar cel mai mic diametru; afecteaza Tabel gauri si Gaurire (aceeasi numerotare). `find_holes` neschimbat.
- v4.28 (02.12.2026): `offset_chain`: arcele cu raza noua <= 1e-9 sunt sarite (`collapsed`), vecinii se intersecteaza -> colt ascutit (c1.dxf: racordari R0,02, offset -0,15 era refuzat). Mesaj doar daca nu ramane nimic sau dispare arcul de capat la lant deschis. Test: poligonul din entitate cu `ezdxf.path.make_path(e).flattening()` (order_segments+segs_xy pe POLYLINE dadea poligon invalid).
- v4.27 (02.12.2026): `join_many` rescris pe imperechere: primitive de lungime <= 1e-9 ignorate; perechi de capete <= tol sortate dupa distanta, fiecare capat cu cel mult un partener (`mate`), lantul se parcurge pe perechi (nu mai depinde de `_order_chain`); ramificatie = 3+ capete la <= 1e-6 (`exact`, componente unite si prin `same`). `_close_gaps(chain, closed, tol)` scos din `_order_chain`; linii paralele (< 0,5 grade) decalate > 1e-4 -> segment de legatura inserat. Caz real: c1.dxf (arc degenerat, racordari R0,02, 4 goluri ~1 mm) -> 1 contur inchis la tol 1,1.
- v4.26 (02.12.2026): on_release join/erase: punctul final din pixeli (`transData.inverted()`) daca butonul e eliberat in afara axelor. `on_delete_key` (bind `<Delete>`): sterge `self.sel`, ignorat in campuri/tabele, dar merge din `cmd_entry` gol. Test: entitatile scoase raman `is_alive` - verificati apartenenta la modelspace.
- v4.25 (02.12.2026): `prims_bbox(prims)` = gabarit EXACT (arce: capete + cadrane). GridDialog: `self.box` din `prims_bbox` (era prim_xy(P, 72) -> cerc Ø10 = 9,9951; utilizatorul: "astea trebuie sa fie precise"). `self.holes` (piesa = numai cercuri): gap implicit False, baza = centrul cercului (la un singur cerc); implicit gap = False si la alte piese. Etichete "Pas X (centru la centru)". Nu folositi poligoane aproximative pentru valori numerice.
- v4.24 (02.12.2026): `fidia_program` - cerinta utilizatorului: dupa M06 T / S M03 (M19) / M08 urmeaza DIRECT blocul G8x complet pe prima gaura (fara G00 X Y / G00 Z intre ele); apoi doar coordonatele care se schimba (X sau Y singur; dublura sarita); sfarsit operatie: G80 / M09 / M05 pe randuri separate (nu mai e G00 Z final M05).
- v4.23 (02.12.2026): `INF_TYPES = ("XLINE", "RAY")` peste tot unde era doar XLINE; `inf_prim(e, box)` (RAY = de la start); `xline_dist` tine cont de RAY. Trim: `trim_inf` (XLINE/RAY taiata la `cons_box` -> `trim_prim`; capetele de pe marginea box-ului = infinit -> item ("XL"/"RAY", punct, directie) in `_create_item`, altfel LINE; atributele pastrate). `_cutters` include liniile infinite. PDF NEregenerat.
- v4.22 (02.12.2026): Prelungire - `_ext_to_boundary` (limita = orice GEOM_TYPES + XLINE, fara COTE/TABEL; XLINE taiata la `cons_box`); `_ext_plan` la extend2: daca al doilea click nu e un element prelungibil (`_ext_pick` da mesaj/None: cerc intreg, polilinie inchisa, XLINE) -> se prelungeste doar primul pana la el. `_ext_pick` accepta si elementele de constructie. PDF NEregenerat.
- v4.21 (02.12.2026, la fabrica): elementele de constructie NU mai trec prin Frontend-ul ezdxf (filter_func cu `is_cons_entity`; ezdxf deseneaza XLINE doar ca segment scurt ~20 mm) - `draw_cons()` in `render` le traseaza (`App.CONS_COLOR` albastru, linie-punct, XLINE taiate la `cons_box`, scalex/scaley=False). Sterge: fereastra ca la Uneste (`_jbox` comun join/erase in on_press/on_release) -> `box_entities(p0, p1)` (toate tipurile; XLINE doar la dreapta->stanga; cote/texte dupa bbox) + `erase_box`; preview: obiectul atins evidentiat / dreptunghiul ferestrei. Tutorial "Sterge cu fereastra". PDF NEregenerat.
- v4.20 (02.12.2026, la fabrica): POSTPROCESOR Fidia (centru vertical BHE2211, manual `Mdo2491_v6.1.0_CNC_EN.pdf`, cap. 2.1.5 cicluri fixe G80-G86, pag. 65-79; exemplu program pag. 117). Panoul din stanga e acum `self.left_nb` (ttk.Notebook): tab "Baza desene" (vechiul `left`) + `PostTab` (`self.post_tab`: setari z0/zs/zend/smax, material, racire, comentarii, CLFINCR incremental, numerotare N; lista `app.post_ops`; program in Text; Salveaza .nc CRLF ASCII / Copiaza). `DrillDialog` (`app.drill_dialog`, `open_drill`): 1) pozitii bifate (Treeview, `pos` StringVar sincron cu bifele, `hole_rows`/`hole_origin`/`hole_table_settings` = aceeasi numerotare ca Tabel gauri - HoleDialog le foloseste si el), 2) ciclu `FIDIA_CYCLES` cu explicatii, 3) scula `TOOL_TYPES` + `PIECE_MATERIALS`, 4) parametri; `cut_data` (Vc/f orientative, G84 F = S x pas cu `tap_speed`), `fidia_program(ops, setari)`, `fidia_op_coords` (R/E absolute sau incrementale), `nc_num`, `ro_num`, `order_nearest`. Bloc: `F.. G8x X Y Z(ciclu) R E [D la G83] [L la G84 rigid] H`, apoi X Y, G80, M06 Tn / S M03 (M19 la tarodare rigida) / M08 / G00 Z final M05, M30. Alt desen -> fereastra Gaurire se inchide (`_post_doc_changed`). Tutorial "Gaurire G8x" (Masina; `post_new_program`). Manual: text v4.20 + 6 verificari noi in imagini.py, PDF NEregenerat (manual/img nu e in git - la fabrica nu exista imaginile; --imagini ocupa ecranul). Faze urmatoare posibile: alte operatii (frezare contur/pocket) in acelasi tab.
- v4.19: ordinea in `edit_dimension` (cota unghiulara): `_free_arm_edit(attached=True)` (linia PORNESTE din varf, varful e pe alt element al profilului) -> `_disc_notch_edit` -> `_free_arm_edit` -> `_angular_edit`. Cauza: segment de cerc (arc 218°) + linie din varf -> latura profilului era luata drept crestatura si se rotea ea. Manual v4.19 (127/127), PDF NEregenerat.
- v4.18: `_free_arm_edit`: linia poate fi LEGATA de profil in varf (capat comun, latura rupta in V, varf de polilinie) - se cere doar ca celalalt capat sa fie liber; capatul din V nu intra in `moved`. Manual v4.18 (126/126), PDF NEregenerat.
- v4.17: Cota unghiulara profil - linie LIBERA: `_free_arm_edit` (latura = LINE ale carei capete nu sunt legate de alt element; se roteste doar linia in jurul varfului, cotele legate de capete o urmeaza, cele impuse blocheaza) - ordinea in `edit_dimension`: `_disc_notch_edit` -> `_free_arm_edit` -> `_angular_edit`. `_notch_feature` cere acum ca arcele marginii discului sa acopere >= 180° (altfel racordarile unui profil erau luate drept disc si profilul se modifica). Manual v4.17 (125/125), PDF NEregenerat.
- v4.16: Copiere in grila: `GridDialog(app, piece, dims, base)` (baza, coloane, randuri, pas X/Y sau distanta intre piese = gabarit + pas cu caseta `gap`, unghi, `skip` + tabel Treeview ca RotDialog, previzualizare punctata cu numere; `offsets` static; `app._last_grid`), mod `gridcopy` (in PICK_TOOLS) ales din ▾ Coincidenta (`set_grid_copy` -> `coinc_btn` text "⊞ Grila", value "gridcopy"); `grid_click` -> `grid_pick` (pe contur = `pick_entity`, altfel cel mai mic contur inchis care contine punctul; piesa prin `coinc_piece`; baza = punct agatat CO_PTS sau click-ul) -> `grid_apply` (un undo "replace"; pozitia 0 omisa = originalul sters). `on_mode` inchide `grid_dialog`. Manual v4.16 (124/124, captura grila_dialog.png), PDF NEregenerat.
- v4.15: Copiere prin coincidenta: sageata ▾ langa Coincidenta (`coinc_menu`, `set_coinc_copy`, `self.co_copy`, buton `self.coinc_btn` -> "⧉ Copiere"); acelasi mod `coinc`, `coinc_apply` -> `coinc_copies(mtxs, msg)` (adauga copii transformate, undo ("replace", [], added), `self.co` ramane aleasa, `co["n"]`); linia de comanda: @dX;dY fata de `co["last"]` (ultima copie), `@dX;dY*N` = N copii la pas egal; `mode_hint(m)`. Butonul "Desen nou" -> "🗋 Nou" (randul 1 = 1480 px). Tutorial nou (actiunea call `coinc_copy_on`). Manual v4.15 (120/120), PDF NEregenerat; varianta portabila stearsa de utilizator, NEreconstruita.
- v4.14: Paralel: faza 1 incearca `_inner_group(mijlocul laturii, punct departe)` -> contur interior (alezaj/buzunar): se roteste doar el (+ cotele din zona) in jurul `co["center"]` (centrul arcului cel mai mare sau centroidul); altfel `coinc_piece` ca inainte. Referinta: `_par_ref_co` (si linii libere din piesa: `_par_loose`, raman pe loc). Manual v4.14 (115/115), PDF NEregenerat; varianta portabila NU e reconstruita (e cea v4.13 - utilizatorul o testeaza).
- v4.12: `dim_upright(d)` (cota liniara cu unghi in (90, 270] -> unghi - 180; aliniata cu p1->p2 spre stanga -> se schimba p1/p2) apelat la inceputul `render()` pentru toate cotele, cele schimbate se redeseneaza (`override().render()`). Cauza: cote cu angle=180 (dupa rotire / oglindire) - ezdxf scrie textul in directia liniei. Manual v4.12 (114/114) regenerat 01.12.2026, fara istoric (istoricul in `Istoric_modificari.txt`).
- v4.11: Crestatura pe disc: in `edit_dimension` cota unghiulara (3p) incearca intai `_disc_notch_edit` (bratul = linie prin varf; `_notch_feature(items, arm)` = elementele legate de brat pana la arcele discului (raza maxima, acelasi centru C), exact 2 contacte; rotire cu +/-delta in jurul lui C aleasa ca unghiul nou sa iasa exact; arcele discului isi schimba capatul atins; cotele cu toate punctele pe crestatura se rotesc (`transform`), cota editata primeste varful nou = intersectia), altfel `_angular_edit` ca inainte. Manual v4.11 (113/113), PDF NEregenerat.
- v4.10: FASIE in `edit_dimension` (dupa candidatii single/symm, inainte de `_rigid_dim` pe celalalt capat): `band_list(pm, pf)` = [(pm, uo, delta), (taietura mai departe, uo, -delta)] la mijlocul dintre noduri; se evalueaza toate si se alege cea care schimba cele mai putine cote neimpuse (`alld`), apoi capatul ales, apoi cea mai apropiata. Mesaj "s-a mutat doar fasia". Manual v4.10 (112/112), PDF NEregenerat.
- v4.9: Cota liniara spre un contur interior: `_inner_group(pm, pf)` (contur inchis care contine pm pe margine sau ca centru de cerc, aflat in alt contur, pf in afara lui -> zona + elementele din el) si `_rigid_dim` (muta conturul interior intreg cu delta pe u daca respecta cotele impuse; cote: masurate in zona se muta, Ø/R si cele cu toate punctele in zona se muta intregi). In `edit_dimension`: intai `_rigid_dim` pe capatul ales (side 1/2), apoi intinderea; daca intinderea nu gaseste solutie -> `_rigid_dim` pe celalalt capat (`chosen == "rigid"`). Manual v4.9 (111/111), PDF NEregenerat.
- v4.8: Click dreapta in modul Selectare (on_press button 3, fara mod): fara selectie selecteaza conturul de sub mouse, apoi `props_menu(x_root, y_root)` (tk.Menu: randuri din `props_lines`, click = copiaza valoarea). `profile_props(ents)` (modul): componente legate dupa capete, `order_segments` + `chain_area` (arie exacta cu arce), cercuri = pi r^2, adancimea de incuibare (shapely) -> arie neta / exterior / gauri, perimetru, capete libere, gabarit. In teste `tk.Menu.tk_popup` se inlocuieste (altfel blocheaza). Manual v4.8 (110/110) regenerat 01.12.2026.
- v4.7: Paralel (mod `paral`, buton `∥ Paralel` in Pozitionare): `paral_click` (faza 1 `_co_element(points=False)` = latura dreapta -> `coinc_piece`, `self.co` kind "par"; faza 2 `_par_ref` = `pick_line_prim` sau XLINE), `par_angle` (|unghi| <= 90), rotire in jurul mijlocului laturii prin `move_entities`; `paral_preview`. Buton "⚙ Roata" (era Roata dintata) -> randul 1 1487 px.
- v4.6: Elemente de constructie: `cons_toggle` (buton `┄ Constructie` + ▾ `cons_menu` pe randul 4; `self.cons_inf` = linii -> XLINE, arce -> CIRCLE, pe `CONS_LAYER`; selectie numai constructie -> strat 0, XLINE raman), `is_cons_entity`, `xline_pd`/`xline_dist`/`clip_xline`/`cons_box`/`cons_prims`. Profil: mod `consprof` (`⬠ Profil`) -> `consprof_click` -> `region_profile(doc, pt)` (`split_prims` la intersectii exacte, shapely polygonize pe muchii discretizate cu capete canonice `cp`, fata cea mai mica ce contine punctul, muchiile pe inele dupa mijloc, `order_segments` -> LWPOLYLINE xyb / CIRCLE pe stratul 0). XLINE: `pick_entity` (distanta la dreapta), `select_click` (un element de constructie), `draw_selection`, agatare Int in `collect_geometry`. bbox ezdxf ignora XLINE; `ent_prims(XLINE)` = []. Randul 4: eticheta "Comanda:", caseta 26 -> 1489 px.
- v4.5: Tabel gauri: `regenerate` / `delete_table` (butoane in HoleDialog; tabelul = tot stratul TABEL_GAURI: `table_ents`, `table_pos` = coltul stanga-sus al cadrului; setarile pe textul titlului XDATA `HOLE_APPID` "DXFMGR_GAURI" (SETARI, origine, px, py, zecimale, grupare), `load_settings`; `insert_in_drawing(at, replace)` -> undo "replace"; a doua inserare intreaba Da=inlocuieste). Originea colt = bbox doar din `is_profile_entity`. Manual v4.5 regenerat (106/106). `imagini.py`: `Driver.grab` readuce fereastra pe ecran (deiconify/lift/topmost, asteapta sa fie afisata) si verificarea "Capturi de ferestre" pica daca o captura iese goala (GRABS).
- v4.4: Tabel gauri in desen = Nr., X, Y, Ø burghiu, Filet (`HoleDialog.thr` din `hole_threads(doc)`: cercul marcat XDATA `THREAD_APPID` "DXFMGR_FILET" de butonul Filet sau arcul FILET concentric; gaura simpla = rubrica goala). Excel neschimbat. Nota filetului: dreapta-jos fata de gaura. Manual v4.4 regenerat (103/103).
- Manual v4.3 (30.11.2026; `make_manual.py --imagini` ocupa ecranul cateva minute - intreaba utilizatorul inainte). Grupul Tehnologie (randul 3): `⊘ Filet` (`ThreadDialog`, `open_thread`: baza `THREAD_COARSE`/`THREAD_FINE`, `THREAD_DRILL` DIN 336, `THREAD_CLEAR` ISO 273, `thread_data`/`thread_parse`/`thread_for_hole`; transforma cercurile din `app.sel` in cerc burghiu + ARC 270° pe stratul `FILET` (in NON_PROFILE_LAYERS) + TEXT pe COTE; undo "replace") si `± Tolerante ▾` (`ToleranceDialog`, `tol_menu`, `tol_mean_copy`). Date ISO 286: `IT_TABLE`, `SHAFT_ES`/`SHAFT_EI`/`SHAFT_EI_RS`, `iso_fit(spec, size)` (regula Δ pentru K M N P R S), ISO 2768 `iso2768`. Cote: DimEditDialog TOL[3]/[4] = ISO 286 / ISO 2768, XDATA `TOL_APPID` (`tol_tag`/`tol_info`), abaterile se recalculeaza in `edit_dimension` din valoarea cotei; `App.dim_tol(d)` = (sup, inf). `tol_mean_copy`: copie prin write/read, cotele marcate XDATA "DXFMGR_MEDIE", `edit_dimension(side="2")` + impuse temporar, 3 treceri, la final toleranta ± simetrica. Bara: padding butoane (3, 2); etichete "Tutoriale", "Manual", "Intersectie"; randuri 1464 / 1446 / 1483 / 1407 px. Tutorialele: ("click", x, y, "control") = Ctrl+click. Cota liniara/aliniata: click pe o latura dreapta (fara agatare pe punct, sau agatare "Mid") -> `dim_on_segment` ia capetele. `_dim_scope(g)` refacut: conturul INCHIS din care face parte elementul atins de capatul cotei (nu cel mai mare contur din jur -> chenarele nu mai prind tot desenul); daca un contur contine ambele capete, doar el; plus tot ce e in el.
- Teste fara ecran: in scripturile de test `app.attributes("-alpha", 0.0)` si `messagebox.ask*` inlocuite (utilizatorul lucreaza in paralel). Verificarile manualului se pot rula invizibil cu scratchpad `run_checks.py` (IMG redirectat, ImageGrab fals).
- v4.1: Cota liniara editata intinde doar piesele ei (`stretch_prep` pe lista restransa, cotele impuse si cotele altor piese nu se ating; fara piesa gasita = tot desenul).
- v4.0: Poligon regulat (`PolygonDialog`, `open_polygon`, buton `⬡ Poligon` la capatul grupului Desenare, randul 2 ~1480 px): `regular_polygon(n, dia, inner, cx, cy, rot)` (rot 0 = latura de jos orizontala), `polygon_data`.
- v3.9: Cotele alezajului cu pana sunt parametrice: XDATA appid `KEY_APPID` ("ALEZAJ", uid, rol P/D/B/T, std) prin `key_tag` / `key_info`; `key_geom` citeste parametrii din contur (merge dupa mutare/rotire); `edit_dimension` -> `_key_group` / `_key_edit` (reface conturul, muta defpoint-urile cotelor); DimEditDialog.load ascunde optiunile capat / raza la ele.
- v3.8: Alezaj + canal de pana (`KeyDialog`, `open_key`, buton `⌀ Alezaj+pana` in Macro): `KEY_STD` (DIN 6885-1) / `key_std`, `key_profile(dia, b, depth, cx, cy, ang)` (depth>0 butuc t2, <0 arbore t1), cote automate, inlocuieste cercul selectat (undo "replace"); tutorial cu actiunea ("call", metoda). Butoanele barei: `width=0`, padding (4, 2) -> randul 1 ~1492 px, randurile 2/3 ~1404/1412 px (loc pentru ~90 px). "Export profil DXF" -> eticheta "Export profil".
- v3.7: Tabelele din desen (tabel gauri, date roata) au XDATA DXFMGR ("TABEL", id) prin `tag_table`; `table_group` (dupa id sau, la tabelele vechi, cadrul de linii + textele din el), in modul Selectare `table_pick` / `table_preview` / `table_drop` (`self._tdrag`: tragere sau click + click), `move_entities` (folosit si de Coincidenta).
- v3.6: Coincidenta (`coinc`, grupul Pozitionare pe randul 1): `self.co`, `_co_element` (faza 1: End/Int/Nod/Cen = punct, altfel dreapta / arc), `coinc_piece` (cel mai mare contur inchis care contine elementul + tot ce e in el + cotele cu `dim_meas_points` in zona), `_co_target`, `line_align` (rotire minima + translatie perpendiculara), `coinc_apply` (undo "replace"); `pick_line_prim(excl=)`. Axe rosii (`AXES_COLOR`), marja 0,3·L+25. Salveaza ca e in sageata ▾ (`save_menu`); butoanele Coordonate / Roata dintata fara "…". Randul 1 are acum ~1496 px - bara e PLINA pe toate randurile: un buton nou cere comasare (meniu ▾) sau un rand nou.
- v3.5: Casete Axe (`show_axes`, `add_axes`/`remove_axes`, strat `AXES_LAYER`="AXE" in NON_PROFILE_LAYERS si exclus din `_cutters`) si Cote (`show_dims`, filter_func in `render`; PDF-ul are mereu cotele); Bisectoare (`bisect`, `bisector`, `self.bis`). Tabel gauri e in grupul Macro (randul 1). Latimi bara: randul 2 ~1484 px, randul 3 ~1492 px - butoanele noi merg pe randul 1. Tutorialele au si actiunea ("check", var, valoare, metoda).
- v3.4: Uneste refacut: selectie cu fereastra in modul `join` (`_jbox` in on_press/on_release, `join_box`, `join_click`, `join_all`) -> `JoinDialog` (`clean_overlaps`, `join_many`, `_order_chain`: golurile <= toleranta, coltul linie-linie la intersectie). Tutorialele au actiunea ("drag", x0, y0, x1, y1).
- Anterior v3.3: Bara: grupul Ajutor (Tutoriale, Manual PDF) e pe randul 3,
  care are acum 1492 px (randul 1 are ~1340 px liberi pentru butoane noi). Manual PDF: `open_manual`
  cauta `MANUAL_NAME` langa program sau in `manual/`. `join_group` (contur legat, toleranta `join_tol`
  implicit 0,01, T = tot desenul); offset simetric (s5 / ±5 / +-5, `offset_sym`,
  `offset_plans`); Tutoriale (F1, grupul Ajutor): `TUTORIALS` (pasi +
  actiuni de demonstratie) si `TutorialDialog` (demo pe desen nou, Incearca singur); la un instrument nou
  adaugati si tutorialul lui. Anterior: oglindire cu click pe o linie = axa
  (`mirror_axis_line`; click pe capat/intersectie/centru = punct ca inainte); Translatie (`move`, `TransDialog`,
  `do_translate`: dX, dY sau 2 puncte, 0 copii = mutare); canal alungit drept / pe cerc (`slot`, `slotarc`,
  `slot_straight`, `slot_arc` -> LWPOLYLINE cu bulge; buton Canal + ▾ si taburi in fereastra Coordonate);
  linii subtiri albastru inchis (BAR_LINE) intre grupurile si randurile barei. Anterior: frezare trocoidala pe profil (TROCOIDAL, o polilinie,
  canal exterior/interior/stanga/dreapta/centrat); pocket cu minim 0,1 mm intre portiunile traseului
  (POCKET_MIN_GAP, `_separate` local la strangulari), o intrare / o iesire, cel mai mare pas care curata tot;
  Trim pe polilinii; sincronizare program + desene (sincronizare.py). Anterior: prelungire, origine tip
  masina-unealta, etichete agatare, centre temporare, offset cu semn, cercuri tangente, rotire cu tabel.
- Idei deschise: cerc transparent la simbolul originii; varianta .exe.

## Simulator 3D Fermat WFT 13 (14.12.2026)
- `simulator_fermat/` = copie locala a artifactului claude.ai "Simulator WFT 13" (slug 862e912a-aed8-421f-b4a4-4afaddcd1660):
  `index.html` + `masina-wft13.json` (modelul 3D al masinii). MODELUL NU E IN GIT (cerinta 15.12.2026: depozitul demo-vasile e
  PUBLIC; modelul vine din GibbsCAM) - e in .gitignore; copia e in depozitul PRIVAT `VasileSp/simulator-wft13`;
  `sincronizare.py` il readuce dupa pull din copia de pe Desktop sau din `..\simulator-wft13\`. Nu-l adaugati inapoi in git. Pornire: dublu-clic pe `Simulator_WFT13.bat`
  (server local python pe portul 8613 + browser; deschis direct ca fisier, modelul 3D nu se incarca). three.js vine de pe
  CDN (jsdelivr) -> trebuie internet. Daca artifactul se schimba, se descarca din nou ambele fisiere aici - ATENTIE: index.html are
  adaugata local (v4.69) citirea programului Klartext de la DXF Manager (genNC, parseH, loadH); se refac la o descarcare noua.
