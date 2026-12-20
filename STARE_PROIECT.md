# Generator NC placă activă – Sodick ALC600G (electroeroziune cu fir)

Ultima actualizare: 2026-12-20. Stadiu: **direcție nouă – fișier IQ generat de DXF Manager; aștept mostre IQ de pe mașină.**
Următorul pas: la fabrică, cu HDD-ul vechi al mașinii conectat pe USB.

## Direcție nouă (2026-12-20): IQ-ul mașinii + fișier IQ din DXF Manager

- Folosim softul **IQ de pe mașină** (are baza tehnologică proprie: condiții C, offseturi H, treceri);
  DXF Manager generează doar **fișierul IQ** cu forma plăcii active.
- „Se pierd segmente” peste 1° = deplasarea conului d = H·tan α (20 mm: 1° → 0,35; 2° → 0,70; 3° → 1,05 mm)
  depășește razele interioare mici / segmentele scurte. Remediu: conturul conic strâns cu m și
  **rotunjit la R ≥ H·tan α + rezervă**, segmente scurte unite, spline → arce.
- Conturul final (poanson + joc) pentru trecerile drepte; trecerea conică cu planul de programare la h.
- **Blocat până la mostre:** 1–2 fișiere IQ salvate de pe mașină (ideal unul cu conicitate).
  Formatul IQ nu se ghicește. De verificat și: import DXF în IQ, setare tip colț la conicitate.
- Variantă intermediară oferită (export DXF cu cele 2 contururi) – amânată.
- **Mașina/IQ știe forme diferite sus și jos** → metoda preferată pentru con: calculăm noi
  ambele contururi (sus = la planul h, conturul final strâns cu m și rotunjit; jos = același
  contur deplasat cu (T−h)·tan α, element cu element, același număr de elemente).
  Controlul nu mai calculează conicitate → nu are ce segmente să piardă; unghiul nu mai e limitat la 1°.
  De aflat din mostră: cum definește IQ planurile (înălțimi) și perechile de elemente sus/jos.

## Problema

- Mașina: Sodick **ALC600G** – foarte precisă mecanic; softul de programare e slab.
- Folosire: producție de **ștanțe de ancoșat** (tole). Problema e la **placa activă**.
- Lipsește un macro „de ștanță” ca la Agie: formă cu **porțiune dreaptă** (înălțime de tăiere h)
  urmată de **conicitate** pentru degajarea deșeului.
- Softul actual refuză conicități > 1° („se pierd segmente”).
- Forma conului NU contează (pe acolo cad deșeurile). Contează: porțiunea dreaptă exactă și
  **jocul de tăiere** față de poanson (poansonul = forma de bază).

## Soluția convenită

### 1. Două etape: conic întâi, drept după
1. **Trecerea conică**: unghi α (2–5°), **planul de programare/pivot la adâncimea h** sub fața de lucru;
   contur = conturul final strâns spre interior cu adaos m (0,05–0,1 mm).
   Sub pivot gaura se lărgește (degajare), deasupra e puțin mai mică; miezul cade în jos.
2. **Trecerile drepte** (rough + skim-uri) pe conturul final, cu condițiile C și offseturile H
   din baza tehnologică. Sub pivot firul trece prin gol; deasupra scoate doar o pană de
   m + h·tan α (ex. h = 4, α = 2° → 0,14 + m). Dacă pana < fanta (~0,3 mm la fir 0,25),
   se erodează complet, fără inel de scos.

### 2. Ocolirea „se pierd segmente”
- Segmentele se pierd la colțuri/arce interioare cu rază < deplasarea conului la ghidaje.
- Generatorul **rotunjește conturul trecerii conice** (offset interior + exterior,
  rază minimă R ≥ distanța până la ghidaj × tan α) → controlul nu mai are ce elimina.
- Alternativă: program pe 4 axe XY/UV calculat de noi (de verificat ce acceptă controlul).

### 3. Jocul de tăiere
- Placă activă = contur poanson **lărgit spre exterior cu jocul pe parte**
  (colțurile convexe primesc rază = jocul, corect tehnologic).
- Poanson = contur de bază, G41/G42 inversat. Placă de ghidare / port-poanson = bază + jocul lor.
- Toate din **același DXF** → fără nepotriviri.

### 4. Program
- Python, ca DXF Manager; ideal **modul „Placă activă” integrat în DXF Manager**
  (desenele sunt deja acolo → program NC la cerere, pentru scalarea proiectării).
- Intrare: DXF poanson, grosime placă, h, α, joc pe parte, gaură start, nr. treceri,
  condiții C / offseturi H, punte de prindere.
- Ieșire: fișier .NC + previzualizare 2D/3D.
- Prima probă pe o piesă simplă (pătrat / o ancoșă) pe material de test.

## Ce am găsit în acest folder (`Desktop\Sodick`)

Nu sunt postprocesoare: sunt **bazele de date tehnologice ESPRIT** pentru wire EDM Sodick
(XML, 92 fișiere, Metric + Inch). **Nu sunt urcate pe GitHub** (sunt ale furnizorului;
există în instalarea Esprit). Scripturile de citire sunt în `instrumente\`.

- Structură: Fluid → WireDiameter → WireMaterial → WorkpieceMaterial → Thickness →
  MachiningType (**Die / Punch**) → NozzlePosition → Condition (1Time/2Times/3orMore) → FinishRy.
- Pe fiecare: treceri Startup, Rough, Skim1..Skim7 cu **Offset (H)**, **Feedrate** și **CutData**:
  `Cx;trecere;flag;ON;OFF;IP;HRP;MAO;SV;V;SF;C;PIK;CTRL;WK;WT;WS;WP;offset;...`
  (numele coloanelor deduse, **neconfirmate** – de verificat pe un program real).
- Exemplu: fir 0,25 alamă, oțel 20 mm, Die, 6 treceri, Ry 1,6:
  offset 0,227 → 0,162 → 0,145 → 0,138 → 0,132 → 0,130 → 0,129.
- **Nu există fișier pentru ALC600G.** Cel mai apropiat pare `SL400G SL600G` (control „SL”,
  generator SPW, fir Hayabusa) – nesigur.
- Nimic despre conicitate și nimic despre formatul programului NC (antet, G/M).

## De făcut la fabrică

1. Conectat **HDD-ul vechi al mașinii** (înlocuit la update) pe USB:
   - doar ca disc de date, **nu boot, nu rulat .exe**, „Continue without scanning”;
   - de pus doar-citire, apoi copiat ce e util în `Desktop\Sodick\HDD_masina` (lucrăm pe copie).
   - Căutat: programe NC (mai ales cu G51/G52), tabele condiții C / offseturi H,
     fișiere de configurare (model + versiune control), manuale.
2. Un **program NC real** pentru ALC600G (ideal unul de placă activă cu conicitate).
3. **Postprocesorul Esprit** pentru Sodick (`.asc` / `.pst`, în folderul Esprit).
4. Ce bază de date e selectată în Esprit pentru ALC600G.
5. Numele controlului + o condiție C de pe ecranul mașinii (pentru confirmarea coloanelor).
6. Valori uzuale: grosime tablă ștanțată, joc pe parte, h, α.

Apoi: generator → probă → integrare în DXF Manager (+ manual și prezentare actualizate).
