# modelare3d

Modelare 3D pentru partea tehnologica, pornind de la desene DXF.

## Pe calculatorul de la fabrica
Prima data (trebuie Python 64 bit si Git), in folderul dorit:

    git clone -b modelare3d https://github.com/VasileSp/demo-vasile.git modelare3d

apoi dublu-clic pe `Instaleaza.bat` (bibliotecile). Dupa aceea, ultima versiune se ia cu `Sincronizeaza.bat`.

## Folosire
Pornire: `Modelare3D.bat`.

1. **Import DXF** - unul sau mai multe desene, in planul XY (sageata de langa buton: XZ sau YZ).
2. Clic pe un profil: pe linia lui sau in interior (se alege cel mai mic profil de sub cursor).
3. **Extrude** - distanta si directia, apoi Enter sau OK. Se extrudeaza numai profilul ales; restul ramane desen 2D.
   Daca exista deja corpuri, programul cere **baza**: clic pe o suprafata plana a unui corp (paralela cu desenul) sau,
   din lista Baza, planul desenului ori un plan la o cota. Daca noul corp atinge altele, alegeti daca **se uneste** cu
   ele sau ramane separat.
4. **Ansamblu** - monteaza un corp pe altul. Clic pe un element al piesei (cerc, muchie, varf, suprafata), apoi pe locul
   unde vine, pe alt corp sau in desenul 2D. Piesa se muta acolo; se adauga reguli pana este fixata, apoi OK.
   Exemplu: centrul unui cerc pe centrul altui cerc, apoi o muchie pe o muchie. Corpurile trebuie sa fie separate.
5. **Culoare** - clic pe un corp, apoi butonul Culoare (sau clic dreapta in arbore).

In arbore: bifa arata / ascunde, dublu-clic modifica, clic dreapta redenumeste sau sterge.
Mouse: stanga tras = roteste, dreapta sau mijloc tras = muta, rotita = mareste la cursor.
Taste: E Extrude, F incadreaza, Esc renunta, Ctrl+Z / Ctrl+Y anuleaza / refa, Ctrl+1..4 vederile.

Piesa se salveaza in fisier `.m3d` (contine si desenele). Corpurile vizibile se exporta STEP din meniul Fisier.
Desenele si piesele NU se sincronizeaza prin Git, fiindca depozitul este public.
