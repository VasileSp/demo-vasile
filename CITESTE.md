# modelare3d

Modelare 3D pentru partea tehnologica, pornind de la desene DXF.

## Pe calculatorul de la fabrica
Prima data (trebuie Python 64 bit si Git), in folderul dorit:

    git clone -b modelare3d https://github.com/VasileSp/demo-vasile.git modelare3d

apoi dublu-clic pe `Instaleaza.bat` (bibliotecile). Dupa aceea, ultima versiune se ia cu `Sincronizeaza.bat`.

Trimiterea pe GitHub este automata dupa fiecare commit (`.githooks/post-commit`, activat de `Instaleaza.bat` sau de
`Sincronizeaza.bat`, o data pe fiecare calculator).

## Folosire
Pornire: `Modelare3D.bat`.

1. **Import DXF** - unul sau mai multe desene, in planul XY (sageata de langa buton: XZ sau YZ).
2. Clic pe un profil: pe linia lui sau in interior (se alege cel mai mic profil de sub cursor).
3. **Extrude** - distanta si directia, apoi Enter sau OK. Se extrudeaza numai profilul ales; restul ramane desen 2D.
   Daca exista deja corpuri, programul cere **baza**: clic pe o suprafata plana a unui corp (paralela cu desenul) sau,
   din lista Baza, planul desenului ori un plan la o cota. Daca noul corp atinge altele, alegeti daca **se uneste** cu
   ele sau ramane separat.
   **Mai multe forme deodata** (la Extrude si la Gol): Ctrl + clic pe fiecare, inainte de comanda sau in timpul ei, ori
   butonul **Mai multe forme** din panou si apoi clicuri simple. Inca un clic pe o forma o scoate. Fiecare forma apare
   separat in arbore; la modificare, bifa **Se schimba toate...** le tine impreuna.
   **Revolve** - roteste profilul in jurul unei axe din planul lui: clic pe o linie din desen (si pe o latura a profilului) sau pe
   o muchie de corp, ori din lista Axa: prin doua puncte, X sau Y. Unghiul: 360 = corp intreg. Profilul poate atinge axa,
   dar nu o poate trece. Gauri, unire si copiere merg ca la Extrude.
4. **Gol** - scoate dintr-un corp o forma: un contur din desen sau marginea altui gol. Programul intreaba ce fel de gol este:
   - **Gaura de stanta** (orice forma): portiune dreapta, apoi aceeasi forma largita pe unghi pana jos;
   - **Gaura de stift** (cerc): cilindru de sus pana jos;
   - **Gaura de surub** (cerc), M3 - M22: pentru tarod (diametrul burghiului), de trecere, sau de trecere cu lamaj pentru
     cap imbus. Cotele vin din tabel si se pot schimba;
   - **Alt gol**: drept sau conic (se largeste ori se ingusteaza), strapuns sau pana la o adancime. La un cerc, lista **Peretii** are si
     toate gaurile din meniul Gauri; la cele de surub cercul da numai locul, iar surubul se alege liber, din tabel.
   Unghiul se masoara pe un perete. Golul porneste de pe fata de sus; clic pe alta suprafata sau butonul **Din partea
   cealalta** schimba asta.
5. **Gauri** - pune gauri direct pe un corp, fara cerc desenat. Se alege felul (simpla, stift, surub pentru tarod / de
   trecere / cu lamaj, stanta rotunda), apoi clic pe suprafata plana din care porneste. Locurile se dau prin clic pe
   puncte (centru, mijloc, capat; inca un clic scoate gaura) sau prin coordonate si **Adauga**. Coordonatele se masoara
   de la originea piesei; cu butonul **Masurat de la** se alege alt punct. Se pot pune mai multe gauri odata.
6. **Text** - scrie pe piesa. Textul se scrie in caseta din stanga, apoi clic pe suprafata (plana) unde vine mijlocul lui; alt clic il
   muta. Gravat sau in relief, font, inaltimea literelor, adancimea, rotirea. Dublu-clic in arbore = se modifica.
7. **Ansamblu** - montaj din mai multe piese `.m3d`, intr-o fereastra separata (vezi mai jos). Din sageata butonului: monteaza un corp
   pe altul in aceeasi piesa. Clic pe un element al piesei (cerc, muchie, varf, suprafata), apoi pe locul
   unde vine, pe alt corp sau in desenul 2D. Piesa se muta acolo; se adauga reguli pana este fixata, apoi OK.
   Exemplu: centrul unui cerc pe centrul altui cerc, apoi o muchie pe o muchie. Corpurile trebuie sa fie separate.
8. **Culoare** - clic pe un corp, apoi butonul Culoare (sau clic dreapta in arbore).
9. **Sterge 2D** - clic pe formele de sters din desen, apoi Sterge. Corpurile facute din ele raman. Formele se aduc inapoi
   din panoul desenului (clic pe desen in arbore).
10. **Axe** - clic pe un punct (centrul unui cerc, mijlocul unei linii sau muchii, un capat): se traseaza doua axe prin el,
   paralele cu X si Y. Clicul pe un cerc ia centrul lui, iar cel pe o linie, mijlocul ei.
11. **Copiere** - o forma 2D, un corp sau un gol. Asezarea:
   - **In linie** - cu un pas pe X, Y (si Z);
   - **In cerc, in jurul unui punct** - clic pe punct, apoi numarul de copii si unghiul dintre ele;
   - **In oglinda, fata de axe** - clic pe axa sau pe un punct; fata de axa paralela cu X, cu Y sau de amandoua (3 copii);
   - **Simetric, fara oglindire** - copia vine in locul simetric, dar nu este intoarsa.
   Golul copiat taie toate corpurile pe care le intalneste in locul nou.

12. **Desen tehnic** - face singur plansa piesei: vederile de care este nevoie (dispunere europeana), sectiunea A - A prin
   gauri (in trepte daca trebuie), axe, cote, notele gaurilor ("2 x M8 x 15 adanc"), vederea izometrica, chenar si indicator.
   Formatul si scara se aleg singure. In stanga se pot schimba: corpul (sau toate), formatul, scara, vederile, sectiunea, liniile
   ascunse, cotele si datele din indicator; masa se socoteste din material. Rotita mareste, tras = muta, dublu-clic = toata foaia.
   **Salveaza DXF** (piesa 1:1, cotele raman cote si se pot muta in DXF Manager sau alt CAD) si **Salveaza PDF**.
   Tabul **Cote**: **Orizontala**, **Verticala**, **Aliniata** (doua puncte sau o linie), **Unghiulara** (doua linii), **Diametru**, **Raza**
   (un cerc), apoi clic unde sa stea cota. **Origine**: clic pe punctul de la care se masoara; cotele in coordonate si tabelul se refac de
   acolo. **Tabel gauri**: numeroteaza gaurile rotunde si le scrie in tabel cu X, Y, diametru si observatii (din sageata butonului:
   grupate dupa diametru). Cotele puse de mana si tabelul se muta prin tragere. **Sterge** scoate orice cota sau nota, si pe cele puse de
   program; din sageata lui se aduc inapoi. Esc renunta, Del sterge cota aleasa, Ctrl+Z anuleaza. Toate raman in fisierul piesei.
   Tabul **Vederi**: **Traseu sectiune** - clic pe rand pe punctele prin care trece sectiunea, apoi clic dreapta sau Enter; treptele le pune
   programul (din sageata butonului: bucati oblice, sectiunea pe vedere noua, sau taiata numai intre capete). **Sectiune partiala** -
   clic pe rand in jurul zonei de taiat, apoi clic dreapta sau Enter; daca programul cere, clic pe alta vedere, pe unde trece planul. **Detaliu** - clic in centru, apoi la marginea
   cercului: ce este in el apare marit alaturi (scara, din sageata butonului). Se muta tragand de titlu si se pot cota.
   Desenul nu se schimba singur dupa ce a fost salvat: dupa o modificare a piesei se apasa din nou butonul.
   Tolerantele, rugozitatile si tratamentele nu se pot ghici din corp: se adauga pe DXF.

Butoanele de mai sus sunt in tabul **Piesa**. Celelalte taburi:

- **Planuri** - planul in care se deseneaza si se importa (scris jos, in dreapta): XY, XZ, YZ, **Plan paralel** (la o
  distanta) **Plan inclinat** (la un unghi, in jurul unei axe) sau **Plan pe suprafata** (clic pe o suprafata plana a unui corp;
  planul merge cu ea cand piesa se modifica). La cel paralel si la cel inclinat, clic pe un punct: planul trece prin el. **Alege planul**
  da lista planurilor facute, iar **Vedere pe plan** priveste drept planul ales.
- **Figuri 2D** - **Linie**, **Dreptunghi**, **Cerc**: clic in desen sau valorile scrise si Enter. Mouse-ul se agata de
  puncte si de linii. La Linie, Esc termina linia inceputa, inca un Esc termina comanda. **Trim**: clic pe bucata de linie
  care trebuie sa dispara (se vede cu rosu). **Desenare complexa** deschide DXF Manager cu proiectia corpurilor pe planul de
  lucru (liniile albastre sunt numai repere). Se deseneaza acolo, apoi **Salveaza**: desenul apare in 3D, bun pentru
  Extrude sau Gol. Se modifica din arbore: clic dreapta, **Modifica in DXF Manager**.
- **Masura** - **Orizontala**, **Verticala**, **Aliniata**: clic pe doua puncte sau pe o linie intreaga, apoi unde sa stea
  cota. **Unghiulara**: clic pe doua linii sau muchii drepte. Fara bifa "Cota ramane pe piesa", masura numai se arata.
- **Deplasare** - muta un corp (desenele raman pe loc): **Translatie** pe X, Y, Z; **Punct pe punct** - clic pe un punct al corpului, apoi unde
  vine: alt punct, o suprafata, oriunde in planul de lucru sau coordonate scrise; **Roteste X / Y / Z** - prin mijlocul corpului, prin origine
  sau printr-un punct ales; **Roteste pe o axa** - clic pe o muchie, o linie din desen, un cerc sau o gaura; **Asaza pe plan** - clic pe
  suprafata care vine pe plan. Corpul se vede mutat inainte de OK. Deplasarea ramane in arbore si se poate modifica (dublu-clic).

Cu mouse-ul pe o forma sau pe o muchie se vad punctele ei importante: cerc cu cruce = centru, triunghi = mijloc,
patrat = capat. Aproape de un punct apar numele si coordonatele lui.

In arbore: bifa arata / ascunde, dublu-clic modifica, clic dreapta redenumeste sau sterge.
Mouse: stanga tras = roteste, dreapta sau mijloc tras = muta, rotita = mareste la cursor.
Taste: E Extrude, R Revolve, G Gol, A Axe, L Linie, D Dreptunghi, C Cerc, T Trim, Del sterge, F incadreaza, Esc renunta, Ctrl+Z / Ctrl+Y anuleaza / refa, Ctrl+1..4 vederile, Ctrl+5 vedere pe plan, Ctrl+D desen tehnic.

Piesa se salveaza in fisier `.m3d` (contine si desenele). Corpurile vizibile se exporta STEP din meniul Fisier.
Desenele si piesele NU se sincronizeaza prin Git, fiindca depozitul este public.

## Ansamblu din piese
1. **Adauga piese** - una sau mai multe piese `.m3d` (sau trase in fereastra). Prima ramane fixata.
2. **Potrivire** - clic pe un element al piesei care vine (suprafata, cerc, muchie, varf, axa unei gauri), apoi pe locul lui de pe alta
   piesa. Piesa se asaza imediat; felul se poate schimba in stanga (Coincident, Concentric, Insertie, Paralel, Perpendicular, Tangent,
   Distanta, Unghi, Blocat), la fel valoarea si sensul (Intoarce). Urmatorul clic incepe alta potrivire; Enter = gata, Esc = renunta.
   Vine piesa aleasa prima, cu ce este prins de ea, si se roteste numai cat cere potrivirea. Daca este deja prinsa si nu mai ajunge, vine
   cealalta. O piesa fixata nu se misca.
   Doua suprafete care privesc in aceeasi parte (de exemplu sus si sus) vin la nivel; altfel se lipesc, iar piesa aluneca pana cand se ating,
   cat mai aproape de locurile pe care ati dat clic. Intoarce schimba intre la nivel si lipite.
   Pentru un bolt in gaura: marginea de sub cap, apoi marginea gaurii = Insertie.
3. **Copiere** (C) - piesa aleasa in arbore, inca de cateva ori: **In linie** (pasul pe X, Y, Z), **In cerc, in jurul unui punct** (clic pe un
   cerc, o gaura, un colt; apoi numarul si unghiul), **In oglinda** sau **Simetric** fata de axe. Copiile se vad inainte de OK si raman piese
   libere. **Inca una** pune piesa o data, alaturi.
4. **Muta** / **Roteste** - se trage piesa cu mouse-ul; potrivirile raman. In arbore scrie cate miscari libere mai are.
5. **Actualizeaza** (F5) - dupa ce o piesa a fost modificata si salvata. Dublu-clic pe piesa in arbore o deschide in program.
6. Se salveaza ca `.m3a`, cu piesele inauntru; Fisier > Exporta STEP da tot ansamblul.
