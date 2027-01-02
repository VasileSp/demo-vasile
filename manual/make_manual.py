"""Construieste manualul PDF al programului DXF Manager.
   python make_manual.py            -> doar PDF (foloseste imaginile existente din img/)
   python make_manual.py --imagini  -> regenereaza intai imaginile si verifica exemplele (imagini.py)
Rezultat: Manual_DXF_Manager.pdf aici si in folderul programului de pe Desktop.
La fiecare modificare a programului: actualizati textul de mai jos + VERSIUNE + ISTORIC si rulati din nou.
ISTORIC NU intra in PDF: se scrie separat in Istoric_modificari.txt (aici si pe Desktop, langa program)."""
import os, sys, shutil, subprocess

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Image, Table,
                                TableStyle, PageBreak, KeepTogether, ListFlowable, ListItem)
from reportlab.platypus.tableofcontents import TableOfContents
from PIL import Image as PILImage

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "img")
OUT = os.path.join(HERE, "Manual_DXF_Manager.pdf")
DESKTOP_COPY = os.path.join(os.path.expanduser("~"), "Desktop", "DXF_Manager", "Manual_DXF_Manager.pdf")

VERSIUNE = "5.02"
DATA = "02.01.2027"
ISTORIC = [
    ("5.02", "02.01.2027", "Buton nou Copie rotita (grupul Pozitionare): profilul ales si punctul de rotatie ales, apoi copia se roteste dupa mouse, cu unghiul afisat langa cursor; click = copia ramane acolo, sau unghiul fata de profilul original tastat in zona de jos + Enter. Tutorial nou. Programul porneste cu grila oprita (F7 sau bifa Grila o porneste). Axele X / Y se intind pe ecran de la o margine la alta, la orice zoom si deplasare."),
    ("5.01", "28.12.2026", "Linie paralela (sageata ▾ de langa Linie): paralela la o linie data, normala sau de constructie (si infinita), la distante tastate sau printr-un punct. Tutorial nou."),
    ("5.00", "26.12.2026", "Previzualizare la Deschide si la Importa: fereastra noua de alegere (lista cu data si marime, cautare, folderele recente) cu desenul fisierului in dreapta. Importa: cercurile si arcele venite ca polilinii (din segmente drepte sau din doua semicercuri) devin cercuri si arce adevarate, cu centru. Curatare DXF: verificare noua, Cercuri / arce desenate din segmente drepte."),
    ("4.99", "26.12.2026", "Buton nou Importa (bara Fisier): unul sau mai multe fisiere DXF / PLD (Kovoprog) aduse pe desenul curent, unul langa altul sau la coordonatele din fisier; un singur Ctrl+Z. Tutorial nou."),
    ("4.98", "24.12.2026", "Constrangeri: o mutare care ar lasa un cerc sau un arc constrans cu raza 0 (de ex. linia tangenta adusa prin centrul cercului) este refuzata cu mesaj, iar desenul ramane neschimbat."),
    ("4.97", "24.12.2026", "Gaurire G8x: doua operatii noi, dupa ciclurile G222 si G262 din Fidia ISOGRAPH - HEL Gaura frezata elicoidal (din plin sau cu pregaura, elice de degrosare si de finisare) si FRF Filet frezat (dreapta / stanga, un dinte sau freza pieptene, 1-6 treceri), cu G23 la Fidia si CP la Fermat. Gauri pe profil (sageata de langa Cerc): gauri egale pe un contur, dupa numar, dupa pas sau in varfuri, pe contur sau la o distanta de el."),
    ("4.96", "22.12.2026", "Offset la un profil deschis: copia se face pe partea pe care se da click (sau pe care e mouse-ul, dupa distanta + Enter), nu mereu spre exterior; cu caseta deschisa, click pe desen de cealalta parte schimba partea, iar -5 in caseta = partea opusa. Racordare si Tesire: profilul care se inchide ramane O SINGURA polilinie inchisa (tesirea descompunea polilinia in linii); un varf dublat in colt nu mai lasa conturul deschis."),
    ("4.95", "19.12.2026", "Modulul Stanta a fost scos din DXF Manager si a devenit aplicatia separata Stanta Studio (proiectare si simulare stante, Qt + 3D, folderul Motor\\Stanta_Studio). In DXF Manager ramane Forta de stantare."),
    ("4.94", "19.12.2026", "Prelungire = pastrarea traiectoriei pana la primul element intalnit: un singur click langa capatul care creste (fara click pe limita), rezultatul se vede inainte de click. Intersectie = cele doua traiectorii prelungite pana se intalnesc."),
    ("4.93", "19.12.2026", "Prelungire si Intersectie: un arc se prelungeste pana la un arc de pe acelasi cerc (golul dintre arcele unui contur se inchide in capatul arcului vecin), o linie pana la o linie de pe aceeasi dreapta."),
    ("4.92", "19.12.2026", "Rotire, Rotire-copiere, Translatie si Oglindire: click pe profil selecteaza tot conturul legat (ca la Selectare), Ctrl+click = un singur element, al doilea click pe contur il scoate din selectie."),
    ("4.91", "19.12.2026", "Constrangerile (tangent, paralel, perpendicular, simetric) se pun si pe liniile de constructie, si pe cele infinite: linia de constructie urmeaza geometria la orice modificare, restul desenului ramane pe loc. Buton nou Coincidenta in panoul Constrangeri: primul punct = tinta, al doilea punct isi aduce elementul (linia de constructie singura, elementul de profil cu toata piesa). Sageata de langa Linie: linii infinite orizontale / verticale (paralele cu axele) la distantele tastate in caseta de jos (10;25;-15, @20) sau prin punctul ales. Doua tutoriale noi."),
    ("4.90", "18.12.2026", "Prelungire pana la punctul de tangenta: o linie tangenta la un arc / cerc (si cercurile tangente intre ele) se prelungeste exact pana in punctul de tangenta, si la raze mari; punctul poate fi si pe prelungirea arcului."),
    ("4.89", "18.12.2026", "Timp estimat de executie la toate ciclurile din postprocesoarele Fidia si Fermat: in coloana Timp a listei de operatii, la fiecare operatie si total in antetul programului. Gaurirea G82-G86 cu avansurile, pasii, pauzele si rapidurile ciclului (rapid 15 m/min); frezarea din lungimea blocurilor si avansuri."),
    ("4.88", "18.12.2026", "Trim pe polilinii ca pe un singur obiect: taietura trece peste varfuri pana la urmatoarea intersectie (cercuri si canale din 2-4 segmente din desenele R12 se taie corect intre tangente); un contur inchis cu o singura taietura cere a doua. Constrangerile urmeaza segmentele renumerotate; linia tangenta isi tine capetele pe cercuri la schimbarea diametrului."),
    ("4.87", "18.12.2026", "Casetele care urmareau mouse-ul (valorile instrumentului si caseta Offset) sunt acum intr-o zona fixa sub desen: campurile apar dupa instrumentul ales (X Y, lungime si unghi, latime si inaltime, raza si diametru, distanta si partea la Offset) si nu mai acopera desenul. Fara instrument, zona arata un text de asteptare."),
    ("4.86", "18.12.2026", "Constrangerile merg si pe desenele vechi (R12) din baza, unde conturul si cercurile sunt polilinii POLYLINE: se aleg laturile si arcele lor, iar cercurile facute din doua arce se misca intregi (centrul si raza raman ale unui singur cerc). Razele nu se mai schimba decat daca o cota sau o constrangere o cere."),
    ("4.85", "18.12.2026", "Constrangeri: la Perpendicular linia se roteste rigid in jurul punctului de intersectie cu referinta, si cand intersectia este pe prelungiri (punct imaginar) - punctul si lungimile raman; la Paralel in jurul capatului legat de profil sau al mijlocului. La refacerea constrangerilor dupa o modificare se pastreaza la fel intersectia. Caseta Offset se pune langa cursor dar in afara figurii si a copiei (nu le mai acopera)."),
    ("4.84", "18.12.2026", "Tab nou Constrangeri (panoul din stanga si butonul de deasupra desenului): Tangent (linie - cerc / arc, cerc - cerc), Paralel, Perpendicular si Simetric fata de o axa, puse pe elementele alese pe desen. Constrangerile se salveaza in DXF si se refac dupa orice modificare (cota editata, intindere, mutare, rotire): geometria se misca cat mai putin, cotele impuse, punctele fixe si capetele comune raman; daca nu se poate, operatia se anuleaza cu mesaj. Lista constrangerilor cu starea lor, simboluri pe desen, stergere, aplicare din nou. Tangentele dintre doua cercuri se pastreaza si fara constrangeri cand se schimba distanta dintre centre. Miscarea mouse-ului mai rapida (evenimentele se comaseaza). Tutorial nou."),
    ("4.83", "18.12.2026", "Postprocesor Fidia - Canal trocoidal: butonul nou din tab-ul Postprocesor goleste un canal alungit drept cu bucle trocoidale, cu intrarea din exterior prin capatul ales (A / B) si capatul opus deschis sau inchis. Fereastra cere Ø frezei, numarul de dinti, materialul sculei si al piesei (turatia si avansurile se calculeaza), adancimea si pasul in Z (prima trecere ia restul), adaosul pe pereti si pasul pe bucla; finisarea peretilor in sensul avansului. Programul: G01 desfasurat sau compact cu bucle FOR / ENDFOR si SIN / COS (ISOGRAPH). Fermat si simulatorul primesc varianta G01. Tutorial nou."),
    ("4.82", "18.12.2026", "Taiere cu fir Sodick refacut pe bazele de conditii ale masinii (cum lucreaza IQ / Condition Search): tehnologia se alege din baza (iGE DB, Sodick DB, Reference DB, Option DB) dupa material, fir, Ø fir, lichid, grosime, prelucrare (Punch / Die / P/D-1st) si duze, apoi numarul de treceri (cu rugozitatea Rz). Grosimea din baza se alege singura dupa grosimea piesei. Conditiile C, offseturile H, vitezele CUTVEL si linia CSP se scriu din blocul ales, iar trecerile urmeaza structura programelor IQ. Degajarea placii active foloseste un bloc cu o trecere. Tehnologia din programe model ramane ca a doua varianta. Verificat: un program real refacut numai din baza masinii iese identic cu cel facut de IQ (exceptand punctul de apropiere)."),
    ("4.81", "18.12.2026", "Taiere cu fir Sodick: punctul de start (gaura de pornire) si punctul de intrare pe contur se pot scrie de mana (X Y fata de originea G54) sau alege pe desen. Macro nou pentru placa activa a stantei (parte dreapta + degajare): partea dreapta spre masa cu degajarea in sus, sau degajarea spre masa - se adauga automat trecerea conica (TP / TN calculate din grosime si inaltimea partii drepte) si taierea partii drepte cu finisari, din aceeasi gaura. Sensul conicitatii se alege ca mai mare SUS / JOS."),
    ("4.80", "18.12.2026", "Postprocesor Sodick ALC600G (electroeroziune cu fir): masina noua in tab-ul Postprocesor si butonul Taiere cu fir. Se alege pe desen conturul, gaura de pornire si punctul de intrare; tehnologia se ia dintr-un program facut pe masina (functia IQ): conditiile C, offseturile H si liniile fiecarei treceri se copiaza exact. Poanson sau matrita, treceri de finisare dus-intors, punte cu M00 inainte si dupa taierea ei, M00 la matrita inainte de ultimul mm, conicitate G51 / G52 cu TP / TN. Mai multe figuri intr-un program (firul se taie si se reinfileaza intre gauri). Programul se salveaza .NC. Verificat refacand programe reale ale masinii din geometria lor."),
    ("4.79", "16.12.2026", "Viteza: desenele se deschid de 2-2,5 ori mai repede (textele cu fonturi lipsa folosesc Arial in loc de Arial Unicode, fiecare font se incarca o singura data); redesenarea dupa o operatie ~40 % mai rapida (liniile, curbele si punctele cu aceeasi culoare se deseneaza impreuna); miscarea mouse-ului de 3-8 ori mai rapida (se reimprospateaza doar zona din jurul cursorului, etichetele de langa mouse se pastreaza ca imagine). Aspectul desenului neschimbat. Simulatorul Fidia: programul se poate edita sau scrie de la zero in fereastra simulatorului (Editeaza / Program nou / Salveaza .nc); capul axei Z mai subtire si transparent (bifa Cap transparent), piesa se vede sub el."),
    ("4.78", "16.12.2026", "Canelura priza de putere: fiecare camp are sub el explicatia lui, iar o figura in fereastra arata pe profilul real ce inseamna DEI, DII, D, Db, E, rola dp si cota MRI (campul in care scrieti se coloreaza portocaliu); la canelurile drepte campurile care nu se folosesc sunt goale; flancurile evolventice se fac din arce de cerc (Toleranta flanc 0,001 mm: 126 de elemente in loc de 1260 de puncte la tip 2). Buton nou ⓘ Despre (randul 4, dreapta): versiunea, data, varianta si autorul. Varianta portabila minima DXF Manager Lite (build_portabil.py --minim), pentru trimis: fara postprocesor, simulatoare, stanta, forta de stantare, manual si voce, cu baza de desene goala; unirea PDF-urilor merge si fara PyMuPDF (pypdf)."),
    ("4.77", "15.12.2026", "Tab nou Macro in panoul din stanga (butonul 🧩 Macro din bara si de deasupra desenului): Coordonate, Roata dintata, Roata pentru lant, Canelura priza de putere, Alezaj + pana, Poligon regulat si Tabel gauri intr-un singur loc; butoanele lor au iesit din bara. Macro nou Canelura interioara pentru priza de putere (ISO 500-3 tip 1: 6 caneluri drepte, tip 2: 21 si tip 3: 20 caneluri evolventice, sau canelura proprie): diametrele si golul la mijlocul tolerantei, flancuri evolventice, cota intre role MRI, cerc exterior al butucului, tabel."),
    ("4.76", "15.12.2026", "Offset fata de un singur element al profilului (latura, arc) sau fata de tot profilul: elementul / profilul de sub mouse se coloreaza portocaliu, click deschide langa mouse caseta Offset (distanta, Fata de Profil / Element, partea: Exterior / Interior, Sus / Jos, Spre centru..., Ambele). Scrierea veche (distanta + Enter, apoi click) merge in continuare. Macro nou Roata pentru lant (buton ⛓ Roata lant pe randul de jos): lanturi ISO 606 seria B si A, profil exact din arce (ri, α, re, da), alezaj cu pana DIN 6885, cerc de divizare + axe, tabel cu date si cota peste role MR."),
    ("4.75", "15.12.2026", "Varianta portabila DXF Laser (python portabil\\build_portabil.py --laser -> Desktop\\DXF_Laser, DXF_Laser.exe): fara postprocesor CNC (tab-ul si butonul Postprocesor, Gaurire G8x, Frezare), fara simulatoare 3D si fara Stanta; titlul ferestrei DXF Laser. Varianta portabila doar DXF include acum simulatorul 3D Fidia (fara simulatorul Fermat)."),
    ("4.74", "15.12.2026", "Directivele 3D (Extrudare, Buzunar, Gauri, Brida), operatiile automate, vizualizarea si sectiunea pe traseu scoase din DXF Manager: lucrul 3D se face in aplicatia separata Atelier 3D (calc3d.py + atelier3d.py), care foloseste postprocesoarele si simulatoarele din DXF Manager."),
    ("4.73", "15.12.2026", "Vizualizare 3D a piesei tinte in fereastra Directive 3D (rotire cu mouse-ul, bride); buzunar deschis (latura pe conturul piesei): freza iese din piesa pe latura libera; serverul simulatorului nu mai imparte portul cu alt program deschis."),
    ("4.72", "15.12.2026", "Directiva Brida (dreptunghi pe stratul BRIDE, inaltime peste Z0; plasare cu click): Z de siguranta peste bride, gauri de sub brida scoase, filtru de zona pe frezari (ocolire pe sus, Fidia + Fermat); bridele in simulatoare + alarma COLIZIUNE cu BRIDA. Cotele sectiunii fara zerouri la coada."),
    ("4.71", "14.12.2026", "Sectiune pe traseu ales (linie / polilinie) din directivele 3D: contur, hasura, titlu A-A, cote adancimi, linie de sectiune cu sageti; in desen, PDF si nota de comanda; Reface toate / Sterge. Adancimile scrise cu minus sunt acceptate; Export profil: totul la Z0."),
    ("4.70", "14.12.2026", "Directive 3D pe desenul 2D (Extrudare piesa, Buzunar, Gauri cu filet / H7 / lamaj / tesitura) in XDATA; operatii automate cu tabel de scule (planare, buzunare, centruire, gaurire, alezare, lamare, tarodare, contur exterior); piesa tinta in simulatoare: Tinta / Abateri (material ramas / taiat in plus)."),
    ("4.69", "14.12.2026", "Postprocesor Fermat: BLK FORM (semifabricatul) in program; butonul Simulator 3D trimite programul Klartext in simulatorul Fermat, care il simuleaza imediat (L, C, CP, cicluri 200-207 + M99); Deschide program .H in simulator."),
    ("4.68", "14.12.2026", "Simulator 3D Fidia: masina redesenata ca GANTRY (picioarele portalului pe ghidaje la sol, traversa cu carucior, berbec cu capul axului), forme rotunjite, umbre si lumina realista, podea."),
    ("4.67", "14.12.2026", "Simulator 3D Fidia: cursele reale ale masinii portal - X 3000, Y 2000, Z 1100 mm (masa si portalul desenate pe aceste curse; alarma la depasire)."),
    ("4.66", "14.12.2026", "Simulator 3D Fidia: masina desenata ca PORTAL (masa fixa, portal pe X pe stalpi laterali, carucior pe traversa Y, berbec Z); cursele implicite 2000 / 1500 / 800 mm."),
    ("4.65", "14.12.2026", "Simulator 3D Fidia: butonul Simulator 3D din tab-ul Postprocesor deschide in browser simularea programului (masina cu masa X Y si cap Z, scula, indepartarea materialului, traiectoria, rulare pe blocuri, alarme: rapid in material, ax oprit, I J gresite, gaura strapunsa, paralele, curse); programul, sculele si semifabricatul vin direct din DXF Manager printr-un server local. Pentru Fermat WFT 13 butonul deschide simulatorul Fermat."),
    ("4.64", "14.12.2026", "Postprocesor Fermat WFT 13 (masina orizontala de alezat-frezat, Heidenhain TNC 640): in tab-ul Postprocesor se alege masina (Fidia sau Fermat); aceleasi operatii de gaurire si frezare dau programul Klartext .H. Gaurirea cu ciclurile TNC 200 / 203 / 201 / 202 / 206 / 207 si M99 pe fiecare gaura, frezarea cu L / CC / C / CP (elice). Setari noi: masa B, capul de lucru (ax D130 3400 rot/min sau UHM 30 3000 rot/min); avertisment in program peste turatia / avansul maxim."),
    ("4.63", "11.12.2026", "Forta de stantare: fereastra refacuta cu tabele (contururi cu tip, lungime, centru, forta + rand TOTAL; rezultate cu relatia de calcul), forta de extragere ke x F, forta presei 1,3 x (F + Fe), centrul de presiune calculat si aratat pe desen; Copiaza tabelul pentru Excel."),
    ("4.62", "11.12.2026", "Buton nou Ordonare cote (deasupra desenului): cotele liniare (orizontale, verticale, aliniate) se aseaza automat in afara piesei, pe randuri, fara suprapuneri; doar cele selectate, daca sunt. Textul cotelor e mai mare: 5 mm la desen nou, iar la deschiderea unui desen inaltimea propusa e diagonala / 50 (era / 70)."),
    ("4.61", "11.12.2026", "Buton nou Forta stantare (deasupra desenului): pentru contururile selectate (click = tot conturul, Ctrl+click = un element) se alege materialul (tabla electrotehnica, otel moale, tabla decapata) si se scrie grosimea; rezulta lungimea de taiere, forta F = L x s x tau_f pe fiecare contur si in total, in kN si tf, si forta presei recomandata 1,3 x F."),
    ("4.60", "10.12.2026", "Cote fata de axe si fata de linii: click pe o axa (oriunde pe ea, fara agatare) = referinta, cota se masoara exact pana la axa (orizontala = pe X, verticala = pe Y, aliniata = perpendiculara). Inainte primul click pe axa dadea cota 0, iar al doilea masura pana la locul click-ului. Editarea simetrica a unei cote fata de axa / origine muta doar piesa (axa nu se misca)."),
    ("4.59", "10.12.2026", "Precizie: doua capete aflate la mai putin de 0,00005 mm unul de altul se considera mereu legate. Inainte, cand zgomotul numeric al unui desen importat cadea exact la pragul rotunjirii la 0,0001 mm, un colt putea aparea rupt si profilul DESCHIS (ex. 10,00004999 si 10,00005001). Golurile reale de 0,00006 mm si mai mari se arata in continuare."),
    ("4.58", "10.12.2026", "Profilele cu un varf dublat (segment de lungime zero) nu mai apar DESCHISE cu 0 capete libere. Inchidere profil reuneste si profilele care nu au fost separate (linii, arce si polilinii legate cap la cap -> o singura polilinie inchisa). Offset merge si pe axele X / Y: o paralela (5) sau doua simetrice (s5)."),
    ("4.57", "09.12.2026", "Eticheta cu proprietatile elementului de sub mouse se pune pe partea opusa casetei de langa cursor (nu mai e acoperita de ea)."),
    ("4.56", "09.12.2026", "Casetele de valori: Tab goleste campul in care intrati, mouse-ul nu mai rescrie campul in care scrieti, prima tasta inlocuieste valoarea veche (si in editorul cotei de pe desen); cifrele vechi nu mai raman."),
    ("4.55", "09.12.2026", "Editarea cotei pe desen: dublu-click pe cota = valoarea editabila peste text, cu sageti stanga / dreapta (sus / jos); sageata aleasa = partea care se muta, fara sageata = simetric; ⋯ = fereastra completa. Tutorial nou Editarea cotei pe desen."),
    ("4.54", "09.12.2026", "Punctele fixe raman pe loc la orice operatie: Paralel / Perpendicular rotesc in jurul punctului fix; mutarea, rotirea, oglindirea etc. care l-ar muta sunt refuzate sau anulate."),
    ("4.53", "09.12.2026", "Intindere / comprimare cu mouse-ul: in Editeaza cota se trage capatul unei cote liniare (sau click, mutare, click; valoarea si in caseta de langa cursor), cu previzualizare reala. Puncte fixe (▾ langa Editeaza cota): salvate in DXF pe stratul PUNCTE_FIXE, respectate la orice intindere; tutorial nou Intindere cu puncte fixe."),
    ("4.52", "09.12.2026", "Caseta de introducere langa cursor: campurile elementului desenat (X/Y, L/unghi, latime/inaltime, R/diametru, latimea canalului) urmaresc mouse-ul; valoarea tastata ramane fixata, Tab = campul urmator, Enter = gata. Linia de comanda din bara de unelte a fost scoasa; indicatia pasului apare in bara de jos. Caseta are aspect inchis la culoare, cu accente cyan; campurile fixate sunt portocalii. Tutoriale cu voce: bifa Voce citeste introducerea, fiecare pas al demonstratiei si sfatul (fisiere mp3 din folderul voce, facute cu tutoriale_voce.py). Tutorial nou: Caseta de langa cursor."),
    ("4.51", "08.12.2026", "Butonul Stanta (deasupra desenului, dreapta) porneste modulul optional stanta.py - stante progresive de decupare plana, cu manual si prezentare separate. Fara stanta.py (varianta portabila doar DXF) butonul si tutorialul lui nu apar."),
    ("4.50", "08.12.2026", "Separare profil: punctele de separare se pastreaza in desen - Selectare alege doar bucata de sub click; separarea merge si in coltul dintre doua elemente. Inchidere profil (sageata ▾ de langa Trim) = inversul Separarii: bucatile se reunesc. Program mai rapid: miscarea mouse-ului nu mai redeseneaza tot desenul, redesenarea dupa o modificare de ~2,5 ori mai rapida."),
    ("4.49", "07.12.2026", "Separare profil (sageata ▾ de langa Trim): profilul ales se intrerupe intr-un punct "
                           "sau la intersectiile cu o linie / alt profil. Butonul Anuleaza arata doar pictograma ↶."),
    ("4.48", "06.12.2026", "Import desene PLD (Kovoprog / AGIEVision, electroeroziune cu fir): Deschide accepta .pld (contururi -> linii si arce exacte, elementele auxiliare pe stratul AUXILIAR); Conversie PLD -> DXF pentru un folder intreg (sageata de langa Salveaza), cu raport; tutorial nou."),
    ("4.47", "06.12.2026", "Verificare DXF si Curatare DXF (butoane deasupra desenului, dreapta): lista problemelor "
                           "unui DXF importat (blocuri, Z / extrudare inversata, dubluri, suprapuneri, goluri mici, "
                           "zgomot numeric, SPLINE etc.), aratate pe desen, si repararea celor bifate intr-o singura "
                           "operatie (Ctrl+Z). Tutorial nou."),
    ("4.46", "06.12.2026", "Linie: la trecerea mouse-ului apar capetele (inceput, sfarsit), unghiul fata de OX si "
                           "lungimea. Perpendicular (sageata ▾ de langa Paralel): linia aleasa se roteste in jurul "
                           "intersectiei cu alta dreapta pana devine perpendiculara pe ea. Butoanele Baza desene si "
                           "Postprocesor (deasupra desenului) ascund / arata panoul din stanga. Manualul refacut: "
                           "capturi pentru frezare. Butonul Alezaj+pana fara pictograma (bara <= 1500 px)."),
    ("4.45", "05.12.2026", "Paralel: un profil aflat in interiorul altui contur (ex. piesa in semifabricat) se "
                           "roteste intreg chiar daca are mici goluri; invers, latura dreptunghiului se poate face "
                           "paralela cu o latura a profilului din el - profilul ramane intreg pe loc."),
    ("4.44", "05.12.2026", "Coincidenta: un punct desenat cu Punct in interiorul piesei poate fi punctul de "
                           "prindere - click pe el alege piesa care il cuprinde si o muta cu punctul in tinta "
                           "(ex. in originea 0;0)."),
    ("4.43", "05.12.2026", "Cerc / arc: la trecerea mouse-ului pe langa el apare langa cursor eticheta cu "
                           "coordonatele centrului si diametrul (la arc si raza); apare si in bara de stare."),
    ("4.42", "05.12.2026", "Agatare: in preajma originii 0;0 originea este punctul prioritar (Orig), inaintea "
                           "capetelor, intersectiilor si centrelor din apropiere."),
    ("4.41", "05.12.2026", "Frezare - zonele de restrictie se ajusteaza cu mouse-ul pe desen: marginile si "
                           "colturile se trag, din interior se muta zona intreaga."),
    ("4.40", "05.12.2026", "Frezare - semifabricat dreptunghiular: apare pe desen ca dreptunghi plin la 10 mm in "
                           "jurul conturului; marginile si colturile se ajusteaza tragand cu mouse-ul."),
    ("4.39", "05.12.2026", "Sincronizare automata cu GitHub la inchiderea programului (fereastra proprie, se "
                           "inchide singura; ramane deschisa daca sincronizarea nu reuseste)."),
    ("4.38", "05.12.2026", "Frezare: originea X0 Y0 a piesei se poate alege si cu mouse-ul (butonul Alege pe desen, "
                           "cu agatare); originea este marcata pe desen cu o cruce rosie X0 Y0."),
    ("4.37", "05.12.2026", "Frezare contur exterior cu semifabricat: retrageri optimizate - trecerile se fac cat mai "
                           "mult pe aceeasi parte, legaturile raman la adancime (inapoi pe trecerea facuta + pas "
                           "lateral, ocolire prin aer), conturul incepe langa freza; retragere doar la zonele de "
                           "restrictie."),
    ("4.36", "05.12.2026", "Frezare contur exterior: punctul ales este punctul de INTRARE - freza coboara acolo pe "
                           "fiecare nivel si merge spre contur; degrosarea semifabricatului se face numai in "
                           "limitele lui (fara treceri in aer in jurul piesei)."),
    ("4.35", "05.12.2026", "Frezare - contur exterior: punct de pornire ales pe desen; semifabricat (fara / "
                           "dreptunghi / contur din desen): fara semifabricat conturul se face cu o singura "
                           "traiectorie, cu semifabricat adaosul se curata cu treceri paralele cu conturul, de la "
                           "margine spre piesa; pana la 4 zone de restrictie dreptunghiulare (prinderi) in care "
                           "scula urca la Z retragere."),
    ("4.34", "05.12.2026", "Postprocesor Fidia - Frezare contur / pocket: contur exterior, contur interior si "
                           "pocket cu insule. Traseul centrului frezei e calculat cu raza frezei (fara G41 / G42), "
                           "mereu in sensul avansului (frezare concordanta), cu razele minime posibile (colt "
                           "concav = raza frezei, colt convex ocolit pe arc). Intrare / iesire tangenta, treceri "
                           "in Z, degrosare cu adaos + finisare, golire cu elice G23; I J absolute sau incrementale "
                           "(SWCNC1 IC)."),
    ("4.33", "05.12.2026", "Copiere cu fereastra (sageata ▾ de langa Coincidenta): fereastra trasa cu mouse-ul "
                           "(stanga->dreapta = cuprinse, dreapta->stanga = si atinse; click = un obiect, T = tot), "
                           "apoi punctul de baza (cu agatare) si punctul tinta: copia se pune astfel incat punctul "
                           "de baza ajunge in punctul tinta. Mai multe tinte = mai multe copii; X;Y, @dX;dY, "
                           "@dX;dY*N. Tutorial nou."),
    ("4.32", "04.12.2026", "Tabel gauri editabil: click dreapta pe tabelul din desen deschide fereastra Tabel gauri; "
                           "A+ / A- maresc / micsoreaza tabelul (si marimea textului tastata); zecimale 0 ... 8; "
                           "rubricile Ø burghiu si Filet se pot scrie de mana (dublu click, click dreapta, butonul "
                           "Editeaza), Valori automate = inapoi. Tabelul din desen se actualizeaza imediat; "
                           "setarile si valorile scrise se pastreaza in desen."),
    ("4.31", "02.12.2026", "Tabel gauri (si Gaurire): la cercuri concentrice (lamaj, gaura filetata) se ia doar "
                           "cercul interior - coordonatele si numarul apar o singura data."),
    ("4.30", "02.12.2026", "Filet: gaurile filetate se pun si pe desen - ⌖ Cu mouse-ul (fiecare click = o gaura, cu "
                           "agatare) si ⬚ Puncte din fereastra (punctele si gaurile cuprinse devin gauri filetate); "
                           "refiletarea inlocuieste si nota veche."),
    ("4.29", "02.12.2026", "Desene vechi R12 (AC1009): Dreptunghi, Polilinie, Poligon, Canal, Alezaj+pana, Pocket "
                           "si celelalte instrumente care fac polilinii dadeau eroarea 'LWPOLYLINE requires DXF "
                           "R2000'. Acum in desenele R12 se creeaza o polilinie POLYLINE echivalenta (aceleasi "
                           "varfuri si arce)."),
    ("4.28", "02.12.2026", "Offset: racordarile mai mici decat distanta (ex. R0,02 la -0,15) dispar, laturile "
                           "vecine se intalnesc in colt ascutit (inainte offsetul era refuzat: 'arcul R0.02 ar "
                           "disparea'). Refuzat doar daca dispar toate arcele sau arcul de la capatul unui "
                           "contur deschis."),
    ("4.27", "02.12.2026", "Uneste pe desene importate cu defecte: elementele de lungime zero (arc degenerat) se "
                           "ignora; fiecare capat se lipeste de cel mai apropiat capat liber, deci elementele mai "
                           "scurte decat toleranta (racordari R0,02) nu mai dau ramificatii false; ramificatie = "
                           "3+ capete exact in acelasi punct. Golul dintre doua linii paralele decalate se inchide cu "
                           "un segment de legatura (liniile nu se mai rotesc)."),
    ("4.26", "02.12.2026", "Sterge: fereastra trasa cu mouse-ul ramane fereastra si cand butonul se elibereaza in "
                           "afara desenului (inainte devenea un simplu click). Tasta Delete sterge obiectele "
                           "selectate; Ctrl+Z = anuleaza."),
    ("4.25", "02.12.2026", "Copiere in grila precisa: gabaritul piesei se calculeaza exact (cercurile si arcele "
                           "dupa punctele de cadran), nu dintr-un poligon aproximativ - inainte o gaura Ø10 avea "
                           "gabaritul 9,9951 x 9,9976 si pasul 'distanta intre piese' iesea 29,9951 in loc de 30. "
                           "La gauri (piesa = cercuri) baza este centrul gaurii si pasul este implicit de la centru "
                           "la centru (caseta 'distanta INTRE piese' debifata); eticheta arata 'Pas X (centru la "
                           "centru)'."),
    ("4.24", "02.12.2026", "Postprocesor Fidia, gaurire: dupa scula (M06 T) si turatie (S.. M03, M08) urmeaza "
                           "direct ciclul G8x complet pe prima gaura (fara G00 X Y / G00 Z inainte). La "
                           "urmatoarele gauri se scriu doar coordonatele care se schimba. Sfarsitul operatiei: "
                           "G80, M09, M05 (fiecare pe randul lui)."),
    ("4.23", "02.12.2026", "Trim pe elementele de constructie: click pe o portiune a unei linii infinite o "
                           "elimina pana la cele mai apropiate intersectii; ce ramane devine linie semi-infinita "
                           "(RAY) sau segment, tot pe stratul CONSTRUCTIE. Liniile infinite taie si celelalte "
                           "elemente la Trim. Liniile semi-infinite se vad, se agata (capatul si intersectiile), "
                           "se sterg, se prelungesc pana la ele si intra in Profil ca liniile infinite."),
    ("4.22", "02.12.2026", "Prelungire pana la cerc: la Prelungire la intersectie, daca al doilea element este un "
                           "cerc intreg (sau o polilinie inchisa, o linie infinita) primul element se prelungeste "
                           "pana la el, iar cercul ramane neschimbat (inainte aparea mesajul 'un cerc intreg nu are "
                           "capete'). Limita la Prelungire poate fi si un element de constructie, o linie infinita "
                           "sau un cerc de filet; se pot prelungi si liniile de constructie."),
    ("4.21", "02.12.2026", "Elementele de constructie se vad clar: linie-punct albastra, iar liniile infinite se "
                           "deseneaza pe toata fereastra (inainte se vedea doar un segment scurt langa punctul "
                           "lor). Sterge cu fereastra: trageti cu mouse-ul apasat; stanga->dreapta = se sterg "
                           "obiectele cuprinse complet, dreapta->stanga = si cele atinse (inclusiv liniile infinite). "
                           "Obiectul de sters se evidentiaza inainte de click. Tutorial nou: Sterge cu fereastra."),
    ("4.20", "02.12.2026", "Postprocesor Fidia (centru vertical), prima faza: tab-ul Postprocesor in stanga (langa "
                           "Baza desene) cu setarile programului, lista operatiilor si programul generat (salvare "
                           ".nc, copiere). Butonul Gaurire G8x: pozitiile se bifeaza din tabelul de gauri (aceeasi "
                           "numerotare si origine), ciclul G82 / G83 / G84 / G85 / G86 cu explicatii (dupa manualul "
                           "Fidia MDO2491), scula HSS / HSS-Co / Carbura si materialul piesei -> S si F calculate; "
                           "R / E absolute sau incrementale (CLFINCR), tarodare rigida cu M19 si L = pas."),
    ("4.19", "01.12.2026", "Cota unghiulara: linia care porneste din varf (legata de profil in acel punct) se roteste "
                           "INAINTE de verificarea crestaturii pe disc - pe un profil cu arc mare (segment de cerc) se "
                           "rotea latura profilului in loc de linie."),
    ("4.18", "01.12.2026", "Cota unghiulara profil - linie: linia se roteste (profilul ramane) si cand e LEGATA de profil "
                           "in varf (capat comun cu laturile profilului, latura rupta in acel punct, varf de polilinie); "
                           "conteaza doar ca celalalt capat al ei sa fie liber."),
    ("4.17", "01.12.2026", "Cota unghiulara intre o latura a profilului si o linie LIBERA (nelegata de alt element): "
                           "la unghi nou se roteste doar linia, in jurul varfului - profilul ramane neschimbat (inainte "
                           "un profil cu racordari era luat drept disc cu crestatura si se modifica)."),
    ("4.16", "01.12.2026", "Copiere in grila (sageata ▾ de langa Coincidenta -> Copiere grila): click in interiorul "
                           "piesei sau pe conturul oricarui profil = piesa intreaga + punctul de baza; fereastra cu "
                           "coloane, randuri, pas sau distanta intre piese, unghiul grilei, pozitii omise si tabelul "
                           "pozitiilor (ca la Rotire-copiere)."),
    ("4.15", "01.12.2026", "Copiere prin coincidenta: sageata ▾ de langa Coincidenta -> Copiere; piesa aleasa ramane "
                           "pe loc si fiecare click pe o tinta (punct, dreapta, arc) pune o copie, pana la Esc; "
                           "@dX;dY = fata de ultima copie, @dX;dY*N = N copii la pas egal. Butonul Desen nou se "
                           "numeste acum Nou."),
    ("4.14", "01.12.2026", "Paralel: latura unui contur interior (alezaj cu canal de pana, buzunar) roteste doar acel "
                           "contur, in jurul centrului lui (alezajul ramane pe loc, cotele lui raman parametrice); ca "
                           "referinta se poate alege si o linie libera desenata pe piesa (ramane pe loc)."),
    ("4.13", "01.12.2026", "Varianta portabila: folderul DXF_Manager_Portabil cu DXF_Manager.exe (merge fara Python, "
                           "pe orice Windows), bibliotecile in biblioteci\\, baza si desenele in date\\, exporturile in "
                           "export\\, manualul si istoricul in manual\\, exemplul in exemple\\. Se face cu "
                           "python portabil\\build_portabil.py (pastreaza datele existente) + arhiva .zip."),
    ("4.12", "01.12.2026", "Corectura: cotele liniare / aliniate cu textul intors (scris cu susul in jos, de ex. "
                           "dupa rotire sau oglindire, sau desenate de la dreapta la stanga) se intorc singure ca sa "
                           "se poata citi; valoarea si cota impusa raman."),
    ("4.11", "01.12.2026", "Cota unghiulara pe o crestatura de pe un disc: la unghi nou crestatura se roteste in "
                           "jurul centrului discului, cu latimea si adancimea neschimbate; arcele discului de langa "
                           "ea se lungesc / scurteaza, cotele crestaturii se rotesc cu ea."),
    ("4.10", "01.12.2026", "Cota spre o crestatura / un umar din marginea piesei: cand intinderea simpla ar strica "
                           "o cota impusa (de ex. latimea piesei), se muta doar FASIA cu crestatura (doua taieturi), "
                           "marginile raman pe loc; dintre solutiile posibile se alege cea care schimba cele mai "
                           "putine alte cote."),
    ("4.9", "01.12.2026", "Cota de la piesa la un contur interior (buzunar, gaura, insula): la valoare noua conturul "
                          "interior se muta INTREG (cu ce e in el si cotele lui), daca asa se respecta cotele impuse - "
                          "inainte se intindea si piesa si, cu latimea piesei impusa, modificarea era refuzata."),
    ("4.8", "01.12.2026", "Click dreapta pe profil (modul Selectare): meniul cu proprietatile profilului - contur "
                          "inchis / deschis (capete libere), perimetru, arie (arie neta fara gauri si aria "
                          "conturului exterior), fiecare contur, gabarit; click pe o valoare = copiata in clipboard."),
    ("4.7", "01.12.2026", "Buton Paralel (grupul Pozitionare): o latura dreapta a piesei devine paralela cu o dreapta "
                          "aleasa (linie, latura, axa, linie de constructie) - toata piesa se roteste in jurul "
                          "mijlocului laturii. Butonul Roata dintata se numeste acum Roata. Exercitiul 21."),
    ("4.6", "30.11.2026", "Elemente de constructie: butonul Constructie (randul 4) transforma selectia in elemente de "
                          "constructie (linii infinite, cercuri intregi, strat CONSTRUCTIE) si inapoi; butonul Profil: "
                          "click intr-o zona inchisa de ele = conturul zonei din intersectii (cu insule). Agatare pe "
                          "intersectiile liniilor infinite. Elementele de constructie nu se exporta. Eticheta "
                          "Comanda (randul 4) mai scurta."),
    ("4.5", "30.11.2026", "Tabel gauri: butoanele Regenereaza tabelul (dupa gauri noi / sterse / mutate: tabelul si "
                          "numerele se refac cu aceleasi setari si in acelasi loc) si Sterge tabelul; a doua "
                          "apasare pe Numeroteaza + tabel intreaba daca inlocuieste tabelul existent. Originea "
                          "Colt stanga-jos / stanga-sus se ia numai din piesa (fara tabel, cote, texte)."),
    ("4.4", "30.11.2026", "Tabelul gaurilor din desen are coloanele Nr., X, Y, Ø burghiu si Filet (rubrica Filet "
                          "ramane goala la gaurile nefiletate); coloana Filet si in fereastra Tabel gauri. Nota M10 "
                          "a gaurii filetate se scrie in dreapta-jos, ca sa nu se suprapuna cu numarul gaurii."),
    ("4.3", "30.11.2026", "Grupul Tehnologie (randul 3): Filet - baza de filete metrice ISO (pas gros si fin: d2, d3, "
                          "D1, burghiu, gauri de trecere) si transformarea gaurilor selectate in gauri filetate "
                          "(ISO 6410); Tolerante - baza ISO 286 (H7, g6, ajustaje) si ISO 2768, toleranta ISO pe cote "
                          "(se recalculeaza cu valoarea) si Copie a desenului la media tolerantelor (pentru CNC). "
                          "Butoane: Tutoriale, Manual, Intersectie (etichete mai scurte). Exercitiile 18 si 19."),
    ("4.2", "30.11.2026", "Cota liniara / aliniata: click pe o latura dreapta (nu pe un capat) ia automat "
                          "capetele ei, ramane doar pozitia liniei de cota. Corectura: la modificarea unei cote se "
                          "intinde doar conturul pe care sta cota (cu gaurile lui), chiar daca un chenar sau alt "
                          "contur mare cuprinde toate piesele sau piesele se ating."),
    ("4.1", "30.11.2026", "Corectura: modificarea unei cote liniare intinde doar piesa (piesele) pe care e asezata "
                          "cota; celelalte piese din desen si cotele lor nu se mai misca. Coincidenta: la piesele cu "
                          "colturi racordate gaurile se muta si ele (inainte puteau ramane pe loc)."),
    ("4.0", "30.11.2026", "Macro Poligon regulat (butonul Poligon, grupul Desenare): n laturi pe cercul exterior "
                          "(varfurile pe cerc) sau pe cercul interior (laturile tangente), centru, rotire; afiseaza "
                          "latura, razele, aria si cota intre fete. Exercitiul 17."),
    ("3.9", "30.11.2026", "Cotele alezajului cu pana sunt modificabile (dublu click): Ø reface tot conturul (cu pana "
                          "standard), b si d + t2 / d - t1 schimba canalul; celelalte cote urmeaza conturul."),
    ("3.8", "30.11.2026", "Buton Alezaj+pana (grupul Macro): alezaj sau arbore cu canal de pana paralela, "
                          "b / t1 / t2 standard DIN 6885-1, cote automate, poate inlocui un cerc selectat. "
                          "Butoanele barei sunt mai compacte; Export profil DXF se numeste acum Export profil. "
                          "Exercitiul 16."),
    ("3.7", "30.11.2026", "Tabelul gaurilor (si tabelul rotii dintate) din desen se muta liber cu mouse-ul: in "
                          "modul Selectare click pe tabel si tragere, sau click + click la destinatie."),
    ("3.6", "30.11.2026", "Buton Coincidenta (grupul Pozitionare): muta toata piesa ca un punct al ei sa ajunga in "
                          "alt punct, o dreapta sa devina coliniara cu alta (cu rotire daca nu sunt paralele) sau "
                          "centrul unui arc sa ajunga intr-un punct / in centrul altui arc. Axele sunt acum rosii "
                          "si mult mai lungi. Salveaza ca... e acum in sageata ▾ de langa Salveaza. Exemplul 2j, "
                          "Exercitiul 15."),
    ("3.5", "30.11.2026", "Caseta Axe (axele X / Y pentru cote, nu intra in profil), caseta Cote (arata / ascunde "
                          "cotele) si butonul Bisectoare (linia de la jumatatea unghiului; la paralele linia de "
                          "mijloc). Exemplul 2i. Butonul Tabel gauri s-a mutat in grupul Macro."),
    ("3.4", "29.11.2026", "Uneste refacut: selectie cu fereastra (completa / cu intersectie), click sau T; fereastra "
                          "Uneste elimina segmentele suprapuse si dublurile, inchide golurile pana la toleranta "
                          "aleasa (colturile se refac la intersectia liniilor) si arata rezultatul pe desen."),
    ("3.3", "29.11.2026", "Buton Manual PDF; grupul Ajutor (Tutoriale, Manual) mutat pe randul 3 al barei."),
    ("3.2", "29.11.2026", "Buton Uneste: liniile / arcele / poliliniile legate cap la cap devin o singura polilinie "
                          "(toleranta pentru capete apropiate, T = tot desenul). Exemplul 2h."),
    ("3.1", "29.11.2026", "Offset simetric: s5 (sau ±5, +-5) face cate o copie de fiecare parte a conturului."),
    ("3.0", "29.11.2026", "Buton Tutoriale (F1): pasii pentru fiecare instrument, cu demonstratie automata pe un "
                          "desen nou si Incearca singur."),
    ("2.9", "29.11.2026", "Oglindire: click pe o linie = axa de simetrie (fara al doilea punct). Buton nou "
                          "Translatie: mutare sau copii multiple cu dX, dY (sau din 2 puncte). Exemplul 2g."),
    ("2.8", "29.11.2026", "Canal alungit drept si pe cerc (bara Desenare si fereastra Coordonate). Grupurile si "
                          "randurile barei despartite de linii subtiri albastru inchis. Exemplul 2f, Exercitiul 14."),
    ("2.7", "29.11.2026", "Frezare trocoidala pe un profil (buton Trocoidal): canal exterior / interior / stanga / "
                          "dreapta / centrat, avans pe bucla, adaos. Exercitiul 13."),
    ("2.6", "29.11.2026", "Pocket: portiunile traseului nu se apropie sub 0,1 mm (si la strangulari); o singura "
                          "intrare si o singura iesire, marcate pe desen."),
    ("2.5", "29.11.2026", "Trim pe dreptunghi / polilinii: polilinia ramane polilinie; o latura netaiata de nimic "
                          "se elimina intreaga. Pocket optimizat: cel mai mare pas care curata tot (traseu mai "
                          "scurt), legaturi sigure si la strangulari."),
    ("2.4", "29.11.2026", "Sincronizare intre calculatoare (program si desene) prin GitHub: Sincronizeaza.bat."),
    ("2.3", "29.11.2026", "Pocket optimizat: traseul este o singura polilinie deschisa, continua, fara "
                          "intersectii; curatarea totala micsoreaza pasul uniform."),
    ("2.2", "29.11.2026", "Pocket (golire) cu insule: diametru scula, pas, adaos, curatare totala cu pas micsorat "
                          "local; traseu ca polilinii deschise pe stratul POCKET. Exercitiul 12."),
    ("2.1", "29.11.2026", "Originea 0,0 are simbolul de la masinile unelte (punct zero piesa) si sagetile X / Y."),
    ("2.0", "29.11.2026", "Butoane noi: Prelungire (pana la un element) si Prelungire la intersectie (doua "
                          "elemente). Exemplul 2e si exercitiul 11."),
    ("1.9", "29.11.2026", "Punctele de agatare au tip afisat langa cursor (End, Mid, Cen, Qua, Int, Tan, Grila). "
                          "Atingerea unui cerc / arc afiseaza centrul lui timp de 15 secunde."),
    ("1.8", "29.11.2026", "Offset nou, pe tot conturul: + = spre exterior, - = spre interior, si la contururi "
                          "deschise; merge direct pe polilinii; previzualizare. Exemplul 2d si exercitiul 10."),
    ("1.7", "29.11.2026", "Si inaltimea textului cotelor se aplica imediat tuturor cotelor din desen."),
    ("1.6", "29.11.2026", "Zecimalele si bifa 'Fara zerouri finale' se aplica imediat tuturor cotelor din desen "
                          "(Ctrl+Z = anuleaza)."),
    ("1.5", "29.11.2026", "Meniul de cercuri (sageata de langa Cerc): cerc tangent la 2 linii + raza si cerc "
                          "tangent la 3 linii. Exemplul 2c si exercitiul 9."),
    ("1.4", "29.11.2026", "Rotire noua (originalul se muta) si fereastra de rotire cu tabel: centrul X;Y, "
                          "unghiul, numarul de repetari si pozitiile care nu apar. Exemplul 2b."),
    ("1.3", "28.11.2026", "Tangentele sunt constrangeri automate: la modificarea diametrelor, razelor sau a "
                          "distantei dintre centre liniile raman tangente. Optiunea 'Raza noua' (cerc cu centru "
                          "fix / racordare). Exemplul 3 completat."),
    ("1.2", "28.11.2026", "Grila pe spatiul de desen (bifa Grila / F7, pas automat sau fix); nodurile grilei "
                          "sunt puncte de agatare."),
    ("1.1", "28.11.2026", "Butoanele programului au fond bleu deschis si colturi rotunjite; instrumentul activ "
                          "apare bleu mai inchis. Capturile de ecran au fost refacute."),
    ("1.0", "28.11.2026", "Prima editie: baza de desene, PDF, nota de comanda, desenare, modificare, cotare "
                          "(inclusiv unghiulara), cote parametrice si impuse, tabel gauri + Excel CNC, roata "
                          "dintata, export profil pentru masina, 5 exemple si 8 exercitii."),
]

# ------------------------------------------------------------------ fonturi si stiluri
FD = r"C:\Windows\Fonts"
pdfmetrics.registerFont(TTFont("Arial", os.path.join(FD, "arial.ttf")))
pdfmetrics.registerFont(TTFont("Arial-Bold", os.path.join(FD, "arialbd.ttf")))
pdfmetrics.registerFont(TTFont("Arial-Italic", os.path.join(FD, "ariali.ttf")))
pdfmetrics.registerFont(TTFont("Consolas", os.path.join(FD, "consola.ttf")))
pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="Arial-Bold", italic="Arial-Italic",
                              boldItalic="Arial-Bold")

BLUE = colors.HexColor("#1f4e79")
LIGHT = colors.HexColor("#eef3f9")
TIPBG = colors.HexColor("#fff8e1")
WARNBG = colors.HexColor("#fdecea")

S = {
    "title": ParagraphStyle("title", fontName="Arial-Bold", fontSize=28, leading=34, textColor=BLUE,
                            alignment=TA_CENTER, spaceAfter=10),
    "sub": ParagraphStyle("sub", fontName="Arial", fontSize=14, leading=18, alignment=TA_CENTER,
                          textColor=colors.HexColor("#444444")),
    "h1": ParagraphStyle("h1", fontName="Arial-Bold", fontSize=17, leading=21, textColor=BLUE,
                         spaceBefore=6, spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName="Arial-Bold", fontSize=12.5, leading=16, textColor=BLUE,
                         spaceBefore=10, spaceAfter=4, keepWithNext=1),
    "p": ParagraphStyle("p", fontName="Arial", fontSize=10, leading=14, spaceAfter=5),
    "li": ParagraphStyle("li", fontName="Arial", fontSize=10, leading=13.5),
    "cap": ParagraphStyle("cap", fontName="Arial-Italic", fontSize=8.5, leading=11, alignment=TA_CENTER,
                          textColor=colors.HexColor("#555555"), spaceAfter=8),
    "cell": ParagraphStyle("cell", fontName="Arial", fontSize=9, leading=11.5),
    "cellb": ParagraphStyle("cellb", fontName="Arial-Bold", fontSize=9, leading=11.5, textColor=colors.white),
    "toc1": ParagraphStyle("toc1", fontName="Arial", fontSize=11, leading=17, leftIndent=10),
    "toc2": ParagraphStyle("toc2", fontName="Arial", fontSize=9.5, leading=13, leftIndent=28,
                           textColor=colors.HexColor("#333333")),
}

story = []
_h1 = [0]
_h2 = [0]


def K(t):
    """Text de tastat / buton, evidentiat."""
    return f'<font name="Consolas" backColor="#eef1f5"> {t} </font>'


def B(t):
    return f"<b>{t}</b>"


def H1(t):
    _h1[0] += 1
    _h2[0] = 0
    story.append(PageBreak())
    p = Paragraph(f"{_h1[0]}. {t}", S["h1"])
    p.toc_level = 0
    story.append(p)


def H2(t):
    _h2[0] += 1
    p = Paragraph(f"{_h1[0]}.{_h2[0]} {t}", S["h2"])
    p.toc_level = 1
    story.append(p)


def P(t):
    story.append(Paragraph(t, S["p"]))


def STEPS(items, bullet=False):
    lf = ListFlowable([ListItem(Paragraph(t, S["li"]), leftIndent=16) for t in items],
                      bulletType="bullet" if bullet else "1", start=None if bullet else 1,
                      bulletFontName="Arial-Bold" if not bullet else "Arial", bulletFontSize=9.5,
                      leftIndent=16, spaceAfter=6)
    story.append(lf)
    story.append(Spacer(1, 3))


def BOX(t, kind="tip"):
    bg, label = {"tip": (TIPBG, "Sfat"), "warn": (WARNBG, "Atentie"), "info": (LIGHT, "De retinut")}[kind]
    tb = Table([[Paragraph(f"<b>{label}:</b> {t}", S["li"])]], colWidths=[16.4 * cm])
    tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("BOX", (0, 0), (-1, -1), 0.4, colors.grey),
                            ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                            ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story.append(tb)
    story.append(Spacer(1, 7))


def TABLE(rows, widths, head=True):
    data = [[Paragraph(str(c), S["cellb"] if (head and i == 0) else S["cell"]) for c in r]
            for i, r in enumerate(rows)]
    tb = Table(data, colWidths=[w * cm for w in widths], repeatRows=1 if head else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b0b8c4")),
          ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if head:
        st += [("BACKGROUND", (0, 0), (-1, 0), BLUE)]
        st += [("BACKGROUND", (0, i), (-1, i), LIGHT) for i in range(2, len(rows), 2)]
    tb.setStyle(TableStyle(st))
    story.append(tb)
    story.append(Spacer(1, 8))


def IMG_(name, width_cm, caption=None):
    p = os.path.join(IMG, name)
    if not os.path.exists(p):
        P(f"<i>[imagine lipsa: {name} - rulati make_manual.py --imagini]</i>")
        return
    w, h = PILImage.open(p).size
    im = Image(p, width=width_cm * cm, height=width_cm * cm * h / w)
    parts = [im]
    if caption:
        parts.append(Paragraph(caption, S["cap"]))
    else:
        parts.append(Spacer(1, 6))
    story.append(KeepTogether(parts))


# ==================================================================== CONTINUT
def continut():
    # ---------------- coperta
    story.append(Spacer(1, 3.5 * cm))
    story.append(Paragraph("DXF Manager", S["title"]))
    story.append(Paragraph("Manual de utilizare", S["sub"]))
    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph("Baza de desene  -  Desenare  -  Cotare parametrica  -  Exemple si exercitii", S["sub"]))
    story.append(Spacer(1, 1.2 * cm))
    IMG_("ex1_placa.png", 11)
    story.append(Spacer(1, 1 * cm))
    story.append(Paragraph(f"Versiunea manualului {VERSIUNE}  -  {DATA}", S["sub"]))
    story.append(PageBreak())
    story.append(Paragraph("Cuprins", S["h1"]))
    toc = TableOfContents()
    toc.levelStyles = [S["toc1"], S["toc2"]]
    story.append(toc)

    # ---------------- 1
    H1("Despre program")
    P("DXF Manager este un program pentru desenele de executie in format DXF. Cu el puteti:")
    STEPS(["deschide si vedea fisiere DXF (din orice program CAD sau masina);",
           "desena piese 2D precis, prin click sau prin coordonate tastate (cu calcule);",
           "pune cote - orizontale, verticale, aliniate, diametru, raza, unghiulare - si modifica desenul "
           "<b>prin cote</b> (cote parametrice si cote impuse);",
           "pastra desenele intr-o <b>baza de date</b> (cod, denumire, destinatie, descriere);",
           "scoate desene in PDF la scara standard si genera <b>note de comanda</b>;",
           "face tabelul gaurilor (cu export Excel pentru ciclurile de gaurire CNC);",
           "salva un profil curat in DXF pentru masini (electroeroziune cu fir, laser, CNC)."], bullet=True)
    H2("Pornire si foldere")
    P(f"Programul se porneste cu dublu-click pe {K('DXF_Manager.bat')} din folderul "
      f"{B('Desktop\\\\DXF_Manager')}. In acelasi folder se afla:")
    TABLE([["Fisier / folder", "Ce contine"],
           ["desene.db", "Baza de date (codurile, denumirile etc.). Nu o stergeti."],
           ["desene\\", "Copiile DXF ale desenelor din baza (numite dupa cod, ex. PL-001.dxf)."],
           ["export\\", "PDF-urile exportate si notele de comanda (cate un subfolder cu data si ora)."],
           ["Manual_DXF_Manager.pdf", "Acest manual."]], [5, 11.4])
    BOX("Copiati periodic tot folderul DXF_Manager pe un stick sau in alt loc - asa aveti copie a bazei "
        "si a tuturor desenelor.", "tip")
    H2("Varianta portabila (fara Python)")
    P(f"Pentru calculatoarele fara Python exista varianta portabila: folderul {B('DXF_Manager_Portabil')} "
      "(si arhiva DXF_Manager_Portabil.zip). Se copiaza intreg, oriunde (stick, alt calculator cu Windows 10 / 11), "
      f"si se porneste cu dublu-click pe {K('DXF_Manager.exe')}. Nu trebuie instalat nimic.")
    TABLE([["Fisier / folder", "Ce contine"],
           ["DXF_Manager.exe", "Programul."],
           ["biblioteci\\", "Python si toate bibliotecile programului - nu se sterge si nu se muta nimic din el."],
           ["date\\desene.db, date\\desene\\", "Baza de desene si DXF-urile ei."],
           ["export\\", "PDF-urile si notele de comanda exportate."],
           ["manual\\", "Acest manual (si butonul Manual din program)."],
           ["exemple\\", "Un desen de proba (exemplu_flansa.dxf)."],
           ["CITESTE.txt", "Explicatia folderului."]], [5, 11.4])
    P(f"Varianta {B('DXF Laser')} (folderul DXF_Laser, programul {K('DXF_Laser.exe')}) este aceeasi, fara "
      "postprocesorul CNC (panoul Postprocesor, Gaurire G8x, Frezare contur / pocket) si fara simulatoarele 3D: "
      "desenare, cotare, baza de desene, PDF, nota de comanda, tabel gauri si export profil. "
      "Capitolele despre postprocesor din acest manual nu se aplica variantei DXF Laser.")
    P(f"Varianta {B('DXF Manager Lite')} (folderul DXF_Manager_Lite, programul {K('DXF_Manager_Lite.exe')}) este "
      "cea mai mica, facuta pentru a fi trimisa altor persoane: ca DXF Laser, dar si fara Forta stantare, fara "
      "manual si fara vocea tutorialelor; baza de desene porneste GOALA (desenele firmei nu pleaca cu ea). Se "
      "construieste cu python portabil\\build_portabil.py --minim.")
    BOX("Varianta portabila are baza ei de desene (date\\) si NU se sincronizeaza cu GitHub. Pentru copie de "
        "siguranta copiati folderul date\\. La o versiune noua a programului (python portabil\\build_portabil.py), "
        "baza si desenele din folderul portabil se pastreaza; se inlocuiesc doar programul, bibliotecile, "
        "manualul si exemplele.", "info")
    H2("Fereastra programului")
    IMG_("fereastra.png", 16.4, "Fereastra principala: sus barele de instrumente, stanga baza de desene, "
                                "dreapta desenul, jos bara de stare.")
    TABLE([["Zona", "Rol"],
           ["Bara de sus - randul 1", "Fisier (deschide, desen nou, salvare, adaugare in baza), Vizualizare, "
                                      "Masina (export profil, Pocket, Trocoidal), Macro (butonul 🧩 Macro: arata / ascunde tab-ul Macro din stanga), Pozitionare (Coincidenta cu copierile din ▾, Paralel / Perpendicular din ▾)."],
           ["Randul 2", "Desenare (inclusiv cercuri, bisectoare si canale alungite) si Cotare (inclusiv "
                        "editarea cotelor)."],
           ["Randul 3", "Modificare (trim, prelungire, offset, uneste, racordare, tesire, oglindire, rotire, "
                        "translatie, stergere), Tehnologie (Filet, Tolerante) si Ajutor (Tutoriale, Manual)."],
           ["Randul 4", "Orto, Agatare, Grila si pasul ei, casetele Axe si Cote, Constructie si Profil, inaltimea "
                        "textului cotelor, zecimale; in dreapta butonul ⓘ Despre."],
           ["Stanga", "Panoul cu trei taburi: Baza desene (cautarea in baza, lista desenelor, butoanele Export "
                      "PDF si Nota de comanda), Macro (toate macro-urile: Coordonate, Roata dintata, Roata pentru "
                      "lant, Canelura priza de putere, Alezaj + pana, Poligon regulat, Tabel gauri) si Postprocesor "
                      "(programul CNC Fidia sau Fermat WFT 13). Panoul se ascunde / apare "
                      "cu butoanele Baza desene, Macro si Postprocesor de deasupra desenului. Tot deasupra desenului, in dreapta: Verificare DXF, Curatare DXF, Forta stantare si Ordonare cote."],
           ["Dreapta", "Desenul. Originea 0,0 este marcata cu simbolul de punct zero de la masinile unelte "
                       "(cerc cu doua cadrane negre) si sagetile axelor X si Y (doar pe ecran)."],
           ["Jos", "Bara de stare: va spune mereu ce urmeaza sa faceti si arata coordonatele cursorului."]],
          [4.2, 12.2])
    BOX("Tineti mouse-ul o clipa pe orice buton: apare o explicatie scurta a functiei (help). "
        "Instrumentul activ are butonul colorat bleu mai inchis. Grupurile si randurile barei sunt despartite "
        "de linii subtiri albastru inchis.", "tip")
    IMG_("bara.png", 16.4, "Barele de instrumente.")
    P(f"{B('Panoul din stanga se poate ascunde')}: deasupra desenului, in stanga numelui desenului, sunt butoanele "
      f"{K('🗄 Baza desene')}, {K('🧩 Macro')} si {K('⚙ Postprocesor')}. Butonul panoului afisat este scris ingrosat. Click pe el "
      "= panoul se ascunde si desenul ocupa toata latimea ferestrei; click pe celalalt buton = panoul apare (sau "
      "ramane) cu tab-ul acela. Cand porniti Gaurire sau Frezare, panoul Postprocesor apare singur. Butonul "
      f"{K('🧩 Macro ▸')} din bara (randul 1) face acelasi lucru ca butonul Macro de deasupra desenului.")
    H2("Tab-ul Macro")
    P("Toate macro-urile (piese complete facute din cateva valori) sunt intr-un singur loc: tab-ul Macro din "
      "panoul din stanga. Fiecare macro are un buton mare si o descriere scurta; click = se deschide fereastra "
      "lui, rezultatul se pune in desenul curent (sau intr-un desen nou daca nu e nimic deschis).")
    TABLE([["Macro", "Ce face"],
           ["⌨ Coordonate", "puncte si elemente scrise numeric (linii, cercuri, arce, dreptunghiuri, canale)"],
           ["⚙ Roata dintata", "roata cilindrica cu dinti drepti, flanc evolventic, tabel cu date"],
           ["⛓ Roata pentru lant", "lant cu role ISO 606, profil exact din arce, cota peste role"],
           ["✳ Canelura priza de putere", "butuc canelat ISO 500-3 tip 1 / 2 / 3 sau canelura proprie"],
           ["⌀ Alezaj + canal de pana", "alezaj sau arbore cu pana DIN 6885, cote parametrice"],
           ["⬡ Poligon regulat", "n laturi pe cercul exterior sau tangente la cercul interior"],
           ["⊕ Tabel gauri", "tabelul gaurilor in desen si in Excel pentru CNC"]], [5.2, 11.2])
    P("Originea 0,0 a desenului este marcata ca punctul zero al piesei pe masinile unelte: cerc cu doua "
      "cadrane negre, cruce si sagetile axelor X si Y. Simbolul are aceeasi marime la orice zoom si nu "
      "intra in DXF sau in PDF.")
    IMG_("origine.png", 4.5, "Simbolul originii (punct zero piesa).")
    H2("Tutoriale (F1) si Manual PDF")
    P(f"Butonul {K('ⓘ Despre')} (randul 4, dreapta) arata numele programului, versiunea, data, varianta si "
      "autorul.")
    P(f"Grupul Ajutor (randul 3 al barei) are doua butoane. {K('Manual')} deschide acest manual "
      "(fisierul Manual_DXF_Manager.pdf de langa program sau din folderul manual) in programul de PDF al "
      "calculatorului.")
    P(f"Butonul {K('Tutoriale')} (sau tasta F1) deschide o fereastra cu mici tutoriale "
      "pentru fiecare instrument: desenare (punct, linie, polilinie, dreptunghi, cercuri, arc, tangenta, canale, "
      "fereastra Coordonate), modificare (trim, prelungire, offset, racordare, tesire, oglindire, rotire-copiere, "
      "translatie), cotare si masina (pocket, trocoidal). In stanga alegeti subiectul; in dreapta apar pasii si "
      "un sfat.")
    TABLE([["Buton", "Ce face"],
           ["Demonstratie pe desen nou", "deschide un desen gol si executa pasii pe rand: pasul curent e "
                                         "evidentiat cu galben, click-urile sunt marcate cu un cerc rosu pe desen. "
                                         "Viteza: lenta / normala / rapida. Daca desenul curent are modificari, "
                                         "programul intreaba intai daca le salveaza."],
           ["Voce", "bifat: la alegerea unui tutorial se citeste introducerea, iar in demonstratie fiecare "
                       "pas este citit cu voce (pasul urmator asteapta sfarsitul explicatiei), la final sfatul. "
                       "Vocea vine din fisierele din folderul voce de langa program; fara ele tutorialele merg "
                       "la fel, fara sunet."],
           ["Opreste", "opreste demonstratia (si vocea) in pasul curent."],
           ["Incearca singur", "porneste instrumentul respectiv, ca sa repetati pasii cu mana dumneavoastra."]],
          [4.6, 11.8])
    IMG_("tutoriale.png", 13, "Fereastra Tutoriale in timpul unei demonstratii (pasul 4 este cel curent).")

    # ---------------- 2 baza
    H1("Baza de desene")
    H2("Deschiderea unui fisier, cu previzualizare")
    P(f"{K('Deschide')} arata in stanga lista de fisiere DXF si PLD, iar in dreapta desenul fisierului ales, cu gabaritul "
      "si numarul de elemente. Fisierul se deschide cu dublu-click, Enter sau butonul Deschide.")
    IMG_("deschide_dialog.png", 14, "Fereastra Deschide: lista de fisiere si previzualizarea desenului ales.")
    TABLE([["Element", "Ce face"],
           ["Sus / casuta cu calea", "Folderul de deasupra; in lista casutei sunt folderele folosite recent, Desktop si "
            "discurile. Se poate scrie si calea (folder sau fisier), apoi Enter."],
           ["Cauta", "Raman in lista doar numele care contin textul scris."],
           ["Nume / Modificat / KB", "Click pe titlul coloanei ordoneaza lista; al doilea click inverseaza ordinea."],
           ["Fereastra Windows", "Fereastra obisnuita de alegere, fara previzualizare (de ex. pentru retea)."]], [5.0, 11.4])
    H2("Adaugarea unui desen in baza")
    STEPS([f"Deschideti un DXF cu {K('Deschide')} sau desenati unul nou cu {K('Nou')}.",
           f"Apasati {K('In baza')}.",
           f"Completati: {B('Cod')} (obligatoriu, unic - ex. PL-001), {B('Denumire')} (obligatoriu), "
           f"{B('Destinatie')} (alegeti din lista valorilor deja folosite sau scrieti una noua) si "
           f"{B('Descriere')}.",
           f"Apasati {K('Salveaza')}. Desenul se copiaza in folderul desene\\ cu numele codului."])
    BOX("Diacriticele (a, a, i, s, t cu semne) se transforma automat in litere simple, ca textul sa apara corect "
        "in PDF, DXF si pe masini.", "info")
    H2("Cautare si filtrare")
    P(f"In caseta {B('Cautare in baza')} alegeti campul ({B('Toate campurile')}, Cod, Denumire, Destinatie sau "
      f"Descriere), scrieti textul cautat si apasati {K('Cauta')} sau Enter. Se gasesc si potriviri partiale "
      f"(ex. \"flans\" gaseste \"Flansa D120\"). {K('Toate')} anuleaza filtrul.")
    H2("Deschidere, editare, stergere")
    TABLE([["Actiune", "Cum"],
           ["Deschide desenul", "Dublu-click pe rand sau butonul Deschide."],
           ["Modifica datele (cod, denumire...)", "Selectati randul, Editeaza date."],
           ["Salveaza modificarile din desen", "Butonul Salveaza din bara Fisier (scrie peste copia din baza)."],
           ["Salveaza desenul in alt loc", "sageata ▾ de langa Salveaza → Salveaza ca... (fisier DXF oriunde pe disc)."],
           ["Sterge din baza", "Selectati randurile, Sterge (cere confirmare)."],
           ["Selecteaza toate randurile afisate", "Selecteaza tot."]], [6, 10.4])
    H2("Export PDF")
    STEPS(["Selectati desenele in lista (Ctrl+click / Shift+click). Daca nu selectati nimic, se exporta "
           "<b>toate randurile afisate</b> - adica rezultatul cautarii.",
           f"Apasati {K('Export PDF')}, alegeti formatul (A4, A3, A2, A1), Alb-negru si daca vreti si un PDF comun.",
           "Programul alege singur scara standard (1:1, 1:2, 2:1...) si pune un cartus cu codul, denumirea "
           "si destinatia. Fisierele apar in export\\Desene_data_ora."])
    H2("Nota de comanda")
    STEPS(["Filtrati / selectati desenele de comandat (ex. Destinatie = \"Banc proba\").",
           f"Apasati {K('Nota de comanda')}.",
           "Completati numarul (se propune automat urmatorul), data, beneficiarul, furnizorul, termenul, "
           "cine a intocmit si observatii. La fiecare pozitie modificati cantitatea si unitatea de masura.",
           f"Bifati {B('Ataseaza desenele')} daca vreti un singur PDF: nota + toate desenele. Apasati Genereaza."])
    BOX("Comanda pentru toate piesele unei masini: cautati dupa Destinatie, apasati Selecteaza tot, apoi "
        "Nota de comanda.", "tip")
    H2("Sincronizarea intre calculatoare")
    P("Programul si baza de desene (desene.db si folderul desene) se pot folosi pe mai multe calculatoare "
      "(de exemplu acasa si la fabrica), prin depozitul GitHub al proiectului. Exporturile (PDF, note) raman "
      "pe fiecare calculator.")
    STEPS([f"Dublu-click pe {B('Sincronizeaza.bat')} cand incepeti lucrul si dupa ce ati lucrat (adaugat, "
           "modificat sau sters desene).",
           "Se aduc noutatile de pe celalalt calculator, programul se actualizeaza, desenele se impaca si ce "
           "s-a schimbat aici se trimite inapoi. Fereastra arata ce s-a facut.",
           "Inchideti programul DXF Manager inainte de sincronizare, ca baza sa nu fie in lucru."])
    P(f"{B('Automat la inchidere')}: cand inchideti DXF Manager, sincronizarea porneste singura intr-o fereastra "
      "separata (programul se inchide imediat). Daca totul e in regula fereastra se inchide dupa cateva "
      "secunde; daca nu (fara internet, conflict) ramane deschisa cu mesajul - rulati atunci Sincronizeaza.bat "
      "mai tarziu. La inceputul lucrului pe celalalt calculator rulati Sincronizeaza.bat ca sa aduceti noutatile.")
    BOX("Daca aceeasi baza sau acelasi desen a fost modificat pe ambele calculatoare intre doua sincronizari, "
        "ramane varianta calculatorului pe care rulati sincronizarea, iar cealalta se pastreaza alaturi cu "
        "numele <fisier>.conflict_<data> - nu se pierde nimic. Sincronizati des ca sa evitati asta.", "info")

    # ---------------- 3 vizualizare
    H1("Verificare si curatare DXF")
    P("DXF-urile primite din alte programe (AutoCAD, programe de masini, desene vechi) au adesea probleme "
      "care nu se vad pe ecran, dar strica exportul pentru masina, trim-ul sau unirea segmentelor: blocuri, "
      "elemente desenate la alta cota Z sau 'cu fata in jos', linii dublate, goluri de cateva miimi intre capete. "
      f"Deasupra desenului, in dreapta, sunt doua butoane: {K('🔍 Verificare DXF')} si {K('✔ Curatare DXF')}.")
    STEPS([f"{K('Verificare DXF')} deschide fereastra cu lista problemelor gasite in desenul deschis: tipul "
           "problemei, cate elemente are si detalii. Desenul nu se schimba.",
           "Click pe o problema: sub lista apare explicatia (ce inseamna si cum se repara), iar elementele ei se "
           "coloreaza cu rosu pe desen; punctele (capete libere, goluri) sunt incercuite cu albastru.",
           f"{K('Arata pe desen')} face zoom pe problema aleasa.",
           f"{K('Curatare DXF')} (butonul de deasupra desenului sau cel din fereastra) trece fereastra in modul "
           "curatare: in coloana Repara, problemele care se pot repara automat sunt bifate. Click in coloana "
           "Repara = bifeaza / debifeaza.",
           f"{K('Curata problemele bifate')}: programul repara tot ce e bifat, verifica din nou desenul si scrie "
           "ce a facut. Raman in lista doar problemele care trebuie corectate de mana."])
    IMG_("verificare_dxf.png", 13, "Fereastra Verificare DXF: lista problemelor unui DXF importat; problema aleasa "
                                  "(golul de 0,005 mm) este explicata sub lista.")
    IMG_("verificare_dxf_desen.png", 13, "Problema aleasa pe desen: elementele cu rosu, capetele cu cercuri albastre.")
    TABLE([["Problema", "Ce face curatarea"],
           ["Blocuri (INSERT)", "Blocul se descompune in elementele lui (si blocurile din interior), la pozitia, "
                                "scara si rotatia lui."],
           ["Elemente la Z diferit de 0 / extrudare inversata", "Elementele se aduc in planul XY (Z = 0). Arcele si "
                                "cercurile 'cu fata in jos' (extrudare -Z) se rescriu normal, in acelasi loc."],
           ["Elemente inclinate fata de planul XY", "Doar se semnaleaza (nu se pot aduce in plan fara a le "
                                "deforma)."],
           ["Elemente de lungime zero (linii, cercuri / arce de raza 0)", "Se sterg."],
           ["Varfuri dublate in polilinii", "Varfurile dublate se elimina."],
           ["Elemente duplicate", "Se sterge dublura (daca o linie e peste latura unei polilinii, polilinia "
                                  "ramane)."],
           ["Linii / arce suprapuse partial", "Liniile pe aceeasi dreapta (sau arcele cu acelasi centru si raza) "
                                              "care se acopera se reunesc intr-un singur element."],
           ["Cercuri / arce desenate din segmente drepte", "Poligonul cu multe laturi mici devine cerc sau arc adevarat, "
            "cu centru si diametru (abatere sub 0,002 mm). Un hexagon sau alt poligon cu laturi mari ramane neschimbat."],
           ["Zgomot numeric (ex. 49,9999999)", "Valorile aflate la mai putin de 0,0000005 mm de o valoare cu 2 "
                                               "zecimale se rotunjesc (49,9999999 -> 50)."],
           ["Goluri mici intre capete", "Capetele mai apropiate decat golul maxim se unesc: capatul liniei / "
                                        "poliliniei se muta in celalalt capat; intre doua arce se pune o linie "
                                        "scurta."],
           ["Curbe SPLINE / ELIPSA *", "Se transforma in polilinie din segmente scurte (abatere maxima "
                                       "0,001 mm)."],
           ["Elemente neacceptate (hasura, solid, imagine, 3D) *", "Se sterg."],
           ["Capete libere, elemente foarte scurte, straturi oprite / inghetate, unitati diferite de mm",
            "Doar se semnaleaza: verificati si corectati de mana."]],
          [5.6, 10.8])
    BOX("Golul maxim (implicit 0,01 mm) se scrie sus in fereastra; dupa schimbare apasati Verifica din nou. "
        "Problemele marcate cu * nu sunt bifate implicit: bifati-le daca doriti. "
        "Toata curatarea este o singura operatie: Ctrl+Z (Anuleaza) readuce desenul exact cum era.", "tip")

    H1("Mai multe fisiere pe acelasi desen (Importa)")
    P(f"{K('Importa')} (bara Fisier) aduce unul sau mai multe fisiere DXF sau PLD (Kovoprog) pe desenul deschis, fara "
      "sa-l inchida. Asa se cupleaza pe un singur desen piese desenate separat. Daca nu e deschis niciun desen, se "
      "face unul nou.")
    STEPS([f"{K('Importa')} -> alegeti fisierele (Ctrl+click sau Shift+click = mai multe deodata); desenul celui ales "
           "se vede in dreapta.",
           f"In fereastra apare lista cu marimea fiecarui fisier si previzualizarea celui ales in lista. {K('Adauga fisiere')} aduce si din alt folder; "
           f"{K('Scoate din lista')} renunta la cele selectate.",
           "Alegeti asezarea (tabelul de mai jos).",
           f"{K('Importa')}. Tot importul este o singura operatie: Ctrl+Z il anuleaza."])
    IMG_("import_dialog.png", 11, "Fereastra Importa: fisierele alese, asezarea si previzualizarea.")
    TABLE([["Asezare", "Ce face"],
           ["Unul langa altul", "Fiecare fisier se pune la dreapta desenului, la distanta scrisa (implicit 20 mm), cu "
            "marginea de jos aliniata."],
           ["La coordonatele din fisier", "Nimic nu se muta: originile 0;0 ale fisierelor se suprapun. Potrivit pentru "
            "piese desenate fata de aceeasi origine."]], [5.6, 10.8])
    IMG_("import_desen.png", 14, "O placa si doua fisiere importate (DXF si PLD), unul langa altul.")
    P(f"Cuplarea: {K('Coincidenta')} (punct pe punct, latura pe latura, centru pe centru) sau {K('Translatie')} muta "
      "piesa importata cu tot ce contine: gauri, cote.")
    TABLE([["Situatie", "Ce face importul"],
           ["Cercuri / arce venite ca polilinii", "Multe programe scriu cercul ca poligon cu laturi mici sau ca doua "
            "semicercuri. Cu bifa pusa (implicit) devin cercuri si arce adevarate: au centru, se coteaza cu Diametru / Raza "
            "si intra in tabelul de gauri. Bara de stare spune cate au fost refacute."],
           ["Straturi, blocuri, cote", "Vin cu piesa. Un strat care exista deja isi pastreaza culoarea din desenul "
            "curent; un bloc cu acelasi nume primeste alt nume."],
           ["Axele X / Y, tabelul de gauri, punctele fixe", "Nu se aduc: tin de originea desenului lor. Tabelul de gauri "
            "se face din nou pentru desenul comun."],
           ["Fisier in alta unitate (inch, cm)", "Se trece in unitatea desenului; debifati caseta daca unitatea scrisa "
            "in fisier e gresita."],
           ["Desenul curent este DXF R12", "Curbele spline si elipsele devin polilinii (abatere sub 0,001 mm)."],
           ["Fisier care nu se poate citi", "Apare cu rosu in fereastra; celelalte se importa."]], [5.6, 10.8])
    BOX("Fisierele importate nu se modifica. Daca desenul curent e din baza, Salveaza scrie peste el: pentru un desen "
        "nou folositi Salveaza ca sau In baza.", "warn")

    H1("Desene PLD (Kovoprog / AGIEVision)")
    P("Desenele facute in programul masinii de electroeroziune cu fir (Kovoprog / AGIEVision, fisiere .pld) se "
      "deschid direct, fara programul masinii: contururile se transforma in linii si arce DXF, cu valorile exacte "
      "din fisier (coordonate, centre, raze).")
    STEPS([f"{K('Deschide')} -> alegeti fisierul .pld (lista de fisiere arata implicit DXF si PLD).",
           "Desenul apare ca orice DXF: contururile pe stratul 0, cercurile si arcele desenate ca auxiliare in "
           "Kovoprog punctat, pe stratul AUXILIAR.",
           f"Pentru a-l pastra: {K('Salveaza ca')} (fisier DXF; numele propus este cel al fisierului .pld, cu "
           "extensia .dxf). Fisierul .pld nu se modifica niciodata."])
    P(f"Conversie pentru multe fisiere: sageata {K('▾')} de langa {K('Salveaza')} -> "
      f"{K('Conversie PLD -> DXF')}. Alegeti folderul: toate fisierele .pld din el si din subfoldere primesc un "
      "DXF alaturi, cu acelasi nume. La sfarsit se scrie in folder raportul conversie_pld_raport.txt.")
    TABLE([["Situatie", "Ce face conversia"],
           ["Exista deja nume.dxf", "Nu se suprascrie: DXF-ul nou se scrie ca nume_pld.dxf."],
           ["Exista si nume.dxf si nume_pld.dxf", "Fisierul se sare (apare in raport)."],
           ["Fisier .pld fara contururi (gol)", "Nu se scrie DXF; apare in raport la Fara geometrie."],
           ["Contur cu intreruperi", "DXF-ul se scrie; fisierul apare in raport la De verificat."]],
          [5.6, 10.8])
    BOX("Dupa import, Verificare DXF arata imediat daca vreun contur are capete libere. Liniile de intrare a "
        "firului desenate in Kovoprog apar ca linii obisnuite.", "tip")

    H1("Vizualizare si selectie")
    TABLE([["Actiune", "Cum"],
           ["Zoom", "Rotita mouse-ului (zoom in jurul cursorului)."],
           ["Deplasare (pan)", "Tineti apasata rotita mouse-ului si trageti."],
           ["Tot desenul", "Incadreaza (originea 0,0 ramane vizibila)."],
           ["Selectare contur", "Selectare, apoi click pe o linie/arc: se selecteaza tot conturul legat cap la cap "
                                "(portocaliu)."],
           ["Adauga / scoate un obiect", "Ctrl+click."],
           ["Deselectare / renuntare", "Esc."],
           ["Editare cota", "Dublu-click pe cota (fara alt instrument activ)."]], [4.5, 11.9])

    # ---------------- 4 desenare
    H1("Desenare")
    H2("Zona de valori de sub desen: valori tastate")
    P("Sub desen (deasupra butoanelor de zoom) este o zona fixa de valori. Cand un instrument de desenare este "
      "activ, in ea apar valorile elementului: titlul spune pasul (ex. Linie: punctul urmator), langa el sunt "
      "campurile, apoi indicatia tastelor. Zona nu se misca dupa mouse si nu acopera desenul; fara instrument ales "
      "arata un text de asteptare. Valorile urmaresc mouse-ul. "
      "Incepeti sa tastati oriunde pe desen: cifrele intra direct in campul curent, fara click. "
      "Ce ati tastat ramane fixat (camp portocaliu), iar mouse-ul mai da doar valorile nefixate. "
      f"{B('Tab')} = campul urmator (Shift+Tab = inapoi): campul in care intrati se goleste, iar mouse-ul nu-l mai "
      "rescrie cat timp scrieti in el; intr-un camp deja fixat prima tasta inlocuieste valoarea veche (sagetile "
      f"stanga / dreapta = corectati valoarea existenta). {B('Enter')} = punctul se pune, {B('Esc')} = renunta. "
      "Un click pe desen respecta si el valorile fixate. Indicatia completa a pasului si optiunile "
      "instrumentului apar in bara de jos a ferestrei.")
    TABLE([["Instrument / pas", "Campuri", "Observatie"],
           ["orice punct (primul punct, centru, colt)", "X, Y", "coordonate absolute"],
           ["Linie, Polilinie: punctul urmator", "L, unghi", "lungime si unghi (grade, trigonometric)"],
           ["Dreptunghi: coltul opus", "Latime, Inaltime", "semnul din partea mouse-ului; +/- = semn impus"],
           ["Cerc: dupa centru", "R, Ø", "se fixeaza unul, celalalt se calculeaza"],
           ["Canal: al doilea capat / latimea", "L, unghi / Latime", ""],
           ["Canal pe cerc: sfarsitul axei", "unghi parcurs", "unghiul parcurs de la inceputul axei"],
           ["Copie rotita: unghiul", "∠ fata de original", "+ = sens trigonometric, minus = invers"],
           ["Cote liniare", "X, Y", "cele doua puncte si pozitia cotei"],
           ["Racordare, Tesire, Offset, Uneste, Bisectoare, Coincidenta, Copiere, Oglindire, Rotire, "
            "Translatie", "Valoare", "un camp liber: raza, distanta, unghi;copii, T etc."]], [5.8, 3.3, 7.3])
    IMG_("caseta.png", 12, "Linie: L fixat la 60 mm (portocaliu), unghiul urmeaza mouse-ul")
    P("In orice camp merge si scrierea clasica de mai jos (coordonate relative, polare, calcule) - textul se "
      "aplica la Enter. Instrumentele care lucreaza doar prin click (Trim, Sterge, cote pe cerc etc.) nu "
      "afiseaza caseta. Virgula sau punctul sunt separator zecimal; intre X si Y se pune punct si virgula.")
    TABLE([["Tastati", "Inseamna", "Exemplu"],
           ["X;Y", "punct absolut (fata de 0,0)", "120;80"],
           ["@dX;dY", "relativ fata de punctul anterior", "@50;0  (50 mm la dreapta)"],
           ["@L&lt;unghi", "polar relativ: lungime si unghi (grade, trigonometric)", "@80&lt;30"],
           ["L", "doar lungimea, pe directia mouse-ului", "45"],
           ["d + diametru", "la cerc: diametrul in loc de raza", "d20"],
           ["C", "la polilinie: inchide conturul", "C"],
           ["Enter gol / click dreapta", "termina polilinia / selectia", ""],
           ["calcule", "+  -  *  /  :  ^  ( )  sqrt  sin cos tan (grade)  pi",
            "(100-2*7,5)/2   cos(30)*40   pi*20"]], [3.4, 7, 6])
    P(f"{B('Orto (F8)')} - liniile desenate cu mouse-ul ies doar orizontale/verticale. "
      f"{B('Agatare (F3)')} - cursorul se prinde de punctele importante ale desenului; langa marcajul verde "
      "apare tipul punctului (si in bara de stare). "
      f"{B('Esc')} renunta la comanda curenta, {B('Ctrl+Z')} anuleaza ultima operatie.")
    TABLE([["Eticheta", "Punct", "Marcaj"],
           ["End", "capat de linie / arc, colt de contur", "patrat"],
           ["Mid", "mijlocul unei linii sau al unui arc", "triunghi"],
           ["Cen", "centrul unui cerc / arc", "cerc"],
           ["Qua", "cadran: punctele de 0°, 90°, 180°, 270° ale cercului", "romb"],
           ["Int", "intersectia a doua elemente (care nu se termina acolo)", "x"],
           ["Tan", "punct de tangenta (linie-cerc, cerc-cerc)", "cerc"],
           ["Grila", "nod al grilei", "patrat"]], [2.2, 10.8, 3.4])
    P("Daca in acelasi loc sunt mai multe tipuri, se afiseaza cel mai important: Tan, Int, End, Mid, Cen, Qua.")
    P(f"{B('Originea 0;0 (Orig)')}: cand cursorul este in preajma originii (aceeasi distanta de agatare, "
      "~12 pixeli), cursorul se agata de origine, chiar daca un capat, o intersectie sau un centru este mai "
      "aproape de cursor. Marcaj: patrat plin (P). Departe de origine regulile raman cele de mai sus.")
    P(f"{B('Proprietatile elementelor')}: cand treceti cu mouse-ul pe langa un element al profilului, langa cursor "
      "apare o eticheta albastra cu proprietatile lui (in orice instrument; fara instrument ales si in bara de "
      "stare). Valorile au zecimalele programului, fara zerourile de la coada. Eticheta se pune in dreapta-jos fata "
      "de cursor.")
    TABLE([["Element", "Ce arata eticheta", "Exemplu"],
           ["Cerc", "coordonatele centrului si diametrul", "Cerc  Centru X = 20  Y = 30  Ø 10"],
           ["Arc (si arcele din polilinii)", "centrul, diametrul si raza; doar pe portiunea desenata a arcului",
            "Arc  Centru X = 70  Y = 30  Ø 16  (R 8)"],
           ["Linie (si laturile poliliniilor)", "punctul de inceput, punctul de sfarsit, unghiul fata de OX "
                                                "(de la inceput spre sfarsit, 0...360°) si lungimea",
            "Linie  Inceput X = 30  Y = -10  Sfarsit X = 60  Y = 40  Unghi fata de OX = 59,04°  L = 58,31"]],
          [3.6, 6.4, 6.4])
    P(f"{B('Centrul temporar')}: cand cursorul atinge un cerc sau un arc, in centrul lui apare o cruce "
      "portocalie care ramane 15 secunde. Va arata unde este centrul si va puteti agata de el (Cen). "
      "Daca il folositi (click pe el), dispare; daca nu, se sterge singur dupa 15 secunde. "
      "Atingerea din nou a cercului reporneste cele 15 secunde.")
    IMG_("agatare_tan.png", 9, "Agatare pe un punct de tangenta (Tan) si centrul temporar (cruce portocalie).")
    P(f"{B('Grila (F7)')} - retea de linii ajutatoare pe ecran, pornind din originea 0,0; liniile mai inchise "
      "sunt la fiecare 5 pasi. Grila nu intra in DXF si nici in PDF. Pasul se alege langa bifa: "
      f"{K('auto')} (se adapteaza la zoom: 1, 2, 5, 10, 20...) sau un pas fix (ex. 10 sau 2,5 + Enter); "
      "pasul efectiv este afisat langa camp.")
    P("<b>Nodurile grilei sunt puncte de agatare</b>: cand cursorul este aproape de un nod, se prinde de el "
      "(patrat verde, iar in bara de stare apare [nod grila]). Punctele desenului (capete, centre, "
      "intersectii) au prioritate fata de noduri. Orto functioneaza si impreuna cu grila. "
      "La pornirea programului grila este oprita: o porniti si o opriti cu bifa Grila sau cu F7.")
    BOX("Cu pas fix 10 si grila pornita puteti desena rapid contururi in multipli de 10 mm doar cu mouse-ul; "
        "valorile exacte se pot corecta apoi prin cote.", "tip")
    H2("Instrumentele de desenare")
    TABLE([["Instrument", "Pasi"],
           ["Punct", "click sau X;Y + Enter."],
           ["Linie", "primul punct, al doilea punct (click sau tastat: 50;0  @30;0  @40&lt;60  sau lungimea). "
                     "Sageata ▾ de langa buton: linie intre 2 puncte / linii infinite orizontale / verticale / linie paralela."],
           ["Oriz. ∞ / Vert. ∞", "linii infinite paralele cu axa X / Y, de constructie (strat CONSTRUCTIE). In caseta "
                                 "de jos distanta fata de axa + Enter: 10 = linia Y = 10 (la verticale X = 10); "
                                 "10;25;-15 = trei linii deodata; @20 = la 20 de ultima linie pusa. Click pe un punct "
                                 "(agatat) = linia trece prin el. Instrumentul ramane activ; Esc = gata, Ctrl+Z "
                                 "anuleaza liniile puse cu un Enter."],
           ["Linie paralela", "sageata ▾ de langa Linie. Click pe linia data: linie, latura de polilinie, axa sau linie de "
                              "constructie (si infinita). Apoi distanta + Enter, pe partea mouse-ului: 10; 10;20;30 = "
                              "mai multe deodata; -10 = partea opusa; s10 = de ambele parti. Sau click pe un punct "
                              "(agatat) = paralela trece prin el. Paralela are lungimea, stratul si culoarea liniei "
                              "date: la o linie de constructie iese tot linie de constructie, la una infinita tot una "
                              "infinita. La o axa iese o linie obisnuita. Esc = alta linie."],
           ["Polilinie", "puncte succesive; Enter gol / click dreapta = gata; C = inchide."],
           ["Dreptunghi", "un colt, apoi coltul opus (ex. 0;0 apoi @120;80). Rezulta o polilinie inchisa."],
           ["Cerc", "centrul, apoi raza (numar), diametrul (d20) sau un click pe circumferinta. "
                    "Sageata ▾ de langa buton deschide meniul de cercuri; butonul arata varianta aleasa."],
           ["Cerc 2T+R", "cerc tangent la 2 linii: click pe prima linie, click pe a doua (langa locul in care "
                         "cercul trebuie sa le atinga), apoi in fereastra raza (sau diametrul) + Enter. "
                         "Cercul se vede in timp real; pozitia (coltul) se alege dupa locul click-urilor."],
           ["Cerc 3T", "cerc tangent la 3 linii: click pe cele 3 linii, langa punctele de tangenta. "
                       "Raza si centrul se calculeaza singure (cerc inscris sau exinscris)."],
           ["Arc 3 puncte", "punctul de start, un punct pe arc, punctul final."],
           ["Tangenta", "click pe primul cerc pe partea dorita, apoi pe al doilea (se vede in timp real). "
                        "Aceeasi parte = tangenta exterioara; parti opuse = interioara. Merge si punct-cerc."],
           ["Bisectoare", "linia de la jumatatea unghiului dintre doua linii: click pe prima linie si pe a doua, "
                          "langa laturile unghiului dorit (click dincolo de varf = unghiul suplementar). Apoi "
                          "lungimea: click (proiectat pe bisectoare), numar + Enter sau Enter gol (cat linia mai "
                          "scurta). La doua linii paralele se deseneaza direct linia de mijloc, pe portiunea comuna. "
                          "Merge si cu axele sau laturile poliliniilor."],
           ["Canal drept", "centrul primului capat, centrul celui de-al doilea (click, X;Y, @dx;dy, @L&lt;unghi sau "
                           "doar lungimea pe directia mouse-ului), apoi latimea: numar + Enter sau click pe "
                           "marginea canalului (se vede in timp real). Rezulta o polilinie inchisa (2 linii + 2 "
                           "semicercuri). Sageata ▾ de langa buton alege canal drept / canal pe cerc."],
           ["Canal pe cerc", "centrul cercului axei, inceputul axei (da raza si unghiul de start; ex. @40&lt;30), "
                             "sfarsitul axei: click, X;Y, &lt;150 (unghiul absolut) sau 120 (unghiul parcurs), "
                             "in sens trigonometric; apoi latimea (numar sau click). Latimea trebuie sa fie mai "
                             "mica decat diametrul axei."]],
          [3.3, 13.1])
    H2("Fereastra Coordonate (tab-ul Macro)")
    txt = Paragraph(f"{K('Coordonate')} deschide o fereastra cu campuri pentru Punct, Linie (libera, "
                    "orizontala sau verticala), Cerc, Arc, Dreptunghi, Canal drept (centrele capetelor sau "
                    "lungimea si unghiul, latimea) si Canal pe cerc (centru, raza axei, unghiurile de start si de "
                    "final, latimea).<br/><br/>In fiecare camp se pot scrie "
                    "calcule; rezultatul apare langa camp. Apasati Deseneaza - elementul apare in desen si se "
                    "poate anula cu Ctrl+Z.<br/><br/>Este utila cand cunoasteti toate coordonatele din desenul de "
                    "executie si vreti sa le introduceti pe rand, fara mouse.", S["p"])
    p = os.path.join(IMG, "coordonate.png")
    if os.path.exists(p):
        w, h = PILImage.open(p).size
        im = Image(p, width=6.5 * cm, height=6.5 * cm * h / w)
        tb = Table([[txt, [im, Paragraph("Fereastra Coordonate.", S["cap"])]]], colWidths=[9.6 * cm, 6.8 * cm])
        tb.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (0, 0), 0)]))
        story.append(tb)
    else:
        story.append(txt)

    H2("Gauri pe profil")
    P(f"Sageata {K('▾')} de langa {K('Cerc')} → {K('Gauri pe profil…')} pune gauri egale de-a lungul unui contur "
      "(flanse, capace, carcase). Conturul selectat se ia singur; altfel "
      f"{K('Alege profilul pe desen')} si click pe contur. Previzualizarea este albastra, crucea rosie arata inceputul.")
    TABLE([["Camp", "Ce inseamna"],
           ["Numar de gauri", "gauri la distante egale, masurate pe profil (si pe arce)"],
           ["Pas pe profil", "gauri la pasul dat, cate incap"],
           ["In varfurile profilului", "cate o gaura la capetele elementelor; cu departare sta pe bisectoare"],
           ["Prima gaura la", "distanta de la inceputul profilului (contur inchis: varful din stanga-jos, sens "
            "trigonometric)"],
           ["Departare de profil", "+ = spre interior la profilul inchis, spre stanga la cel deschis; - = in partea cealalta"]],
          [4.4, 12.0])
    IMG_("gauri_profil_dialog.png", 6.5, "Fereastra Gauri pe profil: 10 gauri la 7 mm spre interior.")
    P("Exemplu: dreptunghi 140 x 80, In varfuri, departare 10: gauri in 10;10, 130;10, 130;70 si 10;70. Daca doua gauri "
      "se suprapun, fereastra avertizeaza. Un singur Ctrl+Z le sterge pe toate.")

    # ---------------- 5 modificare
    H1("Modificarea desenului")
    TABLE([["Instrument", "Cum se foloseste"],
           ["Trim", "click pe portiunea de eliminat; se taie pana la cele mai apropiate intersectii "
                    "(si la punctele de tangenta). La polilinii taietura trece peste varfuri pana la urmatoarea "
                    "intersectie, ca la un singur obiect: un cerc sau un canal desenat din 2-4 segmente (desenele "
                    "vechi R12) se taie corect intre doua tangente; un contur inchis cere doua taieturi. Daca "
                    "elementul nu e taiat de nimic, se elimina intreg. Dreptunghiul si poliliniile raman "
                    "polilinii (deschise acolo unde s-a taiat). Constrangerile raman pe bucatile ramase. Merge si pe elementele de constructie: o linie "
                    "infinita taiata devine linie semi-infinita (taiata la un capat) sau segment (taiata la "
                    "ambele capete) si ramane pe stratul CONSTRUCTIE. Liniile infinite taie si celelalte "
                    "elemente."],
           ["Separare profil", "din sageata ▾ de langa Trim (butonul devine Separare). Click pe profil (tot "
                               "conturul legat se alege), apoi: click pe un punct al profilului (cu agatare: capat, "
                               "mijloc, intersectie, sau oriunde pe el) = profilul se intrerupe acolo; click pe o "
                               "linie, o linie de constructie sau alt profil = se intrerupe in toate punctele de "
                               "intersectie. Nu se sterge nimic: dreptunghiul / polilinia devin polilinii deschise "
                               "in punctele alese, liniile si arcele se impart in doua, cercul cere cel putin 2 "
                               "puncte. Separarea se poate face si in coltul dintre doua elemente. Profilul ramane "
                               "ales pentru alte intreruperi; Esc = alt profil. Punctele de separare raman in desen: "
                               "Selectare alege apoi doar bucata pe care se da click."],
           ["Inchidere profil", "inversul Separarii, din aceeasi sageata ▾ de langa Trim. Click pe o bucata a unui "
                                "profil separat: toate punctele de separare ale conturului dispar si bucatile se "
                                "reunesc - polilinia redevine una singura (inchisa daca inelul se inchide), liniile "
                                "de pe aceeasi dreapta si arcele de pe acelasi cerc se contopesc (arcele unui cerc "
                                "separat redevin cercul). Pe un profil care nu a fost separat (linii, arce si polilinii legate "
                                "cap la cap, chiar pe straturi diferite), click pe orice bucata il face o singura "
                                "polilinie, inchisa daca inelul se inchide, fara varfuri dublate (stratul si culoarea "
                                "de la polilinie). Ctrl+Z anuleaza."],
           ["Prelungire", "= pastrarea traiectoriei pana la primul element intalnit. UN SINGUR click pe element, "
                          "langa capatul care trebuie sa creasca: linia continua pe dreapta ei, arcul pe cercul "
                          "lui, pana la primul element al desenului din drum (contur, cerc, polilinie, cerc de "
                          "filet, element de constructie, linie infinita; nu cote si tabele). Inainte de click se "
                          "vede unde ajunge. Un nou click il duce mai departe, pana la urmatorul element. Arcul se "
                          "opreste si in capatul unui arc de pe ACELASI cerc (golul dintre arcele conturului se "
                          "inchide), linia in capatul unei linii de pe aceeasi dreapta. Merge pe linii, arce si "
                          "capetele poliliniilor deschise."],
           ["Intersectie", "= prelungirea a doua traiectorii pana se intalnesc. Click pe primul element langa "
                              "capatul de prelungit, apoi pe al doilea: amandoua continua pe dreapta / cercul lor "
                              "pana in punctul in care se intalnesc (colt). Daca se incruciseaza deja, raman "
                              "partile pe care ati dat click, ca la Racordare cu R0. Al doilea element cerc intreg, "
                              "polilinie inchisa sau linie infinita ramane cum e."],
           ["Offset", "tastati distanta cu semn + Enter: 5 = spre exterior, -5 = spre interior, s5 (sau ±5, "
                      "+-5) = simetric, cate o copie de fiecare parte (ambele se vad inainte de click si se "
                      "anuleaza impreuna cu Ctrl+Z). Apoi click pe "
                      "contur: se ia tot conturul legat (linii, arce, polilinii), iar copia se vede in timp real "
                      "inainte de click. Colturile raman ascutite, arcele isi schimba raza, tangentele raman "
                      "tangente. Cerc: raza + distanta. Click pe o AXA (X sau Y, butonul Axe): paralela la "
                      "axa, pe toata lungimea ei, ca linie normala pe stratul 0 (5 = in sus / la dreapta, -5 = in "
                      "jos / la stanga, s5 = doua linii simetrice fata de axa); axa ramane neschimbata. "
                      "CASETA OFFSET: fara distanta scrisa inainte, elementul de sub mouse se coloreaza "
                      "portocaliu (tot profilul) si click pe el deschide caseta Offset in zona de valori de sub desen "
                      "(nu acopera figura): DISTANTA, "
                      "FATA DE Profil (tot conturul legat) sau Element (numai latura / arcul de sub mouse, chiar "
                      "si dintr-o polilinie) si PARTEA: Exterior / Interior (contur inchis, cerc), Spre exterior / "
                      "Spre centru (arc), Sus / Jos / Stanga / Dreapta (linie; la un element al unui profil "
                      "inchis si Interior / Exterior), Ambele = doua copii. Copia se vede pe desen; Enter sau "
                      "✔ Aplica o pune, Esc inchide caseta. "
                      "PROFIL DESCHIS: copia se face pe partea pe care dati click (putin intr-o parte a liniei), si "
                      "la distanta scrisa inainte; click exact pe linie sau distanta cu minus = dupa semn. Cu caseta "
                      "deschisa, click pe desen de cealalta parte a profilului schimba partea; o distanta scrisa cu "
                      "minus in caseta (-5) = partea opusa celei alese."],
           ["Uneste", "selectati segmentele: trageti o FEREASTRA (de la stanga la dreapta = doar elementele "
                      "cuprinse complet; de la dreapta la stanga = si cele atinse), sau click pe un element "
                      "(tot conturul legat de el), sau T + Enter (tot desenul). Se deschide fereastra Uneste: "
                      "toleranta pentru goluri (capetele mai apropiate se lipesc; la doua linii coltul se reface "
                      "la intersectia lor) si bifa Elimina segmentele suprapuse / dublate. Rezultatul se vede pe "
                      "desen inainte de Aplica: verde = contur inchis, portocaliu = deschis, rosu = ramas neunit "
                      "(ramificatie cu 3+ capete intr-un punct - faceti intai Trim), cerc albastru = gol inchis. "
                      "Fereastra spune si cel mai mic gol ramas, ca sa stiti ce toleranta trebuie. Fiecare capat "
                      "se lipeste de cel mai apropiat capat liber (merge si cu elemente mai scurte decat "
                      "toleranta); elementele de lungime zero se ignora; golul dintre doua linii paralele "
                      "decalate se inchide cu un segment de legatura."],
           ["Racordare", "click pe COLTUL de rotunjit (patratul verde arata coltul si arcul punctat), tastati raza "
                         "+ Enter. Merge linie-linie, linie-arc, arc-arc, in polilinii (raman intregi) si la doua "
                         "linii in cruce (click in coltul care ramane). Enter gol = aceeasi raza. R0 = colt ascutit. "
                         "Daca tot conturul legat se inchide, el devine o singura polilinie inchisa (si cand era "
                         "din linii si arce separate); elementele cu alt strat / culoare, cu constrangeri sau cu "
                         "puncte de separare raman separate."],
           ["Tesire", "tastati distanta (5) sau distantele (5;3) + Enter, apoi click pe cele doua linii. "
                      "Polilinia ramane polilinie, iar conturul care se inchide devine o singura polilinie inchisa, "
                      "ca la Racordare."],
           ["Oglindire", "click pe profil = tot conturul (Ctrl+click = un element; T = toate), Enter / click dreapta, apoi click pe o LINIE (sau latura "
                         "dreapta a unei polilinii): ea este axa de simetrie, fara al doilea punct; axa se vede "
                         "inainte de click. Pentru o axa oarecare: click pe un punct (capat, intersectie, centru) "
                         "sau X;Y, apoi al doilea punct. Programul intreaba daca pastreaza originalul."],
           ["Translatie", "click pe profil = tot conturul (Ctrl+click = un element; T = toate), Enter; in fereastra: dX, dY (sau butonul Din 2 puncte pe "
                          "desen: punctul de baza, apoi destinatia) si numarul de copii. 0 copii = obiectele se "
                          "muta; n copii = n pozitii noi la 1x, 2x ... nx (dX; dY), originalul ramane. "
                          "Copiile se vad punctat inainte de Aplica."],
           ["Paralel", "(randul 1, grupul Pozitionare) 1) click pe o latura dreapta; 2) click pe dreapta de "
                       "referinta (linie, latura altei piese, axa, linie de constructie sau o linie libera desenata pe "
                       "piesa - ea ramane pe loc). Latura conturului EXTERIOR: se roteste toata piesa (gauri, cote) in "
                       "jurul mijlocului laturii. Latura unui contur INTERIOR (alezaj cu canal de pana, buzunar): se "
                       "roteste doar acel contur, in jurul centrului lui - de ex. canalul de pana se orienteaza dupa "
                       "o linie inclinata, alezajul ramane pe loc. Profil in interiorul altui contur (ex. piesa desenata in "
                       "semifabricat, si cu mici goluri): latura lui = se roteste doar profilul; latura conturului "
                       "din jur + latura profilului ca referinta = se roteste doar conturul din jur, profilul ramane "
                       "intreg pe loc. Unghiul e cel mai mic (cel mult 90°). Esc = "
                       "renunta, Ctrl+Z = anuleaza."],
           ["Perpendicular", "(sageata ▾ de langa Paralel -> Perpendicular; butonul arata apoi ⊥ Perpendicular) "
                             "1) click pe LINIA de rotit (sau selectati-o inainte cu Ctrl+click in modul Selectare "
                             "si apoi alegeti Perpendicular); 2) click pe dreapta fata de care sa devina "
                             "perpendiculara (linie, latura de polilinie, axa, linie de constructie). Linia se "
                             "roteste cu unghiul cel mai mic in jurul punctului de intersectie al celor doua drepte "
                             "(daca nu se ating, al prelungirilor lor): punctul de intersectie ramane pe loc, "
                             "lungimea liniei nu se schimba. Se roteste doar o LINIE (nu latura unei polilinii). "
                             "Dreptele paralele nu au intersectie - mesaj. Esc = renunta, Ctrl+Z = anuleaza."],
           ["Coincidenta", "(randul 1, grupul Pozitionare) muta TOATA piesa: conturul inchis exterior care contine "
                           "elementul atins, plus tot ce e in el (gauri, trasee Pocket, cotele masurate pe piesa). "
                           "1) click pe un punct al piesei (capat, intersectie, centru), pe o dreapta sau pe un arc / "
                           "cerc - sau pe un punct desenat cu Punct oriunde in interiorul piesei (piesa se muta "
                           "agatata de el, ex. ca sa ajunga in originea 0;0); 2) PUNCT: click pe punctul tinta sau X;Y + Enter (@dX;dY = relativ); DREAPTA: click "
                           "pe alta dreapta (si pe axe) - piesa se muta perpendicular pana dreptele sunt coliniare; "
                           "daca nu sunt paralele, piesa se roteste intai cu unghiul cel mai mic, in jurul "
                           "mijlocului dreptei; ARC: centrul lui ajunge in punctul ales sau in centrul altui arc / "
                           "cerc atins. Pozitia noua se vede punctat inainte de click. Ctrl+Z anuleaza."],
           ["Copiere", "(sageata ▾ de langa Coincidenta -> Copiere; butonul arata apoi ⧉ Copiere) ca la "
                       "Coincidenta, dar piesa ramane pe loc si se pun COPII ale ei, de cate ori vreti: 1) click pe "
                       "punctul / dreapta / arcul piesei; 2) fiecare click pe o tinta (sau X;Y + Enter) = inca o "
                       "copie, piesa ramane aleasa. @dX;dY = fata de ultima copie; @dX;dY*N = N copii la pas egal "
                       "(ex. @150;0*4). Esc = gata; Ctrl+Z anuleaza ultima copie (sau ultimul grup *N). Inapoi la "
                       "mutare: ▾ -> Coincidenta."],
           ["Copiere grila", "(sageata ▾ de langa Coincidenta -> Copiere grila; butonul arata apoi ⊞ Grila) click "
                             "in INTERIORUL unei piese (contur inchis) sau pe conturul oricarui profil (si deschis): "
                             "se alege toata piesa (gauri, cote) si punctul de baza = punctul atins (sau capatul / "
                             "centrul agatat). In fereastra: punctul de baza (si ⌖ pe desen), coloane, randuri, pas X "
                             "/ Y (centru la centru) sau - cu caseta bifata - distanta INTRE piese (pas = gabaritul "
                             "exact + distanta). La o gaura (cerc) baza e centrul ei si pasul e implicit de la centru "
                             "la centru. Unghiul "
                             "grilei, pozitiile care NU apar. Tabelul arata fiecare pozitie (rand, coloana, X / Y ale "
                             "punctului de baza); click pe un rand = apare / nu apare; pe desen copiile se vad "
                             "punctat, cu numarul pozitiei. Pozitia 0 = originalul (omisa = originalul dispare). "
                             "Pas negativ = spre stanga / in jos. Un singur Ctrl+Z anuleaza toata grila."],
           ["Copiere cu fereastra", "(sageata ▾ de langa Coincidenta -> Copiere cu fereastra; butonul arata apoi "
                                    "⬚ Copiere) 1) trageti o fereastra in jurul obiectelor de copiat: stanga->dreapta "
                                    "= doar ce e cuprins complet, dreapta->stanga = si ce e atins (click simplu = un "
                                    "singur obiect, T + Enter = tot desenul); obiectele alese se evidentiaza. "
                                    "2) click pe PUNCTUL DE BAZA (agatare pe capat, centru, intersectie, mijloc...) "
                                    "sau X;Y + Enter. 3) click pe PUNCTUL TINTA: se pune o copie a obiectelor astfel "
                                    "incat punctul de baza ajunge exact in punctul tinta; copia se vede punctat "
                                    "inainte de click. Fiecare click pe alta tinta = inca o copie; X;Y, @dX;dY "
                                    "(fata de ultima copie) sau @dX;dY*N = N copii la pas egal. Se copiaza tot ce "
                                    "prinde fereastra: contur, gauri, cote, texte, elemente de constructie. Esc / "
                                    "Enter gol = gata; Ctrl+Z anuleaza ultima copie."],
           ["Rotire", "click pe profil = tot conturul legat (Ctrl+click = un singur element; al doilea click il "
                      "scoate; T = toate), Enter; in fereastra: centrul X;Y (sau butonul Centrul pe "
                      "desen), unghiul (+ = sens trigonometric), Aplica. Originalul se muta."],
           ["Rotire-copiere", "la fel, plus numarul de repetari si pozitiile care NU apar (ex. 2, 5-6). "
                              "Tabelul arata fiecare pozitie; click pe rand = apare / nu apare."],
           ["Copie rotita", "(randul 1, grupul Pozitionare) copia unui profil, rotita cu mouse-ul. 1) click pe profil "
                            "(Ctrl+click = un element; T = toate), Enter / click dreapta; daca profilul e selectat "
                            "inainte de buton, se trece direct la punct. 2) click pe punctul de rotatie (agatare) sau "
                            "X, Y in zona de jos. 3) copia se roteste dupa mouse, punctat, cu unghiul fata de "
                            "original scris langa cursor si in zona de jos. Click = copia ramane acolo; sau tastati "
                            "unghiul + Enter (30, -45, 360/7; + = sens trigonometric). Mouse-ul da unghiul din grad "
                            "in grad; pe un punct agatat mijlocul profilului se aliniaza exact spre acel punct; cu "
                            "Orto (F8) din 90 in 90. Fiecare click sau valoare pune inca o copie, mereu fata de "
                            "original, care ramane pe loc. Esc / Enter gol = gata; Ctrl+Z anuleaza ultima copie."],
           ["Sterge", "click pe obiect (se evidentiaza inainte de click) sau o fereastra trasa cu mouse-ul apasat: "
                      "stanga->dreapta = se sterg obiectele cuprinse complet, dreapta->stanga = si cele atinse "
                      "(inclusiv liniile infinite de constructie); fereastra se poate termina si in afara "
                      "desenului. Tasta Delete sterge obiectele selectate. Ctrl+Z = anuleaza."],
           ["↶ (Anuleaza)", "Ctrl+Z - anuleaza ultima operatie (desen, cote, trim, editare...)."]], [3.3, 13.1])
    BOX("Daca racordarea nu incape, programul spune care este raza maxima posibila in acel colt.", "info")

    # ---------------- 6 cotare
    H1("Cotare")
    H2("Punerea cotelor")
    P("Inainte de cotare alegeti in randul 4: inaltimea textului (implicit 5 mm la un desen nou; la deschiderea "
      "unui desen se propune o inaltime potrivita marimii lui, cam diagonala / 50), numarul de zecimale "
      "(implicit 7) si daca se scriu zerourile finale.")
    BOX("Inaltimea textului, zecimalele si bifa Fara zerouri finale se aplica si cotelor deja desenate: cand "
        "le schimbati, toate cotele din desen se actualizeaza imediat (de ex. 120,0000000 devine 120,00 la 2 "
        "zecimale, sau 120 cu bifa; la text 5 cresc si sagetile si distantele). Schimbarea se anuleaza cu "
        "Ctrl+Z. Cotele impuse raman impuse. La deschiderea unui desen, cotele lui nu se modifica.", "info")
    TABLE([["Cota", "Pasi"],
           ["Orizontala / Verticala", "primul punct, al doilea punct, pozitia liniei de cota. Folositi agatarea."],
           ["Aliniata", "la fel; masoara distanta reala (oblica)."],
           ["Cota fata de o axa / linie", "click pe o AXA (X sau Y), oriunde pe ea, sau pe o linie de constructie: "
                                          "devine referinta; apoi click pe punctul de cotat si pozitia liniei de "
                                          "cota. Si invers: intai punctul, apoi click pe axa sau pe orice linie "
                                          "dreapta. Distanta se ia exact pana la dreapta, nu pana la locul "
                                          "click-ului: orizontala = pe X, verticala = pe Y, aliniata = "
                                          "perpendiculara pe linie. Cand editati o astfel de cota se muta doar "
                                          "piesa; axa ramane pe loc (si la editarea simetrica)."],
           ["Click pe latura", "la toate trei: click pe o latura dreapta (nu pe un capat sau intersectie) = "
                               "capetele ei se iau automat; urmeaza doar click-ul pentru pozitia liniei de cota."],
           ["Diametru / Raza", "click pe conturul cercului/arcului; locul click-ului da directia cotei."],
           ["Unghiulara", "click pe prima linie, pe a doua, apoi unde sa fie arcul cotei. Locul ultimului click "
                          "alege unghiul (interior, exterior)."]], [4, 12.4])
    BOX("Textul cotelor se scrie mereu ca sa se poata citi (de jos sau din dreapta): o cota intoarsa de o rotire "
        "sau oglindire se indreapta singura, fara sa i se schimbe valoarea.", "info")
    BOX("Cotati capetele laturilor drepte (punctele de tangenta ale racordarilor), nu mijlocul laturilor: "
        "liniile ajutatoare nu se suprapun peste contur, iar recalcularea pastreaza racordarile.", "tip")
    H2("Ordonarea automata a cotelor")
    P(f"Butonul {K('☰ Ordonare cote')} (in randul de deasupra desenului, dreapta) aseaza cotele liniare - "
      "orizontale, verticale si aliniate - in afara piesei, ca sa nu se suprapuna peste contur si una peste alta:")
    TABLE([["Regula", "Efect"],
           ["Partea piesei", "fiecare cota ramane pe partea pe care era (sus / jos, stanga / dreapta); cota pusa "
                             "peste piesa merge pe partea cea mai apropiata"],
           ["Distanta", "primul rand la 3 x inaltimea textului de piesa (15 mm la text 5), urmatoarele la "
                        "3 x textul (15 mm)"],
           ["Randuri", "cele mai scurte cote langa piesa; o cota care s-ar suprapune cu alta (cu tot cu text) trece "
                       "pe randul urmator, cotele in lant raman pe acelasi rand"],
           ["Piese", "fiecare piesa din desen se ordoneaza separat (dupa conturul ei exterior)"],
           ["Selectie", "cu cote selectate se ordoneaza doar ele; fara selectie - toate"],
           ["Ce nu se muta", "valorile cotelor, punctele masurate si cotele de diametru, raza si unghi"]],
          [3.4, 13])
    STEPS([f"Placa 100 x 50 cu gaura Ø20 in {K('30;25')} si cinci cote puse la intamplare (cota 100 la 3 mm "
           "deasupra placii, cota 30 a gaurii peste ea, o cota verticala in interiorul placii).",
           f"{K('☰ Ordonare cote')}: cota 30 a gaurii vine la 15 mm deasupra placii, cota 100 pe randul al doilea "
           "(30 mm), cota verticala 50 la 15 mm in dreapta, cota 25 a gaurii la 15 mm in stanga.",
           f"{K('Ctrl+Z')} = cotele revin unde erau."])
    H2("Axe si cote fata de axe; ascunderea cotelor")
    P("In randul 4 al barei sunt doua casete cu bifa:")
    TABLE([["Caseta", "Efect"],
           ["Axe", "bifat = se deseneaza axele X si Y prin origine: linii punct-linie rosii pe stratul AXE. Pe ecran "
                   "tin de la o margine la alta a ferestrei, la orice zoom si deplasare, si se pot alege cu click oriunde pe "
                   "ele; in fisierul DXF si in PDF sunt putin mai lungi decat desenul. Se pot folosi la cote (originea si intersectiile axelor cu conturul sunt "
                   "puncte de agatare), la oglindire, tangente, bisectoare si ca baza pentru Offset (paralele la "
                   "axa). NU intra in Export profil DXF, Pocket, Uneste si nu taie la Trim. Debifat = liniile axelor se sterg; cotele raman. La "
                   "deschiderea unui desen caseta arata daca el are axe."],
           ["Cote", "debifat = cotele se ascund pe ecran (raman in desen, in fisierul DXF si in PDF); bifat = se "
                    "vad din nou. Cand alegeti un instrument de cotare, cotele reapar singure."]], [2.4, 14])
    STEPS([f"Placa: {K('Dreptunghi')} {K('20;10')} {K('@80;40')} si gaura: {K('Cerc')} {K('60;30')} {K('8')}.",
           f"Bifati {K('Axe')}.",
           f"{K('Orizontala')}: punctele {K('0;0')} (originea, intersectia axelor) si {K('60;30')}, pozitia "
           f"{K('30;-15')}: cota 60 de la axa Y la centrul gaurii. La fel {K('Verticala')}: cota 30 de la axa X. "
           f"Se poate si fara origine: click oriunde pe axa Y, apoi pe centrul gaurii.",
           f"Debifati {K('Cote')}: cotele dispar de pe ecran; bifati din nou: reapar."])
    IMG_("axe_cote.png", 9, "Axele X / Y si cotele centrului gaurii fata de axe.")
    H2("Editarea cotelor - desenul se recalculeaza")
    P(f"Dublu-click pe o cota (sau {K('Editeaza cota')} + click pe ea): valoarea cotei devine editabila chiar pe "
      "desen, peste textul ei, intre doua sageti - stanga / dreapta la cotele orizontale si aliniate, sus / jos la "
      "cele verticale, cele doua laturi la cotele unghiulare.")
    TABLE([["Actiune", "Efect"],
           ["Tastati valoarea + Enter", "prima tasta inlocuieste valoarea veche; desenul se recalculeaza (accepta "
                                        "calcule, ex. 40+20)"],
           ["Nicio sageata (implicit)", "cota se modifica SIMETRIC: ambele capete se muta cu jumatate din diferenta"],
           ["Click pe o sageata", "se aprinde portocaliu: se muta doar capatul din partea ei (marcat cu un cerc "
                                  "portocaliu pe desen); al doilea click pe ea = inapoi la simetric"],
           ["Tab", "schimba: simetric -> o parte -> cealalta parte"],
           ["Esc sau click in alta parte", "renunta, desenul ramane neschimbat"],
           ["⋯", "fereastra completa a cotei (mai jos)"]], [4.6, 11.8])
    P("Fereastra completa (butonul ⋯ din editorul de pe desen) are toate optiunile:")
    IMG_("editare_cota.png", 10, "Fereastra de editare a cotei.")
    TABLE([["Camp", "Efect"],
           ["Valoare noua", "Desenul se recalculeaza (daca e bifat Recalculeaza). Accepta calcule."],
           ["Se muta", "La cote liniare: capatul 2 (albastru), capatul 1 (rosu) sau simetric. La unghiulare: "
                       "latura 2, latura 1 sau ambele."],
           ["Cota impusa", "Cota constransa: ramane neschimbata cand editati alte cote (vezi 6.3)."],
           ["Text cota", "&lt;&gt; = valoarea. Ex: Ø&lt;&gt; H7, 4x Ø&lt;&gt;, &lt;&gt; ±0,02."],
           ["Toleranta", "fara, simetrica ±, abateri superioara/inferioara, ISO 286 (campul, ex. H7, g6) sau "
                         "ISO 2768 (clasa f, m, c, v). La ISO abaterile se calculeaza singure si se recalculeaza "
                         "cand se schimba valoarea cotei (vezi capitolul Tolerante)."],
           ["Zecimale, Inaltime text", "Formatul cotei."],
           ["Muta linia de cota", "Click pe desen pentru noua pozitie."]], [4, 12.4])
    story.append(Paragraph(B("Cum se recalculeaza desenul:"), ParagraphStyle("pk", parent=S["p"], keepWithNext=1)))
    STEPS(["<b>Cota liniara</b>: in piesa (piesele) pe care e asezata cota, tot ce e dincolo de capatul care se "
           "muta se deplaseaza; celelalte piese din desen nu se ating. Liniile se lungesc sau "
           "se scurteaza; <b>arcele se muta intregi</b>, deci racordarile si tangentele raman, conturul ramane inchis.",
           "<b>Cota spre o crestatura din margine</b> (de ex. latimea piesei e impusa si cota merge de la margine "
           "la crestatura): daca intinderea simpla ar schimba o cota impusa, programul muta doar FASIA cu "
           "crestatura - liniile marginii de langa ea se lungesc / scurteaza, marginile piesei raman pe loc. Dintre "
           "fasiile posibile o alege pe cea care schimba cele mai putine alte cote (deci si latimea crestaturii ramane, "
           "chiar daca nu e impusa). Bara de stare spune pana unde s-a mutat fasia.",
           "<b>Cota spre un contur interior</b> (de la marginea piesei la un buzunar, o gaura sau o insula - "
           "capatul care se muta e pe conturul interior sau in centrul gaurii): conturul interior se muta INTREG, "
           "cu tot ce e in el si cu cotele lui; piesa nu se intinde. Daca alegeti capatul de pe piesa si intinderea "
           "ar strica o cota impusa, se muta tot conturul interior.",
           "<b>Cota Ø / R pe un cerc sau pe capatul unei parghii</b>: centrul ramane fix, raza se schimba, iar "
           "<b>liniile tangente la el raman tangente</b> (vezi 6.4).",
           "<b>Cota R pe o racordare de colt</b> (arc sub 180° intre doua laturi): racordarea se reface tangent "
           "la laturi (acestea se lungesc sau se scurteaza, centrul arcului se muta).",
           "<b>Cota R pe capatul unui canal</b> (semicerc intre doua linii paralele): se schimba latimea canalului.",
           "<b>Cota Ø pe o gaura</b>: gaura isi schimba diametrul, centrul ramane.",
           "<b>Cota unghiulara pe o crestatura de pe un disc</b> (latura crestaturii fata de o dreapta de "
           "referinta): crestatura se roteste in jurul CENTRULUI DISCULUI cu diferenta de unghi; latimea si "
           "adancimea ei raman exacte, arcele discului din stanga si din dreapta ei se lungesc / scurteaza, cotele "
           "crestaturii (latime, adancime) se rotesc odata cu ea.",
           "<b>Cota unghiulara intre profil si o linie libera</b> (linie cu capatul departe de varf liber; in varf "
           "poate fi legata de profil - pornita de pe o latura, capat comun, latura rupta acolo): se roteste doar "
           "LINIA, in jurul varfului (punctul de legatura ramane); profilul ramane neschimbat. Cotele legate de "
           "capatul liber al liniei o urmeaza.",
           "<b>Cota unghiulara</b>: latura aleasa se roteste in jurul varfului; linia urmatoare isi pastreaza "
           "directia si doar se lungeste/scurteaza."], bullet=True)
    H2("Cote impuse (constranse)")
    P(f"Bifati {B('Cota impusa')} la cotele care trebuie sa ramana exacte (ex. distanta de la margine la o gaura). "
      "Pe ecran ele au eticheta rosie IMPUSA (nu apare in PDF/DXF). Cand editati alta cota, programul cauta "
      "linia de intindere care lasa neschimbate toate cotele impuse si va spune in bara de stare ce a ales. "
      "Daca nu exista solutie, primiti un mesaj cu cotele care blocheaza si desenul nu se modifica.")
    BOX("O cota impusa se poate modifica direct (ramane impusa cu noua valoare). Bifa se salveaza in DXF.", "info")
    H2("Tangentele - constrangeri automate")
    P("Orice linie care atinge tangent un cerc sau un arc (de exemplu cele facute cu instrumentul Tangenta) "
      "ramane legata de el. Programul recunoaste singur aceste legaturi - nu trebuie bifat nimic. Cand modificati "
      "o cota:")
    STEPS(["<b>Diametrul / raza</b> unui cerc: tangenta se recalculeaza pe aceeasi parte a cercurilor; arcele "
           "taiate cu Trim isi muta capetele in noile puncte de tangenta.",
           "<b>Distanta dintre centre</b>: cercul se muta intreg, iar tangentele se refac (nu se 'rup' si nu se "
           "inclina gresit).",
           "Cotele puse pe punctele de tangenta le urmeaza."], bullet=True)
    P(f"La cotele de raza / diametru, in fereastra de editare apare {B('Raza noua')}: <b>automat</b>, "
      "<b>cerc cu centru fix</b> (tangentele urmeaza) sau <b>racordare intre laturi</b> (centrul se muta). "
      "Automat inseamna: cota Ø, arc cu gaura concentrica sau cu cota la centru, arc mai mare de 180° (capat "
      "de parghie) = cerc; arc de colt sub 180° = racordare; semicerc intre doua linii paralele = canal.")
    BOX("Daca tangenta nu mai poate exista (cercurile s-ar suprapune), modificarea este refuzata cu mesaj si "
        "desenul ramane neschimbat.", "warn")

    H2("Intindere / comprimare cu mouse-ul; puncte fixe")
    P(f"Cu {K('Editeaza cota')} activ, apucati cu mouse-ul <b>capatul unei cote liniare</b> (punctul de pe piesa, "
      "la cel mult 10 pixeli) si trageti: piesa se intinde sau se comprima dupa aceleasi reguli ca la "
      "<b>Valoare noua</b> (sectiunea Editarea cotelor), cu cotele impuse si tangentele respectate. Cand opriti "
      "mouse-ul, piesa se redeseneaza cu valoarea de atunci (previzualizare reala); eliberati butonul = gata.")
    TABLE([["Actiune", "Efect"],
           ["Tragere de capatul cotei", "valoarea urmeaza mouse-ul, rotunjita la un pas dupa zoom (0,01 ... 10 mm); "
                                         "agatat pe un punct al desenului = valoarea exacta pana la el"],
           ["Click simplu pe capat", "capatul urmeaza mouse-ul fara buton apasat; al doilea click = gata"],
           ["Zona de valori (sub desen)", "campul Valoare arata valoarea; tastati alta (accepta calcule) + Enter"],
           ["Esc", "renunta: desenul revine cum era"],
           ["Ctrl+Z", "anuleaza o intindere terminata"]], [4.6, 11.8])
    P(f"{B('Puncte fixe')} (sageata ▾ de langa Editeaza cota): click pe un punct al desenului (capat, centru, "
      "mijloc, intersectie - agatarea F3 pornita) = punct fix, marcat cu un triunghi portocaliu; click pe un "
      "punct fix = il scoate. Punctele fixe se salveaza in DXF (stratul PUNCTE_FIXE, nu fac parte din profil) "
      "si raman pe loc pana le scoateti: la intindere (prin tragere sau prin Valoare noua) programul alege capatul, "
      "fasia sau partea piesei care se poate misca fara sa le atinga. Exemplu: placa de 100 mm cu punct fix "
      "in coltul din dreapta - trageti capatul din dreapta al cotei la 80 mm si se muta latura din stanga.")
    P(f"Si la celelalte operatii punctele fixe nu se misca: {K('Paralel')} roteste piesa in jurul punctului ei fix "
      f"(nu in jurul mijlocului laturii), {K('Perpendicular')} roteste linia in jurul capatului fix; mutarea, rotirea, "
      "oglindirea, coincidenta sau orice alta modificare care ar muta un punct fix este refuzata (sau anulata pe loc) "
      "cu mesaj in bara de stare. O piesa cu doua puncte fixe nu se mai poate roti.")
    BOX("Daca punctele fixe nu lasa nicio parte a piesei sa se miste (de exemplu cate un punct fix pe ambele "
        "capete ale cotei), intinderea este refuzata cu mesaj si desenul ramane neschimbat.", "warn")

    H2("Constrangeri: tangent, paralel, perpendicular, simetric")
    P(f"Panoul {K('Constrangeri')} (tab in stanga sau butonul de deasupra desenului) pune legaturi geometrice "
      "intre elemente. O constrangere <b>ramane</b>: dupa orice modificare a desenului (cota editata, intindere, "
      "mutare, rotire, offset pe element) programul recalculeaza geometria ca toate constrangerile sa fie "
      "respectate, miscand elementele cat mai putin. Cotele impuse, punctele fixe si elementul tocmai modificat "
      "raman cum sunt; capetele comune raman comune (profilul nu se rupe).")
    TABLE([["Constrangere", "Elemente (in ordinea click-urilor)", "Rezultat"],
           ["Tangent", "linie si cerc / arc, sau doua cercuri / arce", "linia atinge cercul; doua cercuri se ating "
                                                                       "pe dinafara sau pe dinauntru (cum sunt acum)"],
           ["Paralel", "doua linii (si laturi drepte de polilinie)", "a doua linie se roteste in jurul capatului "
                                                                     "legat de profil (altfel al mijlocului) pana devine "
                                                                     "paralela cu prima"],
           ["Perpendicular", "doua linii", "a doua linie se roteste in jurul punctului de intersectie (si cand "
                                           "acesta e pe prelungiri) pana devine perpendiculara pe prima"],
           ["Simetric", "doua linii sau doua cercuri / arce, apoi axa (o linie)",
            "al doilea element = oglindirea primului fata de axa (la cercuri si aceeasi raza)"]], [3.2, 6.2, 7.0])
    P("Elementele pot fi linii, arce, cercuri si laturile / arcele poliliniilor (si poliliniile vechi din desenele "
      "R12); un cerc desenat ca polilinie din doua arce se muta intreg, cu aceeasi raza. ")
    P("Constrangerile se pun si pe <b>elementele de constructie</b>, inclusiv pe liniile infinite (de exemplu o linie "
      "orizontala infinita tangenta la un cerc, sau o linie infinita perpendiculara pe o latura). Linia de "
      "constructie urmeaza geometria: daca mutati sau modificati cercul, ea se muta dupa el, iar restul desenului "
      "ramane pe loc. Linia infinita nu are capete: la Tangent se deplaseaza paralel cu ea insasi, la Paralel / "
      "Perpendicular se roteste in dreptul elementului de referinta.")
    P("Primul element ales este referinta si ramane pe loc; al doilea se aseaza dupa el. Elementul de sub click se "
      "evidentiaza (violet; axa cu verde). Esc renunta. In lista panoului fiecare constrangere are starea ei "
      "(respectata sau abaterea ramasa); selectarea unui rand arata elementele pe desen, iar pe desen apare simbolul "
      "cu numarul constrangerii (bifa Simboluri pe desen).")
    TABLE([["Buton", "Efect"],
           ["Sterge / Sterge toate", "scoate constrangerea aleasa / toate (geometria ramane cum e)"],
           ["Aplica din nou", "reface toate constrangerile (ex. dupa o modificare in alt program)"],
           ["Ctrl+Z", "anuleaza punerea unei constrangeri sau operatia cu constrangerile refacute, intr-un pas"]],
          [4.6, 11.8])
    P("Exemplu: doua cercuri si dreptele tangente la ele, fiecare dreapta cu constrangerea Tangent la ambele cercuri. "
      "Schimbati diametrul unui cerc sau distanta dintre centre: dreptele se recalculeaza si raman tangente. "
      "(Tangentele simple, fara constrangeri, se refac si ele la editarea cotelor, cand linia atinge cercul.)")
    BOX("Daca o modificare ar face constrangerile imposibil de respectat impreuna cu cotele impuse sau punctele "
        "fixe, operatia se anuleaza si bara de stare spune de ce: stergeti constrangerea sau alegeti alta valoare.",
        "warn")
    H2("Coincidenta a doua puncte (panoul Constrangeri)")
    P(f"Butonul {K('Coincidenta (2 puncte)')} din panou aduce un punct al unui element in punctul altui element:")
    STEPS(["Click pe PRIMUL punct (capat, mijloc, centru, cadran, intersectie - sau un punct oarecare pe element): "
           "este tinta si ramane pe loc.",
           "Click pe AL DOILEA punct: elementul lui se muta (translatie) astfel incat punctul ajunge in primul. "
           "Elementul de constructie (si linia infinita) se muta singur; elementul de profil se muta cu toata piesa "
           "(contur, gauri, cote), ca la Coincidenta din bara de sus.",
           "Ctrl+Z anuleaza mutarea; Esc renunta inainte de al doilea click. Doua puncte ale aceleiasi piese nu se "
           "pot face coincidente (piesa s-ar muta cu tot cu tinta)."])
    P("Coincidenta este o mutare facuta o data (nu apare in lista constrangerilor); constrangerile existente se "
      "refac dupa mutare.")

    # ---------------- 7 gauri
    H1("Tabelul gaurilor si Excel pentru CNC")
    P(f"{K('Tabel gauri')} (tab-ul Macro) gaseste toate gaurile rotunde (cercuri si polilinii-cerc) cu centrul si diametrul. "
      "La cercuri concentrice (lamaj, gaura filetata) se ia doar cercul interior: coordonatele si numarul "
      "apar o singura data.")
    P("Tabelul pus in desen are coloanele Nr., X, Y, Ø burghiu si Filet. Ø burghiu este diametrul cercului gaurii "
      f"(la o gaura filetata facuta cu {K('Filet')} este chiar burghiul pentru filet, de ex. 8,5 la M10). "
      "Coloana Filet arata filetul (M10, M12x1,5) numai la gaurile filetate; la gaurile simple ramane goala. "
      "Filetul se recunoaste dupa butonul Filet sau, la desenele mai vechi, dupa arcul 3/4 de pe stratul FILET "
      "din jurul gaurii.")
    IMG_("tabel_filet.png", 15, "Placa cu doua gauri M10, o gaura M12 si o gaura simpla Ø10: tabelul din desen.")
    IMG_("tabel_gauri.png", 9, "Tabelul gaurilor pentru placa din exemplul 1.")
    STEPS(["Alegeti originea coordonatelor: originea desenului, un colt al piesei sau un punct ales pe desen.",
           "Alegeti numarul de zecimale (0 ... 8) si marimea textului; optional grupati dupa diametru.",
           f"{K('Numeroteaza + tabel in desen')} pune numerele langa gauri si tabelul in desen (in dreapta "
           "piesei). Tabelul se poate muta oriunde: in modul Selectare, click pe el si trageti cu butonul apasat, "
           "sau click (tabelul urmeaza mouse-ul, se vede punctat) si inca un click unde sa ajunga. Esc = renunta, "
           "Ctrl+Z = inapoi. Numerele de langa gauri raman pe loc. La fel se muta tabelul cu datele rotii dintate.",
           f"Daca ati adaugat, sters sau mutat gauri dupa ce ati pus tabelul: {K('Regenereaza tabelul din desen')}. "
           "Tabelul, numerele de langa gauri si marcajul originii se refac cu ACELEASI setari cu care a fost facut "
           "tabelul (originea, punctul ales, zecimalele, gruparea - se pastreaza in desen, si dupa salvare) si in "
           "acelasi loc (si daca l-ati mutat). Ctrl+Z = tabelul vechi.",
           f"Editare: {B('click dreapta pe tabelul din desen')} (sau pe numarul de langa o gaura) deschide "
           f"fereastra Tabel gauri cu randul gaurii selectat. {K('A+')} / {K('A−')} maresc / micsoreaza tot "
           "tabelul de 1,25 ori (coltul stanga-sus ramane pe loc); marimea se poate si tasta (Enter). Zecimalele "
           "se schimba din caseta Zecimale. Rubricile Ø burghiu si Filet se pot scrie de mana: dublu click pe "
           f"celula, click dreapta in lista sau {K('Editeaza Ø burghiu / Filet')} (pentru toate gaurile selectate; "
           "Filet gol = fara filet in tabel). Se schimba doar textul din tabel, nu si cercurile. "
           f"{K('Valori automate')} = inapoi la valorile citite din desen. Tabelul din desen se actualizeaza "
           "imediat, iar valorile scrise, marimea si zecimalele se pastreaza in desen (si la Regenereaza). "
           "Ctrl+Z = inapoi.",
           f"{K('Sterge tabelul din desen')} scoate tabelul, numerele si marcajul originii (Ctrl+Z = inapoi). "
           f"Daca apasati din nou {K('Numeroteaza + tabel in desen')} cand exista deja un tabel, programul "
           "intreaba: Da = il inlocuieste (in acelasi loc), Nu = mai pune unul.",
           f"{K('Export Excel...')} creeaza un fisier cu foile: Gauri (inclusiv coloana {B('Cicluri gaurire (CNC)')} "
           "cu texte de forma X105.000 Y15.000), CNC (aceleasi coordonate grupate pe diametre, gata de copiat in "
           "program) si Sumar."])

    # ---------------- 7b postprocesor Fidia
    H1("Postprocesor Fidia: gaurire cu ciclurile G8x")
    P("In stanga ferestrei, langa tab-ul <b>Baza desene</b>, tab-ul <b>Postprocesor</b> face programul CNC pentru "
      "centrul vertical Fidia (plan de lucru G17 Q1). In prima faza: gaurirea cu ciclurile fixe G82-G86. Ciclurile "
      "sunt MODALE (manualul Fidia MDO2491, cap. 2.1.5): blocul cu ciclul gaureste prima pozitie, fiecare bloc "
      "urmator cu X Y gaureste alta pozitie, iar G80 anuleaza ciclul la sfarsit.")
    IMG_("postprocesor_tab.png", 9, "Tab-ul Postprocesor: setarile, operatiile si programul generat.")
    TABLE([["Ciclu", "Ce face", "Cand se foloseste"],
           ["G82", "rapid la R, avans pana la E, pauza H, rapid la Z", "gauri scurte (pana la ~3 x Ø), centruire, lamare"],
           ["G83", "gaurire in pasi de D mm; H = 0: iese la R dupa fiecare pas; H > 0: pauza de rupere a spanului",
            "gauri adanci"],
           ["G84", "avans pana la E, inversare ax, iesire cu avans; F = S x pas", "tarodare"],
           ["G85", "avans pana la E, pauza H, iesire tot cu avans", "alezor, cutit de alezat"],
           ["G86", "avans pana la E, ax oprit, pauza, iesire rapida, ax pornit", "bara de alezat"]],
          [1.4, 8.6, 6.4])
    P(f"{K('Setari program')} (sus in tab): numele programului (gol = codul desenului), materialul piesei, "
      "<b>Z0 piesa</b> (cota suprafetei, de obicei 0), <b>Z ciclu</b> (cota de pornire / retragere intre gauri, "
      "peste prinderi), <b>Z final</b> (la inceput, la schimbarea sculei si la sfarsit), <b>S max</b> (turatia "
      "maxima a axului) si casetele Racire M08, Comentarii ( ), Numerotare N, R/E incrementale.")
    P(f"{K('Timp estimat')}: fiecare operatie are timpul estimat de executie in coloana <b>Timp</b> a listei de "
      "operatii si in comentariile programului (TIMP ESTIMAT la fiecare operatie si TIMP ESTIMAT TOTAL in antet), "
      "la Fidia si Fermat. Timpul este orientativ. La taierea cu fir (Sodick) nu se estimeaza: avansul e adaptiv.")
    TABLE([["Operatie", "Cum se calculeaza"],
           ["Gaurire G82 / G83 / G84 / G85 / G86", "avansul F pe adancime (la G84 si G85 si iesirea cu avans), pasii "
            "si retragerile G83, pauzele H (G86 fara H: 5 s), rapidul intre gauri si pana la R, schimbarea sculei"],
           ["Frezare (contur, pocket, planare, canal trocoidal)", "lungimea fiecarui bloc G01 / G02 / G03 / elice "
            "G23 impartita la avansul lui, plus rapidul G00; la canalul trocoidal cu FOR se socotesc toate buclele"],
           ["Masina", "rapid 15 m/min (15000 mm/min); schimbarea sculei 15 s la Fidia, 20 s la Fermat; fara "
            "acceleratii si franari (timpul real e de obicei ceva mai mare)"]],
          [5.0, 11.4])
    IMG_("gaurire_dialog.png", 16, "Fereastra Gaurire G8x: 1 pozitiile bifate, 2 ciclul cu explicatia lui, "
                                   "3 scula, 4 parametrii.")
    STEPS([f"Deschideti desenul cu gauri si apasati {K('Gaurire G8x')} in tab-ul Postprocesor.",
           "<b>1. Pozitiile</b>: lista are aceleasi numere si aceeasi origine ca Tabel gauri (fereastra deschisa "
           "sau tabelul pus in desen). Click pe un rand = bifat / debifat; se pot si tasta (1-4, 7), sau Toate / "
           "Niciuna / Inverseaza / Bifeaza dupa Ø. Pozitiile bifate apar incercuite cu portocaliu pe desen. "
           "Coloana <b>In op.</b> arata operatiile in care e deja gaura. Drum scurt = ordinea celui mai apropiat "
           "vecin, altfel ordinea din tabel.",
           "<b>2. Ciclul</b>: sub lista apare explicatia ciclului ales (si ca indicatie pe fiecare buton).",
           "<b>3. Scula</b>: HSS, HSS-Co sau Carbura, materialul piesei, numarul T si Ø sculei (vine singur din "
           "gaurile bifate; la G84 filetul, de ex. M10 pentru gaura Ø8,5 sau filetul pus cu butonul Filet).",
           "<b>4. Parametrii</b>: Z ciclu, R (apropierea deasupra piesei: 2 mm, la tarodare 5 mm), adancimea de la "
           "Z0, pauza H, ciupirea D (G83). S si F se calculeaza din viteza de aschiere a sculei si materialului "
           "(valori orientative, se pot schimba; Recalculeaza S, F le reface). La G84 F = S x pas exact (turatia se "
           "potriveste ca F sa iasa intreg).",
           f"{K('Adauga operatia in program')}: operatia apare in lista Operatii, iar programul se reface in "
           "caseta Program generat. Fereastra ramane deschisa pentru operatia urmatoare (de ex. tarodarea pe "
           "aceleasi gauri).",
           f"In tab: {K('Sus')} / {K('Jos')} schimba ordinea operatiilor, {K('Sterge')} scoate operatia aleasa, "
           f"{K('Program nou')} le sterge pe toate. {K('Salveaza programul...')} scrie fisierul .nc (CR LF, fara "
           f"diacritice) implicit in folderul export; {K('Copiaza')} il pune in clipboard."])
    P("Fiecare operatie produce: M06 Tn, S.. M03 (la tarodarea rigida S.. M19), M08, apoi direct blocul complet al "
      "ciclului pe prima gaura: F, G8x, X, Y, Z, R, E (si D la G83, L la G84 rigid, H). Ciclul e modal: la "
      "urmatoarele gauri se scriu doar coordonatele care se schimba (de ex. doar X daca gaurile sunt pe acelasi "
      "rand). La sfarsitul operatiei: G80, M09, M05. Programul incepe cu G17 Q1, G80, G00 Z final si se termina "
      "cu M30.")
    H2("Gaura frezata elicoidal (HEL) si filet frezat (FRF)")
    P("In aceeasi fereastra, dupa ciclurile G8x, sunt doua operatii facute cu freza, pe elice. Nu folosesc un ciclu al "
      "masinii: miscarile se scriu desfasurat, cu elicea <b>G23 X Y Z I J P</b> la Fidia si cu <b>CP</b> la Fermat, deci "
      "apar in Simulator 3D si in timpul estimat ca orice frezare.")
    TABLE([["Operatie", "Ce face", "Parametri"],
           ["HEL", "gaura cu diametrul din desen, facuta cu o freza mai mica: intrare pe semicerc din centru, elice pana la "
            "adancime, un cerc plan la fund, iesire pe semicerc in centru",
            "dintii frezei; pasul elicei (gol = 0,1 x Ø freza); Ø pregaura (0 = din plin); pasul radial maxim (gol = 0,5 x "
            "Ø freza); adaosul de finisare, luat de ultima elice cu pasul Ø / 2"],
           ["FRF", "filet metric interior cu freza de filetat: pe dreapta de jos in sus, pe stanga de sus in jos",
            "filetul (ex. M30 sau M30x2); lungimea danturii (0 = un dinte, elice continua; altfel multiplu de pas); 1-6 "
            "treceri radiale; Filet pe stanga"]],
          [2.2, 6.7, 7.5])
    IMG_("elice_dialog.png", 15, "Gaura frezata elicoidal: parametrii elicei apar sub cei obisnuiti.")
    P("Exemplu: gaura Ø40 cu freza Ø16, din plin, adancime 20, adaos 0,2: centrul frezei merge pe elice cu razele 7,2, "
      "11,8 si 12 mm. Filet M30 in gaura Ø26,5 cu freza Ø20: raza centrului este 5 mm (15 - 10), pasul elicei 3,5 mm.")
    P("Avansul F din fereastra este cel de la taisul frezei; in program se scrie avansul centrului frezei, mai mic: "
      "F x raza traseului / (raza traseului + raza frezei).")
    BOX("La FRF gaura trebuie facuta inainte, la Ø burghiului de filet si cel putin pana la adancimea filetului: freza "
        "coboara rapid in centrul gaurii. La HEL cu pregaura, pregaura trebuie sa ajunga cel putin la aceeasi adancime.",
        "warn")
    P("Cote: R = Z0 + apropierea, E = Z0 - adancimea; la G82 / G83 cu caseta <b>+ varful burghiului</b> se adauga "
      "0,3 x Ø (varful de 118°). Exemplu: Z0 = 0, R 2, adancime 25, burghiu Ø8,5 -> R2. E-27.55. Cu "
      "<b>R/E incrementale</b> (numai daca masina are CLFINCR = ON): R = Z ciclu - R absolut, E = R absolut - E "
      "absolut (acelasi exemplu cu Z ciclu 25: R23. E29.55).")
    BOX("Verificati programul la masina inainte de prima piesa: originea (X0 Y0 ca in tabelul de gauri), Z0, "
        "Z ciclu peste prinderi si scula din magazie. Vitezele si avansurile sunt orientative.", "warn")
    BOX("Comentariile din program sunt intre paranteze. Daca la masina parametrul SWCNC1 ( este ON, fiecare "
        "comentariu opreste programul pana la START - atunci debifati Comentarii ( ).", "info")

    # ---------------- 7c postprocesor Fidia: frezare
    H1("Postprocesor Fidia: frezare contur si pocket")
    P(f"{K('Frezare contur / pocket...')} (tab-ul Postprocesor, langa Gaurire G8x) face trei operatii: "
      "<b>contur exterior</b>, <b>contur interior</b> si <b>pocket</b> (golire cu insule). Traseul calculat este "
      "traseul CENTRULUI frezei: raza frezei e luata in calcul din start, deci programul NU are G41 / G42 "
      "(compensarea razei) - la masina raza sculei din tabela nu conteaza pentru aceste operatii.")
    TABLE([["Regula", "Cum se aplica"],
           ["Sensul avansului", "frezare concordanta cu axul M03: freza are mereu materialul in dreapta (ca G41). "
                                "Conturul exterior se parcurge in sens orar (G02 in jurul colturilor), conturul "
                                "interior in sens trigonometric, insulele din pocket in sens orar."],
           ["Raze minime", "colt concav (interior): raza = raza frezei, cea mai mica posibila; colt convex "
                           "(exterior): freza ocoleste coltul pe un arc cu raza frezei, coltul piesei ramane ascutit. "
                           "Racordarile din desen mai mici decat raza frezei devin raza frezei."],
           ["Intrare / iesire", "pe sfert de cerc tangent, pe partea libera, din mijlocul celei mai lungi laturi "
                                "(ca la ciclurile Fidia de finisare). Raza se micsoreaza singura daca nu incape."],
           ["Adancime", "impartita in treceri egale, fiecare cel mult Pas in Z. Patrunderea cu avansul FA."],
           ["Pocket", "golire cu treceri paralele cu peretii, toate in sensul avansului, coborare pe elice G23 in "
                      "zona cea mai larga; apoi finisarea peretelui si a insulelor la cota exacta."]],
          [3.2, 13.2])
    IMG_("frezare_dialog.png", 16, "Fereastra Frezare: operatia, conturul, originea, freza, parametrii si cadrul "
                                   "Contur exterior (punct de intrare, semifabricat, zone de restrictie).")
    STEPS([f"Apasati {K('Frezare contur / pocket...')}, alegeti operatia (Contur exterior / Contur interior / "
           f"Pocket) si apoi {K('Alege conturul pe desen')}: click pe o linie, un arc sau un cerc al conturului "
           "inchis. La contur interior si pocket contururile inchise din interior sunt insule (freza le ocoleste).",
           "Originea X0 Y0: aceeasi lista ca la Tabel gauri (originea desenului, colt stanga-jos / stanga-sus sau "
           f"punct ales pe desen). Cu {K('Alege pe desen')} originea se alege cu mouse-ul: click pe desen (agatarea "
           "prinde colturi, centre, mijloace); originea aleasa apare pe desen ca o cruce rosie X0 Y0.",
           "Freza: tipul (HSS / HSS-Co / Carbura), materialul, numarul T, Ø frezei si numarul de dinti. S, F "
           "(contur) si FA (patrundere, 30% din F) se calculeaza; se pot schimba.",
           "Parametrii: adancimea, pasul in Z, adaosul de finisare (contur interior: o trecere de degrosare cu "
           "adaos, apoi finisarea, 0 = o singura trecere; contur exterior: doar cu semifabricat), pasul lateral al "
           "golirii / trecerilor in % din Ø, raza intrarii (gol = raza "
           "frezei), unghiul elicei (0 = coborare verticala), Z siguranta si R apropiere.",
           "<b>Contur exterior</b> (cadrul 4 al ferestrei): "
           f"{K('Punct de intrare pe desen')} - click in afara piesei (la cel putin raza frezei de ea): pe fiecare "
           "nivel Z freza coboara exact in acest punct (cercul verde de pe desen) si merge de acolo spre contur; "
           "traseul pe contur incepe in punctul lui cel mai apropiat de intrare. Daca o legatura la adancime ar "
           "taia in piesa, freza trece prin punctul de intrare sau urca si coboara din nou tot acolo. "
           f"{K('Automat')} = intrare tangenta la mijlocul laturii celei mai lungi. "
           "<b>Semifabricat</b>: Fara = conturul se prelucreaza cu o singura traiectorie (pe fiecare nivel Z); "
           "Dreptunghi (apare pe desen ca un dreptunghi plin, implicit la 10 mm in jurul conturului; trageti cu "
           "mouse-ul marginile sau colturile lui - manerele patrate - ca sa-l ajustati: cursorul isi schimba forma "
           "pe margine, agatarea si grila functioneaza, cotele X min, Y min, X max, Y max se actualizeaza si "
           "traseul se recalculeaza la eliberare; cotele se pot scrie si de mana sau cu 2 colturi pe desen) sau "
           "Contur din desen (click pe conturul inchis al semifabricatului) = adaosul se curata cu "
           "treceri paralele cu conturul, la Pas lateral, de la margine spre piesa, toate in sensul avansului, pana "
           "la contur (cu Adaos finisare > 0 se lasa adaosul, iar finisarea conturului se face la sfarsit). "
           "Trecerile se fac numai in limitele semifabricatului: portiunile in care freza nu ar atinge materialul "
           "se taie din traseu, astfel ca freza nu se plimba in aer in jurul piesei. "
           "<b>Retrageri putine</b>: freza lucreaza cat mai mult pe aceeasi parte (toate trecerile unei parti, de la "
           "margine spre piesa, apoi cealalta parte, apoi conturul), iar intre treceri ramane la adancime: se "
           "intoarce pe trecerea abia facuta (zona golita) si face pasul lateral, sau ocoleste prin aer, pe langa "
           "semifabricat; si intre niveluri revine la adancime in punctul de intrare. Urca la Z retragere doar "
           "pentru zonele de restrictie (sau cand nu exista niciun drum sigur). Numarul de retrageri pe nivel "
           "apare in fereastra.",
           "<b>Zone de restrictie</b> (doar cu semifabricat, cel mult 4): "
           f"{K('Zona (2 colturi pe desen)')} - dreptunghiul unei prinderi (rosu pe desen; se ajusteaza cu "
           "mouse-ul: marginile si colturile se trag, iar tras din interior se muta intreaga zona). Cand centrul frezei ar ajunge la mai "
           "putin de o raza de zona, scula urca cu G00 la <b>Z retragere</b> (peste prinderi, cel mult Z siguranta), "
           "trece rapid peste zona si coboara dupa ea; materialul de sub prinderi ramane pentru o a doua prindere. "
           f"{K('Sterge zona')} scoate zona aleasa din lista.",
           f"{K('Calculeaza si arata traseul')}: traseul apare pe desen - portocaliu finisarea, galben degrosarea "
           "cu adaos, albastru golirea / trecerile prin semifabricat, gri punctat semifabricatul, rosu zonele de "
           "restrictie, verde intrarea / iesirea, sageata arata sensul. Daca freza nu incape "
           "(zona mai ingusta decat Ø, freza ar taia in piesa sau intr-o insula) apare mesajul NU SE POATE.",
           f"{K('Adauga operatia in program')}: operatia intra in lista Operatii (Ctr.ext / Ctr.int / Pocket) "
           "impreuna cu gauririle."])
    IMG_("frezare_traseu.png", 14, "Contur exterior 100 x 60 cu freza Ø10: semifabricatul dreptunghiular (la 10 mm), "
                                   "o zona de restrictie jos (prindere), punctul de intrare in stanga si traseul.")
    P("Programul (manualul Fidia MDO2491): M06 T, S M03, M08; G00 X Y, G00 Z siguranta, G00 Z0 + R; pe fiecare "
      "nivel G01 Z.. F(FA), intrarea G03, conturul cu G01 / G02 / G03 X Y I J (arcele mai mari de 180° in doua "
      "blocuri), iesirea G03; la pocket G23 X Y Z I J P (elice, P = unghiul total) si un cerc la fund. G00 se "
      "scrie in fiecare bloc rapid (G00 nu e modal la Fidia), toate cotele au punct zecimal.")
    BOX("I J: implicit cotele ABSOLUTE ale centrului arcului (parametrul SWCNC1 IC = OF). Daca masina are "
        "IC = ON, bifati <b>I J incrementale</b> in Setari program: I J devin distanta de la inceputul arcului "
        "la centru.", "info")
    BOX("Verificati traseul in simulare la masina inainte de prima piesa: originea, Z0, Z siguranta peste prinderi "
        "si Ø frezei din magazie sa fie acelasi cu cel din fereastra (programul nu foloseste compensarea).", "warn")

    # ---------------- 7c2 postprocesor Fidia: canal trocoidal
    H1("Postprocesor Fidia: canal trocoidal")
    P(f"{K('Canal trocoidal...')} (tab-ul Postprocesor, langa Frezare contur / pocket) goleste un <b>canal alungit "
      "drept</b> (desenat cu Canal alungit drept: doua linii paralele si doua capete semicirculare) cu bucle "
      "trocoidale: freza descrie cercuri mici al caror centru inainteaza putin la fiecare bucla, deci taie mereu cu "
      "o latime mica - se poate lucra cu o freza mare intr-un canal doar putin mai lat decat ea. Freza intra "
      "<b>din exterior</b> prin capatul ales si coboara acolo, in afara piesei, la fiecare nivel Z.")
    TABLE([["Marime", "Cum se calculeaza"],
           ["Raza buclei r", "latimea / 2 - adaos pe pereti - raza frezei (traseul centrului frezei)"],
           ["Pas pe bucla", "in % din Ø frezei (5-15 %); se egalizeaza pe lungimea canalului"],
           ["Segmente pe bucla", "din toleranta de coarda e: unghiul = 2 arccos(1 - e / r)"],
           ["Treceri in Z", "prima ia restul, celelalte cate un pas intreg (25 cu pas 2: 1, 3, 5 ... 25)"],
           ["Turatia S", "din Vc al materialului sculei si al piesei si Ø (ca la Frezare contur)"],
           ["F bucla", "avansul pe tais (fz x dinti x S) x r / (r + R): avansul pe CENTRUL frezei"],
           ["F intoarcere", "jumatatea din spate a buclei nu taie: 3 x F bucla (max 3000)"]],
          [3.6, 12.8])
    STEPS(["Desenati canalul cu Canal alungit drept (capatul pe unde intra freza la marginea piesei sau dincolo de "
           f"ea). Apasati {K('Canal trocoidal...')}: daca desenul are un singur canal, el e ales singur; altfel "
           f"{K('Alege canalul pe desen')} si click pe conturul lui. Capetele apar pe desen cu literele A si B.",
           "Intrare prin capatul A sau B; capatul opus: <b>deschis (strapuns)</b> - buclele ies prin el, sau "
           "<b>inchis</b> - la capat se face o bucla intreaga, iar freza iese inapoi pe axa canalului.",
           "Originea X0 Y0 (ca la Frezare contur: originea desenului, un colt sau un punct ales pe desen).",
           "Scula: <b>Ø freza</b>, <b>numarul de dinti</b>, <b>materialul sculei</b> (HSS / HSS-Co / Carbura), "
           "numarul T si <b>materialul piesei</b>. Turatia S si avansurile F bucla, F intoarcere, F finisare si "
           "F coborare se calculeaza din ele si se pot corecta.",
           "Parametrii: adancimea canalului, pasul in Z la degrosare, pasul in Z la finisare (gol = peretii dintr-o "
           "trecere pe toata adancimea), adaosul pe pereti, pasul pe bucla in % din Ø, toleranta de coarda, "
           "Z siguranta si R apropiere.",
           "Forma programului: <b>G01 desfasurat</b> (merge pe orice comanda, dar un canal lung da sute de mii de "
           "linii) sau <b>Bucle FOR / ENDFOR (ISOGRAPH)</b> - cateva zeci de linii, coordonatele calculate de comanda "
           "cu SIN / COS; unghiul in grade sau radiani, dupa comanda.",
           f"{K('Adauga in program')}: operatia apare in lista cu numele Troc.canal. Pe desen: bucla mov = "
           "degrosarea, portocaliu = finisarea peretilor, cercul verde = locul coborarii."])
    P("Ordinea in program: M06 T, S M03, M08; pe fiecare nivel: G00 la punctul de intrare, coborare cu F coborare "
      "in afara piesei, buclele (in sens trigonometric = frezare concordanta cu M03), la capatul inchis iesirea pe "
      "axa; apoi finisarea peretilor: peretele din dreapta inainte, capatul rotund cu G03 (la canal inchis), "
      "peretele din stanga inapoi.")
    BOX("Varianta FOR: variabilele %1 ... %9 si COS / SIN se scriu ca in limbajul ISOGRAPH. Rulati intai programul "
        "in simularea comenzii (ISOGRAPH) - daca buclele ies deformate, schimbati unghiul in radiani. Simulatorul 3D "
        "si postprocesorul Fermat primesc mereu varianta G01.", "warn")

    # ---------------- 7d postprocesor Fermat
    H1("Postprocesor Fermat WFT 13 (Heidenhain TNC 640)")
    P("Aceleasi operatii de gaurire si frezare se pot scrie si pentru masina ORIZONTALA de alezat-frezat Fermat "
      "WFT 13 (comanda Heidenhain TNC 640). In tab-ul Postprocesor, campul <b>Masina</b>: alegeti <i>Fermat WFT 13 - "
      "Heidenhain TNC 640</i>; programul se reface imediat in limbaj Klartext si se salveaza cu extensia .H. "
      "Lista operatiilor arata ciclul TNC folosit (ex. 203 (G83)).")
    P("Axul sculei este Z (orizontal). Desenul DXF este fata piesei vazuta dinspre ax: X+ la dreapta, Y+ in sus; "
      "Z0 = fata piesei, Z pozitiv spre ax. Setari in plus: <b>Masa B</b> (pozitia mesei rotative, scrisa o data, "
      "dupa prima schimbare de scula) si capul de lucru: ax principal Ø130 (3400 rot/min) sau cap universal "
      "UHM 30 (3000 rot/min). S max se pune singur dupa cap; o turatie sau un avans peste limita masinii "
      "(avans maxim 8000 mm/min) apare ca avertisment in program.")
    TABLE([["Ciclu in fereastra", "Ciclu TNC 640", "Parametri principali"],
           ["G82 gaurire", "200 GAURIRE (o trecere)", "Q201 adancime, Q202 = adancimea, Q211 temporizare"],
           ["G83 fara temporizare", "200 GAURIRE", "Q202 = pasul de patrundere (retragere completa)"],
           ["G83 cu temporizare", "203 GAURIRE UNIVERSALA", "rupere span: Q213 = 99, Q256 = 0,2, Q205 = pasul"],
           ["G84 tarodare rigida", "207 FILETARE GS", "Q239 = pasul filetului (M8 fara pornirea axului)"],
           ["G84 cu mandrina", "206 FILETARE", "Q206 = avansul (S x pas)"],
           ["G85 alezare", "201 ALEZARE ORIFICII", "Q208 = avansul de retragere"],
           ["G86 alezare cu cutit", "202 BORING", "Q214 = 0 (fara decuplare), retragere FMAX"]], [4, 4.5, 8])
    P("Comun tuturor ciclurilor: Q200 = R (distanta de siguranta), Q203 = Z0, Q204 = Z siguranta - Z0, "
      "Q395 = 1 cand adancimea se masoara la varful burghiului. Fiecare gaura: <b>L X Y R0 FMAX M99</b>. "
      "Schimbarea sculei: L Z (final) M9, TOOL CALL T Z S, L Z M13 (M3 fara racire); sfarsitul operatiei: "
      "L Z M5 M9; sfarsitul programului: M30 si END PGM.")
    P("Frezarea foloseste acelasi traseu al centrului frezei ca la Fidia (fara compensare): rapid = L .. R0 FMAX, "
      "liniar = L .. R0 F, arc = CC (centrul) + C X Y DR+ / DR-, intrarea elicoidala la pocket = CC + CP IPA (unghiul "
      "total) IZ (adancimea) DR+.")
    BOX("Verificati programul in simularea grafica a TNC 640 inainte de prima piesa: originea (presetul), Z0, "
        "pozitia mesei B si Ø frezei din tabelul de scule. Programul nu foloseste compensarea razei (R0).", "warn")

    # ---------------- 7d2 postprocesor Sodick
    H1("Postprocesor Sodick ALC600G (taiere cu fir)")
    P("Pentru masina de electroeroziune cu fir Sodick ALC600G (generator SPW, comanda cu functia IQ), in tab-ul "
      "Postprocesor campul <b>Masina</b>: alegeti <i>Sodick ALC600G - electroeroziune cu fir</i>, apoi butonul "
      "<b>✂ Taiere cu fir…</b>. Programul se salveaza cu extensia .NC (fiecare bloc terminat cu ;).")
    P("Tehnologia se ia din <b>bazele de conditii ale masinii</b>, exact ca la functia IQ si la ecranul Condition "
      "Search al comenzii. Pe masina bazele sunt in G:\\users\\Cond_DB; o copie a acestui folder se alege o singura "
      "data cu butonul <b>Folderul bazelor</b> (implicit Desktop\\Sodick_programe\\Cond_DB). Fiecare baza are 4 "
      "fisiere text: listele de alegere (msg_spcond), cheile de cautare (menu_spcond), seriile (memo_spcond) si "
      "blocurile de conditii (cond_spcond).")
    TABLE([["Baza", "Ce contine"],
           ["iGE DB", "seriile IG-S / IG-A / IG-SQ (fir alama si BsH), conditiile cele mai noi"],
           ["Sodick DB", "seriile ACR2 / STD2 / SPD (alama si BsH)"],
           ["Reference DB", "seriile vechi ACR / STD / STD07"],
           ["Option DB", "TC / FTC (optiuni)"]], [4, 12.5])
    P("In fereastra se aleg, in ordine (fiecare lista arata doar ce exista in baza pentru alegerile de deasupra): "
      "materialul piesei, firul, Ø firului, lichidul, <b>grosimea din baza</b> (se pune singura = cea mai mica grosime "
      "din baza >= grosimea piesei TT; se poate schimba), prelucrarea (Punch = poanson, Die = matrita, P/D-1st = o "
      "singura trecere) si duzele (Close, Open-U, Open-D, Open). Tabelul de dedesubt arata blocurile gasite: "
      "<b>numarul de treceri</b>, rugozitatea Rz, seria, codul blocului si vitezele - alegeti randul dorit. Primul rand "
      "al blocului este conditia de apropiere, apoi cate o conditie pe trecere.")
    P("Din blocul ales se scriu: conditiile C0000.. (cele 18 campuri ON, OFF, IP, HRP, MAO, SV, V, SF, C, PIK, CTRL, "
      "WK, WT, WS, WP, PC, SK, BSA), offseturile H0000.. si, inaintea trecerilor, CUTVEL (viteza fiecarei treceri = "
      "media vitezelor minima si maxima din bloc), CSP (Ø fir, grosimea piesei, prelucrarea si duzele), TT si TB - ca "
      "in programele facute de IQ.")
    P("A doua varianta, <b>Dintr-un program facut pe masina</b>: tehnologia se copiaza exact dintr-un program .NC "
      "facut cu IQ (conditiile, offseturile si liniile fiecarei treceri). Butonul <b>Adauga programe model</b> "
      "citeste alte programe .NC; biblioteca se pastreaza in sodick_tehnologii.json langa program.")
    TABLE([["Pas in fereastra", "Ce faceti"],
           ["1. Conturul", "Alege conturul pe desen = click pe o linie / arc / cerc al conturului inchis"],
           ["Piesa", "Matrita / gaura: firul taie pe interior (miezul cade). Poanson / piesa: firul taie pe exterior"],
           ["Gaura de pornire", "Punctul de start al programului (G92): click pe desen (agatare activa) sau X Y scrise "
                                "in casete, fata de originea G54 (Enter). Matrita: in interiorul conturului; poanson: in afara"],
           ["Intrare pe contur", "Punctul in care firul ajunge pe contur: click sau X Y scrise (se proiecteaza pe "
                                 "contur); Automat = cel mai apropiat de gaura"],
           ["Origine G54 (X0 Y0)", "Originea programului = zero-ul G54 al masinii (desen, colt, punct ales)"],
           ["2. Tehnologia", "Baza masinii: material, fir, Ø, lichid, grosime, prelucrare, duze, apoi numarul de "
                             "treceri in tabel (sau un program model cu aceeasi grosime si acelasi fir)"],
           ["3. Parametri", "Grosime TT, TP (masa - planul in care conturul e exact), TN (masa - celalalt plan), "
                            "puntea [mm], conicitatea A [grade], mai mare SUS / JOS"],
           ["4. Placa activa", "Macro pentru placa taietoare a stantei (vezi mai jos)"]], [4, 12.5])
    P("Toate programele lucreaza pe originea G54: G54 G00 la gaura de pornire, apoi G92 cu aceleasi cote (ca "
      "programele IQ ale masinii), deci coordonatele raman cele fata de zero-ul G54.")
    P("Programul generat urmeaza structura programelor IQ ale masinii: antetul cu conditiile C si offseturile H, G90, "
      "G54 G00 la gaura, G92, G29, TP / TN, T94 (prelucrare in apa), T84 (pompa). Pentru fiecare figura: ( FIG-n 1ST "
      "ALL ) sau ( FIG-n 1ST REMAIN ) cu liniile tehnologiei, T91 (infilare), conditia de apropiere C pana la 1 mm de "
      "contur, apoi conditia de taiere, G41 / G42 H, CRT( IQ: ... ), conturul (G01 / G02 / G03 cu I J fata de inceputul "
      "arcului), G40 si iesirea. Intai se face prima trecere la toate figurile, apoi finisarile ( 2ND RECIPROCATE ) "
      "figura cu figura - dus-intors, cu partea firului schimbata la fiecare intoarcere - si la sfarsit puntile. "
      "Intre doua gauri de pornire: T90 (taierea firului), G00, G92, G29, T91; doua figuri din aceeasi gaura nu taie firul.")
    P("<b>Punte (rest)</b> la poanson: se lasa o punte de lungimea data la sfarsitul conturului; prima trecere si "
      "finisarile merg doar pe portiunea taiata. La sfarsit ( FIG-n CUT OFF ): M00 (prindeti piesa), puntea se taie, "
      "M00 (scoateti piesa), cu conditiile primei treceri. La programe model, puntea cere un model cu punte (1ST "
      "REMAIN + CUT OFF). <b>Matrita</b>: cu bifa M00 (sau daca modelul are M00 in contur) se pune M00 inainte de "
      "ultimul 1 mm si M00 la sfarsit (miezul se prinde).")
    P("<b>Conicitate</b>: G51 = firul inclinat la stanga sensului de mers, G52 = la dreapta (manualul SPW; partea de "
      "sus a firului). Bifa <i>conicitatea: mai mare SUS</i> alege codul astfel incat golul matritei / poansonul sa fie "
      "mai mare sus (nebifat: mai mare jos, spre masa); la alegerea tehnologiei se pune dupa programul model. "
      "Firul e vertical la intrare si la iesire: G51 A0. inainte de G41 / G42, A.. dupa H, G50 A0. inainte de G40.")
    P("<b>Placa activa a stantei</b> (punctul 4): golul are o parte dreapta de inaltime h (exacta, de la fata "
      "taietoare) si apoi degajarea conica. Doua macrouri, dupa cum se aseaza placa pe masa:")
    TABLE([["Macro", "Asezare", "Trecerea conica"],
           ["Partea dreapta spre masa, degajarea in sus", "fata taietoare pe masa", "TP = jos + h, TN = fata de sus, "
            "mai mare sus"],
           ["Degajarea spre masa, partea dreapta sus", "fata taietoare sus", "TP = jos + grosime - h, TN = fata de "
            "jos, mai mare jos"]], [6, 4, 6.5])
    P("Se dau: grosimea placii (TT), h, unghiul degajarii, inaltimea fetei de jos peste masa (distantiere) si "
      "tehnologia degajarii (din baza: un bloc cu o singura trecere, P/D-1st, la aceeasi grosime; sau un program "
      "model de matrita cu conicitate). Se adauga doua operatii din aceeasi gaura de "
      "pornire: intai degajarea (o trecere conica, conturul exact la planul TP = capatul partii drepte), apoi partea "
      "dreapta cu fir vertical si tehnologia de la punctul 2 (prima trecere + finisari) - ca in programele masinii "
      "facute cu IQ.")
    BOX("Primul program pentru fiecare tip de piesa: verificati-l pe masina (desenarea traseului si proba fara "
        "eroziune) - mai ales sensul conicitatii, gaura de pornire si puntea. Conditiile C sunt facute pentru "
        "grosimea, firul si materialul blocului ales: daca grosimea piesei difera de grosimea din baza, fereastra "
        "avertizeaza.", "warn")

    # ---------------- 7e simulator 3D
    H1("Simulator 3D (Fidia si Fermat)")
    P("Butonul <b>🧊 Simulator 3D</b> (tab-ul Postprocesor, sub programul generat) deschide in browser simularea "
      "programului. Pentru <b>Fidia</b> se trimite programul din fereastra, cu sculele (diametru, tip) si "
      "semifabricatul (gabaritul piesei din desen; la contur exterior cu 0,8 x Ø frezei in plus pe fiecare parte). "
      "Pentru <b>Fermat WFT 13</b> se trimite programul Klartext din fereastra (cu BLK FORM = semifabricatul) si "
      "sculele; simulatorul Fermat il incarca imediat. Programul DXF Manager porneste un server local (adresa 127.0.0.1, doar pe acest calculator) care "
      "serveste numai cele doua simulatoare. Biblioteca 3D (three.js) se incarca de pe internet.")
    IMG_("simulator_fidia.png", 16, "Simulatorul Fidia: programul cu blocul curent (stanga), masina cu piesa "
         "prelucrata (dreapta), cotele X Y Z, scula, S, F si comenzile de rulare.")
    P("Simulatorul Fidia citeste programul G-code exact ca in fisierul .nc: G00 / G01, arcele G02 / G03 cu I J "
      "(absolute sau incrementale), elicea G23 (I J P), ciclurile fixe modale G82 / G83 (cu ciupire D, retragere la "
      "R sau temporizare H) / G84 / G85 / G86 cu Z R E (absolute sau incrementale, CLFINCR), G80, M06 T, S, M03 / "
      "M05 / M19, M08 / M09, M30.")
    P("Masina Fidia este de tip GANTRY: masa sta pe loc (piesa pe doua paralele), portalul cu doua picioare merge pe X pe ghidajele de la sol de o parte si de alta a mesei, caruciorul pe traversa pe Y, iar berbecul cu axul pe Z. Butonul Izometric arata toata masina, Piesa apropie vederea de piesa.")
    IMG_("simulator_fidia_masina.png", 16, "Masina gantry: picioarele portalului pe ghidajele X de la sol, traversa cu caruciorul Y si berbecul Z deasupra mesei fixe.")
    TABLE([["Comanda", "Ce face"],
           ["Ruleaza / Pauza (tasta Spatiu)", "animatia cu viteza aleasa (1x ... 500x); timpul se calculeaza din F, "
                                                "avansul rapid si schimbarile de scula"],
           ["◀ bloc / bloc ▶ (sagetile)", "blocul anterior / urmator; click pe o linie a programului = salt la ea"],
           ["Bara de timp", "orice moment al prelucrarii; ⏮ inceputul, ⏭ piesa finala"],
           ["Izometric / Sus / Fata / Piesa", "vederi; mouse: trage = rotire, click dreapta = deplasare, rotita = zoom"],
           ["Masina / Traiectorie", "ascunde masina (ramane piesa cu scula) / traiectoria (rosu = rapid, verde = avans)"],
           ["Tinta / Abateri", "(programe din Atelier 3D) piesa ceruta in locul materialului simulat / la sfarsitul programului: "
                               "galben = material ramas, rosu = taiat in plus fata de piesa ceruta"],
           ["Deschide .nc / Lipeste program", "simuleaza un program salvat mai demult (si prin tragere cu mouse-ul)"],
           ["Editeaza / Program nou / Salveaza .nc", "tabul Program: modificati programul sau scrieti unul de la zero, apoi Simuleaza (Ctrl+Enter); sculele se scriu ca comentariu (T3 D10 FREZA) sau in tabul Setari; Salveaza .nc scrie programul pe disc"],
           ["Cap transparent", "capul axei Z se vede transparent, ca sa se vada piesa sub el (si din vederea Sus)"],
           ["Setari", "semifabricatul, grosimea, R/E si I J incrementale, avansul rapid, cursele, pozitia piesei pe "
                      "masa, inaltimea paralelelor, diametrul si tipul fiecarei scule"]], [5.5, 11])
    P("Tab-ul <b>Alarme</b> arata, cu linia programului: rapid G00 in material (coliziune), taiere cu axul oprit "
      "sau fara scula, F lipsa, arc cu raza diferita la capete (I J gresite), ordinea gresita Z R E la cicluri, "
      "scula care iese prin fundul piesei (gaura strapunsa), scula care loveste o paralela sau masa, depasirea "
      "curselor. Liniile cu eroare sunt marcate cu rosu in program.")
    H2("Simulatorul Fermat WFT 13")
    P("Programul Fermat incepe cu <b>BLK FORM 0.1 / 0.2</b> = semifabricatul (colturile minim si maxim): X Y = "
      "gabaritul piesei din desen fata de origine (la contur exterior cu 0,8 x Ø frezei in plus), Z de la fata piesei "
      "(Z0) pana la grosime (adancimea conturului exterior sau adancimea maxima + 5 mm). Asa programul se poate "
      "simula si pe comanda TNC 640 (grafica de test) si in simulatorul Fermat.")
    P("In simulatorul Fermat fiecare operatie a programului apare in lista ca <b>NC</b>, cu scula si timpul ei. "
      "Se simuleaza blocurile L (FMAX = rapid), CC + C DR+ / DR- (arce), CP IPA IZ (elice), CYCL DEF 200 / 201 / 202 "
      "/ 203 / 206 / 207 cu parametrii Q si apelul M99 pe fiecare gaura. Setare arata semifabricatul din BLK FORM, "
      "masa B, capul de lucru si Z sigur (= Z final). Butonul <b>Deschide program .H</b> (Setare) incarca un program "
      "salvat mai demult; sculele se iau din comentariile operatiilor (T si D).")
    IMG_("simulator_fermat.png", 16, "Simulatorul Fermat cu programul trimis de DXF Manager: semifabricatul din "
         "BLK FORM, buzunarul, gaurile si conturul exterior prelucrate.")
    BOX("Cursele masinii Fidia (implicite in Setari): X 3000, Y 2000, Z 1100 mm; depasirea lor apare la Alarme. "
        "Simulatorul se poate porni si fara DXF Manager: dublu-clic pe simulator_fidia\\Simulator_Fidia.bat "
        "(arata un exemplu; programele se deschid cu Deschide .nc).", "warn")

    # ---------------- 8 roata
    H1("Macro: roata dintata")
    P(f"{K('Roata dintata')} (tab-ul Macro) genereaza profilul unei roti cilindrice cu dinti drepti (flanc evolventic real, "
      "racordare la picior), cu centrul in origine. Optional: alezaj cu canal de pana, cerc de divizare + axe "
      "(strat CONSTRUCTIE) si tabelul cu datele rotii in dreapta desenului. In dreapta ferestrei apare explicatia "
      "detaliata a tuturor marimilor (diametre, pas, cota peste dinti Wk, numar minim de dinti etc.).")
    IMG_("roata_dialog.png", 16, "Fereastra macro-ului: parametrii in stanga, explicatiile in dreapta.")
    IMG_("roata.png", 14, "Roata m=2, z=20 generata, cu tabelul de date.")

    H2("Roata pentru lant (ISO 606)")
    P(f"{K('⛓ Roata pentru lant')} (tab-ul Macro) genereaza roata pentru lant cu role, cu centrul in origine. "
      "Lantul se alege din lista (seria B europeana 05B ... 32B, seria A ANSI 08A ... 32A, 081 bicicleta) sau "
      "Alt lant cu pasul p si diametrul rolei d1 scrise; apoi numarul de dinti z si forma golului (Minima / "
      "Medie / Maxima = valorile limita ISO 606 ale razei de asezare si ale unghiului de asezare).")
    TABLE([["Marime", "Relatia (ISO 606)"],
           ["d (divizare)", "p / sin(180°/z) - cercul centrelor rolelor"],
           ["da (cap)", "intre d + p(1 - 1,6/z) - d1 si d + 1,25p - d1 (se poate scrie de mana)"],
           ["df (fund)", "d - d1; real d - 2 ri"],
           ["ri (asezare)", "0,505 d1 ... 0,505 d1 + 0,069 d1^(1/3)"],
           ["α (unghi asezare)", "120° - 90°/z ... 140° - 90°/z"],
           ["re (flanc)", "0,008 d1 (z² + 180) ... 0,12 d1 (z + 2)"],
           ["MR (peste role)", "z par: d + d1; z impar: d cos(90°/z) + d1"]], [4.5, 12])
    P("Profilul e facut numai din arce exacte: rola sta pe arcul de raza ri centrat pe cercul de divizare, "
      "intins pe unghiul α; din capetele lui pleaca flancurile convexe de raza re, tangente, pana la cercul de "
      "cap. Daca flancurile se intalnesc sub da, dintele ramane ascutit (avertisment). Optional: alezaj cu canal "
      "de pana DIN 6885, cerc de divizare + axe (strat CONSTRUCTIE) si tabelul cu datele rotii.")

    H1("Macro: canelura interioara pentru priza de putere")
    P(f"{K('✳ Canelura priza de putere')} (tab-ul Macro) deseneaza alezajul canelat al butucului care intra pe "
      "priza de putere a tractorului (ISO 500-3), cu centrul in origine, ca o singura polilinie inchisa (gata "
      "pentru electroeroziune cu fir). Se alege canelura din lista sau Alta canelura (evolventica / cu flancuri "
      "drepte) cu valorile scrise de mana.")
    TABLE([["Canelura", "z", "Profil", "DEI (fund)", "DII (varf dinti)", "Gol E"],
           ["Tip 1 1 3/8\" (540)", "6", "drepte", "34,95 -0,05", "29,80 -0,15", "8,69 - 8,76"],
           ["Tip 2 1 3/8\" (1000)", "21", "evolventa m 1,5875, 30°", "34,925 +0,036", "31,75 +0,15", "2,494 - 2,565"],
           ["Tip 3 1 3/4\" (1000)", "20", "evolventa m 2,1167, 30°", "44,45 +0,038", "40,2 +0,15", "3,325 - 3,396"]],
          [3.4, 0.8, 3.8, 2.8, 2.8, 2.8])
    P("Programul ia diametrele si golul E la MIJLOCUL tolerantei (se pot schimba in fereastra). La canelurile "
      "evolventice golul are pe cercul de divizare D = z m exact latimea E, flancurile sunt evolvente ale "
      "cercului de baza Db = D cos α, facute din arce de cerc cu abaterea cel mult Toleranta flanc (0,001 mm; "
      "0 = 30 de puncte pe flanc), fundul pe DEI si varfurile dintilor pe DII sunt arce exacte. La flancuri "
      "drepte fiecare canelura are laturile paralele cu axa ei, la ±E/2.")
    TABLE([["Camp", "Ce inseamna"],
           ["z", "numarul de goluri ale alezajului (= dintii arborelui prizei)"],
           ["m, α", "modulul si unghiul de presiune (doar evolventa): D = z m, Db = D cos α"],
           ["DEI", "cel mai MARE diametru al alezajului = fundul golurilor"],
           ["DII", "cel mai MIC diametru = varfurile dintilor butucului"],
           ["E", "latimea golului: pe cercul de divizare D (evolventa) sau intre flancurile paralele (drepte)"],
           ["dp", "rola de masurare; da doar cota intre role MRI, nu schimba profilul"],
           ["Ø exterior butuc", "0 = doar canelura; altfel si cercul exterior al piesei"],
           ["Rotire", "0 = primul gol centrat pe axa +X"],
           ["Toleranta flanc", "abaterea maxima a arcelor fata de evolventa exacta"]], [3.4, 13])
    P("In dreapta ferestrei o figura arata profilul intreg (cu rolele si MRI) si un gol marit cu toate "
      "marimile notate; campul in care scrieti se coloreaza portocaliu in figura.")
    P("Masurare: cota intre doua role de Ø dp asezate in golurile cele mai departate, MRI: inv φ = E/D + inv α - "
      "dp/Db, centrele rolelor pe Db/cos φ; z par: MRI = Db/cos φ - dp, z impar: (Db/cos φ) cos(90°/z) - dp. "
      "Valorile din standard (tip 2: rola Ø2,75 -> 29,240 - 29,380; tip 3: rola Ø3,658 -> 37,012 - 37,153) "
      "sunt afisate in fereastra. Optional: cercul exterior al butucului, cerc de divizare + axe si tabelul cu "
      "datele canelurii.")

    KEY_STD_ = [(6, 8, 2, 2, 1.2, 1.0), (8, 10, 3, 3, 1.8, 1.4), (10, 12, 4, 4, 2.5, 1.8), (12, 17, 5, 5, 3.0, 2.3),
    (17, 22, 6, 6, 3.5, 2.8), (22, 30, 8, 7, 4.0, 3.3), (30, 38, 10, 8, 5.0, 3.3), (38, 44, 12, 8, 5.0, 3.3),
    (44, 50, 14, 9, 5.5, 3.8), (50, 58, 16, 10, 6.0, 4.3), (58, 65, 18, 11, 7.0, 4.4),
    (65, 75, 20, 12, 7.5, 4.9), (75, 85, 22, 14, 9.0, 5.4), (85, 95, 25, 14, 9.0, 5.4),
    (95, 110, 28, 16, 10.0, 6.4), (110, 130, 32, 18, 11.0, 7.4), (130, 150, 36, 20, 12.0, 8.4),
    (150, 170, 40, 22, 13.0, 9.4), (170, 200, 45, 25, 15.0, 10.4), (200, 230, 50, 28, 17.0, 11.4),
    (230, 260, 56, 32, 20.0, 12.4), (260, 290, 63, 32, 20.0, 12.4), (290, 330, 70, 36, 22.0, 14.4),
    (330, 380, 80, 40, 25.0, 15.4), (380, 440, 90, 45, 28.0, 17.4), (440, 500, 100, 50, 31.0, 19.5)]  # DIN 6885-1, la fel ca in program

    H1("Elemente de constructie si Profil")
    P("Elementele de constructie sunt linii ajutatoare: linii infinite si cercuri pe stratul CONSTRUCTIE (pe ecran "
      "albastre, linie-punct; liniile infinite se vad pe toata fereastra, la orice zoom). Pe ele se deseneaza (agatarea prinde intersectiile lor), iar butonul Profil face din ele "
      "conturul piesei, din intersectiile lor.")
    STEPS([f"Selectati elementele (modul Selectare: click = tot conturul, Ctrl+click = un element) si apasati "
           f"{K('Constructie')} (randul 4). Liniile devin <b>infinite</b>, arcele devin cercuri intregi. Din sageata "
           f"{K('▾')} se poate opri prelungirea (elementele raman cum sunt, doar trec pe stratul CONSTRUCTIE).",
           f"{K('Profil')} + click intr-o zona inchisa de elementele de constructie: se creeaza conturul zonei "
           "(polilinie inchisa cu linii si arce, pe stratul 0), cu insulele din interior (de ex. o gaura). Click in "
           "alta zona = inca un profil; Esc = gata. Ctrl+Z anuleaza.",
           f"Selectie numai cu elemente de constructie + {K('Constructie')} = le face din nou contur (liniile "
           "infinite nu au capete, deci raman de constructie).",
           f"Linii infinite paralele cu axele, direct: sageata {K('▾')} de langa {K('Linie')} -> Oriz. ∞ / Vert. ∞, "
           f"apoi distantele in caseta de jos (ex. {K('0;40;60')} + Enter) sau click pe un punct. "
           "Linie paralela (acelasi meniu) pune paralele si la liniile de constructie inclinate.",
           f"Sageata {K('▾')}: Selecteaza toate / Sterge toate elementele de constructie."])
    BOX("Elementele de constructie, cotele si tabelele NU intra in Export profil: se exporta numai profilul "
        "selectat (sau, fara selectie, tot profilul desenului). Nici tabelul gaurilor nu le ia in seama.", "info")
    IMG_("constructie.png", 9, "Dreptunghi si cerc facute elemente de constructie, o linie infinita pe diagonala si "
                               "doua profiluri generate cu Profil.")

    H1("Tolerante ISO 286 / ISO 2768 si media tolerantelor")
    P(f"{K('Tolerante ▾')} (grupul Tehnologie, randul 3) deschide baza de tolerante; sageata din buton are si "
      f"comanda {B('Copie a desenului la media tolerantelor')}.")
    STEPS(["Baza de tolerante: scrieti dimensiunea nominala si campul ISO 286 (litera mare = alezaj / gaura: "
           "D E F G H JS K M N P R S; litera mica = arbore: d e f g h js k m n p r s; treptele IT1...IT18, pana la "
           "500 mm). Fereastra arata abaterile, dimensiunea maxima / minima, MEDIA si toleranta.",
           "Ajustaj: scrieti doua campuri, de ex. H7/g6. Programul spune daca e cu joc, cu strangere sau "
           "intermediar si da jocul / strangerea minima si maxima.",
           "Clasa ISO 2768-1 (f, m, c, v): toleranta generala pentru dimensiunea data, plus tolerantele pentru "
           "raze / tesituri si unghiuri."], bullet=True)
    IMG_("tolerante.png", 14, "Baza de tolerante: Ø25 H7/g6 si ISO 2768-m.")
    H2("Toleranta pe o cota")
    STEPS([f"Dublu click pe cota. La {B('Toleranta')} alegeti ISO 286 (camp H7, g6...) sau ISO 2768 (clasa).",
           f"Scrieti campul in {B('Camp ISO 286 / clasa ISO 2768')} (ex. H7). Langa camp apar abaterile si media.",
           f"{K('Aplica')}: cota primeste abaterile (scrise mic, dupa valoare) si, la ISO 286, textul campului "
           "(ex. Ø25 H7). Daca schimbati apoi valoarea cotei, abaterile se recalculeaza pentru noua dimensiune.",
           "Abaterile scrise de mana (simetrica ± sau superioara / inferioara) raman ca inainte."])
    H2("Copie a desenului la media tolerantelor")
    P("Masinile CNC si electroeroziunea taie cota nominala; la o toleranta nesimetrica (H7, g6, +0,05/0) piesa "
      "iese la marginea campului. Comanda face un DESEN NOU in care fiecare cota cu toleranta nesimetrica e adusa "
      "la mijlocul tolerantei, iar geometria se recalculeaza ca la editarea cotei:")
    STEPS(["Puneti tolerantele pe cote (dublu click pe cota).",
           f"{K('Tolerante ▾')} → {B('Copie a desenului la media tolerantelor')}. Daca desenul are modificari "
           "nesalvate, programul intreaba intai daca le salveaza.",
           "Fiecare cota tolerata se modifica pe rand (capatul 2 se muta), iar cotele deja aduse la medie raman "
           "impuse cat timp se lucreaza la celelalte. Cotele cu toleranta simetrica (±, ISO 2768) raman la fel.",
           "La sfarsit apare lista cotelor (valoare veche → media). In copie cotele au toleranta simetrica "
           "± jumatate din toleranta, in jurul mediei.",
           f"Copia NU e salvata: {K('Salveaza ca…')} sau {K('In baza')}. Desenul original ramane neschimbat."])
    TABLE([["Cota", "Abateri", "Media (in copie)"],
           ["Ø10 H7", "+0,015 / 0", "Ø10,0075 ±0,0075"],
           ["60 f7", "-0,030 / -0,060", "59,955 ±0,015"],
           ["30 ISO 2768-m", "±0,2", "30 ±0,2 (neschimbat)"]], [5, 5, 6.4])
    BOX("Cotele unghiulare nu se aduc la medie. Daca o cota nu se poate modifica (de ex. din cauza cotelor "
        "impuse), apare cu ✖ in lista si ramane la valoarea nominala.", "warn")

    H1("Filete metrice si gauri filetate")
    P(f"{K('Filet')} (grupul Tehnologie, randul 3) transforma o gaura in gaura filetata. Fereastra contine si "
      "baza de filete metrice ISO: pas gros si pas fin, de la M1 la M68.")
    STEPS(["Selectati gaurile (modul Selectare: click pe cerc; Ctrl+click pentru mai multe gauri).",
           f"{K('Filet')}: filetul se propune dupa diametrul gaurii (Ø8,5 → M10; o gaura Ø10 → tot M10). Puteti "
           "scrie altul (M12, M12x1,5) sau alege un rand din tabel.",
           f"{K('Transforma gaurile selectate')}: cercul devine cercul burghiului (sau D1, la alegere), iar pe "
           "stratul FILET apare 3/4 de cerc subtire la diametrul nominal (reprezentarea ISO 6410). Nota M10 se "
           "scrie langa gaura (strat COTE).",
           "Fara gauri selectate, butonul deseneaza o gaura filetata noua in X;Y.",
           f"{K('⌖ Cu mouse-ul')}: fiecare click pe desen pune o gaura filetata cu filetul ales (agatarea pe "
           "capete, centre, intersectii, puncte e activa; click pe centrul unei gauri = gaura se transforma). "
           "Filetul se poate schimba in fereastra intre click-uri.",
           f"{K('⬚ Puncte din fereastra')}: trageti o fereastra pe desen - punctele desenate cu {K('Punct')} din ea "
           "devin gauri filetate (punctul dispare), iar gaurile (cercurile) cuprinse complet se transforma. Click "
           f"simplu = o gaura in punctul atins. {K('Esc')} = gata.",
           "Aceeasi gaura se poate refileta (arcul si nota vechi dispar). Ctrl+Z anuleaza ultima operatie."])
    TABLE([["Coloana", "Semnificatie"],
           ["d2 / d3 / D1", "diametrul mediu, interiorul surubului, interiorul piulitei (ISO 724)"],
           ["Burghiu", "burghiul pentru filet: pas gros din DIN 336 (M12 → 10,2), pas fin d - P"],
           ["Trecere f / m / c", "gaura de trecere pentru surub, ISO 273: fin / mijlociu / grosier"]], [4, 12.4])
    IMG_("filet_dialog.png", 16, "Fereastra Filet: baza de filete si M10 pentru doua gauri Ø8,5 selectate.")
    IMG_("filet.png", 8, "Placa cu doua gauri filetate M10 si o gaura M6.")
    BOX("Arcul 3/4 de pe stratul FILET si nota nu intra in profilul pentru masina si nici in tabelul gaurilor: "
        "masina gaureste cercul burghiului.", "info")

    H1("Macro: poligon regulat")
    P(f"{K('Poligon regulat')} (tab-ul Macro) deseneaza un poligon regulat cu oricate laturi "
      "(minim 3), ca o polilinie inchisa. Marimea se da prin diametrul unui cerc:")
    STEPS(["Cerc exterior: varfurile poligonului sunt pe cerc (la n par, diametrul = cota intre colturi).",
           "Cerc interior: laturile sunt tangente la cerc (la n par, diametrul = cota intre fete, adica "
           "deschiderea cheii la un hexagon).",
           "Centru X, Y si Rotire: 0° = latura de jos orizontala; unghiul pozitiv roteste trigonometric. "
           "Daca selectati un cerc inainte de a deschide fereastra, diametrul si centrul se iau de la el.",
           "Caseta Deseneaza si cercul pune cercul de referinta pe stratul CONSTRUCTIE.",
           "In dreapta ferestrei: R, r, latura, perimetrul, aria, unghiul interior, cota intre fete si intre "
           "colturi. Ctrl+Z anuleaza poligonul."], bullet=True)
    TABLE([["Marime", "Formula"],
           ["Raza interioara r", "r = R · cos(180° / n)"],
           ["Latura a", "a = 2 · R · sin(180° / n)"],
           ["Aria", "A = n · a · r / 2"],
           ["Unghiul interior", "180° · (n - 2) / n"]], [5, 11])
    IMG_("poligon_dialog.png", 15, "Fereastra Poligon regulat: hexagon pe cercul interior Ø50 (cheia 50).")
    IMG_("poligon.png", 9, "Hexagon pe cercul exterior Ø50, hexagon cu cheia 50 (cu cercul interior) si un triunghi "
                          "echilateral rotit cu 180°.")

    H1("Macro: alezaj + canal de pana")
    P(f"{K('Alezaj + canal de pana')} (tab-ul Macro) deseneaza un alezaj (butuc) sau un arbore cu canal de pana "
      "paralela, ca un singur contur inchis (polilinie cu arc). Latimea canalului b si adancimile t1 (in arbore) "
      "si t2 (in butuc) se completeaza singure dupa diametru, din DIN 6885-1; se pot schimba de mana (debifati "
      "caseta Standard daca nu vreti sa fie rescrise cand schimbati diametrul).")
    STEPS(["Cel mai simplu: desenati intai cercul gaurii, selectati-l (modul Selectare, click pe cerc), apoi "
           f"apasati {K('Alezaj+pana')}. Diametrul si centrul se iau de la cerc, iar caseta "
           "Inlocuieste cercul selectat e bifata: cercul devine alezajul cu canal.",
           "Fara cerc selectat: scrieti diametrul si centrul X, Y.",
           "Pozitia canalului: unghiul axei canalului (90° = sus, 0° = dreapta, 180° = stanga, 270° = jos).",
           "Butuc: canalul intra in material cu t2 (cota de executie d + t2). Arbore: canalul se taie in arbore "
           "cu t1 (cota de executie d - t1).",
           "Caseta Cote pune cotele Ø, b si d + t2 (sau d - t1). Ctrl+Z anuleaza tot (si readuce cercul).",
           "Cotele raman legate de alezaj: dublu click pe o cota si valoare noua. Ø nou = tot conturul se reface "
           "(daca alezajul a fost generat standard, pana se alege din nou din tabel: Ø40 → Ø50 da b = 14, "
           "d + t2 = 53,8); b nou = canalul se lateste simetric; d + t2 (d - t1) nou = fundul canalului se muta. "
           "Merge si dupa ce piesa a fost mutata sau rotita, si dupa salvare / redeschidere. Ctrl+Z anuleaza."])
    TABLE([["d peste...pana la", "b x h", "t1", "t2", "d peste...pana la", "b x h", "t1", "t2"]] +
          [[f"{a[0]:g}...{a[1]:g}", f"{a[2]:g} x {a[3]:g}", f"{a[4]:g}".replace(".", ","),
            f"{a[5]:g}".replace(".", ","), f"{c[0]:g}...{c[1]:g}", f"{c[2]:g} x {c[3]:g}",
            f"{c[4]:g}".replace(".", ","), f"{c[5]:g}".replace(".", ",")]
           for a, c in zip(KEY_STD_[:13], KEY_STD_[13:])],
          [2.4, 1.8, 1.2, 1.2, 2.4, 1.8, 1.2, 1.2])
    P("Tolerante uzuale: alezaj H7; latimea canalului b in butuc JS9 (normal) sau P9 (strans), in arbore N9 / P9. "
      "Colturile canalului raman drepte; daca e nevoie de raze, folositi Racordare.")
    IMG_("alezaj_dialog.png", 15, "Fereastra Alezaj + canal de pana: datele in stanga, pana standard si "
                                   "cotele de executie in dreapta.")
    IMG_("alezaj_pana.png", 9, "Placa cu cercul Ø40 inlocuit de alezaj cu canal de pana (b = 12, d + t2 = 43,3).")

    # ---------------- 9 export masina
    H1("Proprietatile profilului (click dreapta)")
    P("In modul Selectare, click dreapta pe un profil (sau pe selectia facuta) deschide un meniu cu proprietatile "
      "lui. Fara selectie, click dreapta pe un contur il selecteaza intai (tot conturul legat).")
    TABLE([["Rand", "Ce arata"],
           ["Contur", "INCHIS sau DESCHIS (cu numarul de capete libere); la contururi inchise si cate gauri / "
                      "insule sunt in selectie."],
           ["Perimetru", "lungimea tuturor elementelor selectate (linii + arce), in mm."],
           ["Arie", "aria conturului inchis, exacta (arcele sunt calculate exact, nu aproximate). Daca selectati si "
                    "gaurile (Ctrl+click), apar Arie neta (fara gauri) si Arie contur exterior."],
           ["Contururi", "la mai multe contururi: lungimea si aria fiecaruia."],
           ["Gabarit", "latimea x inaltimea profilului."]], [3, 13.4])
    STEPS(["Click pe un rand cu valoare (Perimetru, Arie): valoarea se copiaza in clipboard (de pus in Excel, "
           "oferta, nota de comanda).",
           "Copiaza toate proprietatile: tot textul meniului in clipboard. Deselecteaza: ca Esc."], bullet=True)
    BOX("Exemplu: placa 100 x 60 cu o gaura Ø20 - perimetru 382,831853 mm, arie neta 5685,840735 mm² "
        "(6000 - π·10²), aria conturului exterior 6000 mm².", "info")

    H1("Forta de stantare si centrul de presiune")
    P(f"Butonul {K('⚖ Forta stantare')} (randul de deasupra desenului, dreapta) calculeaza forta de taiere pentru "
      "contururile selectate pe desen - conturul exterior al piesei si gaurile care se taie in aceeasi cursa - si "
      "centrul de presiune, punctul in care trebuie sa fie axa presei (cepul) ca stanta sa nu se incline.")
    STEPS([f"Apasati {K('⚖ Forta stantare')}. Fereastra ramane deschisa langa desen (programul trece pe Selectare).",
           "Selectati contururile: click pe un contur = tot conturul; Ctrl+click = un singur element; click pe un "
           "contur deja selectat = il scoate. Tabelele si centrul de presiune se refac la fiecare schimbare.",
           "In grupul Date: materialul din lista, grosimea tablei s [mm] (merge si cu virgula: 0,5) si coeficientul "
           "de extragere ke (implicit 0,07; intre 0,02 si 0,12).",
           f"{K('Copiaza tabelul')} pune ambele tabele in clipboard, cu coloanele despartite prin Tab (se lipesc direct "
           "in Excel)."])
    P("<b>Tabelul contururilor</b> are cate un rand pe contur si randul TOTAL:")
    TABLE([["Coloana", "Continut"],
           ["Nr., Contur", "Exterior, Gaura Ø.. (cerc), Gaura / decupare, Insula; DESCHIS cu rosu = lipseste o "
                           "bucata din selectie"],
           ["Lungime L [mm]", "lungimea taiata a conturului"],
           ["Xc, Yc [mm]", "centrul de greutate al conturului (al liniei taiate, nu al suprafetei)"],
           ["Forta F [kN]", "L x s x tau_f pentru conturul respectiv"],
           ["TOTAL", "lungimea totala, centrul de presiune si forta totala"]], [4, 12.4])
    P("<b>Tabelul rezultatelor</b> (cu relatia de calcul pe fiecare rand):")
    TABLE([["Marime", "Relatia"],
           ["Forta de taiere", "F = L x s x tau_f  (in kN si tf; 1 tf = 9,80665 kN)"],
           ["Forta de extragere", "Fe = ke x F  (smulgerea benzii de pe poansoane)"],
           ["Forta presei recomandata", "Fp = 1,3 x (F + Fe)  (rezerva: uzura taisurilor, joc neuniform)"],
           ["Centrul de presiune X, Y", "X = suma(Li x Xi) / L,  Y = suma(Li x Yi) / L"]], [5.2, 11.2])
    TABLE([["Material", "tau_f [N/mm²]"],
           ["Tabla electrotehnica", "360"],
           ["Otel moale", "300"],
           ["Tabla decapata", "320"]], [8, 5])
    P("Centrul de presiune se calculeaza din liniile taiate, fiecare cu lungimea ei: linia = mijlocul ei, arcul = "
      "centrul de greutate al arcului, cercul = centrul lui. Pe desen apare un cerc portocaliu cu cruce si "
      "eticheta cu X si Y (doar pe ecran, nu intra in DXF); bifa <b>Arata centrul de presiune pe desen</b> il ascunde. "
      "tau_f e orientativ (~0,8 Rm).")
    BOX("Exemplu: placa 100 x 50 cu o gaura Ø20 in 30;25, otel moale, s = 2 mm: L = 300 + 62,832 = 362,832 mm, "
        "F = 362,832 x 2 x 300 = 217,70 kN (~22,20 tf), Fe = 0,07 x F = 15,24 kN, forta presei 1,3 x (F + Fe) = "
        "302,82 kN (~30,88 tf); centrul de presiune X = 46,537, Y = 25 (deplasat spre gaura fata de mijlocul "
        "placii 50; 25).", "info")

    H1("Export profil DXF pentru masina")
    P("Masinile (electroeroziune cu fir, laser, frezare CNC) au nevoie doar de geometrie, fara cote si texte.")
    STEPS([f"Apasati {K('Selectare')} si dati click pe contur: se selecteaza tot conturul legat (portocaliu).",
           "Cu Ctrl+click adaugati alte contururi (ex. gaurile sau alezajul).",
           f"Apasati {K('Export profil')}. Fereastra arata cate linii/arce/cercuri se exporta, gabaritul si "
           "daca <b>conturul este inchis</b>.",
           "Alegeti R12 (recomandat, accepta orice masina) si salvati."])
    IMG_("export_profil.png", 8.5, "Fereastra de export (exemplul 3).")
    P("Fisierul contine doar LINE, ARC si CIRCLE pe stratul 0, cu coordonatele reale in mm; poliliniile sunt "
      "descompuse, curbele SPLINE/elipsele sunt aproximate cu abatere maxima 0,001 mm. Daca nu selectati nimic, "
      "se exporta toata geometria desenului (fara cote, texte, axe, tabele). Toate elementele ies la <b>Z0</b> = "
      "fata de sus a piesei, chiar daca in desenul primit aveau alta "
      "elevatie.")

    H2("Pocket - golirea unui contur cu insule")
    P("Butonul <b>Pocket</b> (grupul Masina) calculeaza traseul centrului sculei pentru golirea unei zone "
      "inchise. Contururile inchise din interior (gauri, bosaje) sunt <b>insule</b>: se gasesc singure si sunt "
      "ocolite. O gaura aflata intr-o insula este in material plin si se ignora.")
    STEPS([f"Apasati {K('Pocket')} si dati click pe conturul exterior (trebuie sa fie inchis).",
           "In fereastra: diametrul sculei, pasul lateral (in mm; alaturi apare cat la suta din diametru) si "
           "adaosul lasat pe pereti si pe insule (0 = la cota).",
           "Traseul apare pe desen (verde, punctul = pornirea). Zonele care ar ramane necuratate apar cu rosu.",
           "Bifa <b>Curatare totala</b>: daca la pasul cerut ar ramane material (pas prea mare, zone inguste, "
           "langa insule), programul cauta <b>cel mai mare pas</b> care curata tot (deci cel mai scurt traseu) "
           "si il foloseste; fereastra arata pasul folosit.",
           f"{K('Genereaza')}: traseul se adauga ca O SINGURA polilinie DESCHISA pe stratul POCKET (verde). "
           "Ctrl+Z il anuleaza."])
    P("Traseul este <b>continuu si fara intersectii</b>: porneste din zona cea mai adanca si iese spre perete, "
      "trecere cu trecere (fiecare trecere e un offset al conturului, la un pas de vecina ei). Trecerile din "
      "jurul insulelor sau din zonele laterale se parcurg ca ocoluri dus-intors: doua legaturi scurte, "
      "paralele, fiecare ocol in sens invers fata de trecerea de pe care pleaca - astfel nicio linie nu "
      "o taie pe alta. Programul verifica la final ca traseul nu se intersecteaza cu el insusi si ca doua "
      "portiuni diferite ale lui nu se apropie sub <b>0,1 mm</b> (si la strangulari, unde o insula aproape "
      "atinge peretele). Traseul are <b>o singura intrare</b> (cerc verde) si <b>o singura iesire</b> "
      "(patrat rosu); coordonatele lor apar in fereastra. "
      "Scula nu atinge niciodata peretii sau insulele (rezerva de 0,003 mm pentru aproximarea arcelor). "
      "Colturile interioare mai mici decat raza sculei nu pot fi curatate de nicio scula de acel diametru.")
    IMG_("pocket_dialog.png", 8.5, "Fereastra Pocket.")
    IMG_("pocket.png", 10, "Pocket intr-o placa in L cu trei insule (o gaura dintr-o insula este ignorata).")
    H2("Frezare trocoidala pe un profil")
    P("Butonul <b>Trocoidal</b> (grupul Masina) genereaza traseul pentru frezarea unui canal de-a lungul unui "
      "profil prin bucle (trocoida): scula descrie cercuri mici care inainteaza putin la fiecare bucla, deci "
      "taie cu o latime mica de contact - potrivit pentru otel dur si scule lungi. Profilul poate fi deschis "
      "sau inchis (linii, arce, polilinii, cerc).")
    STEPS([f"Apasati {K('Trocoidal')} si dati click pe profil (se ia tot profilul legat).",
           "In fereastra: diametrul sculei, latimea canalului (mai mare decat diametrul; raza buclei = "
           "(latime - diametru) / 2), avansul pe bucla (cat inainteaza centrul la fiecare bucla, maxim "
           "latime - diametru) si adaosul fata de profil.",
           "Pozitia canalului: la profil inchis <b>exterior</b> sau <b>interior</b>, la profil deschis "
           "<b>stanga</b> sau <b>dreapta</b> (fata de sensul profilului) - marginea canalului cade pe profil "
           "(plus adaos), deci piesa nu e atinsa; sau <b>centrat pe profil</b> (canal peste linia profilului).",
           "Sensul buclelor: trigonometric sau orar.",
           f"{K('Genereaza')}: traseul se adauga ca O SINGURA polilinie (o intrare, o iesire) pe stratul "
           "TROCOIDAL. Fereastra arata numarul de bucle, lungimea si distanta minima scula - profil."])
    IMG_("troc_dialog.png", 8.5, "Fereastra de frezare trocoidala.")
    IMG_("trocoidal.png", 9, "Canal trocoidal exterior pe un dreptunghi cu racordare.")

    BOX("Un pas de cel mult jumatate din diametru curata de obicei totul din prima. La pas mai mare, "
        "bifa Curatare totala micsoreaza pasul cat e nevoie; fara ea, zonele ramase sunt aratate cu rosu.", "tip")

    # ---------------- 10 exemple
    H1("Exemple de desenare pas cu pas")
    P("Toate exemplele au fost construite in program exact cu pasii de mai jos; rezultatele sunt verificate.")
    H2("Exemplul 1 - Placa cu racordari si gauri")
    STEPS([f"{K('Nou')}. {K('Dreptunghi')}: tastati {K('0;0')} Enter, apoi {K('@120;80')} Enter.",
           f"{K('Racordare')}: click pe coltul din dreapta-sus, tastati {K('10')} Enter. "
           "Pentru celelalte trei colturi: click pe colt + Enter (raza ramane 10).",
           f"{K('Cerc')}: {K('15;15')} Enter, {K('d10')} Enter. Repetati pentru {K('105;15')}, {K('105;65')}, "
           f"{K('15;65')}. Gaura mare: {K('60;40')} Enter, {K('d30')} Enter.",
           f"Cote: {K('Orizontala')} intre capetele de jos ale laturilor verticale (0;10 si 120;10); "
           f"{K('Verticala')} intre capetele din dreapta ale laturilor orizontale (110;0 si 110;80); "
           f"{K('Orizontala')} de la centrul gaurii 105;65 la latura dreapta (15); {K('Diametru')} pe gaura mare; "
           f"{K('Raza')} pe o racordare.",
           f"{K('In baza')}: cod PL-001, denumire \"Placa suport motor\"."])
    IMG_("ex1_placa.png", 11, "Exemplul 1 - rezultat.")
    H2("Exemplul 2 - Flansa cu 6 gauri pe cerc")
    STEPS([f"{K('Cerc')}: {K('0;0')} {K('d120')}, apoi {K('0;0')} {K('d50')}, apoi {K('45;0')} {K('d9')} "
           "(prima gaura, pe cercul de Ø90).",
           f"{K('Rotire-copiere')}: click pe gaura mica, Enter (selectia e gata). In fereastra: centrul X "
           f"{K('0')}, Y {K('0')}, repetari {K('5')}, bifati Pe cerc complet (unghiul devine 360/6 = 60°), Aplica.",
           "Cotati diametrele. A doua gaura este la X=22,5 Y=38,971143 (verificati cu Tabel gauri)."])
    IMG_("ex2_flansa.png", 8, "Exemplul 2 - flansa.")
    H2("Exemplul 2b - Gauri pe cerc cu pozitii lipsa")
    P("Uneori pe cercul de gauri unele pozitii trebuie sa lipseasca (un canal, o nervura). Fereastra de rotire "
      "arata un tabel cu toate pozitiile: numarul, unghiul si coordonatele centrului obiectului rotit. "
      "Pe desen, pozitiile apar numerotate: albastru = apare, gri = omisa.")
    STEPS([f"{K('Cerc')}: {K('0;0')} {K('d120')}, apoi gaura {K('30;0')} {K('d8')}.",
           f"{K('Rotire-copiere')}: click pe gaura, Enter.",
           f"In fereastra: centrul {K('0')} / {K('0')}, repetari {K('7')}, bifati Pe cerc complet (45°).",
           f"La Pozitii care NU apar scrieti {K('2, 5-6')} (sau click pe randurile 2, 5 si 6 din tabel), "
           "apoi Aplica. Raman 5 gauri: pozitiile 0, 1, 3, 4 si 7.",
           "Pozitia 0 este obiectul original: daca scrieti si 0, originalul dispare (se muta). "
           f"Instrumentul {K('Rotire')} face exact asta: o singura pozitie, originalul mutat."])
    IMG_("rot_dialog.png", 9, "Fereastra de rotire: centru, unghi, repetari, pozitii omise si tabelul pozitiilor.")
    IMG_("rot_previz.png", 9, "Previzualizarea pe desen: numerele pozitiilor, cele omise in gri.")
    H2("Exemplul 2b2 - Copie rotita cu mouse-ul")
    STEPS([f"{K('Cerc')}: {K('0;0')} {K('d120')}. {K('Canal')}: {K('25;0')}, {K('@20&lt;0')}, latimea {K('10')}.",
           f"{K('Copie rotita')}: click pe canal, Enter, apoi click pe punctul de rotatie, originea {K('0;0')}.",
           f"Tastati {K('60')} + Enter: prima copie, la 60° fata de canalul original.",
           "Miscati mouse-ul: urmatoarea copie il urmeaza, cu unghiul scris langa cursor. Click cand arata 118°.",
           f"{K('-45')} + Enter: copia din sensul invers. Esc = gata. Rezulta 3 copii si canalul original."])
    IMG_("copie_rotita.png", 11, "Copia provizorie (punctat) urmeaza mouse-ul; unghiul este fata de profilul "
                                 "original (portocaliu).")
    H2("Exemplul 2c - Cercuri tangente la linii")
    P("Liniile pot fi linii simple sau laturi ale unei polilinii. Programul le considera prelungite la "
      "infinit, deci cercul poate atinge si prelungirea unei laturi.")
    STEPS([f"{K('Polilinie')}: {K('0;0')} {K('120;0')} {K('0;80')} {K('C')} (triunghi dreptunghic).",
           f"Sageata ▾ de langa {K('Cerc')} → Tangent la 2 linii + raza. Click pe latura de jos langa colt "
           "(20;0), apoi pe latura din stanga (0;15).",
           f"In fereastra tastati {K('10')} + Enter. Rezulta cercul R10 cu centrul in 10;10.",
           f"Sageata ▾ → Tangent la 3 linii. Click pe cele trei laturi (la mijlocul lor). Rezulta cercul inscris "
           "R = 27,888974 cu centrul in 27,888974;27,888974.",
           f"Din nou Tangent la 2 linii: click pe latura de jos langa coltul din dreapta (100;0), apoi pe ipotenuza "
           f"aproape de acelasi colt, raza {K('8')}. Centrul iese la X=93,577795 Y=8."])
    IMG_("tc_dialog.png", 7, "Fereastra pentru raza; cercul si punctele de tangenta se vad pe desen.")
    IMG_("tc_previz.png", 9, "Previzualizare: liniile alese (portocaliu) si cercul (punctat).")
    IMG_("ex2c_tangente.png", 8, "Exemplul 2c - rezultat.")
    BOX("Daca cele doua linii sunt paralele, raza nu se poate alege: trebuie sa fie jumatate din distanta "
        "dintre ele. Programul afiseaza valoarea corecta.", "info")
    H2("Exemplul 2d - Offset pe contur (+ exterior, - interior)")
    P("Offsetul se face pe tot conturul legat de elementul atins. Semnul distantei alege partea: "
      "+ = spre exterior, - = spre interior. La un contur deschis, exteriorul este cel al formei care "
      "s-ar obtine unind capetele (la un L: partea dinafara colturilor). La o singura linie dreapta, "
      "+ inseamna in sus (linie orizontala) sau la dreapta (linie verticala). La profilele deschise, un click putin "
      "intr-o parte a liniei pune copia pe partea aceea. O racordare mai mica decat "
      "distanta (ex. R0,02 la offset -0,15) dispare: laturile vecine se intalnesc, coltul devine ascutit.")
    STEPS([f"{K('Dreptunghi')}: {K('0;0')} {K('100;60')}; racordati cele 4 colturi cu {K('10')}.",
           f"{K('Offset')}: tastati {K('5')} Enter si dati click pe contur. Rezulta conturul exterior "
           "-5;-5 ... 105;65, cu racordari R15.",
           f"Tastati {K('-5')} Enter si click pe conturul initial: conturul interior 5;5 ... 95;55, cu "
           "racordari R5.",
           f"Cu {K('-12')} racordarile R10 dispar (sunt mai mici decat distanta): rezulta 12;12 ... 88;48 cu "
           "colturi ascutite.",
           f"Simetric: tastati {K('s2')} Enter si click pe conturul de +5. Apar doua copii, la 2 mm de o parte "
           "si de alta: -7;-7 ... 107;67 si -3;-3 ... 103;63."])
    IMG_("ex2d_offset.png", 8, "Exemplul 2d - conturul initial, offseturile +5 si -5 si offsetul simetric "
                               "s2 pe conturul de +5.")
    H2("Exemplul 2e - Prelungire")
    STEPS([f"{K('Linie')}: {K('0;0')} {K('50;0')}; alta linie {K('100;-20')} {K('100;40')} (limita).",
           f"{K('Prelungire')}: un click pe prima linie langa capatul din dreapta (45;0). Linia continua pana "
           "la primul element din drum, linia verticala: ajunge la 100;0.",
           f"{K('Linie')}: {K('0;60')} {K('40;60')} si {K('70;90')} {K('70;130')} (nu se ating).",
           f"{K('Intersectie')}: click pe linia de sus langa capatul din dreapta, apoi pe linia verticala langa "
           "capatul de jos. Ambele se prelungesc pana in coltul 70;60."])
    IMG_("ex2e_prelungire.png", 7, "Exemplul 2e - dupa prelungiri.")
    H2("Exemplul 2f - Canale alungite")
    STEPS([f"{K('Canal')} (varianta dreapta din sageata ▾): {K('0;0')}, {K('@50&lt;0')}, latimea {K('10')}. "
           "Rezulta canalul cu conturul -5;-5 ... 55;5 (lungime totala 60).",
           f"Sageata ▾ → Canal alungit pe cerc: centrul {K('100;0')}, inceputul axei {K('@40&lt;30')}, "
           f"sfarsitul {K('&lt;150')}, latimea {K('8')}. Canalul merge de la 30° la 150°, intre razele 36 si 44.",
           f"{K('Coordonate')} → tabul Canal pe cerc: Xc {K('60')}, Yc {K('0')}, raza axei {K('50')}, "
           f"unghiuri {K('225')} si {K('315')}, latimea {K('10')}, Deseneaza."])
    IMG_("ex2f_canale.png", 8, "Exemplul 2f - canal drept, canal pe cerc si canalul din fereastra Coordonate.")
    H2("Exemplul 2i - Bisectoare")
    STEPS([f"{K('Linie')}: {K('0;0')} {K('100;0')}, apoi {K('0;0')} {K('@80&lt;60')}.",
           f"{K('Bisectoare')}: click pe linia orizontala (50;0), apoi pe cea inclinata (20;34,64). Tastati "
           f"{K('50')} + Enter: bisectoarea merge la 30° pana in 43,301270;25.",
           f"{K('Linie')}: {K('0;0')} {K('-50;0')}. {K('Bisectoare')}: click pe ea (-15;0) si pe linia de 60°, "
           "Enter gol: bisectoarea unghiului de 120° iese la 120°.",
           f"Paralele: {K('Linie')} {K('0;60')} {K('100;60')} si {K('20;80')} {K('120;80')}. {K('Bisectoare')} "
           "pe amandoua: linia de mijloc la Y = 70, de la X = 20 la X = 100 (portiunea comuna)."])
    IMG_("ex2i_bisectoare.png", 7, "Exemplul 2i - bisectoarele si linia de mijloc.")
    H2("Exemplul 2h - Unirea segmentelor")
    P("Exemplul imita un desen importat: o latura dublata partial si un colt care nu se inchide.")
    STEPS([f"{K('Linie')}: 0;0-80;0 si inca o data 40;0-80;0 (suprapusa), 80;0-80;50, 80;50-0,3;50 si "
           "0;49,8-0;0 (coltul din stanga-sus are un gol de 0,36 mm). Separat: 120;0-160;0 si 160,05;0-160;40.",
           f"{K('Uneste')}: trageti o fereastra de la -10;-10 la 90;60 (de la stanga la dreapta): se selecteaza "
           "doar cele 5 linii ale dreptunghiului.",
           "Fereastra Uneste: 1 suprapunere eliminata, dar conturul ramane deschis; cel mai mic gol ramas "
           "este 0,3606 mm.",
           f"Scrieti toleranta {K('0,5')}: golul se inchide, conturul devine verde. Aplica: o polilinie "
           "inchisa cu colturile exacte 0;0, 80;0, 80;50, 0;50.",
           "Trageti o fereastra de la dreapta la stanga peste coltul celor doua linii separate: le prinde si pe "
           f"cele doar atinse. Toleranta {K('0,1')}, Aplica: o polilinie deschisa."])
    IMG_("uneste.png", 9, "Fereastra Uneste cu toleranta 0,5.")
    IMG_("ex2h_previz.png", 11, "Previzualizarea pe desen inainte de Aplica: verde = contur inchis, cerc albastru = "
                                "golul inchis; lantul separat din dreapta (negru) nu e inca selectat.")
    H2("Exemplul 2g - Oglindire fata de o linie si translatie")
    STEPS([f"{K('Canal')}: {K('10;10')}, {K('@30&lt;0')}, latimea {K('10')}. {K('Linie')}: {K('60;-10')} "
           f"{K('60;60')} (axa).",
           f"{K('Oglindire')}: click pe canal, Enter, apoi click pe linia verticala (oriunde pe ea, nu pe capete). "
           "Raspundeti Da (pastrez originalul): copia apare intre X=75 si X=115.",
           f"{K('Translatie')}: click pe canalul initial, Enter. In fereastra: dX {K('0')}, dY {K('25')}, "
           f"copii {K('3')}, Aplica. Rezulta 3 canale noi, la 25, 50 si 75 mm deasupra."])
    IMG_("translatie.png", 6, "Fereastra Translatie; copiile se vad punctat pe desen.")
    IMG_("ex2g_oglindire.png", 6, "Exemplul 2g - rezultat.")
    H2("Exemplul 2j - Coincidenta (pozitionarea piesei)")
    STEPS([f"Placa: {K('Dreptunghi')} {K('20;10')} {K('@80;40')}, gaura {K('Cerc')} {K('60;30')} {K('8')}. "
           f"Piesa fixa: {K('Dreptunghi')} {K('150;0')} {K('@40;30')}; cerc {K('170;80')} {K('5')}. Cotati gaura "
           f"fata de latura din stanga ({K('Orizontala')} 20;50 → 60;30): cota 40.",
           f"{K('Coincidenta')}: click pe coltul 20;10, apoi pe coltul 150;30 al piesei fixe. Placa se muta cu "
           "dX = 130, dY = 20; gaura ajunge in 190;50, cota 40 vine cu ea. Ctrl+Z.",
           f"{K('Coincidenta')}: click pe gaura (pe cerc, nu in centru), apoi pe cercul R5: centrul gaurii ajunge "
           "in 170;80, placa intre X 130...210 si Y 60...100.",
           f"{K('Linie')} {K('0;-40')} {K('@80&lt;30')}. {K('Coincidenta')}: click pe latura de jos a placii, apoi "
           "pe linia inclinata: placa se roteste cu 30° si latura ei de jos ajunge pe dreapta liniei (aici pe "
           "prelungirea ei - piesa se muta doar perpendicular, nu de-a lungul liniei)."])
    IMG_("ex2j_coincidenta.png", 8, "Exemplul 2j - placa (cu gaura si cota) asezata pe linia inclinata.")
    P(f"Daca vreti doar ca latura sa fie paralela cu linia (fara mutare), folositi {K('Paralel')}: click pe latura "
      "placii, apoi pe linie; placa se roteste pe loc, in jurul mijlocului laturii.")
    H2("Exemplul 2k - Copiere prin coincidenta (mai multe copii)")
    STEPS([f"{K('Nou')}. Placa {K('Dreptunghi')} {K('0;0')} {K('@100;60')}, gaura {K('Cerc')} {K('30;30')} {K('5')}.",
           f"Sageata {K('▾')} de langa {K('Coincidenta')} → {K('Copiere')}. Click pe coltul 0;0 al placii.",
           f"Tastati {K('150;0')} Enter: prima copie, cu gaura in 180;30. Placa initiala ramane pe loc si ramane "
           "aleasa.",
           f"Tastati {K('@150;0*3')} Enter: inca 3 copii la pas de 150 (gaurile in 330, 480, 630). "
           f"{K('@0;-100')} Enter = o copie sub ultima. Click-urile pe puncte din desen pun si ele copii.",
           f"{K('Esc')} = gata. Ctrl+Z anuleaza ultima copie (sau tot grupul *3)."])
    H2("Exemplul 2k2 - Copiere cu fereastra (punct de baza -> punct tinta)")
    STEPS([f"{K('Nou')}. Placa {K('Dreptunghi')} {K('0;0')} {K('@100;60')}, gaura {K('Cerc')} {K('30;30')} {K('5')}.",
           f"Sageata {K('▾')} de langa {K('Coincidenta')} → {K('Copiere cu fereastra')}. Trageti cu mouse-ul apasat "
           "o fereastra de la stanga-jos la dreapta-sus in jurul placii: placa si gaura se evidentiaza.",
           "Click pe coltul 0;0 al placii (agatare End) = punctul de baza.",
           "Click pe 120;0 (sau tastati 120;0 Enter) = punctul tinta: copia are coltul in 120;0, gaura in 150;30.",
           f"Tastati {K('@120;0*2')} Enter: inca 2 copii la pas de 120 (gaurile in 270;30 si 390;30). "
           f"{K('Esc')} = gata, Ctrl+Z anuleaza ultima copie."])
    H2("Exemplul 2l - Copiere in grila (cu tabel)")
    STEPS([f"{K('Nou')}. Placa {K('Dreptunghi')} {K('0;0')} {K('@100;60')}, gaura {K('Cerc')} {K('30;30')} {K('5')}.",
           f"Sageata {K('▾')} de langa {K('Coincidenta')} → {K('Copiere grila')}. Click in interiorul placii, in "
           "70;45 (nu pe gaura): fereastra se deschide cu punctul de baza 70;45.",
           f"Coloane {K('3')}, randuri {K('2')}, caseta „Pasul = distanta INTRE piese” bifata, distanta X "
           f"{K('10')}, Y {K('20')}: pasul devine 110 / 80. Tabelul arata 6 pozitii; pozitia 5 are baza in 290;125.",
           f"Click pe randul 4 din tabel: devine NU (gri). {K('Aplica')}: 5 placi, gaurile in 30;30, 140;30, "
           "250;30, 30;110 si 250;110. Ctrl+Z anuleaza toata grila."])
    IMG_("grila_dialog.png", 9, "Fereastra Copiere in grila: baza, coloane, randuri, pas, unghi si tabelul pozitiilor.")
    BOX("Canalul este o polilinie inchisa obisnuita: se poate cota, racorda, decala (offset), folosi la Pocket "
        "sau la frezarea trocoidala.", "info")
    H2("Exemplul 3 - Parghie: tangente, trim si export pentru masina")
    STEPS([f"{K('Cerc')}: {K('0;0')} {K('d40')}, {K('0;0')} {K('d20')}, {K('100;0')} {K('d24')}, "
           f"{K('100;0')} {K('d12')}.",
           f"{K('Tangenta')}: click sus pe cercul mare, apoi sus pe cercul mic (tangenta de sus). "
           "Repetati jos. Fiecare tangenta are 99,679486 mm.",
           f"{K('Trim')}: click pe partea dinspre interior a cercului mare (la dreapta, intre tangente), apoi "
           "pe partea dinspre interior a cercului mic. Raman doua arce si conturul e inchis.",
           f"Cote: {K('Aliniata')} intre centre (100), raze R20 si R12, diametre Ø20 si Ø12.",
           f"{K('Selectare')}: click pe o tangenta (tot conturul), Ctrl+click pe cele doua gauri, "
           f"{K('Export profil')}, R12, Salveaza. Rezulta 2 linii + 2 arce + 2 cercuri, fara cote.",
           "Constrangeri de tangenta: dublu-click pe cota 100 dintre centre, Valoare noua 120, Aplica. Apoi "
           "dublu-click pe R20, Valoare noua 25, Aplica. Tangentele raman tangente, conturul ramane inchis, "
           "gaurile raman concentrice."])
    IMG_("ex3_parghie.png", 12, "Exemplul 3 - parghie.")
    IMG_("ex3_modificat.png", 12, "Exemplul 3 dupa distanta 120 si R25: tangentele au fost refacute automat.")
    H2("Exemplul 4 - Modificare prin cote, cu cota impusa")
    STEPS(["Porniti de la placa din exemplul 1.",
           "Dublu-click pe cota 15 (gaura - margine), bifati <b>Cota impusa</b>, Inchide.",
           "Dublu-click pe cota 120, Valoare noua 150, Se muta: capatul 2, Aplica.",
           "Rezultat: placa are 150, gaurile din dreapta s-au mutat la X=135 (cota 15 a ramas 15), "
           "racordarile R10 sunt intacte, conturul e inchis.",
           "Dublu-click pe cota R10, Valoare noua 20, Aplica: racordarea se reface tangent."])
    IMG_("ex4_impusa.png", 11, "Dupa latimea 150: cota 15 impusa (eticheta rosie) a ramas exacta.")
    IMG_("ex4_dupa.png", 11, "Dupa R10 -> R20 in coltul din dreapta-jos.")
    H2("Exemplul 5 - Cota unghiulara si modificarea unghiului")
    STEPS([f"{K('Polilinie')}: {K('0;0')}, {K('@100;0')}, {K('70;50')}, {K('0;50')}, {K('C')} (trapez).",
           f"{K('Unghiulara')}: click pe latura de jos, pe latura oblica, apoi in interiorul piesei langa coltul "
           "din dreapta-jos. Cota: 59,0362°.",
           "Dublu-click pe cota unghiulara, Valoare noua 60, Se muta: latura 1 (latura oblica, rosie), Aplica. "
           "Coltul de sus ajunge la X=71,132487; latimea de jos ramane 100."])
    t = Table([[Image(os.path.join(IMG, "ex5_inainte.png"), 7.2 * cm, 7.2 * cm * 60 / 110),
                Image(os.path.join(IMG, "ex5_dupa.png"), 7.2 * cm, 7.2 * cm * 60 / 110)]],
              colWidths=[8.2 * cm, 8.2 * cm]) if os.path.exists(os.path.join(IMG, "ex5_dupa.png")) else Spacer(1, 1)
    story.append(t)
    story.append(Paragraph("Stanga: 59,0362°. Dreapta: dupa modificarea la 60°.", S["cap"]))

    # ---------------- 11 exercitii
    H1("Exercitii")
    P("Rezolvati exercitiile in program, apoi verificati cu valorile de control (cap. 12). "
      "Verificarea se face cu Tabel gauri, cu o cota sau privind coordonatele in bara de stare.")
    ex = [
        ("Exercitiul 1 - Tesituri", "Dreptunghi 80 x 50 din 0;0. Tesiti toate colturile 5 x 5. "
         "Control: lungimea ramasa a laturii de jos."),
        ("Exercitiul 2 - Placa cu 4 gauri", "Dreptunghi 100 x 60 din 0;0, racordari R8 la colturi, 4 gauri Ø8 la "
         "10 mm de margini. Faceti Tabel gauri cu originea in coltul stanga-jos si exportati in Excel. "
         "Control: coordonatele CNC ale celor 4 gauri."),
        ("Exercitiul 3 - Flansa cu 8 gauri", "Flansa Ø150 cu alezaj Ø60 si 8 gauri Ø11 pe cercul de Ø120 "
         "(prima gaura pe axa X). Folositi Rotire-copiere (unghi 360/8, 7 repetari). "
         "Control: coordonatele gaurii a doua."),
        ("Exercitiul 4 - Parghie", "Cercuri R25 in 0;0 si R15 in 120;0, tangente exterioare sus si jos, Trim "
         "pe partile interioare. Control: lungimea unei tangente."),
        ("Exercitiul 5 - Canal (gaura alungita)", "Doua cercuri Ø12 in 0;0 si 40;0, tangente sus si jos, Trim "
         "pe semicercurile interioare. Cotati raza unui capat (R6) si modificati-o la 8. "
         "Control: latimea canalului si distanta dintre centre."),
        ("Exercitiul 6 - Unghi", "Trapezul din exemplul 5. Modificati unghiul din dreapta-jos la 45°, rotind "
         "latura oblica. Control: coordonata X a coltului de sus."),
        ("Exercitiul 7 - Cote impuse", "Placa din exemplul 1. Impuneti cota 15 si si o cota noua de la marginea "
         "stanga la centrul gaurii din stanga (15). Modificati latimea 120 la 100. Control: pozitia X a gaurii "
         "mari Ø30 si a gaurilor din dreapta."),
        ("Exercitiul 8 - Roata dintata", "Generati o roata m = 2,5 si z = 24, fara deplasare. "
         "Control: diametrele de divizare, de cap si de picior."),
        ("Exercitiul 9 - Cercuri tangente", "Triunghi dreptunghic cu catetele 90 (pe X) si 60 (pe Y), din 0;0. "
         "Desenati cercul inscris (Cerc 3T) si un cerc R5 tangent la cateta de jos si la ipotenuza (Cerc 2T+R). "
         "Control: raza cercului inscris si centrul cercului R5."),
        ("Exercitiul 10 - Offset pe un contur in L", "Polilinie inchisa: 0;0  100;0  100;30  40;30  40;80  "
         "0;80  C. Faceti offset +5 si -5. Control: coltul interior al fiecarui offset."),
        ("Exercitiul 11 - Prelungire", "Linia 0;0 - 30;0 si cercul cu centrul 80;0 si R20. Prelungiti linia "
         "pana la cerc. Apoi linia 0;50 - 20;50 si linia 50;70 - 50;100: prelungiti-le la intersectie. "
         "Control: noul capat al primei linii si coltul."),
        ("Exercitiul 12 - Pocket cu insula", "Dreptunghi 100 x 60 din 0;0 si un cerc Ø20 cu centrul in 50;30. "
         "Faceti Pocket cu scula Ø10, pas 5, adaos 0. Apoi incercati pas 9 fara bifa Curatare totala si cu ea. "
         "Control: mesajul despre material si distanta traseului fata de pereti."),
        ("Exercitiul 13 - Frezare trocoidala", "Dreptunghi 80 x 50 din 0;0. Frezare trocoidala exterioara cu scula "
         "Ø10, latime canal 16, avans 1,5 mm pe bucla, adaos 0,2. Control: numarul de bucle si distanta minima "
         "scula - profil."),
        ("Exercitiul 14 - Canal pe cerc", "Din fereastra Coordonate desenati un canal pe cerc cu centrul in 60;0, "
         "raza axei 50, de la 225° la 315°, latime 10. Cotati raza exterioara si raza interioara. Control: "
         "razele si lungimea axei."),
        ("Exercitiul 15 - Coincidenta", "Desenati o placa 0;0 @60;30 cu o gaura Ø10 in 15;15 si, separat, un cerc "
         "R3 in 100;100. Cu Coincidenta aduceti centrul gaurii in centrul cercului, apoi asezati latura de sus a "
         "placii pe axa X (bifati Axe)."),
        ("Exercitiul 17 - Poligon regulat", "Desenati un hexagon pentru o cheie de 24 (cerc interior Ø24) in 0;0 si "
         "un octogon inscris in cercul Ø100 in 150;0. Cititi din fereastra latura si aria fiecaruia."),
        ("Exercitiul 18 - Gauri filetate", "Desenati o placa 0;0 @100;60 cu doua gauri Ø6,8 in 20;30 si 80;30. "
         "Selectati-le si transformati-le in gauri filetate. Ce filet propune programul? Ce gaura de trecere "
         "(mijlocie) trebuie in piesa care se prinde cu acesti suruburi?"),
        ("Exercitiul 19 - Media tolerantelor", "Placa 0;0 @80;40 cu o gaura Ø20 in 40;20. Puneti pe cota Ø20 "
         "toleranta H7 si pe cota 80 toleranta h9. Faceti copia la media tolerantelor si cititi cotele."),
        ("Exercitiul 20 - Profil din constructie", "Desenati un dreptunghi 0;0 @120;80 si un cerc R20 in 60;40. "
         "Faceti-le elemente de constructie. Cu Profil faceti placa cu gaura. Cat este aria placii?"),
        ("Exercitiul 21 - Paralel", "Desenati o placa 0;0 @80;40 si rotiti-o cu 35° in jurul originii. Desenati "
         "linia 0;-50 @100<10. Cu Paralel faceti latura lunga de jos a placii paralela cu linia. Cu cat s-a rotit "
         "placa si unde este acum mijlocul laturii?"),
        ("Exercitiul 16 - Alezaj + pana", "Desenati o placa 0;0 @150;100 cu un cerc Ø55 in 75;50. Selectati cercul "
         "si transformati-l cu Alezaj+pana in alezaj cu canal spre dreapta (0°). Cititi din tabel ce pana se "
         "foloseste si ce cote de executie rezulta."),
    ]
    for title, text in ex:
        story.append(KeepTogether([Paragraph(title, S["h2"]), Paragraph(text, S["p"])]))

    H1("Valori de control pentru exercitii")
    TABLE([["Ex.", "Valori de control"],
           ["1", "Latura de jos ramasa: 80 - 2 x 5 = 70 mm; tesitura are 7,071068 mm (5 x radical 2)."],
           ["2", "X10.000 Y10.000;  X90.000 Y10.000;  X90.000 Y50.000;  X10.000 Y50.000."],
           ["3", "Prima gaura X=60 Y=0; a doua X=42,426407 Y=42,426407 (60 x cos 45°)."],
           ["4", "Tangenta = radical(120² - 10²) = 119,582607 mm."],
           ["5", "Dupa R6 -> R8: latimea canalului 16 mm; distanta dintre centre ramane 40."],
           ["6", "La 45° coltul de sus este la X = 100 - 50 / tan 45° = 50."],
           ["7", "Cele doua cote 15 raman 15: gaurile din stanga raman la X=15, cele din dreapta ajung la X=85, "
                 "gaura mare Ø30 ramane la X=60. Bara de stare arata ca intinderea s-a facut la X=105 "
                 "(intre gaura mare si gaurile din dreapta)."],
           ["8", "d = m·z = 60; da = d + 2m = 65; df = d - 2,5m = 53,75 mm."],
           ["9", "Ipotenuza = radical(90² + 60²) = 108,166538; R inscris = (90 + 60 - 108,166538) / 2 = "
                 "20,916731, centrul in 20,916731;20,916731. Cercul R5: centrul X=73,486122 Y=5."],
           ["10", "Offset +5: coltul interior in 45;35 (conturul merge de la -5;-5 la 105;85). Offset -5: coltul "
                  "interior in 35;25."],
           ["11", "Prima linie ajunge la 60;0 (80 - 20). Coltul este in 50;50."],
           ["12", "Pas 5: material curatat total, o singura polilinie. Pas 9 fara bifa: raman zone (rosu); cu bifa: "
                  "curatat total, pasul folosit mai mic decat 9. Traseul ramane la cel putin 5 mm (raza sculei) de "
                  "pereti si de cerc si nu se intersecteaza."],
           ["13", "Linia de mijloc a canalului: dreptunghiul deplasat cu 8,2 mm (colturi rotunde R8,2), lungime "
                  "260 + 2·π·8,2 = 311,52 mm -> 208 bucle; distanta minima scula - profil 0,2 mm (+0,003 rezerva)."],
           ["15", "Dupa prima mutare placa este intre X 85...145 si Y 85...115. Dupa a doua: latura de sus pe "
                  "Y = 0, placa intre Y -30 si 0, X neschimbat (85...145); gaura in 100;-15."],
           ["17", "Hexagon cheia 24: intre colturi 27,712813, latura 13,856406, aria 498,830633. Octogon pe Ø100: "
                  "latura 38,268343, cheia (intre fete) 92,387953, aria 7071,067812."],
           ["18", "Ø6,8 = burghiul pentru M8 (pas 1,25): se propune M8. Gaura de trecere mijlocie ISO 273: Ø9."],
           ["19", "Ø20 H7 = +0,021 / 0 → media Ø20,0105 (±0,0105); 80 h9 = 0 / -0,074 → media 79,963 (±0,037). "
                  "Gaura ramane in centrul ei, latura din dreapta a placii ajunge la X = 79,963."],
           ["20", "Placa 120 x 80 = 9600 mm²; gaura R20 = π·20² = 1256,637 mm²; aria placii = 8343,363 mm²."],
           ["21", "Rotire -25° (de la 35° la 10°). Mijlocul laturii ramane pe loc: X = 40·cos35° = 32,766082, "
                  "Y = 40·sin35° = 22,943057; latura de jos are acum unghiul 10°."],
           ["16", "Ø55 este in intervalul 50...58: pana 16 x 10, t1 = 6, t2 = 4,3. Cote: b = 16, "
                  "d + t2 = 59,3; fundul canalului in X = 75 + 27,5 + 4,3 = 106,8."],
           ["14", "Raza exterioara 50 + 5 = R55, raza interioara 50 - 5 = R45; lungimea axei = 50 · π / 2 = "
                  "78,539816 mm (90°); capetele sunt semicercuri R5 cu centrele in 24,644661;-35,355339 si "
                  "95,355339;-35,355339."]],
          [1.2, 15.2])

    # ---------------- 13 probleme
    H1("Intrebari frecvente")
    TABLE([["Problema", "Rezolvare"],
           ["Nu vad desenul deschis.", "Apasati Incadreaza. Daca fisierul nu are unitati, se considera mm."],
           ["Racordarea spune ca nu e colt.", "In acel punct elementele sunt deja tangente sau in prelungire."],
           ["Raza nu incape.", "Mesajul arata raza maxima; scurtati intai elementele vecine."],
           ["Offset-ul e refuzat.", "Distanta e prea mare spre interior: o latura ar disparea, toate "
                                    "arcele ar disparea sau arcul de la capatul unui contur deschis ar "
                                    "disparea. Racordarile mici din interiorul conturului dispar singure "
                                    "(colt ascutit). Alegeti o distanta mai mica."],
           ["Modificarea cotei e refuzata.", "O cota impusa ar fi schimbata - mesajul spune care. Debifati-o sau "
                                             "alegeti alt capat."],
           ["Unghiul nu se poate modifica.", "Coltul este racordat: faceti-l intai ascutit (Racordare R0)."],
           ["Masina nu citeste fisierul.", "Folositi Export profil cu R12."]], [5.2, 11.2])



# ==================================================================== document
class Doc(BaseDocTemplate):
    def __init__(self, fn):
        super().__init__(fn, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm, topMargin=2 * cm,
                         bottomMargin=1.8 * cm, title="DXF Manager - Manual de utilizare",
                         author="DXF Manager", subject="Manual")
        fr = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="f")
        self.addPageTemplates([PageTemplate("p", [fr], onPage=self.deco)])

    def deco(self, c, doc):
        if doc.page == 1:
            return
        c.saveState()
        c.setFont("Arial", 8)
        c.setFillColor(colors.HexColor("#666666"))
        c.drawString(2.2 * cm, A4[1] - 1.2 * cm, "DXF Manager - Manual de utilizare")
        c.drawRightString(A4[0] - 2.2 * cm, A4[1] - 1.2 * cm, f"versiunea {VERSIUNE} - {DATA}")
        c.setStrokeColor(colors.HexColor("#c8d0da"))
        c.line(2.2 * cm, A4[1] - 1.35 * cm, A4[0] - 2.2 * cm, A4[1] - 1.35 * cm)
        c.drawCentredString(A4[0] / 2, 1 * cm, str(doc.page))
        c.restoreState()

    def afterFlowable(self, f):
        lvl = getattr(f, "toc_level", None)
        if lvl is not None:
            self.notify("TOCEntry", (lvl, f.getPlainText(), self.page))


LOG_NAME = "Istoric_modificari.txt"


def write_log():
    """Istoricul modificarilor, separat de manual (fisier text, cele mai noi sus)."""
    import textwrap
    lines = ["DXF Manager - istoricul modificarilor", "=" * 38,
             f"Versiunea curenta: {VERSIUNE} ({DATA}). Cele mai noi modificari sunt primele.", ""]
    for ver, dt, txt in ISTORIC:
        lines.append(f"v{ver}  -  {dt}")
        lines += textwrap.wrap(txt, 100, initial_indent="    ", subsequent_indent="    ")
        lines.append("")
    path = os.path.join(HERE, LOG_NAME)
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(lines))
    print("Istoric:", path)
    dst = os.path.join(os.path.dirname(DESKTOP_COPY), LOG_NAME)
    if os.path.isdir(os.path.dirname(dst)):
        shutil.copy(path, dst)
        print("Copiat:", dst)


def main():
    write_log()
    if "--istoric" in sys.argv:
        return
    if "--imagini" in sys.argv:
        r = subprocess.run([sys.executable, os.path.join(HERE, "imagini.py")])
        if r.returncode:
            print("ATENTIE: unele verificari ale exemplelor au esuat - vezi mesajele de mai sus")
    continut()
    Doc(OUT).multiBuild(story)
    print("Manual:", OUT)
    if os.path.isdir(os.path.dirname(DESKTOP_COPY)):
        shutil.copy(OUT, DESKTOP_COPY)
        print("Copiat:", DESKTOP_COPY)


if __name__ == "__main__":
    main()
