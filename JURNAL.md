# modelare3d - jurnal

Cele mai noi sus. La fiecare sesiune: ce a cerut utilizatorul, ce s-a facut, ce s-a hotarat, unde s-a ramas.

## 28.12.2026 - sincronizare automata (programul neschimbat, v0.20)

**Cerinta:** modelare3d pus si pe calculatorul acesta; modificarile sa se sincronizeze automat.

**Facut:** `.githooks/post-commit` trimite pe GitHub dupa fiecare commit; daca pe GitHub sunt modificari mai noi, le aduce intai.
`Instaleaza.bat` si `Sincronizeaza.bat` il activeaza; pe celalalt calculator se ruleaza `Sincronizeaza.bat` de doua ori
(prima rulare aduce versiunea noua a fisierului).

**Verificat:** pe un depozit de proba: trimitere simpla, modificari pe ambele calculatoare, conflict. Autotestul nu a fost rulat
(codul programului nu s-a schimbat).

## 27.12.2026 - v0.20 (Ansamblu: suprafetele potrivite chiar se ating)

**Cerinta:** nu merge ansamblul (situatia de pe ecran: polul fixat si pastila dintre poli, cu Coincident, Coincident, Paralel intre ele,
iar pastila statea departe de pol si cu 30 mm mai sus).

**Cauze gasite:** (1) Coincident intre doua suprafete le lipea mereu: sus pe sus intorcea piesa si o punea peste cealalta, nu la nivel;
(2) doua suprafete coincidente erau aduse numai in acelasi plan, oricat de departe una de alta; (3) la un clic pe o rotunjire, doua directii
aproape paralele puteau duce piesa la kilometri.

**Facut:** suprafetele care privesc deja in aceeasi parte vin la nivel, celelalte se lipesc; Intoarce schimba, iar panoul scrie cum sunt acum.
Daca suprafetele lipite (sau suprafata si muchia, muchie si muchie, cilindru tangent) nu se ating, piesa aluneca drept, cat o mai lasa
potrivirile, pana cand punctele pe care s-a dat clic ajung unul langa altul; daca se ating deja, nu aluneca. Daca sensul propus nu se poate, se
incearca singur celalalt. O asezare la distante uriase se refuza, cu mesaj.

**Hotarat (de confirmat de utilizator):** la nivel numai daca normalele sunt aproape la fel (sub ~25 de grade); altfel lipite.

**Verificat:** aceiasi pasi facuti cu mouse-ul, cu piesele utilizatorului: la nivel, lipita de pol, apoi bila in locas; asezata complet, fetele la
0,003 mm. Toate cele douazeci si patru de parti ale autotestului (1081 de verificari).

**Unde s-a ramas:** utilizatorul incearca v0.15 - v0.20. Ansamblul de pe ecranul lui nu era salvat.

## 27.12.2026 - v0.19 (Ansamblu: piesele nu se mai deplaseaza necontrolat)

**Cerinta:** potrivirea in ansamblu nu este corecta, piesele se deplaseaza necontrolat.

**Cauze gasite:** (1) calculul alegea drumul cel mai scurt amestecand rotirea cu deplasarea, deci piesa se si rasucea (6,6 grade la "gaura
pe gaura"); (2) daca piesa care vine era deja prinsa undeva, pleca cealalta: la o piesa pusa intre alte doua, al doilea capat muta piesa
vecina in loc sa o roteasca pe ea; (3) cand se schimba felul potrivirii, piesa pornea de unde o dusese felul dinainte, nu de unde era.

**Facut:** piesa se roteste numai cat cere potrivirea, restul este deplasare dreapta. Vine numai piesa care vine (prima aleasa), cu ce este
prins numai de ea; daca nu mai are cum, vine cealalta; toate se misca numai daca altfel nu se poate. Alt fel, alta valoare si Intoarce
pornesc de unde erau piesele la inceputul potrivirii. La Actualizeaza, piesele se aseaza pe rand, pornind de la cele fixate.

**Verificat:** toate cele douazeci si patru de parti ale autotestului (1071 de verificari); si un montaj cu doua piese ale utilizatorului,
prinse la ambele capete (abatere 0,001 mm).

**Unde s-a ramas:** utilizatorul incearca v0.15 - v0.19.

## 27.12.2026 - v0.18 (Deplasare; Copiere in ansamblu)

**Cerinta:** in programul principal un meniu de deplasare a formei 3D: translatie, rotatie, un punct al piesei adus intr-un punct din planul sau
din spatiul de lucru, rotatii in jurul axelor. In programul de montaj, si meniul de copiere.

**Facut:**
- Tabul si meniul **Deplasare**: Translatie (X, Y, Z), Punct pe punct (centru, mijloc sau capat de pe corp, dus in alt punct, pe o suprafata,
  oriunde in planul de lucru sau la coordonate scrise), Roteste X / Y / Z (prin mijlocul corpului, prin origine sau printr-un punct ales),
  Roteste pe o axa (muchie, linie din desen, cerc sau gaura), Asaza pe plan (o suprafata plana a corpului pusa pe un plan). Corpul se vede
  mutat inainte de OK. Fiecare deplasare este o operatie in arbore: dublu-clic o modifica, Del o sterge. Si din clic dreapta pe corp.
- Fereastra Ansamblu, butonul si meniul **Copiere** (C): in linie, in cerc in jurul unui punct, in oglinda si simetric fata de axe. Copiile se
  vad inainte de OK. Inca una a ramas.
- Mai iute: un corp numai mutat nu se mai imparte din nou in triunghiuri (placa cu 39 de gauri: 0,26 -> 0,05 s la fiecare cifra scrisa).

**Hotarat (de confirmat de utilizator):** desenele 2D nu se muta odata cu corpul. Se muta cate un corp odata. "Punct pe punct" pe un punct
ales ramane legat de el: daca se modifica piesa de acolo, corpul mutat vine dupa ea; la coordonate scrise sta pe loc. Unghiul pozitiv este
invers acelor de ceas, privit dinspre varful axei. Copiile din ansamblu sunt piese libere, fara potriviri; cele in oglinda sunt alta
piesa de executat (stanga / dreapta) si se vad asa in arbore.

**Verificat:** toate cele douazeci si patru de parti ale autotestului (1061 de verificari).

**Unde s-a ramas:** utilizatorul incearca v0.15 - v0.18.

## 27.12.2026 - v0.17 (Gol: gaurile in lista Peretii)

**Cerinta:** la Gol, "Alt gol, drept sau conic", la Peretii sa apara tot meniul de la Gauri. La filet, trecere si trecere cu lamaj sa nu se
mai tina cont de diametrul selectat. Daca forma nu este un cerc, meniul nu apare.

**Facut:** la un cerc, lista Peretii are dupa Drepti / Conici si cele sase gauri din meniul Gauri. La cele de surub, cercul da numai centrul:
surubul porneste de la M8 si apoi ramane cel ales ultima data. Gaura simpla, stiftul si stanta au diametrul cercului. Daca se alege apoi o forma
care nu este cerc, gaurile dispar din lista si felul golului se intreaba din nou.

**Hotarat (de confirmat de utilizator):** "Gaura de surub" din lista de sus propune in continuare surubul dupa cercul desenat. O gaura facuta din
lista Peretii se redeschide la "Gaura de surub", cu aceleasi cote.

**Verificat:** toate cele douazeci si una de parti ale autotestului (976 de verificari).

**Unde s-a ramas:** utilizatorul incearca v0.15 - v0.17.

## 27.12.2026 - v0.16 (Ansamblu din mai multe piese)

**Cerinta:** la piesa, un buton Ansamblu cu care se fac montaje din diverse piese .m3d, cu optiuni de potrivire ca la celelalte CAD-uri.

**Facut:** butonul Ansamblu (tabul Piesa) deschide o fereastra separata, cu fisierul ei `.m3a`:
- Adauga piese: una sau mai multe piese .m3d (sau trase cu mouse-ul in fereastra), ori piesa deschisa acum in program. Inca una = aceeasi
  piesa pusa din nou.
- Potrivire: clic pe un element al piesei care vine (suprafata, cerc, muchie, varf, axa), apoi pe locul ei de pe alta piesa. Felul se alege
  singur si se poate schimba pe loc: Coincident, Concentric, Insertie, Paralel, Perpendicular, Tangent, Distanta, Unghi, Blocat; cu valoare
  in mm sau grade si Intoarce. Dublu-clic in arbore o modifica.
- Prima piesa este fixata; Fixeaza schimba. In arbore se vede cate miscari libere mai are fiecare piesa.
- Muta si Roteste: piesa se trage cu mouse-ul, iar potrivirile raman (si mecanismele inchise se misca).
- Actualizeaza (F5): citeste din nou piesele modificate; potrivirile urmeaza gaurile mutate. Dublu-clic pe piesa o deschide in program.
- Exporta STEP cu tot ansamblul; ascunderea pieselor; Anuleaza / Refa.
- Montajul unui corp pe altul, in aceeasi piesa (cel vechi), a ramas in sageata butonului Ansamblu.

**Hotarat (de confirmat de utilizator):** ansamblul are piesele inauntru: se deschide si pe alt calculator fara fisierele lor. Piesele nu se
modifica in ansamblu. Doua suprafete se lipesc fata in fata (Intoarce le pune la fel orientate). O potrivire care se contrazice cu
celelalte nu se pune, cu mesaj. Nu exista inca: lista de piese, verificarea suprapunerilor, desen tehnic de ansamblu.

**Verificat:** autotest in douazeci si una de parti (963 de verificari). Trei placi cu cate 39 de gauri si opt bolturi: potrivirea ~0,01 s, tragerea cu mouse-ul
0,03 s; aducerea pieselor ~4 s (se calculeaza placa, o singura data).

**Unde s-a ramas:** utilizatorul incearca v0.15 (texte) si v0.16 (ansamblu).

## 27.12.2026 - v0.15 (Texte pe desen si pe piesa)

**Cerinta:** pe desenul tehnic, o caseta de text de unde sa se insereze un text; la piesa, o caseta de text pentru text pe partile
componente. (Tot atunci: buton de Ansamblu pentru montaje din mai multe piese .m3d, cu potriviri ca la celelalte CAD-uri - v0.16.)

**Facut:**
- Desen tehnic, butonul Text (taburile Plansa si Cote): clic pe foaie, se scrie direct acolo (Enter = rand nou, clic alaturi = gata).
  Se muta prin tragere, dublu-clic il modifica, Del il sterge; marimea din sageata butonului. Se salveaza in DXF, PDF si in piesa.
- Tabul Piesa, butonul Text: se scrie in caseta din panou, clic pe piesa unde vine mijlocul textului. Gravat sau in relief, font, inaltimea
  literelor, adancimea, rotirea; clic langa un punct = se prinde de el; coordonatele se pot scrie. Dublu-clic in arbore il modifica.
- Textele de pe piesa apar si in desenul tehnic, pe vederile din care se vad, pe stratul TEXT (nu CONTUR).

**Hotarat (de confirmat de utilizator):** textul se pune numai pe suprafete plane. Contururile literelor se salveaza in piesa: pe un calculator
fara fontul acela piesa ramane la fel. Lista de fonturi este scurta (cele obisnuite din Windows). Textul gravat nu este cotat in desen.

**Verificat:** autotest in nouasprezece parti (884 de verificari). Pe placa cu 39 de gauri: mutarea textului 0,05 s, o litera scrisa ~0,1 s,
gravarea la OK ~2 s; desenul tehnic nu este incetinit de litere.

**Unde s-a ramas:** urmeaza Ansamblul din piese.

## 27.12.2026 - v0.14 (Desen tehnic: sectiuni partiale)

**Cerinta:** la desen sa se poata face si sectiuni partiale.

**Facut:** in fereastra Desen tehnic, tabul Vederi:
- Sectiune partiala: clic pe rand in jurul zonei de taiat, pe orice vedere, apoi clic dreapta, Enter sau clic pe primul punct. Numai ce este
  in contur se arata taiat, cu linie de ruptura subtire; restul vederii ramane vazut din afara. Planul trece prin gaura din contur; daca
  sunt gauri la adancimi diferite, programul cere un clic pe alta vedere. Din sageata butonului planul se poate alege mereu asa, sau se
  schimba la o sectiune partiala deja pusa (aleasa cu clic pe linia de ruptura).
- Traseu sectiune, bifa "Numai intre capete": se taie numai intre primul si ultimul punct al traseului.
- Pot fi mai multe pe aceeasi vedere; se pot cota si detalia. Sterge, Del, Anuleaza si Refa merg si pentru ele.

**Hotarat (de confirmat de utilizator):** conturul tras de mana nu are litere si nici traseu desenat pe alta vedere; traseul dintre capete are
(A - A). Cat timp vederea are o sectiune partiala, sectiunea intreaga pusa de program nu se mai face in ea. Fara nicio gaura in contur,
planul trece prin mijlocul piesei. Doua sectiuni nu se suprapun: a doua, pe traseu, vine pe vedere noua. Traseul partial se opreste
putin dupa gaura din capat. Conturul nu se muta singur daca piesa se schimba.

**Verificat:** autotest in saptesprezece parti (829 de verificari). Pe placa cu 39 de gauri: o sectiune partiala ~0,7 s, miscarea mouse-ului sub
0,03 s.

**Unde s-a ramas:** utilizatorul incearca v0.14.

## 27.12.2026 - v0.13 (Desen tehnic: traseu de sectionare, detaliu)

**Cerinta:** la desen, un buton de detaliu, care sa arate marit ce se afla intr-un cerc trasat arbitrar, si un buton pentru traseul de
sectionare.

**Facut:** tabul Vederi in fereastra Desen tehnic.
- Traseu sectiune: clic pe rand prin gauri (sau oriunde) pe o vedere, apoi clic dreapta sau Enter. Intre doua puncte programul pune
  singur o treapta, pe langa gauri. Din sageata butonului: bucati oblice (sectiunea se roteste in planul vederii, distantele sunt cele
  de pe traseu) si sectiune pe vedere noua. Pot fi mai multe: A - A, B - B...
- Detaliu: clic in centru, clic la marginea cercului. Apare marit, cu litera si scara; scara o alege programul sau se ia din sageata
  butonului. Se poate face si pe o sectiune. Cotele puse pe el spun marimea adevarata.
- Detaliile si sectiunile pe vedere noua se muta tragand de titlu. Sterge, Del, Anuleaza si Refa merg si pentru ele.
- Reparat: la cotele orizontale si verticale puse de mana de la capatul mai mare spre cel mai mic, sagetile ieseau pe dos.

**Hotarat (de confirmat de utilizator):** sectiunea pe traseul ales tine locul vederii din directia ei (de exemplu, traseu pe X in vederea de
sus: vederea din fata) si al sectiunii puse de program; daca locul este luat sau traseul este oblic, sta pe vedere noua. La flanse cu
traseul frant in centru, sectiunea rotita ramane in locul vederii. Capetele traseului ies singure din piesa (sectiune intreaga).
Conturul detaliului este in DXF pe stratul CONSTRUCTIE, fiind marit: nu trebuie luat drept contur de prelucrat.

**Verificat:** autotest in saptesprezece parti (794 de verificari). Pe placa cu 39 de gauri: o sectiune noua ~1 s, un detaliu ~0,4 s, miscarea
mouse-ului ~0,01 s.

**Unde s-a ramas:** utilizatorul incearca v0.13.

## 27.12.2026 - v0.12 (Desen tehnic: tabul Cote, originea, tabelul de gauri)

**Cerinta:** la desenul tehnic, un tab de cote, un buton pentru plasarea semnului de origine si posibilitatea generarii unui
tabel de gauri.

**Facut:** fereastra Desen tehnic are taburile Plansa si Cote.
- Cote puse de mana: Orizontala, Verticala, Aliniata, Unghiulara, Diametru, Raza. Se agata de capete, mijlocuri si centre;
  un clic pe o linie o ia intreaga. Se vad inainte de a fi puse, se muta prin tragere.
- Origine: semnul se pune intr-un punct ales; cotele automate in coordonate si tabelul se masoara de acolo.
- Tabel gauri: numere langa gauri si tabelul Nr., X, Y, diametru, observatii (M8 x 15 adanc, stift, lamaj, stanta). Optional grupat
  dupa diametru. Se poate muta cu mouse-ul.
- Sterge: orice cota sau nota, si cele puse de program (se pot aduce inapoi). Anuleaza / Refa in fereastra desenului.
- Ce s-a pus si optiunile ferestrei (vederi, format, scara) raman in fisierul .m3d. Cotele merg dupa piesa cand se modifica; cele
  ramase fara puncte nu se mai deseneaza si se spune cate sunt.

**Hotarat (de confirmat de utilizator):** cu tabel, notele si coordonatele gaurilor rotunde nu se mai scriu in vederi (ar fi de doua
ori). Fara origine aleasa, tabelul se masoara de la coltul din stanga jos, la piesele rotunde din centru, si semnul apare acolo.
Numerotarea: de sus in jos, de la stanga la dreapta (ca in DXF Manager). La gaura cu lamaj, diametrul din tabel este al gaurii de
trecere. Contururile necirculare raman cotate in vedere, nu intra in tabel.

**Verificat:** autotest in saptesprezece parti (747 de verificari). Pe placa cu 39 de gauri: tabelul ~0,7 s, originea ~0,5 s, o cota
in lucru ~0,01 s.

**Unde s-a ramas:** utilizatorul incearca v0.12.

## 27.12.2026 - v0.11 (Revolve; desenul tehnic facut singur)

**Cerinta:** un buton de generare automata a desenului tehnic din piesa 3D si un buton Revolve, in jurul unei axe alese
arbitrar, pentru un profil importat sau desenat.

**Facut:**
- Revolve (tasta R): axa = o linie din desen (si o latura a profilului), o muchie de corp, doua puncte, X sau Y. Unghi oarecare, mai
  multe forme odata, unire, gauri si copii in corpurile rotite.
- Desen tehnic (Ctrl+D, tabul Piesa si meniul Fisier): vederi, sectiune A - A prin gauri (dreapta sau in trepte), axe, cote,
  notele gaurilor pe grupe, raze, filete, vedere izometrica, chenar si indicator cu masa. Formatul si scara se aleg singure; totul se
  poate schimba in fereastra. Se salveaza DXF (piesa 1:1, cote adevarate) si PDF.
- Reparat: gaura din lateralul unui cilindru extrudat putea lasa la varf o pelicula de 0,00006 mm.

**Hotarat (de confirmat de utilizator):** axa Revolve este in planul desenului, iar profilul nu o poate trece. Dispunerea este
europeana. Cotele pornesc din coltul din stanga jos (la piesele rotunde, din centru); de la 5 valori in sus se scriu in coordonate.
La mai multe corpuri se cotaza numai marimea totala. Arborii nu se sectioneaza. Vederile sunt dupa axele piesei: gaurile
inclinate se vad, dar nu primesc nota. Tolerante, rugozitati si tratamente nu se pun.

**Verificat:** autotest in saptesprezece parti. Pe placa cu 39 de gauri de stanta plansa apare in ~2,5 s prima data, apoi
fiecare schimbare ~0,4 s (aproape tot timpul este calculul liniilor ascunse, OpenCASCADE).

**Unde s-a ramas:** utilizatorul incearca v0.11.

## 26.12.2026 - v0.10 (plan pe o suprafata)

**Cerinta:** la Planuri, si plan pe o suprafata.

**Facut:** butonul "Plan pe suprafata" in tabul si in meniul Planuri: clic pe o suprafata plana a unui corp (si fundul unei
gauri), apoi Enter. Planul devine cel de lucru si merge cu suprafata cand se modifica piesa. Campul Departarea il duce
la o distanta de suprafata, spre exterior (0 = chiar pe ea).

**Hotarat (de confirmat de utilizator):** pe suprafetele paralele cu XY, XZ sau YZ coordonatele raman ale piesei; pe un perete
inclinat se masoara de la coltul lui de jos, X pe muchie, Y in sus. Un montaj facut dupa plan nu muta planul. Daca
suprafata dispare, planul ramane unde era, iar in arbore apare cu rosu.

**Verificat:** autotest in treisprezece parti (550 de verificari).

**Unde s-a ramas:** utilizatorul incearca v0.10.

## 26.12.2026 - v0.9 (mai multe forme la Extrude si Gol; programul mai iute)

**Cerinta:** la Extrude si la Gol sa se poata alege mai multe forme. Programul are latenta: de optimizat.

**Facut:**
- Mai multe forme: Ctrl + clic adauga o forma sau o scoate, inainte de comanda sau in timpul ei; butonul "Mai multe forme"
  din panou tine alegerea deschisa pentru clicuri simple. La Extrude, cat nu exista corpuri, clicurile aduna singure.
- Fiecare forma devine operatia ei in arbore; toate intra ca un singur pas de anulat. La modificare, bifa "Se schimba toate
  cele N facute odata" (ca la Gauri); forma si locul se schimba numai la cea deschisa. Sterge 2D ia toate formele alese.
- Viteza, pe o placa cu 8 gauri de stanta si inca un corp (v0.8 -> v0.9): refacerea vederii 5,1 s -> 0,01 s; OK la Gol
  11,7 s -> 0,13 s; previzualizarea golului 2,2 s -> 0,2 s; pornirea comenzii Gol 4 s -> 0,06 s; Anuleaza 6,3 s -> 0,05 s.
  Cu 39 de gauri: OK la Gol 0,2 s, grosimea placii schimbata 0,8 s; in v0.8 masuratoarea nu se termina in 110 s.
- La pornire apare dupa ~1 s o fereastra mica; programul se deschide tot in 6-8 s (incarcarea bibliotecilor 3D).

**Cauza latentei:** piesa se recalcula la fiecare afisare, iar adancimea fiecarui gol se masura triangulind tot corpul.
Acum starea se tine minte cat nu se schimba operatiile, se citesc numai fetele noi, iar golurile consecutive se taie odata.

**Hotarat (de confirmat de utilizator):** formele de la Extrude au aceeasi baza, distanta si directie si trebuie sa fie in
plane paralele. La Gol, toate au acelasi fel si aceleasi cote; stiftul si surubul apar numai daca toate sunt cercuri.

**Verificat:** autotest in treisprezece parti (533 de verificari); golurile taiate odata dau acelasi volum ca pe rand.

**Unde s-a ramas:** utilizatorul incearca v0.9. Pornirea nu se poate scurta usor: tine de biblioteci.

## 26.12.2026 - v0.8 (taburi: Planuri, Figuri 2D, Masura; Desenare complexa in DXF Manager)

**Cerinta:** un tab de masura orizontala, verticala, aliniata, unghiulara; un tab cu figuri uzuale: cerc, dreptunghi,
linie si trim; desenele se fac in XY sau in planul ales prin butoane; un tab cu alegerea planurilor, paralele cu cele
standard sau la un unghi fata de ele. Un buton "Desenare complexa" care porneste DXF Manager cu planul XY si proiectia
corpurilor pe el; desenul facut acolo apare in planul din 3D si se foloseste la extrudare sau gol.

**Facut:**
- Butoanele sunt in patru taburi: Piesa (cele de pana acum), Planuri, Figuri 2D, Masura.
- Planuri: XY / XZ / YZ, plan paralel la o distanta, plan inclinat la un unghi in jurul unei axe; clic pe un punct = planul
  trece prin el. Planul ales este planul de lucru (scris jos in dreapta): in el se deseneaza si se importa. Planurile sunt in
  arbore; daca se modifica, desenele si corpurile din ele se muta.
- Figuri: clic sau valori scrise si Enter; se agata de puncte importante, de linii si de coordonate rotunde. Figurile din
  acelasi plan intra in acelasi desen. Trim scoate bucata de linie dintre doua intersectii; se vede cu rosu inainte.
- Masura: doua puncte, o linie intreaga sau punct - linie; unghi intre doua linii ori muchii. Cota ramane pe piesa (se
  poate debifa) si se schimba odata cu ea.
- Desenare complexa: DXF Manager se deschide cu proiectia corpurilor si cu celelalte desene din plan, ca repere albastre.
  La fiecare Salveaza desenul apare in planul de lucru, fara repere. Clic dreapta pe desen: Modifica in DXF Manager (se
  redeschide cu cotele lui; extrudarile din contururile neschimbate raman).

**Hotarat (de confirmat de utilizator):** DXF Manager nu s-a modificat: `m3d/legatura_dxfm.py` il porneste si schimba numai ce
face Salveaza in fereastra aceea. Se foloseste copia de pe Desktop, altfel cea de langa modelare3d, altfel programul
intreaba unde este. La trim, extrudarile facute din linia taiata raman cum erau. O coarda intr-un cerc nu il imparte in
doua profile pana nu se taie cercul cu Trim (liniile fara capat comun nu se despart, ca la import).

**Verificat:** autotest in unsprezece parti, inclusiv drumul complet prin DXF Manager adevarat.

**Unde s-a ramas:** utilizatorul incearca v0.8.

## 26.12.2026 - v0.7 (golul copiat taie orice corp, meniul Gauri)

**Cerinta:** de ce nu se copiaza si un gol, daca intalneste corpuri solide? (pe ecran: corpul copiat in cerc de 3 ori,
apoi golul lui copiat la fel, refuzat). Unde e meniul cu gaurile? Trebuie sa se poata pune o gaura pe un corp la
anumite coordonate sau puncte.

**Cauza:** golul copiat era legat de corpul din care provenea si nu putea taia alt corp.

**Facut:**
- Copia unui gol taie toate corpurile pe care le intalneste. Golul strapuns trece prin toata grosimea corpului intalnit.
  Este refuzata numai daca in locul copiei nu e niciun corp.
- Butonul si meniul Gauri: simpla, stift, surub (tarod, trecere, lamaj), stanta rotunda. Se alege suprafata plana din care
  porneste (si laterala, inclinata sau fundul altei gauri), apoi locurile: clic pe puncte importante sau coordonate
  scrise, masurate de la originea piesei sau de la un punct ales. Mai multe gauri odata; nu trebuie cerc desenat.
- Gaurile facute odata se pot modifica impreuna sau una singura; cele puse in puncte se muta cu punctul lor.

**Hotarat (de confirmat de utilizator):** gaura intra perpendicular pe suprafata aleasa. O gaura nu trece si in piesa pe
care sta corpul gaurit, daca originalul nu ajungea acolo. In piesele salvate cu v0.6, copiile de goluri care atingeau
si alte corpuri le taie acum si pe acelea.

**Verificat:** autotest in opt parti, inclusiv cazul utilizatorului (corp copiat in cerc, apoi golul lui).

**Unde s-a ramas:** utilizatorul incearca v0.7.

## 26.12.2026 - v0.6 (puncte importante, axe, copii in oglinda / simetrice / in cerc)

**Cerinta:** programul sa puna in evidenta punctele importante ale formelor 2D si ale muchiilor (centrul cercului,
mijlocul unei muchii). Un buton care traseaza automat axe printr-un punct ales, paralele cu X si Y. Copierea sa se poata
face fata de aceste axe, ca simetrie in oglinda sau ca simetrie fara oglindire, si circular in jurul unui punct ales
(centrul unui cerc sau al unei muchii circulare, mijlocul unei muchii drepte).

**Facut:**
- Puncte: cu mouse-ul pe o forma sau pe o muchie de corp apar centrul, mijlocurile si capetele ei; aproape de un punct
  se scriu numele si coordonatele lui. Forma aleasa isi pastreaza punctele. In comenzi se vad toate punctele (pana la 800;
  peste, numai cele de sub cursor).
- Axe (tasta A): fiecare clic pe un punct traseaza doua axe; pe un cerc = centrul lui, pe o linie = mijlocul ei. Axele
  sunt in arbore si se muta cu forma de care tine punctul.
- Copiere (2D, corpuri, goluri): in oglinda sau simetric, fata de o axa sau de amandoua (3 copii); in cerc, in jurul
  oricarui punct. Se poate alege si direct un punct, fara axe trasate. Copiile urmeaza punctul si axele.
- Copia care ar cadea in afara ecranului este adusa in vedere. Panoul din stanga ocupa numai cat ii trebuie.

**Hotarat (de confirmat de utilizator):** "simetrie fara oglindire" = copia vine in locul simetric, dar ramane cu aceeasi
orientare (este numai deplasata). La modificarea copiilor 3D numarul lor ramane acelasi.

**Verificat:** autotest in sase parti; miscarea mouse-ului pe desene reale de pana la 25 000 de linii: sub 0,1 s.

**Confirmat de utilizator:** la simetria fara oglindire copia este doar deplasata, cu aceeasi orientare.

**Unde s-a ramas:** utilizatorul incearca v0.6.

## 26.12.2026 - v0.5 (gaura de surub: tarod, trecere, lamaj)

**Cerinta:** gaura de surub ramane la diametrul burghiului pentru tarod, dar sa fie si celelalte variante: gaura de
trecere si gaura de trecere cu lamaj pentru cap imbus.

**Facut:** la Gol, Gaura de surub se alege felul: pentru tarod, de trecere, de trecere cu lamaj. Cotele vin din tabel
dupa surub (M3 - M22) si se pot schimba de mana. Surubul se propune dupa cercul desenat. Fundul lamajului poate fi baza
pentru Extrude, iar cercurile lui loc de montaj.

**Hotarat (de confirmat de utilizator):** trecerea este seria mijlocie ISO 273; lamajul (diametru si adancime, cu capul
ingropat) este din tabelul Misumi dupa JIS B 1176 - DIN 974-1 are la unele suruburi alte cote (M8 - Ø15 in loc de Ø14).

**Verificat:** autotest in patru parti, volumele fata de valori exacte.

**Confirmat de utilizator:** lamajul ramane dupa tabelul JIS; cotele se schimba de mana la fiecare gaura.

**Unde s-a ramas:** utilizatorul incearca v0.5.

## 26.12.2026 - v0.4 (Gol, stergere 2D, copiere)

**Cerinta:** un buton prin care o forma se transforma in gol, drept sau conic la un unghi; forma se alege din cele
importate sau din muchiile rezultate de la alt gol. La gaura de stanta sa intrebe pentru orice forma: gol drept urmat de
aceeasi forma golita pe unghi. La cercuri sa intrebe si de stift (cilindric de sus pana jos) si de surub (tabel de
filete metrice normale M3 - M22). Butoane pentru stergerea unei forme 2D. Meniu pentru copierea formelor 2D si 3D.

**Facut:**
- Gol: dupa alegerea formei intreaba ce fel de gol este; se vede corpul gaurit si volumul scos. Porneste de pe fata de
  sus a corpului; "Din partea cealalta" sau clic pe alta suprafata schimba asta. Merge si dupa ce piesa a fost montata.
- Stanta: inaltimea portiunii drepte si unghiul (se tin minte ultimele valori). Surub: gaura la diametrul burghiului.
- Sterge 2D: forma, forma cu tot ce e in ea sau o singura linie; mai multe odata. "Adu inapoi" in panoul desenului.
- Copiere: forme 2D, corpuri, goluri; in linie sau in cerc, mai multe odata.
- Reparat: dupa un dublu-clic in vedere, mouse-ul nu mai alegea nimic (greseala din v0.1).

**Hotarat (de confirmat de utilizator):** "de sus" = dupa normala desenului (Z+ la XY). Unghiul este pe un perete, nu
cel total. La surub se face gaura pentru tarod, nu gaura de trecere si nici lamaj; filetul nu se modeleaza. Corpurile
si golurile facute dintr-o forma raman cand forma se sterge din desen. Copiile urmeaza originalul cand el se modifica.

**Verificat:** autotest in patru parti; gauri de stanta in 333 de forme din desene reale: 329 bune, cu volumul verificat.
Cele 4 refuzate sunt litere de 1 - 3 mm facute din linii.

**Unde s-a ramas:** utilizatorul incearca v0.4.

## 26.12.2026 - v0.3 (Ansamblu)

**Cerinta:** un meniu numit Ansamblu, unde corpurile extrudate se imbina dupa reguli: de exemplu coincidenta intre doua
centre de cerc + o muchie, si alte asemenea constrangeri. Piesa se sterge din pozitia ei din plansa si se monteaza in
locul desemnat.

**Facut:**
- Meniul Ansamblu (sus, si ca buton). Se alege un element de pe piesa, apoi locul unde vine; piesa se muta imediat.
  Regulile se aduna: centre de cerc, axe, muchii (suprapuse sau paralele), suprafete (lipite / in acelasi plan), varfuri.
  Felul regulii se ghiceste din elementele alese sau se fixeaza din meniu.
- La fiecare regula: departare (centre, suprafete), Intoarce (180 de grade), Sterge regula. Panoul spune cate miscari
  libere mai are piesa si daca regulile se contrazic.
- Locul de montaj poate fi si un cerc, o linie sau un capat din desenul 2D (gaurile sunt deocamdata numai desenate).
- Montajul este o operatie in arbore: se modifica, se sterge (piesa revine la locul ei) si se reface singur cand se
  modifica extrudarile.

**Hotarat:** piesa care se muta este cea aleasa intai. Muchiile care nu se pot suprapune (dupa doua centre) devin
paralele. Regulile pot diferi cu 0,01 mm fara sa se contrazica. Desenul 2D al piesei ramane in plansa, la Z0.

**Verificat:** autotest (81 + 51); rezolvarea pe 300 de pozitii intamplatoare, toate gasite.

**Unde s-a ramas:** utilizatorul incearca v0.3. Nu se verifica daca piesele montate intra una in alta; nu exista inca
gauri / buzunare (scadere).

## 26.12.2026 - v0.2 (baza extrudarii, unirea, culori)

**Cerinta:** "Butonul functioneaza bine" (Extrude). De adaugat: daca exista deja corpuri, sa ceara suprafata sau planul
de baza fata de care se face extrudarea si sa se precizeze daca noul corp se uneste cu cele cu care e in contact.
Apoi: alegerea culorii corpurilor.

**Facut:**
- Baza: clic pe o suprafata plana a unui corp, sau din lista: planul desenului / plan la o cota scrisa. Fara corpuri
  vizibile baza este planul desenului, fara intrebare. Dupa clic, directia porneste din corp in afara.
- Baza pe o suprafata este legata de ea: daca se modifica extrudarea de dedesubt, corpul de deasupra se muta odata.
- Daca noul corp atinge altele, panoul le numeste si intreaba: "Se uneste cu ele" (implicit) sau "Ramane corp separat".
- Culoare: butonul de sus sau clic dreapta in arbore; zece culori sau alta la alegere. Un corp unit are o singura culoare.
- La modificarea unei operatii se vad numai corpurile dinaintea ei.

**Hotarat:** contact = suprafata comuna sau suprapunere; numai o muchie sau un punct comun nu uneste. Suprafata de baza
trebuie sa fie plana si paralela cu planul desenului. Desenele raman la Z0. Culorile nu se scriu in STEP.

**Verificat:** autotest; pe 11 desene reale, profilele din interior asezate pe suprafata si unite dau un singur corp valid.

**Unde s-a ramas:** utilizatorul incearca v0.2. Inca nu exista scaderea unui corp din altul (gauri, buzunare).

## 26.12.2026 - v0.1 (inceputul)

**Cerinta:** program de modelare 3D special pentru partea tehnologica, numit modelare3d; importul unuia sau mai
multor DXF, in XY daca nu e specificat alt plan; primul buton Extrude, care extrudeaza numai profilul ales, restul
desenelor raman 2D la Z0; butoanele sus, arborele cu operatii in stanga; totul notat si sincronizat cu fabrica.

**Facut:**
- Import DXF (mai multe deodata, si prin tragere in fereastra); sageata de langa buton = import in XZ sau YZ. Planul,
  cota lui si mutarea desenului se pot schimba si dupa import.
- Extrude: alegere cu clic pe linie sau in interior, distanta, directia (Z+, Z-, simetric), previzualizare.
- Arbore: bifa vizibil, dublu-clic modifica, redenumire, stergere. Anuleaza / Refa. Fisiere .m3d, export STEP.
- Vederi: Sus, Fata, Dreapta, Izometric, Incadreaza.

**Hotarat (de confirmat de utilizator la folosire):**
- Desenele se vad sters si prin corpuri, ca profilele din interior sa poata fi alese.
- Tehnologie: Python + PySide6 + VTK + OpenCASCADE (corpuri exacte, nu plase de triunghiuri).

**Verificat:** autotest; toate profilele din 15 desene reale au dat corpuri valide, cu volumul = aria x inaltimea.

**Unde s-a ramas:** utilizatorul incearca v0.1; urmatoarele operatii le spune el.
