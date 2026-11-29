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
  - textul in `manual/make_manual.py` (sectiunea potrivita), `VERSIUNE` crescuta, rand nou in `ISTORIC`;
  - daca s-a schimbat comportamentul: exemplu / verificare in `manual/imagini.py` (conduce programul real,
    verifica numeric si face capturile in `manual/img/`);
  - rulare: `cd manual` apoi `python make_manual.py --imagini` -> toate verificarile trebuie sa fie corecte;
    PDF-ul se copiaza si in `~/Desktop/DXF_Manager/` daca folderul exista.
- Programul se extinde, nu se rescrie (un singur fisier `dxf_manager.py`).
- Dupa modificari: `python -m py_compile dxf_manager.py`; copia de pe Desktop se actualizeaza prin
  `sincronizare.py` (nu mai e nevoie de copiere manuala).
- Bara de instrumente are 4 randuri si trebuie sa incapa in ~1500 px (verifica `manual/img/bara.png`).
- **Tinta finala: .exe care ruleaza fara Python** (PyInstaller). Doar dependinte care se pot impacheta
  (vezi `requirements.txt`). De rezolvat la impachetare: `BASE` (inceputul lui `dxf_manager.py`) vine din
  `__file__`; cand e "frozen" trebuie `os.path.dirname(sys.executable)`.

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
- Pocket: shapely; traseu pe stratul `POCKET`, rezerva 0.003 mm fata de pereti.

## Stare (actualizati la sfarsitul fiecarei sesiuni)
- Manual v2.5 (29.11.2026), 54/54 verificari. Trim pe polilinii (raman polilinii, latura netaiata se elimina);
  pocket: cel mai mare pas care curata tot (bisectie) + strategie cu treceri intermediare, se pastreaza cel mai
  scurt traseu; legaturi la GAP 1e-3 de alte treceri. Sincronizare program + desene (sincronizare.py). Ultimele adaugiri: pocket cu insule ca O SINGURA polilinie
  deschisa, continua, fara intersectii (arbore de treceri, ocoluri dus-intors in sens opus, pas micsorat
  uniform), prelungire (la element / la intersectie), simbol origine tip masina-unealta, etichete de agatare
  (End/Mid/Cen/Qua/Int/Tan/Grila), centre temporare 15 s, offset cu semn pe contur, cercuri tangente
  (2T+R, 3T), rotire cu tabel de pozitii.
- Idei deschise: cerc transparent la simbolul originii; varianta .exe.
