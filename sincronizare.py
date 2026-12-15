"""Sincronizare DXF Manager intre calculatoare prin GitHub (ramura dxf-manager).

Pasi:
 1. git pull                         - aduce ce s-a lucrat pe celalalt calculator
 2. program -> copia de lucru        - acasa: ~/Desktop/DXF_Manager primeste programul si manualul din depozit
 3. desene (desene.db + desene/)     - se impaca intre depozit si copia de lucru:
       s-a schimbat doar intr-o parte -> se copiaza in cealalta;
       s-a sters doar intr-o parte    -> se sterge si din cealalta (cele sterse din program sunt in desene/_sterse);
       s-a schimbat in ambele        -> ramane varianta din copia de lucru, cealalta se pastreaza
                                        alaturi ca <fisier>.conflict_<data> (nu se pierde nimic)
 4. git add / commit / push          - trimite pe GitHub ce s-a schimbat

Automat: dupa fiecare commit (carligul .githooks/post-commit, activat la prima rulare) si la inchiderea
         programului DXF Manager (python sincronizare.py --la-inchidere, in fereastra proprie).
Folosire:  python sincronizare.py          (sau dublu-click pe Sincronizeaza.bat)
           python sincronizare.py --fara-push   (doar pull + impacare, fara commit/push)
"""
import datetime
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys

REPO = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.join(os.path.expanduser("~"), "Desktop", "DXF_Manager")
STATE = os.path.join(REPO, ".sincronizare_stare.json")       # ultima stare sincronizata (local, in .gitignore)
PROGRAM = ["dxf_manager.py", "DXF_Manager.bat", "exemplu_flansa.dxf", "CITESTE.md", "calc3d.py", "atelier3d.py",
           "Atelier3D.bat",
           os.path.join("manual", "Manual_DXF_Manager.pdf"), os.path.join("manual", "Istoric_modificari.txt")]
DATA_FILES = ["desene.db"]
DATA_DIRS = ["desene"]


def git(*args, check=True):
    env = dict(os.environ, DXF_SYNC="1")             # commit-ul facut aici nu mai porneste carligul post-commit
    r = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, env=env)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} a esuat:\n{r.stdout}{r.stderr}")
    return r


def sha(path):
    if not os.path.isfile(path):
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def data_relpaths(root):
    out = set()
    for f in DATA_FILES:
        if os.path.isfile(os.path.join(root, f)):
            out.add(f)
    for d in DATA_DIRS:
        base = os.path.join(root, d)
        for dp, _, files in os.walk(base):
            for f in files:
                out.add(os.path.relpath(os.path.join(dp, f), root))
    return out


def copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)


def main():
    push = "--fara-push" not in sys.argv
    msgs = []
    # sincronizare automata: dupa fiecare commit carligul .githooks/post-commit ruleaza acest program
    if os.path.isdir(os.path.join(REPO, ".githooks")) and             git("config", "core.hooksPath", check=False).stdout.strip() != ".githooks":
        git("config", "core.hooksPath", ".githooks", check=False)
        msgs.append("sincronizare automata activata (dupa fiecare commit)")
    have_live = os.path.isdir(LIVE) and os.path.normcase(os.path.abspath(LIVE)) != os.path.normcase(REPO)

    # 1) pull
    try:
        git("pull", "--no-rebase", "--quiet")
        msgs.append("git pull: OK")
    except RuntimeError as ex:
        print("EROARE la git pull (fara internet sau conflict):\n", ex)
        return 1

    # modelul 3D Fermat nu mai e in depozitul public (.gitignore): dupa pull se readuce dintr-o copie locala
    mdl = os.path.join(REPO, "simulator_fermat", "masina-wft13.json")
    if not os.path.isfile(mdl):
        for alt in (os.path.join(LIVE, "simulator_fermat", "masina-wft13.json"),
                    os.path.join(os.path.dirname(REPO), "simulator-wft13", "masina-wft13.json")):
            if os.path.isfile(alt) and os.path.normcase(os.path.abspath(alt)) != os.path.normcase(mdl):
                os.makedirs(os.path.dirname(mdl), exist_ok=True)
                copy(alt, mdl)
                msgs.append("modelul 3D Fermat readus din copia locala")
                break
        else:
            msgs.append("ATENTIE: lipseste simulator_fermat/masina-wft13.json (modelul 3D Fermat). Il luati din depozitul "
                        "PRIVAT: git clone https://github.com/VasileSp/simulator-wft13.git langa folderul dxf_manager")

    if have_live:
        # 2) programul din depozit -> copia de lucru
        for rel in PROGRAM:
            src = os.path.join(REPO, rel)
            dst = os.path.join(LIVE, os.path.basename(rel))
            if os.path.isfile(src) and sha(src) != sha(dst):
                copy(src, dst)
                msgs.append(f"program actualizat pe Desktop: {os.path.basename(rel)}")
        for sd in ("simulator_fidia", "simulator_fermat"):        # simulatoarele 3D (butonul Simulator 3D)
            ssrc = os.path.join(REPO, sd)
            if not os.path.isdir(ssrc):
                continue
            for f in os.listdir(ssrc):
                src, dst = os.path.join(ssrc, f), os.path.join(LIVE, sd, f)
                if os.path.isfile(src) and not f.endswith(".pyc") and sha(src) != sha(dst):
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    copy(src, dst)
                    msgs.append(f"simulator actualizat pe Desktop: {sd}/{f}")
        vsrc, vdst, nv = os.path.join(REPO, "voce"), os.path.join(LIVE, "voce"), 0   # vocea tutorialelor
        if os.path.isdir(vsrc):
            os.makedirs(vdst, exist_ok=True)
            want = set(os.listdir(vsrc))
            for f in want:
                if not os.path.isfile(os.path.join(vdst, f)):
                    shutil.copy2(os.path.join(vsrc, f), os.path.join(vdst, f))
                    nv += 1
            for f in set(os.listdir(vdst)) - want:            # texte de tutorial schimbate
                if f.endswith(".mp3"):
                    os.remove(os.path.join(vdst, f))
            if nv:
                msgs.append(f"vocea tutorialelor pe Desktop: {nv} fisiere")
        bat = os.path.join(LIVE, "Sincronizeaza.bat")
        text = f'@echo off\r\npython "{os.path.join(REPO, "sincronizare.py")}"\r\npause\r\n'
        if not os.path.isfile(bat) or open(bat, encoding="utf-8", errors="ignore").read() != text:
            with open(bat, "w", encoding="utf-8", newline="") as f:
                f.write(text)

        # 3) impacarea desenelor
        try:
            state = json.load(open(STATE, encoding="utf-8"))
        except Exception:
            state = {}
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        for rel in sorted(data_relpaths(REPO) | data_relpaths(LIVE)):
            r, l = os.path.join(REPO, rel), os.path.join(LIVE, rel)
            hr, hl, last = sha(r), sha(l), state.get(rel)
            if hr == hl:
                pass
            elif hl is None and last is not None and hr == last:      # sters pe acest calculator
                os.remove(r); msgs.append(f"sters si din depozit: {rel}")
                state.pop(rel, None)
                continue
            elif hr is None and last is not None and hl == last:      # sters pe celalalt calculator
                os.remove(l); msgs.append(f"sters si de pe Desktop (sters pe celalalt calculator): {rel}")
                state.pop(rel, None)
                continue
            elif hl is None:
                copy(r, l); msgs.append(f"desen nou adus: {rel}")
            elif hr is None:
                copy(l, r); msgs.append(f"desen nou trimis: {rel}")
            elif hl == last:                       # s-a schimbat doar in depozit
                copy(r, l); msgs.append(f"actualizat din depozit: {rel}")
            elif hr == last:                       # s-a schimbat doar in copia de lucru
                copy(l, r); msgs.append(f"trimis spre depozit: {rel}")
            else:                                  # schimbat in ambele parti
                keep = l + f".conflict_{stamp}"
                copy(r, keep)
                copy(l, r)
                msgs.append(f"CONFLICT {rel}: ramane varianta de pe acest calculator; cealalta salvata ca "
                            f"{os.path.basename(keep)}")
            state[rel] = sha(l) if os.path.isfile(l) else sha(r)
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1)

    # 4) commit + push
    if push:
        git("add", "-A")
        if git("diff", "--cached", "--quiet", check=False).returncode != 0:
            git("commit", "-q", "-m", f"Sincronizare automata ({platform.node()}, "
                                      f"{datetime.datetime.now():%d.%m.%Y %H:%M})")
            msgs.append("commit: OK")
        try:
            git("push", "--quiet")
            msgs.append("git push: OK")
        except RuntimeError as ex:
            print("\n".join(msgs))
            print("EROARE la git push:\n", ex)
            return 1
    print("\n".join(msgs) if msgs else "Nimic de sincronizat.")
    print("Sincronizare terminata.")
    return 0


if __name__ == "__main__":
    if "--la-inchidere" in sys.argv:            # pornit de DXF Manager la inchidere, in fereastra proprie
        print("DXF Manager s-a inchis - sincronizare cu GitHub...\n")
        try:
            rc = main()
        except Exception as ex:
            print("EROARE:", ex)
            rc = 1
        if rc:
            input("\nSincronizarea NU s-a facut. Apasati Enter pentru a inchide fereastra...")
        else:
            import time
            time.sleep(3)
        sys.exit(rc)
    sys.exit(main())
