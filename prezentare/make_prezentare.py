"""Prezentarea de utilizare Stanta Studio -> Prezentare_Stanta_Studio.pptx langa program.

    python prezentare/make_prezentare.py

Capturile vin din manual/img (python manual/imagini.py). Arata doar ce face programul acum. Nu editati .pptx de mana.
Animatiile (anim.py) pornesc singure si merg si in PowerPoint 2007."""
from comun import *                # noqa: F401,F403,E402

# ---------------------------------------------------------------- 1. titlu
s = slide(True)
txt(s, 0.7, 1.75, 5.7, 1.0, "Stanta Studio", 54, WHITE, True, "Cambria")
txt(s, 0.7, 2.85, 5.4, 1.3, "De la desenul piesei la stanta de decupare, in 5 etape", 24, ICE)
box(s, 0.75, 4.5, 3.9, 0.5, ORANGE, f"Ghid de utilizare  |  versiunea {app.VERSIUNE}", 15, NAVY, radius=0.5)
txt(s, 0.7, 5.2, 5, 0.4, f"{app.DATA_VERSIUNE}   {app.AUTOR}", 13, "8FA3B8")
pic(s, "3d", 6.6, 1.3, 6.2, 4.9)

# ---------------------------------------------------------------- 2. etapele
s = slide()
head(s, "Lucrul merge pe 5 etape")
D = [("Alegeti desenul, materialul si grosimea", "Programul recunoaste gaurile si conturul"),
     ("Alegeti asezarea piesei pe tabla", "Programul propune varianta cu cel mai putin deseu"),
     ("Acceptati pasii sau mutati poansoanele", "Programul propune cei mai putini pasi"),
     ("Verificati stanta si porniti simularea", "Placile, poansoanele si suruburile sunt deja asezate"),
     ("Exportati desenele si fisa de calcul", "DXF, PDF si proiect FreeCAD")]
for i, (a, b) in enumerate(D):
    y = 1.45 + i * 1.07
    c1 = box(s, 0.6, y, 2.6, 0.9, BLUE, f"{i + 1}  {STAGES[i]}", 20)
    c2 = box(s, 3.35, y, 9.4, 0.9, WHITE, [[(a, {"size": 19, "color": NAVY})],
                                           [(b, {"size": 14, "color": GRAY, "bold": False})]], line=LINE,
             align=PP_ALIGN.LEFT, radius=0.08)
    A.add(s, c1, "fade", trig="after", dur=250)
    A.add(s, c2, "wipe", trig="with", dur=350, dir="l")

# ---------------------------------------------------------------- 3. fereastra
s = slide()
head(s, "Fereastra: setarile in stanga, desenul in dreapta")
_, at = pic(s, "pasi", 4.55, 1.45, 8.3, 5.4)
todo(s, [("Etapele", "Click pe o etapa sau butonul Inainte."), ("Setarile etapei", "Doar ce este necesar la pasul acesta."),
         ("Avansat", "Joc, punti, pereti. Lasate inchise, raman calculate."),
         ("Rezultat si verificari", "Forta, presa, atentionari."), ("Desenul", "Rotita mareste, butonul drept deplaseaza.")],
     y=1.6)
for n, (fx, fy) in enumerate(((0.33, 0.085), (0.245, 0.206), (0.245, 0.303), (0.245, 0.39), (0.63, 0.40)), 1):
    mark(s, *at(fx, fy), n)

# ---------------------------------------------------------------- 4 - 8. etapele pe rand
s = slide(trans="push")
head(s, "Deschideti desenul si alegeti materialul", 0)
_, at = pic(s, "piesa", 4.55, 1.6, 8.3, 5.3)
todo(s, [("Deschide desenul (DXF)", "Sau trageti fisierul peste fereastra."),
         ("Material si grosime", "Jocul si rezistenta se iau din tabel."),
         ("Verificati piesa", "Dimensiunile si gaurile recunoscute."),
         ("Inainte: Banda", "Stanta este deja calculata.")])
STEP1 = at

s = slide(trans="push")
head(s, "Alegeti asezarea pe banda", 1)
_, at2 = pic(s, "banda", 4.55, 1.6, 8.3, 5.3)
todo(s, [("Varianta cu stea", "Foloseste cea mai multa tabla; este deja aleasa."),
         ("Alta varianta", "Un click o aplica: alt unghi, alta latime de banda."),
         ("Piloti si cutit de pas", "Lasati bifate, daca presa nu are alimentator precis.")])

s = slide(trans="push")
head(s, "Mutati un poanson: il trageti in alt pas", 2)
C = (0.264, 0.118, 1.0, 0.732)
_, _q = pic(s, "tragere", 0.6, 1.65, 6.0, 3.6, C)
_, _q = pic(s, "tragere_rosu", 6.75, 1.65, 6.0, 3.6, C)
for x, c, a, b in ((0.6, GREEN, "Verde: se poate", "La eliberare, stanta se recalculeaza singura."),
                   (6.75, RED, "Rosu: nu se poate", "Scrie si motivul. La eliberare nu se schimba nimic.")):
    b_ = box(s, x, 5.4, 6.0, 0.8, WHITE, [[(a, {"size": 18, "color": c})], [(b, {"size": 14, "color": GRAY, "bold": False})]],
             line=c, radius=0.1)
    A.add(s, b_, "fade", trig="after", dur=300)
txt(s, 0.6, 6.35, 12.2, 0.6, "Portocaliu: se poate, dar perete subtire in placa.  „Anuleaza mutarea” da inapoi, "
    "„Propunerea programului” revine la optim.", 15, DARK, align=PP_ALIGN.CENTER)

s = slide(trans="push")
head(s, "Priviti stanta 3D si porniti simularea", 3)
_, at4 = pic(s, "simulare", 4.55, 1.6, 8.3, 5.3)
todo(s, [("Simulare", "Banda avanseaza, stanta taie; piesa cade dupa cate curse o tine gura activa."),
         ("Deschidere si vederi", "Ridicati partea de sus sau faceti-o transparenta."),
         ("Forta pe cursa", "Se compara cu presa recomandata."),
         ("Coloane si placa taietoare", f"Implicit: 2 coloane, placa de {sc.fnum(sc.HD_PRACTIC)} mm.")])

s = slide(trans="push")
head(s, "Verificati desenele si exportati", 4)
_, at5 = pic(s, "desene", 4.55, 1.6, 8.3, 5.3)
todo(s, [("Alegeti desenul din lista", "Banda, placile, poansoanele, sectiunea."),
         ("Fisa de calcul", "Joc, forte, presa, constructie."),
         ("Export DXF + fisa PDF", "Un DXF pentru fiecare piesa si documentatia A4."),
         ("Proiect FreeCAD", "Model 3D si planse; cere FreeCAD instalat.")])

# ---------------------------------------------------------------- 9. tole
s = slide()
head(s, "Tolele de motor: crestaturile se muta toate odata")
pic(s, "tola_mutat", 0.6, 1.4, 7.9, 5.4)
todo(s, [("Tola motor / Tola E, I", "In etapa Piesa: tola se face din parametri."),
         ("5 pasi propusi", "Rotorul si statorul ies din aceeasi banda."),
         ("Grupul se trage impreuna", "Aici: 36 de crestaturi, cu un singur gest."),
         ("Crestare cu divizare", "Meniul Tole, pentru serii mici.")], x=8.75, y=1.6, w=4.1)

# ---------------------------------------------------------------- 10. inainte de executie
s = slide()
head(s, "Inainte sa dati stanta in executie")
R = [("Fara erori la Verificari", "Rosu opreste exportul. Maro se citeste si se decide."),
     ("Materialul tablei", "Valorile din tabel sunt orientative; la alt material scrieti rezistenta."),
     ("Jocul de taiere", "Se vede in rezultat. Pentru tabla electrotehnica de 0,5 mm: 0,05 mm total."),
     ("Presa", "Forta nominala trebuie sa fie peste presa recomandata."),
     ("Poansoanele subtiri", "Cele fara surub sunt presate: verificati sa nu fie smulse la extragere.")]
for i, (a, b) in enumerate(R):
    y = 1.5 + i * 1.04
    c1 = box(s, 0.6, y, 12.15, 0.88, WHITE, [[(a, {"size": 19, "color": NAVY})],
                                             [(b, {"size": 15, "color": GRAY, "bold": False})]], line=LINE,
             align=PP_ALIGN.LEFT, radius=0.08)
    A.add(s, c1, "fade", trig="after", dur=300)

# ---------------------------------------------------------------- 11. final
s = slide(True)
txt(s, 0.7, 1.2, 11.9, 0.9, "Incercati acum cu piesa exemplu", 38, WHITE, True, "Cambria")
for i, (a, b) in enumerate([("Porniti", "Dublu-click pe Stanta_Studio.bat"), ("Piesa exemplu", "Butonul din etapa 1"),
                            ("Inainte", "Parcurgeti cele 5 etape"), ("Salvati", "Ctrl+S pastreaza proiectul .stanta")]):
    c1 = box(s, 0.75 + i * 3.0, 2.7, 2.8, 1.9, "1D3B57", [[(a, {"size": 21, "color": ORANGE})],
                                                        [(b, {"size": 15, "color": ICE, "bold": False})]])
    A.add(s, c1, "zoom", trig="after", dur=300)
txt(s, 0.7, 5.2, 11.9, 0.9, "Manualul complet: tasta F1 sau butonul Manual din program.", 18, ICE)

# marcajele numerotate ale etapelor 1, 2, 4, 5 (fractii din captura)
sl = list(prs.slides)
for sld, at_, pts in ((sl[3], STEP1, ((0.24, 0.193), (0.245, 0.343), (0.60, 0.25), (0.245, 0.955))),
                      (sl[4], at2, ((0.245, 0.215), (0.245, 0.30), (0.245, 0.476))),
                      (sl[6], at4, ((0.29, 0.18), (0.625, 0.18), (0.60, 0.87), (0.02, 0.207))),
                      (sl[7], at5, ((0.24, 0.32), (0.245, 0.19), (0.02, 0.466), (0.245, 0.492)))):
    for n, (fx, fy) in enumerate(pts, 1):
        mark(sld, *at_(fx, fy), n)

save("Prezentare_Stanta_Studio.pptx", "Stanta Studio - ghid de utilizare")
