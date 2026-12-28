# modelare3d - note pentru dezvoltare

Program de modelare 3D special pentru partea TEHNOLOGICA, cerut de utilizator pe 26.12.2026. Se lucreaza in multe
sesiuni, pe doua calculatoare (acasa si la fabrica).

## La fiecare sesiune
1. `git pull` la inceput. Se citesc acest fisier si `JURNAL.md` (cerintele utilizatorului, deciziile, unde s-a ramas).
2. Dupa fiecare schimbare terminata si verificata: nota in `JURNAL.md`, commit si `git push`, fara sa mai intrebi
   (sincronizarea cu fabrica este ceruta de utilizator).
3. Verificarea (obligatoriu `TOTAL OK` la toate cele douazeci si patru; cate 7 deodata, cu rapoarte diferite, ~2 min):
   `python modelare3d.py --autotest r1.txt --calcul`, la fel `--fereastra`, `--goluri`, `--fereastra2`, `--puncte`, `--fereastra3`,
   `--gauri`, `--fereastra4`, `--figuri`, `--fereastra5`, `--multe`, `--fereastra6`,
   `--rotire`, `--fereastra7`, `--desen`, `--fereastra8`, `--text`, `--fereastra9`, `--ansamblu`, `--fereastra10`, `--deplasare`, `--fereastra11`,
   `--fereastra12`, `--legatura` (ferestrele sunt in afara ecranului; `--capturi` scrie imaginile in `capturi/` langa raport - de privit la orice schimbare de aspect).
4. Versiunea: `VERSIUNE` / `DATA_VERSIUNE` in `m3d/__init__.py`.

Sincronizarea: `.githooks/post-commit` face push dupa fiecare commit (la nevoie intai pull --rebase). Intr-o clona noua se
activeaza cu `git config core.hooksPath .githooks`. Dupa commit trebuie sa apara "git push: OK" sau "git pull + push: OK".

Git: ramura `modelare3d` din repo-ul PUBLIC VasileSp/demo-vasile. Nu se pun desene, piese sau date ale firmei
(`.gitignore` lasa numai `exemple/`). Celelalte ramuri sunt alte programe: nu se ating.

## Reguli cerute de utilizator
- Programul incepe cu importul unuia sau mai multor DXF. Importul este in planul XY daca nu e specificat alt plan.
- Primul buton dupa Import este Extrude: se alege profilul si se extrudeaza NUMAI acel profil. Desenele din interiorul
  sau din afara lui nu se scad si nu se extrudeaza: raman forme 2D in XY, la Z0, ca la import.
- Daca exista deja corpuri, Extrude cere baza (suprafata sau plan) si intreaba daca noul corp se uneste cu cele atinse.
- Culoarea se alege pe corp.
- Gol: forma din desen sau din muchia altui gol, drept sau conic. Programul INTREABA ce fel de gol este: la ORICE forma
  gaura de stanta (portiune dreapta, apoi aceeasi forma golita pe unghi); la cercuri si stift (cilindru de sus pana
  jos) sau surub (tabel de filete metrice normale M3 - M22), in trei variante: pentru tarod (diametrul burghiului), de
  trecere, de trecere cu lamaj pentru cap imbus. La "Alt gol", lista Peretii are la cercuri si tot meniul Gauri (`gauri.MENIU`);
  acolo surubul NU se propune dupa diametrul cercului. La alte forme gaurile nu apar.
- La Extrude si la Gol se pot alege mai multe forme odata.
- Programul trebuie sa raspunda fara intarziere: la functiile noi se masoara si pe o piesa cu multe gauri (~40).
- Butoane pentru stergerea formelor 2D; meniu de copiere pentru forme 2D si 3D.
- Punctele importante (centre, mijlocuri) se pun in evidenta. Butonul Axe: axe printr-un punct, paralele cu X si Y.
  Copierea se face si fata de axe, in oglinda sau simetric fara oglindire, si circular in jurul unui punct ales.
- Golul copiat taie orice corp solid pe care il intalneste. Meniul Gauri: gauri puse direct pe un corp, la coordonate
  sau in puncte, fara desen.
- Meniul Ansamblu: corpurile se monteaza dupa reguli (centre de cerc, muchii...); piesa pleaca din locul ei din plansa.
- Taburi: Planuri (paralele sau inclinate fata de cele standard, sau pe o suprafata), Figuri 2D (cerc, dreptunghi, linie, trim; in XY sau in planul
  ales), Masura (orizontala, verticala, aliniata, unghiulara).
- Desenare complexa: porneste DXF Manager cu proiectia corpurilor pe plan; desenul de acolo vine in planul din 3D.
- Revolve: profilul importat sau desenat se roteste in jurul unei axe alese oricum in planul lui.
- Desen tehnic: un buton face singur desenul tehnic din piesa 3D. In fereastra lui: tab de cote, semnul de origine, tabel de gauri,
  detaliu (ce este intr-un cerc tras oriunde) si traseu de sectionare ales de el, sectiuni partiale, caseta de text.
- Text pe piesa: gravat sau in relief, scris intr-o caseta de text.
- Ansamblu din mai multe piese .m3d, cu potriviri ca la celelalte CAD-uri (fereastra separata).
- Butoanele in partea de sus a ecranului; in stanga, arborele cu operatiile.
- Interfata si documentele fara diacritice (ca in celelalte programe); numerele cu virgula.
- Doua incercari 3D mai vechi in DXF Manager nu i-au placut: functiile noi se fac dupa cerintele lui, pe rand,
  nu din proprie initiativa.

## Structura
- `modelare3d.py` - pornire, erorile neprevazute in `erori.log`.
- `m3d/dxf.py` - DXF -> elemente exacte in mm (L, A, C, S). $INSUNITS lipsa = mm. Straturile AXE, COTE, CONSTRUCTIE...
  si liniile CENTER / HIDDEN se vad, dar nu intra in profile (`aux`). Textele, cotele, hasurile nu se importa.
- `m3d/profile.py` - capete unite la 0,01 mm, dubluri eliminate, regiunile grafului plan -> `Profil` (independent,
  fara goluri). Un profil este identificat prin indicii elementelor (`cheie`), deci NU schimba ordinea elementelor
  la citire. Liniile care se taie fara capat comun nu se despart.
- `m3d/solid.py` - OpenCASCADE prin OCP 8 (`OCP.collections` in loc de TColgp): `Plan`, extrudare, triangulare, STEP.
  Integrarea volumului greseste ~0,3% la curbele rationale (elipse), corpul e corect: volumul afisat vine din arie.
- `m3d/document.py` - lista de operatii (parametrica), anuleaza / refa, fisierul `.m3d` (JSON, contine desenele).
  `evalueaza(pana)` = corpurile dupa operatii; un corp are id-ul primei lui extrudari si `membri`. Suprafetele se tin
  minte parametric (`baza`: extrudarea + "start" / "sfarsit" / linia din profil), nu prin fetele OpenCASCADE, care se
  schimba la fiecare unire. Orice operatie noua care face suprafete trebuie sa le dea in `fete_op`.
  `stare(pana, proba)` da si `st`: unde a dus montajul fiecare extrudare (`T`); operatiile de dupa montaj lucreaza pe
  pozitia noua. Orice loc care foloseste geometria unei extrudari trece prin `_geo(oid, st)`.
- Viteza: `stare` tine minte rezultatul (cheia = continutul operatiilor), deci NU se modifica ce intoarce; memoriile sunt
  `_Tine` (pleaca ce nu s-a mai folosit). `_goleste_multe` taie golurile consecutive odata si renunta (False) cand depind unul
  de altul; atunci se fac pe rand. `solid.plasa` citeste numai fetele si muchiile noi (`_FETE`, `_LINII`, dupa TShape).
  Triangularea Delabella numai la fete plane: la cele curbe lasa uneori fata goala.
- Revolve (`revolve`): `ax` = linie din desen / muchie / axe / directia planului / doua puncte, rezolvata de `Document.axa`; geometria
  prin `_geo_rev` (nu `_geo`), `st[oid]["rev"]`; elementele "rot" = cercurile facute de colturile profilului. `rotire.py` = comanda.
  Golul in suprafata curba porneste cu 1e-4 deasupra varfului exact (`loc_gol`), altfel ramane o pelicula.
- Mai multe forme: `Fereastra.alese` = [(sid, profil)], `sel` = prima; la Gol, `cmd["lista"]` = [{"forma", "loc"}] ("forma",
  "loc", "op" = ale primeia). Operatiile facute odata au acelasi `grup` (`Document.grup`, `extrude_multe`, `gauri`).
- Golurile (`_goleste`): unealta = corp drept + con; `st[gol]` are contururile (`p`) si inaltimile (`h`) la "start",
  "mijloc", "sfarsit", din care poate porni alt gol (`sursa`). `gauri.py` = felurile si tabelele de suruburi; la lamaj
  `st[gol]` are si "umar" (marginea de jos a lamajului) si `salt` (diferenta de raza). Peretele
  inclinat: `profile.trepte` / `largit` (fiecare latura mutata; laturile mici care se sting impart conul in trepte),
  `solid.con` (DraftAngle, apoi suprafete riglate daca nu merge), verificat cu volumul din ariile sectiunilor. Elipsele
  si curbele spline trec intai in arce tangente (`in_arce`, abatere < 0,002). `cu` = golul merge cu piesa montata.
- Copiile 3D (`copie3d`, cate o operatie de fiecare copie) dau in `st` elemente numite "copie:original"; `op()` si
  `nume()` le inteleg. Copia 2D (`copie2d`) este un desen nou, asezat cu desenul din care provine.
- Copia unui gol: `_intalneste` cauta corpurile atinse pe lungimea originalului, `_unealta_gol` reface unealta pentru
  fiecare; in alt corp decat al originalului elementul se numeste "copie:corp:gol".
- Gaura pusa direct (`pus` + `diam`, fara `schita_id`): `profil` da un cerc in jurul originii, `loc_gaura` matricea care il
  duce pe suprafata; restul e ca la orice gol. Gaurile facute odata au acelasi `grup`.
- Punct important = referinta parametrica (`punct`, `pct`), rezolvata de `Document.punct(ref, st)`; axele (`axe`) nu au
  geometrie, `st[axe]["p0"]` = locul lor. Miscarea unei copii: `miscare` (3D, cu `st`) si `cu_punct_2d` + `schita_copie`
  (2D; desenul copiei este calculat, iar `_reface_2d` il reface cand se muta punctul). La oglindire `T` are determinantul
  -1: `solid.mutat` rescrie geometria, iar normalele ies bune fiindca trec toate prin `_geo`.
- Stergerea 2D: lista `sterse` la import; schita ramane intreaga, `schita(o)` da desenul fara ele, cu aceiasi indici.
- Planul unui desen: "XY" / "XZ" / "YZ" sau id-ul unei operatii `plan`; peste tot se trece prin `Document.plan_ref` / `plan`,
  care dau `solid.Plan` (`axe`, `axa` = axa cotei, `cheie`). Nu se compara nume de planuri.
  Planul pe suprafata are locul calculat (`asezare`), refacut de `_reface_2d`: se cheama dupa orice modificare sau stergere.
- Desenele facute aici (`desen`) cresc prin adaugare la sfarsit; ce s-a taiat sta in `taiate`, ce s-a sters in `sterse`:
  indicii elementelor nu se schimba niciodata, fiindca extrudarile se leaga de ei. `taiere.py` = intersectiile pentru Trim.
- Cotele (`cota`, geometria in `cote.py`) se socotesc ultimele in `stare`; se sterg fara intrebare cu ce masoara.
- DXF Manager: `desen_complex.py` (butonul, urmarirea fisierului), `schimb.py` (desenul dus si intors; reperele pe straturile
  PROIECTIE_3D, DESEN_3D), `legatura_dxfm.py` (ruleaza in procesul DXF Manager-ului, ii inlocuieste numai Salveaza; foloseste
  din el `App`, `load_file`, `save_changes`, `confirm_discard`, `NON_PROFILE_LAYERS`). Codul DXF Manager nu se schimba de aici.
- Desenul tehnic: `desen_tehnic.py` (fara Qt): `Desen` = vederile (HLR, `_curata` leaga bucatile), sectiunea (`drum` = pe unde trece),
  cotele din `Document.elemente`, nu ghicite din linii; `_Plansa` = asezarea si desenarea in ezdxf. DXF-ul este singura sursa: ecranul
  si PDF-ul (`plansa.Foaie`) se deseneaza din el. Piesa este 1:1; textele si chenarul sunt marite cu inversul scarii. Straturile de
  acolo sunt cele stiute ca "nu contur" de DXF Manager si de import. Ce costa este HLR (~0,5 s pe vedere la 40 de gauri): se tine
  minte in `Desen._gata`. `Document.fise` = datele din indicator, in `.m3d`; numele celui care deseneaza, numai in setari.
  `plansa.py` se importa abia la prima apasare (0,4 s).
- Ce pune utilizatorul pe desenul tehnic: `adaosuri.py` (fara Qt, parte din `_Plansa`): `agatari` = punctele / liniile / cercurile unei vederi,
  `zerouri` = originea, `randuri` / `tabel`, `cota_mana`; `self.ob` = ce se poate alege pe foaie, cu `cheie` ("m", i) cota de mana,
  ("x" / "y" / "d" / "n", ...) automate, ("t",), ("o", vedere). `cotare.py` = tabul Cote (mouse, anulare, mutare). Datele: `Document.fise[corp]`
  ("origine", "tabel", "cote", "scoase", "optiuni"); fisa se completeaza, nu se inlocuieste. Cotele de mana sunt pe ecran un strat separat
  (`_Plansa.strat`), cea in lucru inca unul: plansa nu se reface la mouse; la salvare `fa(mana=True)` le pune in DXF.
- Sectiunile si detaliile: `sectiuni.py` (fara Qt; `Noi` = parte din `_Plansa`). O sectiune (`traseu`, `automata`) are `v` = vederea cu traseul,
  `t` = vederea din directia careia se priveste, `seg` = bucatile; tine locul vederii `t` (`_Plansa.sec`) sau este vedere noua, "s:id".
  Detaliul este vederea "d:id", cu `f` = de cate ori este marit fata de plansa (la cote, `dimlfac`). `Desen.linii(k, sec)`. O vedere noua are
  `baza` = vederea obisnuita in ale carei coordonate este (None la sectiunile rotite): prin ea se leaga punctele de piesa.
- Sectiunile partiale: `Document.fise[corp]["partiale"]` (contur tras de mana) si "cap" la "sectiuni" (numai intre capete). `compune(d, k, sec, rup)`
  face vederea din cea intreaga si din sectiunea intreaga, taiate dupa zona (`imparte`); tot ce citeste liniile unei vederi trece prin ea,
  nu direct prin `Desen.linii`. `_Plansa.rup` = {vederea: [NS(zona, sec, id, traseu)]}.
- Textele de pe foaie: `Document.fise[corp]["texte"]`, `caseta.py` (scrierea pe loc), cheia ("w", i), in acelasi strat ca si cotele de mana.
- Textul de pe piesa (op `text`): `litere.py` = contururile exacte din font (`Litere`, salvate in piesa; cheile folosesc `Litere.nr`), `scriere.py` =
  comanda, `solid.prisme` / `scris`. In `st` nu are `p`: nu da elemente de montaj. Desenul tehnic lucreaza pe `Document.fara_texte()` (HLR cu
  literele ar tine de zece ori mai mult) si deseneaza literele separat (`Desen.scrise`). `solid.valid` = verificarea pe mai multe fire.
- Ansamblul din piese (`.m3a`, are piesele inauntru): `potriviri.py` = ecuatiile (`Sistem`: Gauss-Newton cu toate piesele odata; `cauta` = 24 de
  rotiri de pornire; `libere`; `trage`), `asamblare.py` = `Piesa` (un `.m3d` citit o data, elementele in coordonatele ei) si `Asamblare`
  (instante cu matricea `T`, potriviri, istoric, fisier), amandoua fara Qt; `fereastra_ans.py` = fereastra, `vedere_ans.py` = vederea (forma
  comuna, matrice pe actori). Un fel nou: `FELURI`, `AJUTOR`, `se_poate`, `_ecuatii`, `Asamblare.propune`, iconita "p_...".
  Altceva decat `montaj.py` + `ansamblu.py`, care muta corpuri in aceeasi piesa. Elementele se leaga prin `ref`, deci `Document.element` si
  numele lor nu se schimba.
- Deplasarea (op `muta`): `Document.matrice_muta` / `_deplaseaza`, ca montajul: schimba `forma` si `T` din `st` la toti membrii corpului. Ce
  foloseste (puncte, axa, suprafata) se masoara inainte de mutare. `deplasare.py` = comanda, `PanouMuta` in `panouri2.py`. Afisarea unui
  corp numai mutat: `Vedere._pregatit` ia plasa de dinainte (`solid.fata_de`).
- Copierea in ansamblu: `copiere_ans.py`; copiile de proba sunt in vedere cu numere negative. Piesa in oglinda = `T` cu determinantul -1:
  VTK nu alege si nu lumineaza bine cu asa o matrice, deci `vedere_ans._intors` tine suprafata oglindita gata facuta.
- Cine se misca la o potrivire: `Asamblare._aseaza` (intai a cu ce poarta ea, `_purtate`; apoi b; la urma toate). `potriviri.ROTIRE` face
  rotirea scumpa fata de deplasare: fara el piesele se rasucesc singure.
  Doua suprafete in acelasi plan nu se si ating: `_apropie` aluneca piesa spre punctele atinse cu mouse-ul (`cmd["clic"]`, nu se salveaza), numai
  daca `_se_ating` spune ca nu. Sensul propus: la nivel cand normalele sunt la fel, altfel lipite; `_sau_intors` incearca si celalalt.
  In comanda, orice schimbare porneste din `cmd["T0"]` (`de_la`).
- Cutia de incadrare OpenCASCADE poate fi mai mare decat corpul (0,2 mm la spline): se folosesc `solid.puncte`.
- Stilul mouse-ului se pune cu `iren.style`: pus direct in VTK, pyvista il inlocuieste la dublu-clic.
- `m3d/montaj.py` - regulile si rezolvarea lor (Gauss-Newton pe miscarea rigida, 24 de pozitii de pornire);
  `m3d/ansamblu.py` - comanda din fereastra. O regula noua: `FELURI`, `ELEMENTE`, `PERECHI`, `variante`, `_ecuatii`.
- `m3d/vedere.py` - VTK / pyvistaqt: stratul de sus arata desenele prin corpuri; alegerea profilului cu mouse-ul.
- `m3d/puncte.py` - punctele de sub cursor si comanda Axe; semnele au marime fixa pe ecran (`Vedere._aseaza_semne`).
- `m3d/goluri.py` (comanda Gol), `m3d/gaurire.py` (meniul Gauri), `m3d/copiere.py` (Sterge 2D, Copiere), `planuri.py`, `figuri.py`, `masura.py`, `deplasare.py` (taburile noi; panourile in `panouri2.py`): parti din `Fereastra`, ca `ansamblu.py`.
- `m3d/fereastra.py`, `panouri.py`, `iconite.py` - fereastra. `m3d/autotest.py`, `autotest_goluri.py`, `autotest_puncte.py`, `autotest_gauri.py`,
  `autotest_figuri.py`, `autotest_multe.py`, `autotest_rotire.py`, `autotest_desen.py`, `autotest_text.py`, `autotest_ansamblu.py`, `autotest_deplasare.py`, `exemple.py` - verificarea.

O operatie noua: tipul ei in `document.py` (calcul + fisier), panoul in `panouri.py`, butonul in `fereastra.py`,
teste in `autotest.py`.
