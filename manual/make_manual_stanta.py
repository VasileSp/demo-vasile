"""Manualul PDF al modulului Stanta (stanta.py) - separat de manualul DXF Manager.
   python make_manual_stanta.py            -> doar PDF (imaginile existente din img/)
   python make_manual_stanta.py --imagini  -> intai verificari_stanta.py (invizibil: verifica exemplul si
                                             face imaginile stanta_*.png), apoi PDF
Rezultat: Manual_Stanta.pdf aici si in Desktop\DXF_Manager (daca exista). Istoricul: Istoric_Stanta.txt.
Foloseste stilurile si unealtele din make_manual.py (aceeasi infatisare)."""
import os, sys, shutil, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_manual as MM                                       # noqa: E402
from make_manual import (K, B, P, STEPS, BOX, TABLE, IMG_, S, story, PageBreak, Paragraph, Spacer,
                         TableOfContents, cm, A4, colors)      # noqa: E402

OUT = os.path.join(HERE, "Manual_Stanta.pdf")
DESKTOP_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "DXF_Manager")
VERSIUNE = "1.1"
DATA = "08.12.2026"
ISTORIC = [
    ("1.1", "08.12.2026", "Numar de posturi (auto / 1 - 6); stanta cu un singur post (combinata) pentru presa automata "
                          "cu banda (Mossini: piesa ramane in matrita, tijele de ejectie -> aruncator -> transportor) "
                          "sau presa manuala (semifabricat individual pe 3 stifturi, piesa scoasa manual); forta "
                          "nominala a presei; Simulare pe curse (banda, poansoane, forta si excentricitatea pe cursa)."),
    ("1.0", "08.12.2026", "Prima editie: piesa din desen / fisier / baza, joc la taiere z = 0,01 c s sqrt(tau_f), "
                          "forte, centrul de presiune, banda (unghi, pas, punti, latime), max 6 pasi cu cutit de pas "
                          "si piloti, mutarea manuala a operatiilor; DXF placa taietoare / ghidare / poansoane / "
                          "banda si fisa PDF. Tutorial."),
]


def H1(t):
    """Capitol fara pagina noua (manualul e scurt); doar primul capitol incepe pe pagina noua."""
    MM._h1[0] += 1
    MM._h2[0] = 0
    if MM._h1[0] == 1:
        story.append(PageBreak())
    p = Paragraph(f"{MM._h1[0]}. {t}", S["h1"])
    p.toc_level = 0
    story.append(p)


def continut():
    story.append(Spacer(1, 3.5 * cm))
    story.append(Paragraph("Stanta", S["title"]))
    story.append(Paragraph("Stante de decupare plana (progresive si cu un singur post) - manual de utilizare", S["sub"]))
    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph("Joc la taiere  -  Forte  -  Banda si pasi  -  Placi si poansoane", S["sub"]))
    story.append(Spacer(1, 1.2 * cm))
    IMG_("stanta_banda.png", 15)
    story.append(Spacer(1, 1 * cm))
    story.append(Paragraph(f"Versiunea manualului {VERSIUNE}  -  {DATA}", S["sub"]))
    story.append(PageBreak())
    story.append(Paragraph("Cuprins", S["h1"]))
    toc = TableOfContents()
    toc.levelStyles = [S["toc1"], S["toc2"]]
    story.append(toc)
    H1("Despre program")
    P("Stanta este un modul al programului DXF Manager pentru proiectarea stantelor care fac piese PLANE: numai "
      "perforari si decupare, fara indoire - stante progresive cu cel mult 6 posturi sau stante combinate cu un "
      "singur post (de exemplu pentru tolele mari). Din conturul piesei calculeaza jocul la "
      "taiere, fortele, centrul de presiune, banda si impartirea pe pasi si scrie desenele DXF ale placilor si "
      "poansoanelor, planul benzii si o fisa PDF cu calculele.")
    H1("Pornire")
    STEPS(["Din DXF Manager: deschideti desenul piesei si apasati " + K("Stanta") + " (deasupra desenului, "
           "dreapta). Butonul exista doar in varianta cu modulul Stanta (fisierul " + B("stanta.py") + " langa "
           "program, respectiv varianta portabila COMPLETA).",
           "Separat, fara DXF Manager: " + K("python stanta.py piesa.dxf") + " (sau fara nume de fisier, apoi "
           + K("Fisier DXF...") + ").",
           "Butonul " + K("Manual") + " din fereastra deschide acest manual."], bullet=True)
    H1("Piesa")
    P("Piesa este desenul deschis: elementele selectate, iar daca nu e nimic selectat, tot desenul. Conturul inchis cel mai "
      "mare este conturul exterior (se decupeaza), contururile inchise din el sunt gaurile (se perforeaza). Contururile "
      "din afara piesei sau din interiorul unei gauri sunt ignorate (apare un mesaj). In fereastra, butoanele "
      + K("Din desenul curent") + ", " + K("Fisier DXF...") + " si " + K("Din baza...") + " schimba piesa.")
    H1("Material, grosime, joc si forte")
    TABLE([["Camp", "Ce inseamna"],
           ["Material", "Lista cu rezistenta la forfecare tau_f (N/mm2) si densitatea; ultima linie, <b>Alt material</b>, "
                        "permite scrierea lui tau_f de mana."],
           ["Grosime s", "Grosimea tablei, mm."],
           ["Coeficient c", "Jocul bilateral z = 0,01 x c x s x sqrt(tau_f); c = 1 pentru piese precise, pana la 1,5 "
                            "pentru forte mai mici si durabilitate mai mare. Jocul pe parte j = z / 2."],
           ["Extragere ke", "Forta de extragere a benzii de pe poansoane Fe = ke x F (0,02 - 0,12)."]], [3.2, 13.2])
    STEPS(["<b>Decupare</b> (conturul exterior): placa taietoare are cota piesei, poansonul este micsorat cu j pe parte.",
           "<b>Perforare</b> (gauri): poansonul are cota gaurii, deschiderea din placa taietoare este marita cu j pe parte.",
           "<b>Forta de taiere</b> F = L x s x tau_f (L = lungimea taiata de toate poansoanele la o cursa); presa "
           "recomandata = 1,3 x (F + Fe).",
           "<b>Centrul de presiune</b> = centrul de greutate al tuturor muchiilor taietoare, in pozitia lor din placa; "
           "aici se pune axa cepului. Placile se deseneaza centrate pe el, cu originea (0, 0) in axa cepului."], bullet=True)
    H1("Banda si pasii")
    P("Campurile cu <b>auto</b> sunt calculate; se poate scrie si o valoare. Puntea dintre piese a si puntea laterala b "
      "vin dintr-un tabel dupa grosime. Unghiul piesei pe banda se alege automat (0 - 175 grade, din 5 in 5) astfel "
      "incat suprafata de banda pe piesa (p x B) sa fie cea mai mica. Pasul p este distanta minima intre doua piese "
      "vecine la care puntea este cel putin a (verificata exact, si pentru piesele care se intrepatrund). Latimea benzii "
      "B = inaltimea piesei + 2 b + latimea cutitului de pas.")
    STEPS(["<b>Cutit de pas</b> (bifat implicit): in pasul 1 taie marginea benzii pe lungimea unui pas; treapta "
           "ramasa opreste banda la fiecare cursa.",
           "<b>Piloti</b> (bifat implicit): cele mai departate doua gauri rotunde perforate inainte (Ø >= 3 mm si >= 1,5 s) "
           "primesc cate un pilot in poansonul de decupare, cu diametrul putin mai mic decat gaura; ei centreaza banda.",
           "<b>Repartizarea automata</b>: perforarile (cele mari intai) intra in primul pas in care deschiderea lor din "
           "placa taietoare este la cel putin <b>peretele minim</b> (implicit max(2 s, 3 mm)) de celelalte deschideri; "
           "decuparea vine in pasul urmator (sau mai tarziu, cu pas gol, daca ar fi prea aproape).",
           "<b>Mutarea manuala</b>: alegeti o operatie in tabelul de jos si apasati " + K("Pas - 1") + " sau "
           + K("Pas + 1") + ". Daca o perforare ajunge in pasul decuparii, decuparea trece automat in pasul urmator. "
           + K("Repartizare automata") + " reface impartirea programului."], bullet=True)
    TABLE([["Camp", "Ce face"],
           ["Numar de posturi", "<b>auto</b> = cate posturi trebuie (cele mai putine). <b>2 - 6</b> = decuparea se pune pe "
                                "ultimul post cerut (posturile libere raman pasi goi); daca operatiile au nevoie de mai "
                                "multe posturi apare o eroare. <b>1</b> = stanta combinata (capitolul urmator)."],
           ["Forta nominala presa", "Optional, in kN: daca forta recomandata o depaseste, apare un avertisment."]],
          [4.2, 12.2])
    IMG_("stanta_banda.png", 15, "Planul benzii pentru piesa exemplu: la fiecare pas contururile taiate pana acolo "
         "(colorat = taiat in acel pas), pilotii (portocaliu), cutitul de pas (rosu), CP = centrul de presiune si "
         "scheletul de deseu dupa ultimul pas.")
    H1("Stanta cu un singur post (combinata)")
    P("Cu <b>Numar de posturi = 1</b> perforarile si decuparea se fac la aceeasi cursa, in acelasi loc: jos sta "
      "<b>poansonul-matrita</b> (exterior = piesa - j, gaurile = gaura + j, prin ele cad deseurile), sus <b>matrita</b> "
      "(deschiderea = cota piesei) cu <b>aruncatorul</b> in ea si poansoanele de perforare ghidate de aruncator. Nu sunt "
      "cutit de pas si piloti. Peretele minim (implicit max(1,5 s, 2 mm)) se verifica in poansonul-matrita: intre gauri "
      "si de la gauri pana la conturul exterior. Campul <b>Presa (pentru 1 post)</b> alege cum se lucreaza:")
    TABLE([["Presa", "Cum se lucreaza", "Ce calculeaza programul"],
           ["Automata, cu banda (Mossini 300 / 500)",
            "Banda avanseaza cu pasul p. Piesa taiata ramane sus, in matrita; la revenire tijele de ejectie ale presei "
            "lovesc aruncatorul (rigid) si piesa este aruncata pe banda transportoare, spre evacuare.",
            "Banda (latime, pas, folosire) ca la stanta progresiva, fara cutit. Forta aruncatorului Fa = ke x F decupare "
            "este data de tijele presei la revenire: NU se aduna la forta de taiere."],
           ["Manuala, semifabricat individual",
            "Se pune o bucata de tabla (semifabricat) pe 3 stifturi, presa taie o piesa, piesa se scoate manual (aruncatorul "
            "elastic - arcuri / cauciuc - o impinge afara la revenire), apoi se scoate rama de deseu.",
            "Semifabricatul = gabaritul piesei + b de jur imprejur (rotunjit la 1 mm), la unghiul cu cel mai mic "
            "semifabricat; folosirea materialului; 3 stifturi Ø6. Aruncatorul elastic se comprima la taiere: Fa SE ADUNA "
            "la forta presei."]], [3.4, 6.5, 6.5])
    IMG_("stanta_semifabricat.png", 11, "Presa manuala: semifabricatul 68 x 33 al piesei exemplu, cu cele 3 stifturi de "
         "asezare (doua pe latura lunga, unul pe latura scurta).")
    P("Fisierele stantei combinate: " + B("matrita.dxf") + " (placa de sus, cu deschiderea piesei), " +
      B("poanson_matrita.dxf") + ", " + B("aruncator.dxf") + " (exterior = piesa - 0,1 mm pe parte, gaurile = cota "
      "poansoanelor de perforare), " + B("poansoane.dxf") + " (doar poansoanele de perforare), " + B("banda.dxf") +
      " sau " + B("semifabricat.dxf") + " si fisa PDF. Originea tuturor = axa cepului.")
    H1("Simulare")
    P("Butonul " + K("Simulare") + " deschide o fereastra in care stanta lucreaza cursa cu cursa: banda (sau "
      "semifabricatul) avanseaza, poansoanele care taie la cursa respectiva se coloreaza in rosu, piesa decupata cade "
      "prin placa (progresiva), ramane in matrita si este aruncata pe banda transportoare (presa automata) sau este "
      "scoasa manual (presa manuala). Jos, forta pe fiecare cursa si linia presei recomandate.")
    STEPS([K("Cursa urmatoare") + " = o cursa animata; " + K("Porneste") + " / " + K("Opreste") + " = curse una dupa "
           "alta; " + K("De la inceput") + " = cursa 1; viteza lenta / normala / rapida.",
           "La stanta progresiva primele curse taie mai putin (banda n-a ajuns la toate posturile): forta e mai mica si "
           "centrul de presiune al cursei (x albastru) nu e in axa cepului (+ rosu) - titlul arata <b>excentricitatea</b>; "
           "prima piesa buna iese la cursa egala cu postul decuparii.",
           "Bara de sus arata cursa, cate operatii taie, forta, excentricitatea si cate piese sunt gata."], bullet=True)
    IMG_("stanta_simulare.png", 14, "Simulare, stanta progresiva a exemplului: cursa 2, toate poansoanele taie, prima "
         "piesa cade prin placa; jos forta pe curse (cursa 1 = doar perforari + cutit).")
    IMG_("stanta_combinata.png", 14, "Simulare, stanta cu un singur post pe presa automata: piesa ramasa in matrita este "
         "aruncata de tijele de ejectie pe banda transportoare.")
    H1("Rezultate si fisiere")
    P("Panoul din stanga arata jocul, fortele, banda, centrul de presiune si placile; mesajele rosii sunt avertismente "
      "(pereti prea subtiri in placa sau in piesa, poansoane prea solicitate - efort peste 1800 N/mm2, lipsa pilotilor). "
      "Placa taietoare: grosimea H = cbrt(0,1 F) rotunjita la o valoare uzuala, marginea dintre deschideri si "
      "marginea placii cel putin 1,5 H (minim 20 mm). " + K("Export DXF + PDF...") + " creeaza subfolderul "
      + B("stanta_&lt;piesa&gt;") + " cu:")
    TABLE([["Fisier", "Continut"],
           ["placa_taietoare.dxf", "Placa cu deschiderile (jocul inclus), dimensiunile placii, axa cepului in 0, 0."],
           ["placa_ghidare.dxf", "Aceeasi placa, deschiderile la cota poansoanelor, pilotii si canalul benzii punctat."],
           ["poansoane.dxf", "Fiecare poanson separat, cu pasul, cota si pozitia fata de axa cepului; pilotii in "
                             "poansonul de decupare."],
           ["banda.dxf", "Planul benzii cu pasii, cotele p si B, centrul de presiune."],
           ["fisa_calcul.pdf", "Toate calculele, operatiile pe pasi, planul benzii si placa taietoare."]], [4.2, 12.2])
    IMG_("stanta_placa.png", 9, "Placa taietoare a exemplului (+ = axa cepului).")
    H1("Tutorial: stanta pentru piesa exemplu")
    STEPS(["Tutoriale (F1) -> Masina -> <b>Stanta progresiva de decupare</b> -> Demonstratie: pe un desen nou "
           "apare piesa exemplu - placuta 65 x 30 mm cu un capat rotunjit R15, gauri Ø10 si Ø6 si o gaura "
           "dreptunghiulara 10 x 6 (aceeasi piesa e si in fisierul exemplu_stanta.dxf).",
           "Apasati " + K("Stanta") + ". Cu OL37 si s = 1,5: joc z = 0,26 mm (j = 0,13), piesa asezata la 90 de grade, "
           "pas 31,2 mm, banda 69,5 mm, folosire 77,8%, 2 pasi (perforari + cutit de pas, apoi decupare), F = 131,44 kN, "
           "presa recomandata 182,8 kN, 2 piloti (in gaurile Ø10 si Ø6), placa taietoare 145 x 150 x 25 mm.",
           "Scrieti 0 la <b>Unghi piesa</b> si apasati " + K("Calculeaza") + ": pasul devine 66,2 mm si banda 34,5 mm "
           "(consum mai mare). Scrieti din nou auto.",
           "Alegeti in tabel <b>P2 Perforare 2</b> si apasati " + K("Pas + 1") + ": gaura dreptunghiulara trece in pasul 2, "
           "decuparea in pasul 3. " + K("Repartizare automata") + " revine la 2 pasi.",
           "La <b>Numar de posturi</b> alegeti 1: stanta combinata pentru presa automata - toate operatiile in postul 1, "
           "banda 68 mm fara cutit de pas, presa recomandata 162,4 kN. La <b>Presa</b> alegeti Manuala: semifabricat "
           "68 x 33 mm, folosire 75,2%, presa recomandata 169,6 kN (cu aruncatorul elastic).",
           K("Simulare") + ": apasati " + K("Cursa urmatoare") + " de cateva ori, apoi " + K("Porneste") + ".",
           K("Export DXF + PDF...") + ": alegeti folderul; deschideti fisa PDF si fisierele DXF in DXF Manager."])
    BOX("Valorile tau_f si punti sunt orientative. Verificati la sculer jocul ales (c), forta presei si grosimea placilor; "
        "pentru piese foarte precise reduceti c, pentru durabilitate mai mare a muchiilor cresteti-l.", "warn")



class Doc(MM.Doc):
    def __init__(self, fn):
        super().__init__(fn)
        self.title = "Stanta - Manual de utilizare"

    def deco(self, c, doc):
        if doc.page == 1:
            return
        c.saveState()
        c.setFont("Arial", 8)
        c.setFillColor(colors.HexColor("#666666"))
        c.drawString(2.2 * cm, A4[1] - 1.2 * cm, "Stanta - Manual de utilizare")
        c.drawRightString(A4[0] - 2.2 * cm, A4[1] - 1.2 * cm, f"versiunea {VERSIUNE} - {DATA}")
        c.setStrokeColor(colors.HexColor("#c8d0da"))
        c.line(2.2 * cm, A4[1] - 1.35 * cm, A4[0] - 2.2 * cm, A4[1] - 1.35 * cm)
        c.drawCentredString(A4[0] / 2, 1 * cm, str(doc.page))
        c.restoreState()


def write_log():
    import textwrap
    lines = ["Stanta - istoricul modificarilor", "=" * 32,
             f"Versiunea curenta: {VERSIUNE} ({DATA}). Cele mai noi modificari sunt primele.", ""]
    for ver, dt, txt in ISTORIC:
        lines.append(f"v{ver}  -  {dt}")
        lines += textwrap.wrap(txt, 100, initial_indent="    ", subsequent_indent="    ")
        lines.append("")
    path = os.path.join(HERE, "Istoric_Stanta.txt")
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(lines))
    print("Istoric:", path)


def main():
    write_log()
    if "--imagini" in sys.argv:
        r = subprocess.run([sys.executable, os.path.join(HERE, "verificari_stanta.py")])
        if r.returncode:
            print("ATENTIE: unele verificari ale stantei au esuat - vezi mesajele de mai sus")
    continut()
    Doc(OUT).multiBuild(story)
    print("Manual:", OUT)
    if os.path.isdir(DESKTOP_DIR):
        shutil.copy(OUT, os.path.join(DESKTOP_DIR, os.path.basename(OUT)))
        print("Copiat:", os.path.join(DESKTOP_DIR, os.path.basename(OUT)))


if __name__ == "__main__":
    main()
