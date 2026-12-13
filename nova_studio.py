"""NOVA Studio - mediu de programare si simulare Arduino.

Lansatorul serveste interfata local (doar pe acest calculator), o deschide in fereastra proprie
si face legatura cu placa reala prin arduino-cli (detectare, compilare, incarcare).

    NovaStudio.exe [proiect.nova]
    NovaStudio.exe --autotest raport.txt      verificare automata, fara fereastra
"""
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

INGHETAT = getattr(sys, "frozen", False)
RES = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
BAZA = os.path.dirname(sys.executable) if INGHETAT else os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(RES, "web")
DATE = os.path.join(BAZA, "date")
AUTO = os.path.join(DATE, "ultima_lucrare.nova")
CHEIE = secrets.token_hex(16)
FARA_FEREASTRA = 0x08000000
fisier = None
ultimul = [time.time()]
raport = []
lacat = threading.Lock()          # o singura operatie arduino-cli odata
TIPURI = {".html": "text/html", ".js": "application/javascript", ".css": "text/css", ".png": "image/png", ".svg": "image/svg+xml"}


# ------------------------------------------------------------------ arduino-cli
def gaseste_cli():
    cand = [os.path.join(BAZA, "arduino-cli", "arduino-cli.exe"), os.path.join(BAZA, "arduino-cli.exe"), shutil.which("arduino-cli") or ""]
    for r in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData"):
        b = os.environ.get(r, "")
        cand.append(os.path.join(b, "Arduino IDE", "resources", "app", "lib", "backend", "resources", "arduino-cli.exe"))
        cand.append(os.path.join(b, "Programs", "Arduino IDE", "resources", "app", "lib", "backend", "resources", "arduino-cli.exe"))
    for c in cand:
        if c and os.path.isfile(c):
            return c
    return None


CLI = gaseste_cli()


def ruleaza(args, timeout=300):
    if not CLI:
        return 127, "", "arduino-cli nu a fost găsit (instalează Arduino IDE 2 sau pune arduino-cli.exe lângă program)"
    env = os.environ.copy()
    local = os.path.join(BAZA, "arduino-cli")
    if os.path.dirname(CLI) == local:
        # varianta portabila: compilatorul si pachetele placilor stau in folderul programului
        env["ARDUINO_DIRECTORIES_DATA"] = os.path.join(local, "date")
        env["ARDUINO_DIRECTORIES_DOWNLOADS"] = os.path.join(local, "date", "staging")
        env["ARDUINO_DIRECTORIES_USER"] = os.path.join(local, "schite")
        env["ARDUINO_UPDATER_ENABLE_NOTIFICATION"] = "false"
        env["ARDUINO_DIRECTORIES_BUILTIN_LIBRARIES"] = os.path.join(local, "date", "libraries")
    else:
        b = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Arduino15", "libraries")
        if os.path.isdir(b):     # bibliotecile incluse in Arduino IDE (Servo, LiquidCrystal, SD...)
            env["ARDUINO_DIRECTORIES_BUILTIN_LIBRARIES"] = b
    env["ARDUINO_LIBRARY_ENABLE_UNSAFE_INSTALL"] = "true"      # permite instalarea din .zip ales de utilizator
    p = subprocess.run([CLI] + args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, creationflags=FARA_FEREASTRA, env=env)
    return p.returncode, p.stdout, p.stderr


# placile recunoscute dupa VID:PID chiar daca pachetul lor nu e inca instalat
PID_PLACI = {"2341:0069": ("Arduino UNO R4 Minima", "arduino:renesas_uno:minima"), "2341:0369": ("Arduino UNO R4 Minima (bootloader)", "arduino:renesas_uno:minima"),
             "2341:1002": ("Arduino UNO R4 WiFi", "arduino:renesas_uno:unor4wifi"), "2341:006D": ("Arduino UNO R4 WiFi (bootloader)", "arduino:renesas_uno:unor4wifi"),
             "2341:0043": ("Arduino Uno", "arduino:avr:uno"), "2341:0001": ("Arduino Uno", "arduino:avr:uno"), "2341:0042": ("Arduino Mega 2560", "arduino:avr:mega")}
VID_NUME = {"1A86": "clonă cu CH340 (Uno/Nano)", "0403": "clonă cu FTDI", "10C4": "placă cu CP210x (ESP32?)", "2341": "Arduino original", "2A03": "Arduino original"}


def placi():
    cod, out, err = ruleaza(["board", "list", "--format", "json"], 30)
    if cod != 0:
        return {"porturi": [], "eroare": (err or out).strip()}
    try:
        d = json.loads(out or "{}")
    except ValueError:
        return {"porturi": []}
    lst = d.get("detected_ports", d if isinstance(d, list) else [])
    r = []
    for x in lst:
        port = x.get("port", {})
        if port.get("protocol") != "serial":
            continue
        mb = x.get("matching_boards") or []
        prop = port.get("properties") or {}
        vid = (prop.get("vid") or "").upper().replace("0X", "")
        pid = (prop.get("pid") or "").upper().replace("0X", "")
        cunoscut = PID_PLACI.get(vid + ":" + pid)
        nume = mb[0].get("name") if mb else cunoscut[0] if cunoscut else VID_NUME.get(vid, "placă necunoscută" if vid else "port serial")
        fq = mb[0].get("fqbn") if mb else cunoscut[1] if cunoscut else None
        if not fq and vid == "10C4":
            fq = "esp32:esp32:esp32"
        r.append({"port": port.get("address"), "nume": nume, "fqbn": fq})
    return {"porturi": r}


# traducerea erorilor compilatorului pe intelesul tuturor
REGULI = [
    (r"expected (?:',' or )?';' before", "Lipsește punctul și virgula «;» la sfârșitul instrucțiunii (pe linia aceasta sau pe cea de dinainte)."),
    (r"'(\w+)' was not declared in this scope", "«{0}» nu e cunoscut: ai scris greșit numele sau ai uitat să creezi variabila / să incluzi biblioteca."),
    (r"expected '\}' at end of input", "Lipsește o acoladă de închidere «}». Fiecare «{» are nevoie de perechea ei."),
    (r"expected '\)' before|expected '\('", "Paranteză lipsă: verifică perechile ( )."),
    (r"expected primary-expression before", "Instrucțiune incompletă: lipsește o valoare sau un nume înainte de acest semn."),
    (r"redefinition of '([^']+)'", "«{0}» e definit de două ori. Folosește alt nume."),
    (r"([\w.]+\.h): No such file or directory", "Biblioteca «{0}» nu e instalată. Instaleaz-o din managerul de biblioteci."),
    (r"too few arguments to function '([^']+)'", "Funcția «{0}» are nevoie de mai mulți parametri."),
    (r"too many arguments to function '([^']+)'", "Funcția «{0}» a primit prea mulți parametri."),
    (r"invalid conversion|cannot convert", "Tip de date nepotrivit (de ex. text pus într-un număr)."),
    (r"lvalue required", "Nu se poate atribui o valoare aici (ai folosit = în loc de == într-o comparație?)."),
    (r"stray '\\?(\d+)' in program|stray '.' in program", "Caracter nepermis în cod (ghilimele „curbe”, diacritice în afara textului?)."),
    (r"'else' without a previous 'if'", "«else» fără un «if» înainte: verifică acoladele."),
    (r"undefined reference to `(setup|loop)'", "Lipsește funcția obligatorie «{0}()»."),
    (r"Sketch too big|text section exceeds available space", "Programul e prea mare pentru memoria plăcii."),
]


def prietenos(msg):
    for pat, txt in REGULI:
        m = re.search(pat, msg)
        if m:
            return txt.format(*m.groups())
    return msg


def schita(cod):
    d = os.path.join(tempfile.gettempdir(), "NovaStudio_schita", "NovaSchita")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "NovaSchita.ino"), "w", encoding="utf-8") as f:
        f.write(cod)
    return d


def compileaza(cod, fqbn, port=None):
    d = schita(cod)
    args = ["compile", "--fqbn", fqbn, "--format", "json", d]
    if port:
        args[1:1] = ["--upload", "-p", port]
    c, out, err = ruleaza(args, 600)
    try:
        j = json.loads(out)
    except ValueError:
        j = {}
    text = (j.get("compiler_err") or "") + "\n" + (j.get("compiler_out") or "") + "\n" + (err or "")
    ok = c == 0 and j.get("success", True) is not False
    r = {"ok": ok}
    br = j.get("builder_result") or {}
    sec = {s.get("name"): s for s in br.get("executable_sections_size") or []}
    if sec:
        r["mem"] = {"flash": sec.get("text", {}).get("size", 0), "flashMax": sec.get("text", {}).get("max_size", 0),
                    "ram": sec.get("data", {}).get("size", 0), "ramMax": sec.get("data", {}).get("max_size", 0)}
    if not ok:
        erori = []
        for m in re.finditer(r"NovaSchita\.ino:(\d+):(?:(\d+):)?\s*(?:fatal )?error:\s*(.+)", text):
            erori.append({"linie": int(m.group(1)), "original": m.group(3).strip(), "prietenos": prietenos(m.group(3))})
        if not erori:
            for m in re.finditer(r"(undefined reference to `\w+'|Sketch too big[^\n]*|text section exceeds[^\n]*)", text):
                erori.append({"linie": 0, "original": m.group(1), "prietenos": prietenos(m.group(1))})
        r["erori"] = erori
        r["mesaj"] = (j.get("error") or text).strip()[-3000:]
        pl = re.search(r"[Pp]latform '?([\w-]+:[\w-]+)'? (?:is )?not (?:found|installed)", r["mesaj"])
        if pl:
            r["lipsaPachet"] = pl.group(1)
            r["prietenos"] = "Pachetul plăcilor «" + pl.group(1) + "» nu e instalat. Apasă «Instalează pachetul» în tabul PLACA REALĂ (descărcare o singură dată, are nevoie de internet)."
            r["erori"] = [{"linie": 0, "original": "platform not installed", "prietenos": r["prietenos"]}]
    return r


def incarca(cod, fqbn, port):
    r = compileaza(cod, fqbn, port)
    if r["ok"]:
        return r
    if r.get("erori"):
        r["prietenos"] = "Programul are erori de compilare."
        return r
    m = r.get("mesaj", "")
    if r.get("lipsaPachet"):
        return r
    if re.search(r"Access is denied|cannot open port|Accesul este interzis|busy", m, re.I):
        r["prietenos"] = "Portul " + port + " e ocupat de alt program (monitor serial, alt IDE). Închide-l și reîncearcă."
    elif re.search(r"not in sync|stk500|programmer is not responding|timeout", m, re.I):
        r["prietenos"] = "Placa nu răspunde. Verifică tipul plăcii (la Nano clonă: «bootloader vechi»), cablul USB sau apasă RESET chiar înainte de încărcare."
    elif re.search(r"no such file|could not find|not found", m, re.I) and "esp32" in fqbn:
        r["prietenos"] = "Pachetul pentru ESP32 nu e instalat în Arduino IDE (Boards Manager → esp32)."
    else:
        r["prietenos"] = "Încărcarea a eșuat."
    r["detalii"] = m[-1500:]
    return r


# ------------------------------------------------------------------ biblioteci: lista, functiile lor, cautare, instalare
_cache_api = {}


def _fara_comentarii(t):
    t = re.sub(r"/\*.*?\*/", " ", t, flags=re.S)
    t = re.sub(r"//[^\n]*", "", t)
    return re.sub(r"^\s*#.*$", "", t, flags=re.M)


def _corp(t, i):
    """t[i] == '{' -> indexul acoladei pereche"""
    d = 0
    for k in range(i, len(t)):
        if t[k] == "{":
            d += 1
        elif t[k] == "}":
            d -= 1
            if d == 0:
                return k
    return len(t) - 1


FUNC = re.compile(r"(?:^|[;{}:])\s*((?:(?:virtual|static|inline|explicit|const|unsigned|signed|long|short)\s+)*[\w:<>]+[\s\*&]+)?(~?\w+)\s*\(([^()]*(?:\([^()]*\)[^()]*)*)\)\s*(?:const\s*)?(?:override\s*)?(?:noexcept\s*)?(?=[;{=])", re.S)
NU_FUNCTII = {"if", "while", "for", "switch", "return", "sizeof", "defined", "operator", "__attribute__", "PROGMEM"}


def _functii(corp, cls=None):
    r = {}
    for m in FUNC.finditer(corp):
        ret, nume, par = (m.group(1) or "").strip(), m.group(2), " ".join(m.group(3).split())
        if nume in NU_FUNCTII or nume.startswith("_") or nume.startswith("~") or "operator" in (ret + nume):
            continue
        if cls and nume == cls:
            r.setdefault("__ctor__", []).append(par)
            continue
        if not ret:
            continue
        r.setdefault(nume, {"ret": ret, "p": []})
        if par not in r[nume]["p"]:
            r[nume]["p"].append(par)
    return r


def api_header(cale):
    """clasele (cu metodele publice), obiectele globale si functiile dintr-un fisier .h"""
    t = _fara_comentarii(open(cale, encoding="utf-8", errors="replace").read())
    clase, scoase = {}, []
    for m in re.finditer(r"\b(class|struct)\s+(\w+)\s*(?::\s*([^{;]+))?\{", t):
        a = m.end() - 1
        b = _corp(t, a)
        scoase.append((m.start(), b))
        corp, publ, buc = t[a + 1:b], m.group(1) == "struct", []
        # doar sectiunile public:, fara corpurile functiilor inline si fara clase imbricate
        poz = 0
        for sec in re.finditer(r"\b(public|private|protected)\s*:", corp):
            if publ:
                buc.append(corp[poz:sec.start()])
            publ, poz = sec.group(1) == "public", sec.end()
        if publ:
            buc.append(corp[poz:])
        pub = ";".join(buc)
        pub = re.sub(r"\{[^{}]*\}", ";", re.sub(r"\{[^{}]*\}", ";", pub))
        f = _functii(pub, m.group(2))
        baze = [x.strip().split()[-1] for x in (m.group(3) or "").split(",") if x.strip()]
        clase[m.group(2)] = {"ctor": f.pop("__ctor__", []), "metode": f, "baze": baze}
    rest = "".join(t[i] if not any(a <= i <= b for a, b in scoase) else " " for i in range(len(t))) if len(t) < 400000 else ""
    rest = re.sub(r"\{[^{}]*\}", ";", rest)
    obiecte = [{"n": m.group(2), "cls": m.group(1)} for m in re.finditer(r"\b(?:extern|static)\s+(\w+)\s+(\w+)\s*;", rest) if m.group(1) in clase or m.group(1)[0].isupper()]
    functii = _functii(re.sub(r"\bextern\b", "", rest))
    for o in obiecte:
        functii.pop(o["n"], None)
    return {"clase": clase, "obiecte": obiecte, "functii": functii}


PRINT = {"print": {"ret": "size_t", "p": ["valoare"]}, "println": {"ret": "size_t", "p": ["valoare"]}, "write": {"ret": "size_t", "p": ["uint8_t"]}}


def api_biblioteca(lib):
    d = lib.get("install_dir") or ""
    src = os.path.join(d, "src") if os.path.isdir(os.path.join(d, "src")) else d
    inc = lib.get("provides_includes") or [f for f in os.listdir(src) if f.endswith(".h")][:6] if os.path.isdir(src) else []
    hdr = []
    for h in inc:
        p = os.path.join(src, h)
        if not os.path.isfile(p):
            continue
        k = (p, os.path.getmtime(p))
        if k not in _cache_api:
            try:
                _cache_api[k] = api_header(p)
            except Exception:
                _cache_api[k] = {"clase": {}, "obiecte": [], "functii": {}}
        a = _cache_api[k]
        clase = json.loads(json.dumps(a["clase"]))
        for c in clase.values():     # metodele mostenite de la Print / Stream (print, println) si de la clasele din acelasi fisier
            for bz in c["baze"]:
                if bz in ("Print", "Stream"):
                    for n, v in PRINT.items():
                        c["metode"].setdefault(n, v)
                elif bz in a["clase"]:
                    for n, v in a["clase"][bz]["metode"].items():
                        c["metode"].setdefault(n, v)
        hdr.append({"h": h, "clase": clase, "obiecte": a["obiecte"], "functii": a["functii"]})
    ex = []
    for e in lib.get("examples") or []:
        ino = os.path.join(e, os.path.basename(e) + ".ino")
        if os.path.isfile(ino):
            ex.append({"nume": os.path.relpath(e, os.path.join(d, "examples")).replace("\\", " / "), "cale": ino})
    return {"nume": lib.get("name"), "versiune": lib.get("version", ""), "autor": lib.get("author", ""), "descriere": lib.get("sentence", ""),
            "loc": lib.get("location", ""), "headere": hdr, "exemple": ex}


_dirs_biblioteci = set()


def biblioteci_instalate(fqbn):
    args = ["lib", "list", "--all", "--format", "json"]
    if fqbn and not fqbn.startswith("esp32"):
        args[3:3] = ["--fqbn", fqbn]
    c, out, err = ruleaza(args, 120)
    try:
        lst = json.loads(out or "{}").get("installed_libraries") or []
    except ValueError:
        lst = []
    if not lst and "--fqbn" in args:        # pachetul placii nu e instalat: macar bibliotecile generale
        c, out, err = ruleaza(["lib", "list", "--all", "--format", "json"], 120)
        try:
            lst = json.loads(out or "{}").get("installed_libraries") or []
        except ValueError:
            return {"eroare": (err or out)[-500:], "lista": []}
    r = []
    for x in lst:
        lib = x.get("library") or {}
        if lib.get("install_dir"):
            _dirs_biblioteci.add(os.path.normcase(os.path.abspath(lib["install_dir"])))
        try:
            r.append(api_biblioteca(lib))
        except OSError:
            pass
    r.sort(key=lambda b: (b["loc"] == "platform", b["nume"].lower()))
    return {"lista": r}


def cauta_biblioteci(q):
    c, out, err = ruleaza(["lib", "search", "--omit-releases-details", "--format", "json"] + q.split()[:6], 120)
    try:
        lst = json.loads(out or "{}").get("libraries") or []
    except ValueError:
        return {"eroare": (err or out)[-500:], "lista": []}
    cuv = [w.lower() for w in q.split()]

    def scor(b):        # intai cele cu toate cuvintele in nume, apoi cele cu nume scurt
        n = (b.get("name") or "").lower()
        return (-sum(w in n for w in cuv), n != " ".join(cuv), len(n))
    lst.sort(key=scor)
    r = []
    for b in lst[:60]:
        ult = b.get("latest") or {}
        r.append({"nume": b.get("name"), "autor": ult.get("author", ""), "descriere": ult.get("sentence", ""), "versiune": ult.get("version", ""),
                  "include": ult.get("provides_includes") or []})
    return {"lista": r, "total": len(lst)}


def instaleaza_biblioteca(nume=None, zip_cale=None):
    args = ["lib", "install", "--zip-path", zip_cale] if zip_cale else ["lib", "install", nume]
    c, out, err = ruleaza(args, 600)
    if c == 0:
        return {"ok": True, "mesaj": (out or "").strip()[-400:]}
    m = (err or out or "").strip()
    p = "Fără conexiune la internet: biblioteca nu poate fi descărcată." if re.search(r"dial tcp|no such host|connection|timeout", m, re.I) else "Instalarea a eșuat."
    return {"ok": False, "prietenos": p, "mesaj": m[-800:]}


def instaleaza_pachet(core):
    c, out, err = ruleaza(["core", "install", core], 1800)
    if c == 0:
        return {"ok": True}
    m = (err or out or "").strip()
    return {"ok": False, "prietenos": "Fără conexiune la internet." if re.search(r"dial tcp|no such host|connection", m, re.I) else "Instalarea pachetului a eșuat.", "mesaj": m[-800:]}


def exemplu(cale):
    c = os.path.normcase(os.path.abspath(cale))
    if not c.endswith(".ino") or not any(c.startswith(d + os.sep) for d in _dirs_biblioteci):
        return {"eroare": "cale nepermisă"}
    return {"cod": open(c, encoding="utf-8", errors="replace").read()}


# ------------------------------------------------------------------ dialoguri de fisiere (fereastra Windows nativa)
def dialog(salvare, nume_implicit=None, tipuri=None):
    import tkinter
    from tkinter import filedialog
    rez = {}

    def f():
        root = tkinter.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        tp = tipuri or [("Proiect NOVA", "*.nova"), ("Toate", "*.*")]
        if salvare:
            rez["p"] = filedialog.asksaveasfilename(defaultextension=".nova", filetypes=tp, initialfile=nume_implicit or "proiect.nova")
        else:
            rez["p"] = filedialog.askopenfilename(filetypes=tp)
        root.destroy()
    t = threading.Thread(target=f)
    t.start()
    t.join()
    return rez.get("p") or None


# ------------------------------------------------------------------ server
class Server(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _trimite(self, b, tip="application/json", cod=200):
        try:
            self.send_response(cod)
            self.send_header("Content-Type", tip + "; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b)
        except (ConnectionError, OSError):
            pass        # fereastra s-a inchis intre timp

    def _json(self, o):
        self._trimite(json.dumps(o, ensure_ascii=False).encode("utf8"))

    def _permis(self, cheie=True):
        ultimul[0] = time.time()
        ok = self.headers.get("Host") == "127.0.0.1:%d" % self.server.server_port and (not cheie or self.headers.get("X-Cheie") == CHEIE)
        if not ok:
            self._trimite(b"{}", cod=403)
        return ok

    def do_GET(self):
        cale = self.path.split("?")[0]
        if cale in ("/", "/index.html"):
            if self._permis(False):
                t = open(os.path.join(WEB, "index.html"), encoding="utf8").read()
                t = t.replace("<!--API-->", "<script>window.NOVA_API={cheie:'%s'}</script>" % CHEIE)
                if "autotest" in self.path:
                    t = t.replace("</body>", '<script src="autotest.js"></script></body>')
                self._trimite(t.encode("utf8"), "text/html")
        elif cale == "/api/start":
            if self._permis():
                r = {}
                try:
                    if fisier:
                        r = {"fisier": open(fisier, encoding="utf-8-sig").read(), "nume": fisier}
                    elif os.path.isfile(AUTO):
                        r = {"auto": open(AUTO, encoding="utf8").read()}
                except OSError:
                    pass
                self._json(r)
        elif cale == "/api/placi":
            if self._permis():
                with lacat:
                    self._json(placi())
        elif re.fullmatch(r"/[\w.-]+\.(js|css|png|svg)", cale) and self._permis(False):
            p = os.path.join(WEB, cale[1:])
            if os.path.isfile(p):
                self._trimite(open(p, "rb").read(), TIPURI.get(os.path.splitext(p)[1], "application/octet-stream"))
            else:
                self._trimite(b"", cod=404)
        else:
            self._trimite(b"", cod=404)

    def do_POST(self):
        global fisier
        if not self._permis():
            return
        n = int(self.headers.get("Content-Length") or 0)
        if n > 50_000_000:
            return self._trimite(b"{}", cod=400)
        b = self.rfile.read(n)
        try:
            j = json.loads(b or b"{}")
        except ValueError:
            return self._trimite(b"{}", cod=400)
        cale = self.path
        if cale == "/api/raport":
            raport.append(j.get("text", ""))
            return self._json({})
        if cale == "/api/auto":
            try:
                os.makedirs(DATE, exist_ok=True)
                with open(AUTO + ".tmp", "wb") as f:
                    f.write(b)
                os.replace(AUTO + ".tmp", AUTO)
                return self._json({})
            except OSError as e:
                return self._json({"eroare": str(e)})
        if cale == "/api/salveaza":
            p = j.get("nume") or dialog(True)
            if not p:
                return self._json({})
            try:
                with open(p, "w", encoding="utf8") as f:
                    f.write(j.get("date", ""))
                fisier = p
                return self._json({"fisier": p})
            except OSError as e:
                return self._json({"eroare": "Nu pot salva: " + str(e)})
        if cale == "/api/deschide":
            p = dialog(False)
            if not p:
                return self._json({})
            try:
                fisier = p
                return self._json({"fisier": p, "date": open(p, encoding="utf-8-sig").read()})
            except OSError as e:
                return self._json({"eroare": str(e)})
        if cale.startswith("/api/bibl/") or cale == "/api/pachet":
            fq = j.get("fqbn", "arduino:avr:uno")
            if not re.fullmatch(r"[\w:=.,-]+", fq):
                return self._json({"eroare": "parametri invalizi"})
            if cale == "/api/bibl/exemplu":
                return self._json(exemplu(j.get("cale", "")))
            if cale == "/api/bibl/zip":
                z = dialog(False, tipuri=[("Bibliotecă Arduino (.zip)", "*.zip")])
                if not z:
                    return self._json({})
            with lacat:
                try:
                    if cale == "/api/bibl/instalate":
                        r = biblioteci_instalate(fq)
                    elif cale == "/api/bibl/cauta":
                        r = cauta_biblioteci(str(j.get("q", ""))[:80])
                    elif cale == "/api/bibl/instaleaza":
                        n = str(j.get("nume", ""))
                        r = instaleaza_biblioteca(n) if re.fullmatch(r"[\w .@:+-]{1,80}", n) else {"ok": False, "prietenos": "nume invalid"}
                    elif cale == "/api/bibl/zip":
                        r = instaleaza_biblioteca(zip_cale=z)
                    else:
                        core = ":".join(fq.split(":")[:2])
                        r = instaleaza_pachet(core)
                except subprocess.TimeoutExpired:
                    r = {"ok": False, "prietenos": "Operația a durat prea mult."}
            return self._json(r)
        if cale in ("/api/compileaza", "/api/incarca"):
            cod, fqbn, port = j.get("cod", ""), j.get("fqbn", "arduino:avr:uno"), j.get("port")
            if not re.fullmatch(r"[\w:=.,-]+", fqbn) or (port and not re.fullmatch(r"[\w./-]+", port)):
                return self._json({"ok": False, "mesaj": "parametri invalizi"})
            with lacat:
                try:
                    r = compileaza(cod, fqbn) if cale == "/api/compileaza" else incarca(cod, fqbn, port)
                except subprocess.TimeoutExpired:
                    r = {"ok": False, "mesaj": "arduino-cli nu a răspuns la timp", "prietenos": "Operația a durat prea mult."}
            return self._json(r)
        self._trimite(b"{}", cod=404)


class ServerExclusiv(ThreadingHTTPServer):
    # pe Windows, SO_REUSEADDR lasa doua programe pe acelasi port; aici portul e exclusiv
    allow_reuse_address = False

    def server_bind(self):
        import socket
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def browser():
    for r in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData"):
        for p in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            c = os.path.join(os.environ.get(r, ""), p)
            if os.path.isfile(c):
                return c
    return None


def main():
    global fisier
    s = None
    for port in (47821, 47822, 47823, 0):      # port fix, ca setarile ferestrei sa se pastreze
        try:
            s = ServerExclusiv(("127.0.0.1", port), Server)
            break
        except OSError:
            continue
    threading.Thread(target=s.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/" % s.server_port
    b = browser()
    if "--autotest" in sys.argv:
        i = sys.argv.index("--autotest")
        rap = os.path.abspath(sys.argv[i + 1]) if len(sys.argv) > i + 1 else os.path.join(BAZA, "raport.txt")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            p = subprocess.Popen([b, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + t, url + "?autotest"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=FARA_FEREASTRA)
            t0 = time.time()
            while not raport and time.time() - t0 < 180:
                time.sleep(.2)
            p.terminate()
            p.wait()
        txt = raport[0] if raport else "ERR  pagina nu a raspuns"
        txt += "\n" + ("OK   arduino-cli: " + CLI if CLI else "ERR  arduino-cli negasit")
        if CLI:
            r = compileaza("void setup(){pinMode(13,OUTPUT);}\nvoid loop(){digitalWrite(13,HIGH);delay(500);digitalWrite(13,LOW);delay(500);}\n", "arduino:avr:uno")
            txt += "\n" + ("OK   compilare Blink: Flash %s/%s, RAM %s/%s" % (r["mem"]["flash"], r["mem"]["flashMax"], r["mem"]["ram"], r["mem"]["ramMax"]) if r["ok"] and r.get("mem") else "ERR  compilare Blink: " + str(r)[:300])
            r = compileaza("void setup(){}\nvoid loop(){int x = 3\n}\n", "arduino:avr:uno")
            e = r.get("erori") or [{}]
            txt += "\n" + ("OK   eroare tradusa: linia %s: %s" % (e[0].get("linie"), e[0].get("prietenos")) if not r["ok"] and e[0].get("prietenos") else "ERR  traducere eroare: " + str(r)[:300])
            bl = biblioteci_instalate("arduino:avr:uno")["lista"]
            lc = [h for x in bl for h in x["headere"] if h["h"] == "LiquidCrystal.h"]
            nm = sorted(lc[0]["clase"]["LiquidCrystal"]["metode"]) if lc and "LiquidCrystal" in lc[0]["clase"] else []
            txt += "\n" + ("OK   biblioteci instalate: %d; LiquidCrystal are %d functii (begin, print, setCursor...)" % (len(bl), len(nm)) if {"begin", "print", "setCursor"} <= set(nm) else "ERR  biblioteci: %d, LiquidCrystal: %s" % (len(bl), nm[:10]))
            r = compileaza('#include <LiquidCrystal.h>\nLiquidCrystal ecran(12, 11, 5, 4, 3, 2);\nvoid setup(){ecran.begin(16, 2); ecran.print("Salut!");}\nvoid loop(){}\n', "arduino:avr:uno")
            txt += "\n" + ("OK   compilare cu biblioteca LiquidCrystal: Flash %s" % r["mem"]["flash"] if r["ok"] and r.get("mem") else "ERR  compilare LiquidCrystal: " + str(r)[:300])
            r = compileaza("void setup(){}\nvoid loop(){}\n", "arduino:renesas_uno:unor4wifi")
            txt += "\n" + ("OK   UNO R4 WiFi: compilare reusita" if r["ok"] else "OK   UNO R4 WiFi: pachet lipsa, mesaj clar" if r.get("lipsaPachet") else "ERR  UNO R4: " + str(r)[:300])
        with open(rap, "w", encoding="utf8") as f:
            f.write(txt)
        print(txt.encode("ascii", "replace").decode())
        sys.exit(1 if "\nERR" in "\n" + txt else 0)
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if a and os.path.isfile(a[0]):
        fisier = os.path.abspath(a[0])
    if b:
        # profil separat: fereastra are procesul ei, iar programul se inchide odata cu ea
        prof = os.path.join(tempfile.gettempdir(), "NovaStudio_%d" % s.server_port)
        p = subprocess.Popen([b, "--app=" + url, "--user-data-dir=" + prof, "--no-first-run", "--no-default-browser-check", "--disable-sync", "--start-maximized", "--autoplay-policy=no-user-gesture-required"])
        p.wait()
    else:
        webbrowser.open(url)
        while time.time() - ultimul[0] < 4 * 3600:
            time.sleep(30)


if __name__ == "__main__":
    main()
