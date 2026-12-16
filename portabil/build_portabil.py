"""Varianta PORTABILA a DXF Manager: un folder care merge pe orice calculator cu Windows, fara Python.

Rulare (din folderul proiectului):
    python portabil\\build_portabil.py              varianta DOAR DXF (implicit; la fel ca --doar-dxf)
    python portabil\\build_portabil.py --complet    varianta COMPLETA: DXF Manager + Stanta (stanta.py)
    python portabil\\build_portabil.py --laser      varianta DXF LASER: fara postprocesor, simulatoare si stanta
                                                  (Desktop\\DXF_Laser\\, DXF_Laser.exe, titlul "DXF Laser")
    python portabil\\build_portabil.py --minim      varianta MINIMA "DXF Manager Lite" (pentru trimis, ex. Facebook):
                                                  fara postprocesor, simulatoare, stanta, forta de stantare,
                                                  manual si voce; baza de desene GOALA (desenele firmei nu
                                                  pleaca); biblioteci mari scoase (pymupdf -> pypdf, pandas...)
                                                  (Desktop\\DXF_Manager_Lite\\ + .zip)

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
LASER = "--laser" in sys.argv and not COMPLET            # DXF Laser: fara postprocesor / simulatoare / stanta
MINIM = "--minim" in sys.argv and not COMPLET and not LASER   # DXF Manager Lite: cat mai mic, fara date
EXE = "DXF_Laser" if LASER else "DXF_Manager_Lite" if MINIM else "DXF_Manager"
DEST = os.path.join(DESKTOP, "DXF_Laser" if LASER else "DXF_Manager_Lite" if MINIM else
                    "DXF_Manager_Portabil" + ("_Complet" if COMPLET else ""))
WORK = os.path.join(os.path.dirname(REPO), "_build_portabil" + ("_complet" if COMPLET else "_laser" if LASER else
                                                                 "_minim" if MINIM else ""))
# bibliotecile instalate pe calculator pe care programul NU le foloseste (PyInstaller le-ar lua prin dependinte
# optionale) - scoase din varianta Lite; pymupdf (94 MB) e inlocuit de pypdf la unirea PDF-urilor
MINIM_EXCLUDE = ["pymupdf", "fitz", "pymupdf4llm", "pymupdf_layout", "pandas", "pyarrow", "lxml", "scipy",
                 "IPython", "jupyter", "notebook", "PySide6", "PyQt5", "PyQt6", "shiboken6", "pyvista", "pyvistaqt",
                 "vtk", "vtkmodules", "build123d", "OCP", "jinja2", "docutils", "sphinx", "pytest", "numba",
                 "sklearn", "sympy", "cv2", "tornado", "zmq", "edge_tts", "aiohttp", "pptx", "docx", "pygments",
                 "babel", "botocore", "boto3", "h5py", "tables", "xarray", "dask", "pyinstaller", "PyInstaller",
                 "tkinter.test", "pydoc_data", "lib2to3", "test", "matplotlib.tests", "numpy.tests",
                 "stanta", "atelier3d", "calc3d", "ssl", "_ssl", "_hashlib"]
# fisiere sterse din biblioteci\ dupa compilare in varianta Lite (programul nu le foloseste): imagini AVIF / WebP,
# sursele C ale ezdxf, fonturile matplotlib Serif / Mono / Computer Modern, datele de exemplu, OpenSSL (hashlib
# foloseste atunci variantele lui interne)
MINIM_PRUNE = ["PIL/_avif*.pyd", "PIL/_webp*.pyd", "ezdxf/acc/*.c", "ezdxf/acc/*.pyx", "ezdxf/acc/*.pxd",
               "ezdxf/acc/*.h", "ezdxf/acc/*.hpp", "ezdxf/acc/*.cpp", "matplotlib/mpl-data/fonts/ttf/DejaVuSerif*",
               "matplotlib/mpl-data/fonts/ttf/DejaVuSansMono*", "matplotlib/mpl-data/fonts/ttf/cm*.ttf",
               "matplotlib/mpl-data/sample_data", "libssl-3*.dll", "libcrypto-3*.dll", "_ssl.pyd", "_hashlib.pyd"]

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

CITESTE_MINIM = """DXF Manager Lite
================

Program gratuit pentru desene DXF: vizualizare, desenare si modificare (mini-CAD), cotare, baza de desene,
export PDF la scara cu cartus, nota de comanda, tabel de gauri, macro-uri (roti dintate, roti pentru lant,
caneluri, alezaje cu pana, poligoane).

Pornire: dezarhivati tot folderul (click dreapta pe arhiva -> Extragere totala), apoi dublu-click pe
DXF_Manager_Lite.exe. Nu trebuie instalat nimic. Merge pe Windows 10 / 11 (64 biti).
La prima pornire Windows poate afisa "Windows a protejat PC-ul" (programul nu e semnat digital):
apasati "Mai multe informatii" -> "Executati oricum".

Ce este in folder:
  DXF_Manager_Lite.exe   programul
  biblioteci\\           bibliotecile programului - NU stergeti si nu mutati nimic din el
  date\\                 baza de desene (se creeaza la prima pornire) si desenele salvate in ea
  exemple\\              un desen de proba (exemplu_flansa.dxf)

Ajutor: butonul Tutoriale (F1) arata pas cu pas fiecare instrument. Butonul Despre arata versiunea.

By eng Spirea Vasile
"""


def run_pyinstaller():
    os.makedirs(WORK, exist_ok=True)
    if LASER or MINIM:                           # modulul de varianta citit de post_enabled() / app_title()
        with open(os.path.join(WORK, "dxf_varianta.py"), "w", encoding="utf-8") as f:
            f.write('FARA_POST = True\nTITLU = "DXF Laser"\n' if LASER else
                    'FARA_POST = True\nMINIM = True\nTITLU = "DXF Manager Lite"\n')
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onedir",
           "--name", EXE, "--contents-directory", "biblioteci",
           "--collect-data", "ezdxf", "--collect-submodules", "ezdxf",
           "--collect-submodules", "shapely", "--hidden-import", "PIL._tkinter_finder",
           # matplotlib incarca dinamic backend-urile de salvare (PDF-ul desenelor!) - PyInstaller nu le vede singur
           "--hidden-import", "matplotlib.backends.backend_pdf", "--hidden-import", "matplotlib.backends.backend_svg",
           "--hidden-import", "matplotlib.backends.backend_ps", "--hidden-import", "matplotlib.backends.backend_agg",
           "--distpath", os.path.join(WORK, "dist"), "--workpath", os.path.join(WORK, "build"),
           "--specpath", WORK]
    if MINIM:
        for m_ in MINIM_EXCLUDE:
            cmd += ["--exclude-module", m_]
        cmd += ["--hidden-import", "pypdf"]
    else:
        cmd += ["--hidden-import", "stanta"] if COMPLET else ["--exclude-module", "stanta"]
    cmd += ["--paths", WORK, "--hidden-import", "dxf_varianta"] if LASER or MINIM else ["--exclude-module",
                                                                                      "dxf_varianta"]
    cmd.append(os.path.join(REPO, "dxf_manager.py"))
    print("PyInstaller ...")
    r = subprocess.run(cmd, cwd=WORK)
    if r.returncode:
        sys.exit("EROARE: PyInstaller a esuat")
    return os.path.join(WORK, "dist", EXE)


def assemble(built):
    os.makedirs(DEST, exist_ok=True)
    # programul + bibliotecile (se inlocuiesc complet)
    shutil.copy2(os.path.join(built, EXE + ".exe"), os.path.join(DEST, EXE + ".exe"))
    lib = os.path.join(DEST, "biblioteci")
    if os.path.isdir(lib):
        shutil.rmtree(lib)
    shutil.copytree(os.path.join(built, "biblioteci"), lib)
    if MINIM:
        import glob
        n_ = 0
        for pat in MINIM_PRUNE:
            for f in glob.glob(os.path.join(lib, pat)):
                n_ += 1
                shutil.rmtree(f) if os.path.isdir(f) else os.remove(f)
        print(f"Lite: {n_} fisiere / foldere nefolosite sterse din biblioteci")
    # datele: numai daca nu exista deja (nu suprascriem desenele utilizatorului)
    date = os.path.join(DEST, "date")
    src_root = LIVE if os.path.isfile(os.path.join(LIVE, "desene.db")) else REPO
    if MINIM:                                    # Lite: baza GOALA (programul o creeaza), desenele firmei nu pleaca
        if os.path.isdir(date):
            shutil.rmtree(date)
        for sd in ("manual", "voce", "simulator_fidia", "simulator_fermat", "export"):
            if os.path.isdir(os.path.join(DEST, sd)):
                shutil.rmtree(os.path.join(DEST, sd))
        os.makedirs(os.path.join(date, "desene"), exist_ok=True)
        ex = os.path.join(DEST, "exemple")
        os.makedirs(ex, exist_ok=True)
        shutil.copy2(os.path.join(REPO, "exemplu_flansa.dxf"), os.path.join(ex, "exemplu_flansa.dxf"))
        with open(os.path.join(DEST, "CITESTE.txt"), "w", encoding="utf-8", newline="\r\n") as f:
            f.write(CITESTE_MINIM)
        return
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
    for sd, want in (("simulator_fidia", not LASER), ("simulator_fermat", COMPLET)):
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
    elif LASER:
        extra = ("\nVarianta DXF LASER: desenare, cotare, baza de desene, PDF, nota de comanda, tabel gauri, export\n"
                 "profil - FARA postprocesor CNC, simulatoare 3D si Stanta. Capitolele Postprocesor din manual nu se\n"
                 "aplica acestei variante.\n")
    else:
        extra = "\nVarianta DOAR DXF (fara modulul Stanta si fara simulatorul Fermat).\n"
    if not LASER:
        extra += ("\nSimulator 3D Fidia: tab-ul Postprocesor -> butonul Simulator 3D (se deschide in browser; trebuie\n"
              "internet pentru biblioteca 3D). Fisierele lui sunt in simulator_fidia\\ - nu le mutati.\n")
    txt = CITESTE
    if LASER:
        txt = (txt.replace("DXF Manager - varianta portabila\n================================",
                           "DXF Laser - varianta portabila\n==============================")
               .replace("DXF_Manager.exe", "DXF_Laser.exe").replace("DXF_Manager.exe ", "DXF_Laser.exe ")
               .replace("  simulator_fidia\\     simulatorul 3D al centrului Fidia (butonul Simulator 3D)\n", ""))
    with open(os.path.join(DEST, "CITESTE.txt"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write(txt + extra)


def make_zip():
    z = DEST + ".zip"
    if os.path.exists(z):
        os.remove(z)
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=9 if MINIM else 6) as zf:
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
