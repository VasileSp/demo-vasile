"""Prezentarea "Stante in FreeCAD" (instalare, pornire, prima stanta) -> Prezentare_Stante_FreeCAD.pptx.

    python prezentare/make_prezentare_freecad.py

Capturile fc_*.png vin din FreeCAD real: python test_wb.py --capturi. Nu editati .pptx de mana."""
from comun import *                # noqa: F401,F403

SUBSOL[0] = "Stante in FreeCAD"
SITE = {"color": BLUE, "bold": True, "size": 17}
M3D = [(0.747, 0.773), (0.747, 0.812), (0.747, 0.841), (0.747, 0.91)]
MSIM = [(0.873, 0.627), (0.83, 0.718), (0.747, 0.777), (0.44, 0.72)]
PX = 0.747                          # marginea stanga a panoului in capturi


def inst(s, n, title):
    for i, t in enumerate(["FreeCAD", "Python", "Folderul si instalarea"]):
        on = i == n
        box(s, 0.6 + i * 2.95, 0.25, 2.8, 0.36, BLUE if on else "E3E9EF", f"{i + 1}  {t}", 12, WHITE if on else GRAY,
            bold=on, radius=0.4)
    txt(s, 0.55, 0.72, 12.2, 0.75, title, 30, NAVY, True, "Cambria")


def cards(s, rows, y=1.5, h=0.88, gap=1.04):
    for i, (a, b) in enumerate(rows):
        c = box(s, 0.6, y + i * gap, 12.15, h, WHITE, [[(a, {"size": 19, "color": NAVY})],
                                                       [(b, {"size": 15, "color": GRAY, "bold": False})]], line=LINE,
                align=PP_ALIGN.LEFT, radius=0.08)
        A.add(s, c, "fade", trig="after", dur=300)


def ecran(s, name, bot=0.93):
    """Captura unei etape: desenul in stanga, panoul marit in dreapta. Intoarce pozitia dupa fractia capturii."""
    _, a = pic(s, name, 4.7, 1.65, 3.75, 5.2, (0.185, 0.16, 0.735, 0.94))
    _, b = pic(s, name, 8.65, 1.65, 4.3, 5.2, (0.738, 0.385, 1.0, bot))
    return lambda fx, fy: (a if fx < 0.735 else b)(fx, fy)


def marks(s, at, pts):
    for n, (fx, fy) in enumerate(pts, 1):
        if fx is not None:
            mark(s, *at(fx, fy), n)


# ---------------------------------------------------------------- titlu
s = slide(True)
txt(s, 0.7, 1.55, 5.7, 1.0, "Stante in FreeCAD", 46, WHITE, True, "Cambria")
txt(s, 0.7, 2.75, 5.4, 1.3, "De la instalare pana la prima stanta de decupare", 24, ICE)
box(s, 0.75, 4.4, 4.3, 0.5, ORANGE, "Ghid pas cu pas, cu ecranele programului", 15, NAVY, radius=0.5)
txt(s, 0.7, 5.1, 5, 0.4, f"{app.DATA_VERSIUNE}   {app.AUTOR}", 13, "8FA3B8")
pic(s, "fc_3d", 6.5, 1.3, 6.3, 4.9, (0.255, 0.16, 0.735, 0.94))

# ---------------------------------------------------------------- drumul
s = slide()
head(s, "Drumul complet")
for x, t, c, rows in ((0.6, "O singura data: instalarea", GRAY, ["Instalati FreeCAD", "Instalati Python",
                                                                 "Dublu-click pe Instaleaza_FreeCAD.bat"]),
                      (4.75, "De fiecare data: pornirea", ORANGE, ["Porniti FreeCAD", "Alegeti Stante din lista",
                                                                   "Panoul se deschide singur"]),
                      (8.9, "Stanta, in 5 etape", BLUE, ["1  Piesa", "2  Banda", "3  Pasii", "4  Stanta 3D", "5  Desene"])):
    b = box(s, x, 1.55, 3.85, 0.7, c, t, 18)
    A.add(s, b, "fade", trig="after", dur=250)
    for i, r in enumerate(rows):
        b = box(s, x, 2.45 + i * 0.82, 3.85, 0.68, WHITE, r, 17, NAVY, line=LINE)
        A.add(s, b, "wipe", trig="after", dur=200, dir="t")

# ---------------------------------------------------------------- instalarea
s = slide(trans="push")
inst(s, 0, "Instalati FreeCAD 1.1")
_, at = pic(s, "fc_bun_venit", 4.75, 1.6, 8.1, 5.2)
todo(s, [("Descarcati", "freecad.org, butonul Download, varianta Windows Installer."),
         ("Instalati", "Dublu-click pe fisierul descarcat, apoi Next pana la final."),
         ("Prima pornire", "La Welcome to FreeCAD lasati Navigation Style pe CAD si apasati Done."),
         ("Inchideti FreeCAD", "Se redeschide dupa instalarea modulului Stante.")], w=3.95, gap=1.2)
marks(s, at, [(None, 0), (None, 0), (0.865, 0.75), (None, 0)])

s = slide(trans="push")
inst(s, 1, "Instalati Python")
todo(s, [("Descarcati", "python.org/downloads, butonul mare Download Python."),
         ("Bifati Add python.exe to PATH", "Casuta de jos din prima fereastra. Fara ea, instalarea Stante nu gaseste Python."),
         ("Apasati Install Now", "La final, Close.")], w=5.4, gap=1.35, y=1.9)
b = box(s, 6.7, 1.75, 6.0, 3.9, WHITE, line=LINE, radius=0.03)
txt(s, 6.95, 1.9, 5.5, 0.5, "Fereastra de instalare (schita)", 13, GRAY)
box(s, 7.0, 2.45, 5.4, 1.2, "E3E9EF", "Install Now", 22, NAVY, radius=0.05)
box(s, 7.0, 3.85, 5.4, 0.55, WHITE, "Customize installation", 14, GRAY, bold=False, line=LINE, radius=0.05)
c = box(s, 7.0, 4.75, 0.34, 0.34, GREEN, "✓", 15, radius=0.1)
txt(s, 7.45, 4.7, 4.8, 0.45, "Add python.exe to PATH", 18, NAVY, True)
r = box(s, 6.85, 4.6, 5.7, 0.65, WHITE, line=ORANGE, radius=0.15)
r.fill.background()
r.line.width = Pt(3)
A.add(s, r, "zoom", trig="after", dur=300)
txt(s, 0.6, 6.15, 12.1, 0.6, "Aveti deja Python? Treceti direct la pasul 3.", 16, DARK)

s = slide(trans="push")
inst(s, 2, "Dublu-click pe Instaleaza_FreeCAD.bat")
todo(s, [("Folderul Stanta_Studio", "Pe acest calculator: Desktop \\ Motor \\ Stanta_Studio. Pe altul: copiati tot folderul."),
         ("Dublu-click", "Pe fisierul Instaleaza_FreeCAD.bat din folder."),
         ("Asteptati GATA", "Prima data descarca bibliotecile de calcul: cateva minute, cu internet."),
         ("Nu mutati folderul", "Daca il mutati, porniti din nou fisierul din locul nou.")], w=4.6, gap=1.25)
b = box(s, 5.5, 1.7, 7.3, 1.75, WHITE, line=LINE, radius=0.04)
txt(s, 5.7, 1.78, 6.9, 0.35, "Motor  ›  Stanta_Studio", 13, GRAY)
b = box(s, 5.7, 2.2, 6.9, 0.48, "DBE8F7", "Instaleaza_FreeCAD.bat", 17, NAVY, align=PP_ALIGN.LEFT, line=BLUE, radius=0.1)
A.add(s, b, "fade", trig="after", dur=300)
txt(s, 5.72, 2.78, 6.9, 0.6, "Prezentare_Stante_FreeCAD.pptx     Manual_Stanta_Studio.pdf     Stanta_Studio.bat", 13, GRAY)
box(s, 5.5, 3.7, 7.3, 2.95, "16202A", radius=0.03)
txt(s, 5.7, 3.8, 6.95, 2.8, ["STANTE pentru FreeCAD - instalare", "", "1 / 2  Bibliotecile de calcul ...",
                             "2 / 2  Workbench-ul Stante ...", "", [("GATA. ", {"color": "7FD18C", "bold": True}),
                                                                   ("Porniti FreeCAD si alegeti \"Stante\"", {})],
                             "din lista de workbench-uri."], 16, "D8E2EC", font="Consolas")

# ---------------------------------------------------------------- pornirea
s = slide(trans="push")
head(s, "Pornirea: alegeti Stante din lista de sus")
_, at = pic(s, "fc_lista", 4.75, 1.5, 8.1, 5.3)
todo(s, [("Deschideti lista", "Lista cu modulele FreeCAD, in bara de sus (de obicei scrie Part Design)."),
         ("Alegeti Stante", "Apar meniul Stante si butoanele 1 - 5."),
         ("Panoul se deschide", "Gol, sau cu piesa din DXF-ul deschis in FreeCAD. Altfel apasati butonul 1.")], w=3.95, gap=1.4)
marks(s, at, [(0.185, 0.045), (0.187, 0.42), (None, 0)])

s = slide()
head(s, "Ce vedeti pe ecran")
_, at = pic(s, "fc_pasi", 4.75, 1.5, 8.1, 5.3)
todo(s, [("Butoanele 1 - 5", "Aceleasi etape ca in panou; redeschid panoul."),
         ("Etapele", "Click pe o etapa sau pe Inainte."),
         ("Setarile etapei", "Restul sta la Avansat: lasati inchis si se calculeaza singur."),
         ("Desenul", "Rotita mareste, apasata deplaseaza.")], w=3.95, gap=1.25)
marks(s, at, [(0.145, 0.13), (PX, 0.457), (PX, 0.66), (0.20, 0.29)])

# ---------------------------------------------------------------- etapele
s = slide(trans="push")
head(s, "Alegeti piesa, materialul si grosimea", 0)
at = ecran(s, "fc_piesa")
todo(s, [("Deschide desenul (DXF)", "Pentru prima incercare: Exemple, Placa cu gauri."),
         ("Material si grosime", "Jocul de taiere se ia din tabel."),
         ("Verificati piesa", "Dimensiunile si gaurile recunoscute."),
         ("Rezultatul", "Verde: stanta se poate face. Rosu: scrie ce nu e bine."),
         ("Inainte", "Trece la etapa Banda.")], w=3.95, gap=1.02)
marks(s, at, [(PX, 0.608), (PX, 0.735), (0.275, 0.37), (PX, 0.86), (0.99, 0.51)])

s = slide(trans="push")
head(s, "Aveti piesa deschisa in FreeCAD? Se ia direct", 0)
_, at = pic(s, "fc_selectie", 0.6, 1.6, 6.05, 3.75)
_, at2 = pic(s, "fc_selectie_gata", 6.75, 1.6, 6.05, 3.75)
for x, a, b in ((0.6, "1. Click pe piesa, apoi „Ia piesa din FreeCAD”", "Schita, fata plana sau corp de tabla. La un DXF deschis nu selectati nimic."),
                (6.75, "2. Conturul si grosimea se iau singure", "Stanta se face intr-un document nou; piesa ramane neatinsa.")):
    c = box(s, x, 5.55, 6.05, 0.95, WHITE, [[(a, {"size": 17, "color": NAVY})], [(b, {"size": 14, "color": GRAY, "bold": False})]],
            line=LINE, radius=0.1)
    A.add(s, c, "fade", trig="after", dur=300)

s = slide(trans="push")
head(s, "Alegeti asezarea pe banda", 1)
at = ecran(s, "fc_banda")
todo(s, [("Cea mai buna", "Prima varianta, deja aleasa: foloseste cea mai multa tabla."),
         ("Alta varianta", "Un click schimba unghiul si latimea benzii."),
         ("Piloti si cutit de pas", "Lasati bifate, daca presa nu are alimentator precis."),
         ("Verificati pe desen", "Latimea benzii, pasul si folosirea tablei.")], w=3.95, gap=1.25)
marks(s, at, [(PX, 0.645), (PX, 0.708), (PX, 0.86), (0.32, 0.235)])

s = slide(trans="push")
head(s, "Stabiliti ce se taie la fiecare pas", 2)
at = ecran(s, "fc_tragere_gata")
todo(s, [("Propunerea e gata", "Cei mai putini pasi posibili. Daca va convine, apasati Inainte."),
         ("Trageti un poanson", "Click pe el, il duceti in alt pas si dati drumul."),
         ("Sau folositi butoanele", "Mai devreme / Mai tarziu, pentru operatia aleasa."),
         ("V-ati razgandit?", "Anuleaza da inapoi, Propunere revine la optim.")], w=3.95, gap=1.25)
marks(s, at, [(PX, 0.70), (0.438, 0.415), (PX, 0.88), (PX, 0.914)])

s = slide(trans="push")
head(s, "Culoarea va spune daca mutarea e buna", 2)
C = (0.185, 0.20, 0.735, 0.90)
for x, f, c, a, b in ((0.6, "fc_tragere", GREEN, "Verde: se poate", "La eliberare, stanta se recalculeaza."),
                      (6.75, "fc_tragere_rosu", RED, "Rosu: nu se poate", "Scrie motivul; la eliberare nu se schimba nimic.")):
    pic(s, f, x, 1.6, 6.05, 3.85, C)
    c_ = box(s, x, 5.55, 6.05, 0.8, WHITE, [[(a, {"size": 18, "color": c})], [(b, {"size": 14, "color": GRAY, "bold": False})]],
             line=c, radius=0.1)
    A.add(s, c_, "fade", trig="after", dur=300)
txt(s, 0.6, 6.45, 12.2, 0.5, "Portocaliu: se poate, dar ramane un perete subtire in placa. Mai bine alt pas.", 16, DARK,
    align=PP_ALIGN.CENTER)

s = slide(trans="push")
head(s, "Stanta 3D se construieste singura", 3)
at = ecran(s, "fc_3d")
todo(s, [("Asteptati constructia", "Cateva secunde; la tolele cu multe crestaturi, in jur de un minut."),
         ("Deschide / Inchide", "Ridica partea de sus, ca sa vedeti poansoanele si placile."),
         ("Transparenta", "Trageti cursorul: placile devin stravezii, poansoanele raman pline."),
         ("De verificat", "Cititi atentionarile din caseta galbena.")], w=3.95, gap=1.25)
marks(s, at, M3D)

s = slide(trans="push")
head(s, "Porniti simularea: vedeti ce cade si cand", 3)
at = ecran(s, "fc_sim_cade")
todo(s, [("Simulare", "Banda avanseaza, stanta taie, piesele si deseurile cad."),
         ("O cursa", "O singura lovitura, apoi se opreste. Pauza si Viteza sunt alaturi."),
         ("Forta de acum", "Fata de presa recomandata, inclusiv impingerea prin gura activa."),
         ("Verde: piese. Portocaliu: deseuri", "Cad dupa cate curse le tine gura activa.")], w=3.95, gap=1.25)
marks(s, at, MSIM)

s = slide(trans="push")
head(s, "Bucatile raman in gura activa pana le imping urmatoarele", 3)
pic(s, "fc_sim_gura", 0.6, 1.5, 7.6, 5.3, (0.31, 0.15, 0.735, 0.72))
for i, (a, b) in enumerate([("Tinute prin frecare", "La exemplu, 2 bucati pe post. Se vad sub banda, in placa taietoare."),
                            ("Forta in plus", "Fiecare bucata se impinge cu o parte din forta de taiere; presa recomandata o cuprinde."),
                            ("Valoare orientativa", "Coeficientul depinde de joc, ungere si uzura. Se schimba la Avansat.")]):
    c = box(s, 8.45, 1.6 + i * 1.75, 4.35, 1.55, WHITE, [[(a, {"size": 19, "color": NAVY})], [(b, {"size": 15, "color": GRAY, "bold": False})]],
            line=LINE, align=PP_ALIGN.LEFT, radius=0.06)
    A.add(s, c, "fade", trig="after", dur=300)

s = slide(trans="push")
head(s, "Scrieti deschiderea mesei presei dvs.", 3)
cards(s, [("De ce conteaza", "Sub forta, placile se incovoaie peste gaura mesei si muchia taietoare se muta fata de poanson."),
          ("Ce verifica programul", "Mutarea sa ramana sub jumatate din jocul pe parte. Altfel apare atentionare."),
          ("Ce alege singur", "Grosimea placii de baza de jos, de la 30 la 100 mm."),
          ("Ce scrieti dvs.", "Etapa 4, Deschiderea mesei: 600 sau 800x500; 0 pentru masa plina."),
          ("Poansoanele subtiri", "Se verifica la flambaj. Jocul ghidajului presei nu intra in calcul.")])

s = slide(trans="push")
head(s, "Scoateti desenele de executie", 4)
at = ecran(s, "fc_desene", 0.90)
todo(s, [("Planse de executie (PDF)", "Ansamblu, sectiune, lista de piese si planse cotate."),
         ("Fisiere DXF + fisa de calcul", "Cate un DXF pentru fiecare placa si poanson."),
         ("Proiectul .stanta", "Se deschide si in Stanta Studio."),
         ("Documentul FreeCAD", "Pastreaza modelul 3D si toate setarile.")], w=3.95, gap=1.25)
D5 = at, s

s = slide()
head(s, "Asa arata plansele")
pic(s, "fc_ansamblu", 0.6, 1.5, 6.05, 4.6)
pic(s, "fc_placa", 6.75, 1.5, 6.05, 4.6)
for x, t in ((0.6, "Ansamblul, cu sectiunea si vederile"), (6.75, "Placa taietoare, cu gauri si tabel de pozitii")):
    txt(s, x, 6.2, 6.05, 0.5, t, 17, NAVY, True, align=PP_ALIGN.CENTER)

s = slide()
head(s, "Merge si pentru tole de motor")
pic(s, "fc_tola_pasi", 0.6, 1.5, 6.05, 3.9, (0.185, 0.36, 0.735, 0.70))
pic(s, "fc_tola_3d", 6.75, 1.5, 6.05, 3.9, (0.185, 0.16, 0.735, 0.94))
cards(s, [("Etapa 1, Exemple, Tola de motor (stator + rotor)",
           "5 pasi, 75 de operatii. Cele 36 de crestaturi se trag toate odata. Tola proprie se incarca din DXF.")], y=5.65, h=0.95)

s = slide(trans="push")
head(s, "Simulati si o stanta proiectata separat")
at = ecran(s, "fc_extern")
todo(s, [("Deschideti fisierul .FCStd", "Simularea e scrisa in el; panoul porneste singur in workbench-ul Stante."),
         ("Unghi", "Trageti cursorul si opriti berbecul in orice punct al cursei."),
         ("Sectiune", "Taie stanta cu un plan: se vad piesele pline din interior."),
         ("Forta de acum", "Fata de forta presei, in fiecare moment al cursei.")], w=3.95, gap=1.25)

# ---------------------------------------------------------------- mai tarziu, probleme, verificari
s = slide()
head(s, "Continuati alta data o stanta salvata")
cards(s, [("Deschideti fisierul", "In FreeCAD: File, Open, apoi fisierul .FCStd salvat la etapa 5."),
          ("Alegeti Stante din lista de sus", "Apoi apasati butonul etapei la care vreti sa reveniti, de exemplu 3."),
          ("Modificati", "Piesa, materialul, pasii mutati si celelalte setari sunt cele salvate."),
          ("Reconstruiti", "Daca ati schimbat ceva, etapa 4 reface stanta 3D dupa noile valori."),
          ("Stanta noua", "Primul buton din bara Stante incepe alta stanta, in alt document.")])

s = slide()
head(s, "Daca ceva nu merge")
cards(s, [("Stante nu apare in lista", "Inchideti FreeCAD, porniti din nou Instaleaza_FreeCAD.bat, apoi FreeCAD."),
          ("„Workbench-ul nu gaseste folderul Stanta Studio”", "Folderul a fost mutat. Porniti Instaleaza_FreeCAD.bat din locul nou."),
          ("„Nu exista niciun contur inchis in desen”", "Conturul piesei are un capat nelegat. Inchideti-l in desenul DXF."),
          ("Butonul Inainte este gri", "Cititi caseta rosie din panou: lipseste piesa sau o valoare e gresita."),
          ("Ati inchis panoul", "Apasati butonul 1 - 5 din bara Stante. Nu se pierde nimic.")])

s = slide()
head(s, "Inainte sa dati stanta in executie")
cards(s, [("Caseta galbena", "Cititi fiecare atentionare si decideti."),
          ("Materialul tablei", "Rezistentele din tabel sunt orientative; verificati materialul real."),
          ("Jocul de taiere", "Pentru tabla electrotehnica de 0,5 mm: 0,025 mm pe parte."),
          ("Presa", "Forta nominala peste presa recomandata; deschiderea mesei scrisa la etapa 4."),
          ("Poansoanele subtiri", "Cele fara surub sunt presate: verificati sa nu fie smulse la extragere.")])

s = slide(True)
txt(s, 0.7, 1.2, 11.9, 0.9, "Faceti acum prima stanta", 38, WHITE, True, "Cambria")
for i, (a, b) in enumerate([("1  Porniti", "FreeCAD, apoi Stante din lista"), ("2  Exemplu", "Exemple, Placa cu gauri"),
                            ("3  Inainte", "Pana la etapa 4, Stanta 3D"), ("4  Planse", "Etapa 5, Planse de executie")]):
    c1 = box(s, 0.75 + i * 3.0, 2.7, 2.8, 1.9, "1D3B57", [[(a, {"size": 21, "color": ORANGE})],
                                                        [(b, {"size": 15, "color": ICE, "bold": False})]])
    A.add(s, c1, "zoom", trig="after", dur=300)
txt(s, 0.7, 5.2, 11.9, 0.9, "Manualul complet: ultimul buton din bara Stante.", 18, ICE)

marks(D5[1], D5[0], [(PX, 0.595), (PX, 0.63), (PX, 0.662), (PX, 0.695)])
save("Prezentare_Stante_FreeCAD.pptx", "Stante in FreeCAD - instalare si utilizare")
