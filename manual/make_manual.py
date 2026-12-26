"""Manualul Stanta Studio (PDF, reportlab) -> Manual_Stanta_Studio.pdf langa program.

    python manual/make_manual.py            (imaginile existente din manual/img)
    python manual/make_manual.py --imagini  (refa intai capturile: manual/imagini.py)

Manualul descrie doar ce face programul acum (fara istoric de modificari).
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
sys.path.insert(0, BASE)

import geom                                     # noqa: E402
import stanta_calc as sc                        # noqa: E402
import stanta_studio as app                     # noqa: E402
from reportlab.lib import colors                # noqa: E402
from reportlab.lib.pagesizes import A4          # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import cm              # noqa: E402
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle,  # noqa: E402
                                PageBreak, KeepTogether)

IMG = os.path.join(HERE, "img")
OUT = os.path.join(BASE, sc.MANUAL_NAME)
ACC = colors.HexColor("#1f4e79")

if "--imagini" in sys.argv:
    subprocess.run([sys.executable, os.path.join(HERE, "imagini.py")], check=True)

F, FB = geom.register_fonts()
S = {
    "t": ParagraphStyle("t", fontName=FB, fontSize=26, leading=32, textColor=ACC, spaceAfter=10),
    "sub": ParagraphStyle("sub", fontName=F, fontSize=12, leading=16, textColor=colors.HexColor("#444444")),
    "h1": ParagraphStyle("h1", fontName=FB, fontSize=16, leading=20, textColor=ACC, spaceBefore=10, spaceAfter=6),
    "h2": ParagraphStyle("h2", fontName=FB, fontSize=12, leading=15, textColor=ACC, spaceBefore=8, spaceAfter=4),
    "p": ParagraphStyle("p", fontName=F, fontSize=10, leading=14, spaceAfter=5),
    "li": ParagraphStyle("li", fontName=F, fontSize=10, leading=14, leftIndent=14, bulletIndent=4, spaceAfter=2),
    "cap": ParagraphStyle("cap", fontName=F, fontSize=8.5, leading=11, textColor=colors.HexColor("#555555"),
                          alignment=1, spaceAfter=8),
    "cell": ParagraphStyle("cell", fontName=F, fontSize=9, leading=12),
    "cellb": ParagraphStyle("cellb", fontName=FB, fontSize=9, leading=12),
}
story = []
W = A4[0] - 4 * cm


def H1(t):
    story.append(Paragraph(t, S["h1"]))


def H2(t):
    story.append(Paragraph(t, S["h2"]))


def P(t):
    story.append(Paragraph(t, S["p"]))


def L(*items):
    for t in items:
        story.append(Paragraph(t, S["li"], bulletText="•"))


def B(t):
    return f"<font name='{FB}'>{t}</font>"


def IM(name, cap, w=W):
    f = os.path.join(IMG, name + ".png")
    if not os.path.isfile(f):
        return
    from PIL import Image as PI
    with PI.open(f) as im:
        iw, ih = im.size
    h = w * ih / iw
    if h > 15 * cm:
        w, h = w * 15 * cm / h, 15 * cm
    story.append(KeepTogether([Image(f, width=w, height=h), Paragraph(cap, S["cap"])]))


def T(rows, widths, head=True):
    data = [[Paragraph(str(c), S["cellb"] if (head and i == 0) or j == 0 else S["cell"]) for j, c in enumerate(r)]
            for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * cm for w in widths])
    st = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b8c4d0")),
          ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if head:
        st.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e3ebf5")))
    t.setStyle(TableStyle(st))
    story.append(KeepTogether([t]) if len(rows) <= 9 else t)     # tabelele mici nu se rup intre pagini
    story.append(Spacer(1, 6))


# ------------------------------------------------------------------ coperta
story += [Spacer(1, 5 * cm), Paragraph("STANTA STUDIO", S["t"]),
          Paragraph("Proiectarea si simularea stantelor de decupare plana", S["sub"]), Spacer(1, 6),
          Paragraph("Stante progresive si combinate, tole de motoare si transformatoare, crestare cu divizare",
                    S["sub"]),
          Spacer(1, 2 * cm),
          Paragraph(f"Manual de utilizare - versiunea {app.VERSIUNE} - {app.DATA_VERSIUNE}", S["sub"]),
          Paragraph(app.AUTOR, S["sub"]), PageBreak()]

# ------------------------------------------------------------------ 1
H1("1. Ce face programul")
P("Stanta Studio primeste " + B("desenul de produs") + " (DXF, din baza de desene a DXF Manager sau generat din "
  "parametri pentru tole), " + B("recunoaste operatiile") + " de taiere, " + B("propune numarul minim de pasi")
  + " si construieste stanta completa: banda, placile, poansoanele, coloanele, desenele de executie, fisa de "
  "calcul si modelul 3D cu simularea cursei.")
L("Decupare + perforare: stante progresive (2 - " + str(sc.MAX_STEPS) + " posturi) si combinate (1 post).",
  "Tole de motoare (stator + rotor in aceeasi banda) si tole E / I de transformator.",
  "Crestaturi separate pe cercul de baza (crestaturile statorului si rotorului) si crestare cu divizare "
  "(o crestatura pe cursa, masa rotativa).",
  "Pasii propusi se pot schimba tragand poansoanele cu mouse-ul; programul verifica ordinea si peretii placii taietoare.",
  "Export: desene DXF de executie (banda, placi, poansoane, sectiune) si fisa de calcul PDF.",
  "Proiect FreeCAD: modelul 3D complet al stantei (cu aruncatoare, arcuri, suruburi, stifturi, coloane) si "
  "plansele de executie TechDraw cu cartus, lista de componenta, PDF, DXF si STEP.")
H2("Pornire")
P("Dublu-click pe " + B("Stanta_Studio.bat") + " (sau " + B("python stanta_studio.py") + "; un fisier DXF sau "
  ".stanta dat ca argument se deschide direct). Necesita Python 3 cu PySide6, pyvista, pyvistaqt, shapely, "
  "ezdxf, matplotlib, numpy si reportlab (lista in requirements.txt). Verificare completa: "
  + B("python stanta_studio.py --autotest raport.txt") + ".")

# ------------------------------------------------------------------ 2
H1("2. Fereastra programului")
P("Lucrul merge pe " + B("5 etape") + ", in bara de sus. Etapele se parcurg cu butonul " + B("Inainte") + " sau cu "
  "click direct pe etapa; bifa verde = etapa vazuta, rosu = sunt erori la pasi.")
IM("pasi", "Fereastra principala: etapele sus, setarile etapei in stanga, desenul in dreapta.")
T([["Etapa", "Ce faceti", "Ce vedeti in dreapta"],
   ["1. Piesa", "alegeti desenul DXF, materialul si grosimea tablei", "piesa cu dimensiunile si gaurile recunoscute"],
   ["2. Banda", "alegeti o varianta de asezare; piloti, cutit de pas", "planul benzii"],
   ["3. Pasii", "acceptati propunerea sau trageti poansoanele in alt pas", "planul benzii si tabelul operatiilor"],
   ["4. Stanta 3D", "coloane, grosimea placii taietoare, deschiderea mesei presei; porniti simularea", "stanta 3D"],
   ["5. Desene", "rasfoiti desenele si fisa de calcul, exportati", "desenul ales sau fisa"]], [2.6, 7.4, 7.0])
L("In stanga, sub setari, apar mereu " + B("rezultatul") + " (banda, pasul, forta, presa, placa) si " +
  B("Verificari") + " (erori cu rosu, atentionari cu maro).",
  B("Avansat") + " (sageata de sub setari) deschide campurile tehnice: rezistenta, jocul, puntile, peretele minim, "
  "segmentele, degajarea. Daca nu le deschideti, programul foloseste valorile calculate.",
  "Orice schimbare recalculeaza singura stanta.",
  "Pe planul benzii: rotita mouse-ului = marire, butonul drept tras = deplasare, " + B("Incadreaza") + " = tot desenul.")

# ------------------------------------------------------------------ 3
H1("3. Desenul de produs")
P("Piesa se ia din conturul inchis cel mai mare al desenului (straturile de cote, axe, text sunt ignorate). "
  "Contururile din interior sunt gauri; o piesa aflata intr-o gaura (rotorul in alezajul statorului) devine "
  + B("piesa interioara") + " si se decupeaza in aceeasi banda; gaurile ei sunt perforate inainte.")
L(B("Deschide desenul (DXF)...") + " - orice fisier DXF (linii, arce, cercuri, polilinii, spline, elipse); "
  "fisierul se poate si trage cu mouse-ul direct peste fereastra.",
  B("Din baza...") + " - baza de desene a DXF Manager (desene.db); cautare dupa cod / denumire.",
  B("Piesa exemplu") + " - placuta cu capat rotunjit si 3 gauri (exemplu_stanta.dxf).",
  B("Tola motor...") + " - stator + rotor din parametri (vezi capitolul 8).",
  B("Tola E / I...") + " - tole de transformator din marimea standard.")

IM("piesa", "Etapa 1: piesa recunoscuta, cu dimensiunile si diametrele gaurilor.")

# ------------------------------------------------------------------ 4
H1("4. Recunoasterea operatiilor")
P("Fiecare contur devine o operatie cu tipul, lungimea taiata, forta si centrul ei de presiune:")
T([["Tip", "Ce este", "Cum se recunoaste"],
   ["Perforare", "gaura rotunda sau profilata", "contur interior al piesei (sau al piesei interioare)"],
   ["Crestatura", "crestaturile de pe un cerc (tole)", "cel putin 3 adancituri din acelasi cerc de baza "
    "(alezaj, contur exterior); la tola E: ferestrele fata de infasuratoarea convexa"],
   ["Cerc de baza", "cercul ramas dupa crestaturi", "se taie dupa toate crestaturile lui"],
   ["Decupare interioara", "piesa din interior (rotorul)", "contur exterior aflat intr-o gaura a piesei"],
   ["Decupare", "conturul exterior al piesei", "ultima operatie (piesa cade)"],
   ["Cutit de pas", "taierea marginii benzii", "pasul 1, opreste banda la pas"]],
  [3.2, 4.6, 9.2])
P("Poansonul unei crestaturi este prelungit in deseu (rotunjit) cu " + B("min(1,5; max(0,5; s))") + " mm, ca "
  "taieturile sa se suprapuna fara bavura. Ordinea obligatorie (coloana Dupa din tabel): gaurile piesei "
  "interioare -> decuparea interioara -> crestaturile alezajului -> cercul de baza -> decuparea finala. "
  "In etapa Pasii, la Avansat, bifa " + B("Crestaturi separate") + " activeaza descompunerea (implicit la tole), iar " +
  B("Crestaturi si pe contur necircular") + " o aplica si ferestrelor tolei E.")

# ------------------------------------------------------------------ 5
H1("5. Banda si numarul optim de pasi")
P("Banda: unghiul piesei se alege pentru folosirea maxima a tablei (piesele rotunde raman la 0 grade); pasul "
  "p = gabaritul + puntea a; latimea B = gabaritul + 2 punti laterale b (+ cutitul de pas). Puntile "
  "automate dupa grosime:")
T([["s pana la [mm]"] + [sc.fnum(r[0]) for r in sc.PUNTI],
   ["a intre piese [mm]"] + [sc.fnum(r[1]) for r in sc.PUNTI],
   ["b lateral [mm]"] + [sc.fnum(r[2]) for r in sc.PUNTI]], [3.6] + [1.9] * len(sc.PUNTI), head=False)
H2("Variantele de asezare (etapa 2)")
P("Lista arata cele mai bune asezari ale piesei pe banda, fiecare cu miniatura, procentul de tabla folosita, unghiul, "
  "tabla consumata pe piesa, latimea benzii si pasul. Prima (cu stea) consuma cel mai putin si este aleasa automat; "
  "un click pe alta varianta o aplica imediat. Alt unghi se scrie la " + B("Avansat") + ".")
IM("banda", "Etapa 2: variantele de asezare si planul benzii.")
H2("Impartirea pe pasi (etapa 3)")
P("Pasii: programul cauta " + B("cel mai mic numar de posturi") + " in care toate operatiile incap respectand "
  "ordinea obligatorie si " + B("peretele minim") + " al placii taietoare intre doua deschideri din acelasi "
  "post. Intre variantele cu acelasi numar de posturi o alege pe cea cu placa cea mai scurta in jurul centrului "
  "de presiune si fortele cele mai egale pe posturi. Pilotii se pun in gaurile rotunde perforate inainte; daca "
  "nu exista, programul adauga 2 gauri de pilotare in deseul benzii.")
IM("tola_banda", "Tola de motor: 75 de operatii in 5 posturi (crestaturi rotor, decupare rotor, crestaturi "
   "stator, alezaj, decupare stator). Crucea rosie = centrul de presiune.")
H2("Mutarea poansoanelor cu mouse-ul")
P("In etapa " + B("Pasii") + " apasati pe un poanson de pe banda si trageti-l in alt pas. Coloana de sub mouse arata "
  "inainte de eliberare daca se poate:")
T([["Culoare", "Inseamna", "La eliberare"],
   ["Verde", "se poate", "operatia se muta si stanta se recalculeaza"],
   ["Portocaliu", "se poate, dar raman pereti prea subtiri in placa taietoare", "se muta, cu atentionare"],
   ["Rosu", "ordinea nu este permisa (motivul este scris)", "nu se schimba nimic"]], [2.6, 8.2, 6.2])
IM("tragere", "Perforarea de Ø10 trasa in pasul 2: verde, se poate.")
L("Tras dupa ultimul pas (peste deseu), poansonul face un pas nou. Decuparea ramane singura dupa toate celelalte.",
  "Cu bifa " + B("Muta impreuna gaurile / crestaturile identice") + " se muta deodata toate crestaturile aceluiasi "
  "cerc, respectiv gaurile identice din acelasi pas.",
  B("Anuleaza mutarea") + " revine cu cate o mutare; " + B("Propunerea programului") + " revine la impartirea optima.",
  "Se poate si din tabel: alegeti operatia si apasati " + B("Pas - 1") + " / " + B("Pas + 1") + " (aici ordinea "
  "gresita se accepta si apare ca EROARE).",
  B("Numar de pasi") + " impune numarul de posturi; 1 = stanta combinata, iar la Avansat se alege presa.")
IM("tola_mutat", "Cele 36 de crestaturi ale statorului trase in pasul 2: rosu - se fac dupa decuparea rotorului.")

# ------------------------------------------------------------------ 6
H1("6. Calcule")
T([["Marime", "Formula"],
   ["Jocul la taiere (total)", "z = k x s, k = procent din grosime dupa material (tabelul de mai jos); "
    "j = z / 2 pe parte. Ex.: tabla electrotehnica 0,5 mm, k = 10% -> z = 0,05 mm, j = 0,025 mm"],
   ["Decupare", "placa taietoare = cota piesei; poansonul = piesa - j pe parte"],
   ["Perforare", "poansonul = cota gaurii; placa = gaura + j pe parte"],
   ["Forta de taiere", "F = L x s x tau_f (L = lungimea taiata)"],
   ["Forta de extragere", "Fe = ke x F (ke = 0,02 - 0,12)"],
   ["Presa recomandata", f"{sc.fnum(sc.PRESS_K)} x (F + Fe + Fi); Fi = impingerea bucatilor prin gura activa (mai jos); la combinata cu "
    "aruncator elastic se adauga si forta lui"],
   ["Centrul de presiune", "centrul de greutate al muchiilor taiate (ponderat cu lungimea); stanta se aseaza "
    "cu el in axa presei"],
   ["Poansoane subtiri", f"verificate la compresiune (sigma admisibil {sc.fnum(sc.SIGMA_PUNCH, 0)} N/mm2)"]],
  [4.5, 12.5])
P("Materiale predefinite (valori orientative). La etapa Piesa, Avansat, campul " + B("Joc total [% din s]") + " ramane pe auto (valoarea "
  "materialului) sau se scrie de mana; la " + B(sc.ALT_MATERIAL) + " jocul implicit este " + sc.fnum(sc.ZP_ALT) +
  "% din grosime.")
T([["Material", "tau_f [N/mm2]", "Joc total k [% din s]", "z la s = 0,5 / 1 / 2 mm"]] +
  [[m[0], sc.fnum(m[1], 0), sc.fnum(m[3]), " / ".join(sc.fnum(m[3] / 100 * s_, 3) for s_ in (0.5, 1.0, 2.0))]
   for m in sc.MATERIALE], [6.6, 2.6, 3.6, 4.2])
H2("Retinerea in gura activa")
P("Piesele si deseurile raman intepenite in partea dreapta a gurii active (latimea de taiere h) si cad abia cand "
  "urmatoarele le imping sub ea. Numarul lor: n = (h - patrunderea poansonului) / s, rotunjit in sus. Fiecare cere la "
  "impingere k x F, deci Fi = n x k x F. Coeficientul k se alege dupa grosime si material (otel: 0,1 la 0,1 mm, 0,063 "
  "pana la 0,5 mm, 0,055 pana la 2,5 mm, 0,045 pana la 6,5 mm; aluminiu 0,05; cupru si alama 0,06). " + B("Valorile sunt "
  "orientative") + ": depind de joc, ungere si uzura; daca aveti valoarea dvs., scrieti-o la Avansat, " +
  B("Coeficient de retinere") + ".")
L("Mai mult de " + str(sc.RET_MAX) + " bucati retinute = atentionare: gura activa se incarca, latimea de taiere se micsoreaza.",
  "Retinerea se compara cu aspiratia poansonului (vidul de sub deseu la tabla unsa). Daca este prea mica, deseul "
  "poate urca odata cu poansonul si programul atentioneaza.")
H2("Sageata placilor si flambajul")
P("Sub forta de taiere pachetul de jos (placa taietoare + placa de baza) se incovoaie peste deschiderea mesei presei. "
  "Programul calculeaza prin elemente finite cat se muta muchia taietoare a fiecarei operatii, din trei cauze adunate: "
  "inclinarea placilor, deschiderea gurii active sub apasarea laterala (" + sc.fnum(sc.rigiditate.K_LAT) + " x F) si "
  "incovoierea poansonului. " + B("Conditia") + ": suma sa nu treaca de " + sc.fnum(100 * sc.rigiditate.ADM, 0) +
  "% din jocul pe parte, ca poansonul sa nu iasa din jocul de taiere.")
L(B("Placa de baza jos") + " se alege automat, cea mai subtire din seria " +
  ", ".join(sc.fnum(v, 0) for v in sc.rigiditate.BAZE) + " mm care respecta conditia. La Avansat se poate impune.",
  B("Deschiderea mesei presei") + " conteaza cel mai mult. Scrieti valoarea presei dvs. (600, sau 800x500; 0 = masa plina, "
  "cu gauri de cadere doar sub posturi). Pe auto se ia minimul prin care cad bucatile, adica varianta cea mai favorabila.",
  "Daca nici placa cea mai groasa nu ajunge, apare o atentionare cu operatia si valoarea depasirii.",
  B("Flambajul poansoanelor") + ": formula lui Euler, capat incastrat - capat ghidat, cu siguranta cel putin " +
  sc.fnum(sc.rigiditate.C_FLAMB) + ".")
P("Ipoteze: placile sunt asezate una pe alta, fara lipire; berbecul presei si ghidajele sunt socotite rigide, deci jocul "
  "ghidajului presei nu este cuprins in rezultat.")

# ------------------------------------------------------------------ 7
H1("7. Constructia, 3D si simularea")
P("Stanta progresiva: placa de baza, placa taietoare, rigle, placa de ghidare, portpoanson, placa de presiune, "
  "poansoane, piloti, coloane si bucse (2 pe diagonala, 2 in spate sau 4). Stanta combinata: matrita sus, "
  "poanson-matrita jos, aruncator si desprinzator. Grosimile placilor se aleg din seria standard dupa forta; "
  "materialele: " + ", ".join(f"{k} {v}" for k, v in sc.MATERIAL_PL.items()) + ". Placile active (placa "
  "taietoare, matrita) au implicit " + sc.fnum(sc.HD_PRACTIC) + " mm, grosimea uzuala in atelier (campul " +
  B("Grosime placa taietoare") + "; auto = calcul H = cbrt(0,1 F) din seria standard). Placile se prind cu "
  "suruburi ISO 4762 asezate pe tot conturul, la cel mult " +
  ", ".join(f"{sc.fnum(v)} mm (M{k})" for k, v in sc.SCREW_PITCH.items()) + " unul de altul, si se centreaza "
  "cu stifturi ISO 8734; pe fiecare desen de placa gaurile sunt notate (A = suruburi, B = stifturi, ...) cu "
  "tabelul coordonatelor, iar sectiunea de ansamblu arata un surub si un stift din fiecare grup de placi.")
P(B("Placa taietoare din segmente") + ": o placa calita mai lunga de " + sc.fnum(sc.LSEG) + " mm se imparte "
  "automat in segmente (cat mai putine, de lungimi apropiate). Imbinarile sunt drepte, perpendiculare pe "
  "avans, si trec numai prin material plin (cel putin 15 mm de la orice deschidere; daca nu se poate, 12, 10 "
  "sau 8 mm). Fiecare segment are desenul lui (placa_taietoare_s1.dxf, ...), se prinde singur pe placa de baza "
  "cu 2 suruburi de jos si 2 stifturi oarbe, apoi este strans si de suruburile pachetului (ghidare - rigle - "
  "segmente - baza). Segmentele se rectifica impreuna pe fata de sus dupa montaj.")
IM("3d", "Stanta 3D: partea de sus poate fi transparenta si ridicata (cursorul Deschidere).")
P("Bucatile retinute in gura activa cad dupa numarul de curse din calcul. Simularea care arata fiecare piesa si fiecare "
  "deseu in gura activa este in FreeCAD (capitolul 11).")
P("Etapa " + B("Stanta 3D") + ": vederi Iso / Fata / Lateral / Sus, banda vizibila sau nu. "
  "Simularea arata cursa completa (avansul benzii, coborarea, taierea, ridicarea) - " + B("Simulare") + ", " +
  B("O cursa") + ", " + B("De la inceput") + ", viteza. Sub model: ce operatii taie la cursa curenta, "
  "forta cursei, excentricitatea fata de axa presei si graficul fortelor pe curse (la pornire banda nu a ajuns "
  "inca la toate posturile).")
IM("simulare", "Simularea: cursa 2 (regim stabil), forta 131,4 kN fata de presa recomandata.")

# ------------------------------------------------------------------ 8
H1("8. Tole de motoare si transformatoare")
P(B("Tola motor...") + " genereaza statorul (crestaturi semiinchise cu fund rotund, crestaturi de sudura pe "
  "exterior, gauri de prindere) si, optional, rotorul in alezaj (crestaturi para inchise sau semiinchise, "
  "ax cu pana). Dreapta: previzualizarea; jos: pasul dentar, latimea dintelui, jugurile, diametrul rotorului. "
  + B("Foloseste in stanta") + " pune automat tabla electrotehnica 0,5 mm si crestaturile separate; "
  + B("Salveaza DXF produs") + " scrie desenul tolei.")
IM("dlg_tola", "Parametrii tolei de motor.")
P(B("Tola E / I...") + ": E = 3a x 2a cu doua ferestre a/2 x 1,5a, I = 3a x a/2 (a = latimea / 3), gauri de "
  "prindere optionale. La tola E ferestrele se taie ca crestaturi pe infasuratoarea convexa.")
IM("dlg_ei", "Tola E / I.", W * 0.7)
H2("Crestare cu divizare")
P("Pentru serii mici sau tole mari: semifabricatul rotund (cu alezajul deja taiat) se prinde pe o masa "
  "divizoare si la fiecare cursa se taie o singura crestatura. Fereastra " + B("Crestare cu divizare") + " (meniul Tole) arata "
  "numarul de crestaturi, unghiul de divizare, forta pe cursa, presa, timpul pe tola si tolele pe ora, cu "
  "animatia taierii.")
IM("dlg_crestare", "Crestarea cu divizare: 36 de crestaturi, 10 grade pe cursa.")

# ------------------------------------------------------------------ 9
H1("9. Desene de executie, export si proiecte")
P("Etapa " + B("Desene") + " are in stanga lista desenelor (banda, placile, poansoanele, sectiunea); desenul ales "
  "apare in dreapta, cu zoom si deplasare. Butonul " + B("Fisa de calcul") + " arata fisa. Pe planul poansoanelor, poansoanele identice (ex. crestaturile tolei) apar o singura data, "
  "cu numarul de bucati. " + B("Export DXF + fisa PDF") + " scrie intr-un folder ales:")
L("progresiva: banda.dxf (sau semifabricat.dxf la presa manuala), placa_taietoare.dxf, placa_ghidare.dxf, "
  "poansoane.dxf, celelalte placi, sectiune.dxf si fisa_calcul.pdf;",
  "combinata: in plus matrita.dxf, poanson_matrita.dxf, aruncator.dxf.")
P(B("fisa_calcul.pdf") + " cuprinde fisa de calcul si " + B("documentatia de executie") + ": lista planselor "
  "(denumire, material, dimensiuni, bucati, fisier) si fiecare desen pe o pagina A4 orizontala, cu chenar si "
  "cartus (denumire, material, dimensiuni, bucati, fisierul DXF, grosimea si jocul).")
IM("desene", "Etapa 5: lista desenelor si placa de ghidare.")
IM("fisa", "Fisa de calcul: date de intrare, joc, operatii, forte, presa, constructie.")
P(B("Salveaza proiectul") + ": piesa, parametrii si pasii mutati de mana se salveaza intr-un fisier " + B(".stanta") +
  " si se redeschid exact la fel.")

# ------------------------------------------------------------------ 10
H1("10. Proiectul FreeCAD (3D + desene de executie)")
P(B("Proiect FreeCAD") + " (butonul din etapa Desene, meniul Fisier sau Ctrl+F) "
  "porneste FreeCAD (1.x, instalat in Program Files; fara fereastra, in fundal) si construieste stanta "
  "completa. Fereastra de progres arata piesa / plansa la care a ajuns; o stanta obisnuita dureaza sub un "
  "minut, o stanta de tole cu zeci de poansoane cateva minute. Programul ramane utilizabil in acest timp. "
  "La sfarsit FreeCAD se deschide cateva secunde minimizat, ca sa salveze culorile pieselor in proiect.")
H2("Modelul 3D")
L("toate placile, cu deschiderile exacte (linii + arce), degajarea de sub latimea de taiere (la placile cu "
  "multe deschideri, ca la tole, degajarea este data in notele desenului), gaurile de "
  "trecere, lamajele, gaurile de filet, gaurile de stift, buzunarele;",
  "poansoanele (cu gaura de filet a surubului de retinere), pilotii cu varf conic, banda dupa cateva curse si "
  "piesa decupata;",
  B("aruncatoarele") + ": la stanta combinata aruncatorul din matrita cu tijele de aruncare, desprinzatorul "
  "elastic cu arcuri si suruburi cu umar; la poansoanele destul de late " + B("aruncatoare cu arc") + " (stift "
  "cu cap care iese " + sc.fnum(sc.EJ_OUT) + " mm din fata poansonului, arc in locasul de sus de " +
  sc.fnum(sc.EJ_POCKET) + " mm, sprijinit pe placa de presiune) - desprind piesa sau deseul lipit de poanson, "
  "mai ales la tabla subtire unsa;",
  "elementele standard: suruburi ISO 4762 (cu locasul hexagonal), stifturi ISO 8734, arcuri, coloane si bucse "
  "de ghidare.")
P("Piesele sunt grupate in arbore: Partea superioara, Partea inferioara, Banda, Elemente standard sus / jos; "
  "fiecare piesa are proprietatile Material, Dimensiuni si Fisier_DXF.")
H2("Plansele TechDraw")
L(B("ansamblul") + ": sectiunea A-A a stantei inchise, vederea de sus si vederea izometrica;",
  B("lista de componenta") + ": pozitie, denumire, bucati, material / standard, dimensiuni si numarul desenului;",
  B("planul benzii") + " cu datele benzii;",
  B("fiecare placa") + " (A3): vederea de sus cu literele gaurilor, sectiunea A-A prin gaurile de prindere, "
  "cotele de gabarit, notele (material, joc, degajare, fisierul DXF al conturului) si tabelul gaurilor cu "
  "coordonatele fata de axa presei;",
  B("fiecare poanson") + " (poansoanele identice, si cele rotite, o singura data, cu numarul lor) si pilotii: "
  "vedere din fata + de sus, cote, note (A4, sau A3 la cele mari);",
  B("contururile cotate") + " (dupa fiecare placa activa / segment, placa de ghidare, portpoanson si dupa "
  "poansoane): deschiderile identice sunt grupate pe tipuri; pentru fiecare tip conturul marit cu punctele "
  "P1..Pn, gabaritul cotat si tabelul elementelor (coordonatele punctelor, linie sau arc, raza, centrul "
  "arcului) fata de punctul de referinta O, apoi pozitiile lui O (X; Y; unghiul de rotire) fata de axa presei. "
  "Gaurile rotunde: diametrul si pozitiile centrelor.")
P("Cartusul (sablonul ISO 5457 al FreeCAD, cu etichete in romana) se completeaza singur: denumirea, materialul, "
  "scara, numarul desenului, plansa n / total, data. Vederile si sectiunile sunt calculate de FreeCAD "
  "(TechDraw): muchiile vizibile, cele ascunse (punctate), sectiunile hasurate, linia de sectiune A-A cu "
  "sagetile. Plansele raman modificabile in FreeCAD; PDF-ul este vectorial (se poate mari fara pierderi).")
H2("Fisierele scrise (folderul stanta_<nume>_freecad)")
L(B("<nume>.FCStd") + " - modelul 3D colorat si plansele (se deschide in FreeCAD; butonul Deschide in "
  "FreeCAD din fereastra de la sfarsit il deschide direct, cu ansamblul in vedere izometrica);",
  B("<nume>.step") + " - ansamblul pentru alte programe CAD;",
  B("desene_freecad.pdf") + " - toate plansele intr-un singur PDF;",
  B("desene_freecad\\*.dxf") + " - fiecare plansa ca DXF.")
IM("fc_ansamblu", "Plansa de ansamblu generata in FreeCAD (stanta din exemplu).")
IM("fc_placa", "Plansa unei placi: vedere de sus cu literele gaurilor, sectiunea A-A, cote si tabelul gaurilor.")
IM("fc_contur", "Plansa de contur cotat: tipurile de deschideri, punctele P1..Pn, tabelul elementelor, pozitiile.")

H1("11. Workbench-ul Stante in FreeCAD")
P("Stanta se poate proiecta si direct din FreeCAD, cu workbench-ul " + B("Stante") + " (meniu, bara de unelte si "
  "panou propriu). Calculul il face tot Stanta Studio (cu Python-ul calculatorului, in fundal); modelul 3D se "
  "construieste in documentul FreeCAD deschis, iar plansele se fac ca in capitolul 10.")
H2("Instalarea")
L("instalati FreeCAD 1.1 (freecad.org) si Python 3 (python.org, cu " + B("Add python.exe to PATH") + " bifat);",
  "dublu-click pe " + B("Instaleaza_FreeCAD.bat") + " din folderul Stanta_Studio (prima data descarca bibliotecile de "
  "calcul, deci cere internet). Din Stanta Studio: meniul Fisier, " + B("Instaleaza workbench-ul Stante in FreeCAD") + ";",
  "porniti FreeCAD si alegeti " + B("Stante") + " din lista de workbench-uri. Fara document deschis, panoul se deschide "
  "singur; cu un desen DXF deschis, se deschide direct cu piesa din el; altfel apasati butonul 1 din bara Stante;",
  "daca mutati folderul Stanta_Studio, porniti din nou Instaleaza_FreeCAD.bat. Dezinstalarea: python "
  "instaleaza_workbench.py --dezinstaleaza.")
H2("Cele 5 etape")
L(B("1. Piesa") + ": un desen DXF, piesa din FreeCAD (desenul DXF deschis in el sau piesa selectata: schita, fata plana, corp "
  "de tabla; grosimea se ia din corp), un exemplu sau un proiect .stanta. Apoi materialul si grosimea tablei;",
  B("2. Banda") + ": variantele de asezare pe tabla; prima consuma cel mai putin. Pilotii si cutitul de pas;",
  B("3. Pasii") + ": banda se vede de sus, in fereastra FreeCAD. Poansonul se trage cu mouse-ul in alt pas: verde = se "
  "poate, portocaliu = perete subtire in placa, rosu = ordine gresita (scrie motivul). " + B("Anuleaza") + " da inapoi, " +
  B("Propunere") + " revine la impartirea optima;",
  B("4. Stanta 3D") + ": stanta se construieste in document, in grupul Stanta. " + B("Deschide stanta") + " ridica partea de "
  "sus, " + B("Simulare") + " arata lucrul stantei (mai jos). Aici se scrie si " + B("Deschiderea mesei") + " presei;",
  B("5. Desene") + ": plansele de executie din capitolul 10, fisierele DXF cu fisa de calcul, proiectul .stanta si "
  "documentul FreeCAD.")
P("Butoanele Inainte / Inapoi trec prin etape; butoanele 1 - 5 din bara Stante deschid direct etapa. Campurile tehnice "
  "sunt la " + B("Avansat") + ": gol inseamna calculat de program. Caseta de jos arata rezultatul (verde), ce trebuie "
  "verificat (galben) sau de ce nu se poate calcula (rosu).")
IM("fc_pasi", "Etapa 3 in FreeCAD: banda cu pasii si panoul.")
IM("fc_tragere_rosu", "O mutare care nu se poate: decuparea inaintea perforarilor.")
IM("fc_3d", "Etapa 4: stanta construita in documentul FreeCAD, deschisa.")
H2("Simularea si transparenta")
P("La " + B("Simulare") + " banda avanseaza, poansoanele taie, iar piesele (verde) si deseurile (portocaliu) raman in gura "
  "activa, tinute prin frecare. La fiecare cursa coboara cu o grosime de tabla; cand trec de latimea de taiere cad prin "
  "placa de baza. La stanta combinata piesa ramane in matrita de sus si o scoate aruncatorul.")
L(B("Pauza / Continua") + ", " + B("O cursa") + " (o singura lovitura, apoi se opreste), " + B("De la inceput") + " si " +
  B("Viteza") + ";",
  "bara arata " + B("forta de acum") + " fata de presa recomandata: varful la taiere, apoi impingerea prin gura activa;",
  "caseta de jos: operatiile cursei, forta de impingere, cate bucati stau in gura activa, piese taiate si cazute;",
  B("Transparenta") + ": cursorul face placile stravezii de la 0 la 95%, toate, numai cele de sus sau numai cele de jos; "
  "poansoanele raman pline. Merge si fara simulare. La pornirea simularii placile se fac singure transparente;",
  B("Opreste") + " aduce stanta si transparenta la loc; documentul nu este modificat de simulare.")
IM("fc_sim_cade", "Simularea in FreeCAD: piesele si deseurile cazute pe masa.")
IM("fc_sim_gura", "Vedere din fata, marita: bucatile tinute in gura activa, sub banda.")
P("Parametrii si pasii mutati se salveaza in documentul FreeCAD (.FCStd): dupa redeschidere, butoanele 1 - 5 continua "
  "de unde ati ramas. Prezentarea " + B("Prezentare_Stante_FreeCAD.pptx") + " arata tot drumul, de la instalare la prima "
  "stanta.")
H2("Simularea unei stante proiectate separat")
P("Un document FreeCAD poate avea scrisa in el simularea unei stante care nu a fost calculata de Stanta Studio (de exemplu o "
  "stanta combinata cu doua piese pe cursa). Deschideti fisierul .FCStd si alegeti workbench-ul " + B("Stante") + ": panoul "
  + B("Simularea cursei") + " porneste singur. Daca l-ati inchis, il redeschide butonul " + B("Simularea cursei") +
  " din bara. Calculul Stanta Studio nu este folosit aici.")
L(B("Porneste simularea / Pauza") + ", " + B("O cursa") + " si " + B("De la inceput") + ";",
  B("Unghi") + ": trageti cursorul ca sa opriti berbecul in orice punct al cursei, inainte sau inapoi;",
  B("Mai incet cat timp taie") + ": taierea dureaza putin fata de restul cursei, asa ca simularea o incetineste;",
  "caseta arata faza, unghiul, inaltimea berbecului si piesele taiate si iesite; bara arata forta de acum fata de presa;",
  B("Stanta intreaga / Sectiune") + ": taie modelul cu un plan ales de proiectant; piesele taiate se vad pline;",
  B("Transparenta sus") + ": placile de sus devin stravezii, piesele care taie raman pline.")
P("Modelul se construieste dintr-un fisier JSON cu piesele si miscarile lor; formatul este descris in stante_extern.py, iar "
  "exemplu_extern.py scrie un exemplu complet (o saiba). Limbile taiate partial si indoite din banda se vad ridicate, cum ies din stanta.")
IM("fc_extern", "O stanta proiectata separat: saiba cazuta pe banda iese odata cu avansul.", W * 0.88)
IM("fc_extern_sectiune", "Aceeasi stanta in sectiune, inchisa.", W * 0.88)

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                        bottomMargin=1.8 * cm, title="Manual Stanta Studio", author=app.AUTOR)


def foot(c, d):
    if d.page == 1:
        return
    c.saveState()
    c.setFont(F, 8)
    c.setFillColor(colors.HexColor("#777777"))
    c.drawString(2 * cm, 1 * cm, f"Stanta Studio {app.VERSIUNE} - manual")
    c.drawRightString(A4[0] - 2 * cm, 1 * cm, str(d.page))
    c.restoreState()


doc.build(story, onFirstPage=foot, onLaterPages=foot)
print("Manual:", OUT)
