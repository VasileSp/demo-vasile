"""Varianta PORTABILA a DXF Manager: un folder care merge pe orice calculator cu Windows, fara Python.

Rulare (din folderul proiectului):
    python portabil\\build_portabil.py              varianta DOAR DXF (implicit; la fel ca --doar-dxf)
    python portabil\\build_portabil.py --complet    varianta COMPLETA: DXF Manager + Stanta (stanta.py)

Rezultat:  Desktop\\DXF_Manager_Portabil\\           (doar DXF; + DXF_Manager_Portabil.zip langa el)
           Desktop\\DXF_Manager_Portabil_Complet\\   (complet; + .zip): in plus butonul Stanta,
               manual\\Manual_Stanta.pdf, manual\\Prezentare_Stanta.pptx, exemple\\exemplu_stanta.dxf
Varianta doar DXF se compileaza cu --exclude-module stanta: programul vede ca modulul lipseste si nu arata
butonul Stanta, nici tutorialul lui (load_stanta() in dxf_manager.py). Ambele variante din acelasi cod.
    DXF_Manager.exe          programul (dublu-click)
    biblioteci\\              Python + toate bibliotecile (nu se umbla in el)
    date\\desene.db           baza de desene
    date\\desene\\            DXF-urile din baza
    export\\                  PDF-urile si notele de comanda exportate
    manual\\                  Manual_DXF_Manager.pdf + Istoric_modificari.txt
    exemple\\                 exemplu_flansa.dxf
    CITESTE.txt              ce este fiecare lucru

La o reconstruire, baza si desenele din folderul portabil NU se suprascriu (se inlocuiesc doar programul,
bibliotecile, manualul si exemplele). Prima data, baza si desenele se copiaza din Desktop\\DXF_Manager
(copia de lucru), daca exista, altfel din proiect.
"""
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DESKTOP = os.path.join(os.path.expanduser("~"), "Desktop")
LIVE = os.path.join(DESKTOP, "DXF_Manager")                # copia de lucru (programul + desenele utilizatorului)
COMPLET = "--complet" in sys.argv                        # altfel: doar DXF (implicit / --doar-dxf)
DEST = os.path.join(DESKTOP, "DXF_Manager_Portabil" + ("_Complet" if COMPLET else ""))
WORK = os.path.join(os.path.dirname(REPO), "_build_portabil" + ("_complet" if COMPLET else ""))   # intermediare (in afara git)

CITESTE = """DXF Manager - varianta portabila
================================

Pornire: dublu-click pe DXF_Manager.exe. Nu trebuie instalat nimic (nici Python).
Tot folderul se poate copia pe stick sau pe alt calculator cu Windows 10 / 11 si merge la fel.

Ce este in folder:
  DXF_Manager.exe      programul
  biblioteci\\          bibliotecile programului - NU stergeti si nu mutati nimic din el
  date\\desene.db       baza de desene (coduri, denumiri, destinatii)
  date\\desene\\        desenele DXF din baza
  export\\              PDF-urile si notele de comanda exportate (cate un subfolder cu data si ora)
  manual\\              Manual_DXF_Manager.pdf (si butonul Manual din program) + Istoric_modificari.txt
  exemple\\             un desen de proba (exemplu_flansa.dxf)
  simulator_fidia\\     simulatorul 3D al centrului Fidia (butonul Simulator 3D)

Copie de siguranta: copiati periodic tot folderul (sau macar folderul date\\) in alt loc.
Varianta portabila NU se sincronizeaza singura cu GitHub: desenele de aici sunt separate de
cele din Desktop\\DXF_Manager.
"""


def run_pyinstaller():
    os.makedirs(WORK, exist_ok=True)
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onedir",
           "--name", "DXF_Manager", "--contents-directory", "biblioteci",
           "--collect-data", "ezdxf", "--collect-submodules", "ezdxf",
           "--collect-submodules", "shapely", "--hidden-import", "PIL._tkinter_finder",
           # matplotlib incarca dinamic backend-urile de salvare (PDF-ul desenelor!) - PyInstaller nu le vede singur
           "--hidden-import", "matplotlib.backends.backend_pdf", "--hidden-import", "matplotlib.backends.backend_svg",
           "--hidden-import", "matplotlib.backends.backend_ps", "--hidden-import", "matplotlib.backends.backend_agg",
           "--distpath", os.path.join(WORK, "dist"), "--workpath", os.path.join(WORK, "build"),
           "--specpath", WORK]
    cmd += ["--hidden-import", "stanta"] if COMPLET else ["--exclude-module", "stanta"]
    cmd.append(os.path.join(REPO, "dxf_manager.py"))
    print("PyInstaller ...")
    r = subprocess.run(cmd, cwd=WORK)
    if r.returncode:
        sys.exit("EROARE: PyInstaller a esuat")
    return os.path.join(WORK, "dist", "DXF_Manager")


def assemble(built):
    os.makedirs(DEST, exist_ok=True)
    # programul + bibliotecile (se inlocuiesc complet)
    shutil.copy2(os.path.join(built, "DXF_Manager.exe"), os.path.join(DEST, "DXF_Manager.exe"))
    lib = os.path.join(DEST, "biblioteci")
    if os.path.isdir(lib):
        shutil.rmtree(lib)
    shutil.copytree(os.path.join(built, "biblioteci"), lib)
    # datele: numai daca nu exista deja (nu suprascriem desenele utilizatorului)
    date = os.path.join(DEST, "date")
    src_root = LIVE if os.path.isfile(os.path.join(LIVE, "desene.db")) else REPO
    if not os.path.isfile(os.path.join(date, "desene.db")):
        os.makedirs(date, exist_ok=True)
        if os.path.isfile(os.path.join(src_root, "desene.db")):
            shutil.copy2(os.path.join(src_root, "desene.db"), os.path.join(date, "desene.db"))
        if os.path.isdir(os.path.join(src_root, "desene")):
            shutil.copytree(os.path.join(src_root, "desene"), os.path.join(date, "desene"), dirs_exist_ok=True)
        print(f"Date copiate din {src_root}")
    else:
        print("Datele existente din folderul portabil au fost pastrate.")
    os.makedirs(os.path.join(date, "desene"), exist_ok=True)
    os.makedirs(os.path.join(DEST, "export"), exist_ok=True)
    # manualul, istoricul, exemplele
    man = os.path.join(DEST, "manual")
    os.makedirs(man, exist_ok=True)
    docs = [("manual", "Manual_DXF_Manager.pdf"), ("manual", "Istoric_modificari.txt")]
    if COMPLET:
        docs += [("manual", "Manual_Stanta.pdf"), ("prezentare", "Prezentare_Stanta.pptx")]
    for d, f in docs:
        p = os.path.join(REPO, d, f)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(man, f))
    for f in ("Manual_Stanta.pdf", "Prezentare_Stanta.pptx"):     # nu ramane din alta varianta
        if not COMPLET and os.path.isfile(os.path.join(man, f)):
            os.remove(os.path.join(man, f))
    vsrc = os.path.join(REPO, "voce")                              # vocea tutorialelor (mp3, tutoriale_voce.py)
    if os.path.isdir(vsrc):
        shutil.copytree(vsrc, os.path.join(DEST, "voce"), dirs_exist_ok=True)
    # simulatoarele 3D (butonul Simulator 3D din tab-ul Postprocesor): Fidia in ambele variante; Fermat doar in cea
    # completa (modelul 3D al masinii Fermat nu se distribuie in varianta doar DXF)
    for sd, want in (("simulator_fidia", True), ("simulator_fermat", COMPLET)):
        dst = os.path.join(DEST, sd)
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        src = os.path.join(REPO, sd)
        if want and os.path.isfile(os.path.join(src, "index.html")):
            os.makedirs(dst)
            for f in os.listdir(src):
                if f.endswith((".html", ".json", ".nc")):
                    shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
    ex = os.path.join(DEST, "exemple")
    os.makedirs(ex, exist_ok=True)
    for f in ["exemplu_flansa.dxf"] + (["exemplu_stanta.dxf"] if COMPLET else []):
        p = os.path.join(REPO, f)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(ex, f))
    if COMPLET:
        extra = ("\nVarianta COMPLETA: butonul Stanta (deasupra desenului, dreapta) proiecteaza stante progresive\n"
                 "de decupare plana. Manualul: manual\\Manual_Stanta.pdf; prezentarea: manual\\Prezentare_Stanta.pptx;\n"
                 "piesa de proba: exemple\\exemplu_stanta.dxf.\n")
    else:
        extra = "\nVarianta DOAR DXF (fara modulul Stanta si fara simulatorul Fermat).\n"
    extra += ("\nSimulator 3D Fidia: tab-ul Postprocesor -> butonul Simulator 3D (se deschide in browser; trebuie\n"
              "internet pentru biblioteca 3D). Fisierele lui sunt in simulator_fidia\\ - nu le mutati.\n")
    with open(os.path.join(DEST, "CITESTE.txt"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write(CITESTE + extra)


def make_zip():
    z = DEST + ".zip"
    if os.path.exists(z):
        os.remove(z)
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for dp, _, files in os.walk(DEST):
            for f in files:
                full = os.path.join(dp, f)
                zf.write(full, os.path.join(os.path.basename(DEST), os.path.relpath(full, DEST)))
    print("Arhiva:", z, f"({os.path.getsize(z) / 1e6:.0f} MB)")


if __name__ == "__main__":
    built = run_pyinstaller()
    assemble(built)
    if "--fara-zip" not in sys.argv:
        make_zip()
    print("Gata:", DEST)
