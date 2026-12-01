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
- Programul se extinde, nu se rescrie (un singur fisier `dxf_manager.py`).
- Dupa modificari: `python -m py_compile dxf_manager.py`; copia de pe Desktop se actualizeaza prin
  `sincronizare.py` (nu mai e nevoie de copiere manuala).
- Bara de instrumente are 4 randuri si trebuie sa incapa in ~1500 px (verifica `manual/img/bara.png`).
- **NU reconstrui varianta portabila fara acordul utilizatorului** (o testeaza; cerinta 01.12.2026).
- **Varianta portabila (.exe, fara Python) - FACUTA (v4.13)**: `python portabil/build_portabil.py` -> PyInstaller
  onedir (`--contents-directory biblioteci`, `--collect-data/-submodules ezdxf`, intermediare in `..\_build_portabil`)
  -> `Desktop\DXF_Manager_Portabil\` (DXF_Manager.exe, biblioteci\, date\desene.db + date\desene\, export\, manual\,
  exemple\, CITESTE.txt) + .zip; datele existente din folderul portabil NU se suprascriu. In program: `FROZEN`,
  `BASE` = folderul exe-ului, `DATA_DIR` = BASE\date (doar la exe). Verificare fara ecran:
  `DXF_Manager.exe --autotest raport.txt` (si `python dxf_manager.py --autotest ...`). Doar dependinte care se pot
  impacheta (vezi `requirements.txt`). La o schimbare importanta: reconstruiti varianta portabila.

## Testare
- Testele GUI se fac simuland evenimente matplotlib (`MouseEvent` pe `app.canvas.callbacks.process`) si
  `app.cmd.set(..); app.on_input()` pentru linia de comanda; `messagebox` se inlocuieste in teste.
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
