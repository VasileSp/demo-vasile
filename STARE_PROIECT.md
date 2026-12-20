# Cuptor impregnare AHT 7500-gk 2 (53-11396) – starea proiectului

Ultima actualizare: 2026-12-20. Fișierul acesta ține minte ce s-a lucrat, ce s-a decis și ce mai e de
verificat, ca lucrul să poată continua pe orice calculator (inclusiv cu Claude, care îl citește la pornire).

## Instalația, pe scurt
- Uscător cu cameră Airtec AHT 7500-gk 2, pentru Cummins (piese impregnate, bobinaje generatoare).
- Arzător pe gaz **Br.1, Weishaupt WG30, 300 kW**, putere reglată în 3 puncte (servomotor „+”/„−”).
- Ventilatoare: recirculare M1, M2 (15 kW, soft-startere), evacuare M3 + clapetă motorizată Y3 (Joventa).
- **PLC Moeller Easy 800** (A1 = 821-DC-TCX, A2.1 = extensie 620-DC-TE, A2 = afișaj MFD):
  pornire/oprire, supraveghere, post-ventilare 30 min, cărucior (convertizor FU1), lămpi, claxon.
- **Regulator de program JUMO IMAGO 500 (N1)**: In1 = sonda **B10 aer recirculat** (valoarea reglată),
  In2 = sonda **B20 obiect** (condiții program). Înregistrator JUMO Logoscreen nt (A100), Modbus cu IMAGO.
- Schema electrică: **06-11396-00** (E-Plan).

## Concluzii tehnice stabilite
- **Puterea arzătorului o reglează automat IMAGO** (Regulator 1, PID în 3 puncte cu pas), după **B10**.
  Operatorul alege doar consemnul (manual) sau programul (automat). Nu există trepte fixe.
  - 2:7–2:8 → T8 = „+” (servomotorul deschide); 3:5–3:6 → T7 = „−” (închide).
- **LK1**: contactul 2:5–2:6 oprește arzătorul la consemn + 5 °C (repornește sub consemn + 4 °C).
- **Lanț de eliberare arzător T1–T2 (serie)**: K11 (Easy Q4) · N1 2:5–2:6 (LK1) · K7 (STB B7 cameră) ·
  K8 (STB B8 arzător).
- **Easy → IMAGO**: S1→K100→Bin.1 start program, S2→K101→Bin.2 anulare, S3→K102→Bin.3 manual/automat.
- **IMAGO → Easy**: 1:5–1:6→R8 program pornit, 1:7–1:8→R9 program terminat, 3:7–3:8 (SK1)→R10 clapetă.
- **Biții SK din program**: câmpul „Steuerkontakte 8...1” (JUMO pag. 27) → **SK1 = cifra din dreapta (LSB)**.
  Programul 01: segm. 1 = 00000111 (SK1+SK2+SK3), segm. 2 = 00000010 (SK2).
- **SK1** = clapeta de evacuare deschisă. **SK2/SK3** = așteptare / salt de segment la B20 = 150 °C (LK2).
  **SK4/SK5** = la fel, la 100 °C (LK5). SK2–SK5 rămân în IMAGO, nu ajung la Easy sau la arzător.
- Releele interne IMAGO se notează după borne (N:5–N:6), nu K1…K10, ca să nu se confunde cu K7/K8 STB.

## Documente făcute
Sincronizate pe GitHub (ramura `cuptor-impregnare`):
- `Tutorial IMAGO 500/` – configurarea ieșirilor IMAGO pentru arzător (cod 0002, Regulator 1 3Pkt.Schritt,
  ieșiri binare 2/8/3/9, LK1 tip lk5), parametri, verificare, intrarea PT100 + recalibrare, depanare,
  test pe banc. Completat (pag. 11–17): intrări binare + ieșirile 1/7, sonda B20 + LK2/LK5 (lk7),
  SK1–SK5 (două variante posibile de legare), Geber + Programul 01, simbolurile Br.+/Br.− (Reglerbild 1),
  refacere după resetare, erorile din „Procedura_Reprogramare…v2.pdf” (adusă din afară, NU se sincronizează).
  PDF generat din `make_tutorial.py`.
- `Schema bloc IMAGO-Easy-Arzator/` – schema bloc de interacțiune (pag. 1) + tabele semnale, secvența
  în automat, defecte (pag. 2). PDF generat din `make_schema_bloc.py`.
- `Biti SK si sonda B20/` – biții SK8…1 (SK1 = LSB) și unde acționează în schemă / pe contactele IMAGO;
  sonda B20: montaj, conectare In 2, Analogeingang 2, LK2/LK5, legare SK2–SK5, programe noi, test pe banc.
  PDF generat din `make_sk_b20.py` (2026-12-20).
- `sincronizare_fabrica.bat` / `.ps1` / `sync_pull.ps1` – sincronizare automată pe calculatorul din fabrică.

Doar pe calculatorul de birou (NU sunt pe GitHub – conțin documentația furnizorului, tradusă):
- `E-Plan/AHT-7500-gk_RO.pdf` – schema electrică cu inscripțiile în română, aceeași formă ca originalul.
- `E-Plan/AHT-7500-gk_RO_Traducere_si_Schema_Logica.pdf` – tabele de traducere pe foi, I/O, schemă logică.
- `IMAGO 500 - traducere RO/` – manualul JUMO IMAGO 500 tradus (90 pag.), BDA cap. 6 tradus,
  manual scurt de utilizare IMAGO pentru acest cuptor.

## De verificat pe aparat (deschis)
- [x] Pragul **LK2** = 150 °C. „170 °C” din captura BDA pag. 31 este consemnul segmentelor Programului 01.
- [ ] Cum sunt legate SK2–SK5 de LK2/LK5 (formule Logik sau Funktionssteuerung) – nedocumentat.
- [ ] Funcția ieșirii 1 (1:5–1:6, „Programm Start” → Easy R8) – nu există semnal direct în IMAGO; de citit.
- [ ] Copie a configurației cu programul Setup JUMO (cablu 70/00301315 sau USB 70/00456352).
- [ ] Configurația reală IMAGO: Regulator 1 → Eingänge → **Istwert = Analog.Ein. 1 (B10)**.
- [ ] Configurația existentă a ieșirilor binare și LK1 comparată cu tutorialul (fotografiați înainte de modificări).
- [ ] Logica Easy (eliberare K11 după debit aer, oprire la ușă deschisă, oprire la sfârșit program) e
      **dedusă din cablaj**, programul Easy nu a fost citit.

## Cum se lucrează
- Calculator birou: se modifică documentele, se fac commit + push pe `cuptor-impregnare`.
- Calculator fabrică: o singură dată `git clone -b cuptor-impregnare https://github.com/VasileSp/demo-vasile.git`,
  apoi dublu-click pe `sincronizare_fabrica.bat` → pull automat la logare și din oră în oră.
  Nu modificați fișierele pe calculatorul din fabrică (pull-ul s-ar opri).
- Un folder nou se sincronizează doar dacă e adăugat în `.gitignore` ca `!/<folder>/`.
