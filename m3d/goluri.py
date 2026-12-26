"""Comanda Gol: scade dintr-un corp o forma din desen sau muchia altui gol. Parte din Fereastra.

Se alege forma (sau mai multe: fiecare devine un gol), programul intreaba ce fel de gol este, apoi se vede corpul gaurit. Golul porneste de pe fata cea mai
de sus a corpului (privita dupa normala desenului); clic pe alta suprafata sau "Din partea cealalta" schimba asta."""
import math

from . import gauri
from .profile import nr
from .solid import EroareSolid
from .vedere import C_SEL


class Goluri:
    # self: Fereastra (doc, v, p_gol, cmd...)
    def gol(self, oid=None):
        """Porneste comanda; oid = golul de modificat."""
        if self.cmd is not None:
            alta = self.cmd["tip"] != "gol"
            self.opreste()
            if not alta:
                return
        o, alese = self.doc.op(oid), self.alese
        # "lista" = formele alese, cu locul fiecareia; "forma", "loc", "op" = ale primeia
        self.cmd = {"tip": "gol", "oid": oid, "pas": "forma", "multe": False, "lista": [], "forma": None, "loc": None,
                    "op": None}
        self.v.arata_puncte()
        self._arata_corpuri()
        if not self.v.corpuri:
            self.opreste()
            self._indica("Pentru un gol trebuie intai un corp vizibil.")
            return
        self.p_gol.titlu.setText("Gol" if o is None else "Modifica " + o["nume"])
        self.p_gol.pune(o, float(self.setari.value("gol_drept", 5.0)), float(self.setari.value("gol_unghi", 1.0)))
        self.p_gol.pune_grup(oid, len(self.doc.grup(oid)) if o else 0)
        self.panou.setCurrentWidget(self.p_gol)
        if o:
            self._gol_lista([dict(forma={k: o[k] for k in ("schita_id", "profil", "sursa") if o.get(k) is not None},
                                  loc={k: o[k] for k in ("corp", "sens", "baza", "cu") if o.get(k) is not None})])
            self.cmd["pas"] = "loc"
        elif alese:
            self._gol_forme([{"schita_id": sid, "profil": list(p.cheie)} for sid, p in alese])
            return
        self._gol_arata()

    def _gol_lista(self, lista):
        a = lista[0] if lista else {"forma": None, "loc": None}
        self.cmd.update(lista=lista, forma=a["forma"], loc=a["loc"])

    def _gol_profil(self, f):
        """Profilul formei f sau None."""
        try:
            return self.doc.profil(f, self.doc.stare(self.cmd["oid"])["st"])[1]
        except EroareSolid:
            return None

    def _gol_adauga(self):
        """Clicul pe o forma o adauga la cele alese (sau o scoate)?"""
        c = self.cmd
        return c["oid"] is None and (self.v.ctrl() or (c["multe"] and c["pas"] == "forma"))

    def _gol_forme(self, forme, adauga=False):
        """Formele alese; adauga = se pastreaza si cele de pana acum, iar o forma deja aleasa se scoate."""
        c, p = self.cmd, self.p_gol
        lista = c["lista"] if adauga else []
        for f in forme:
            ramase = [x for x in lista if x["forma"] != f]
            lista = ramase if len(ramase) < len(lista) else \
                lista + [dict(forma=f, loc=self.doc.loc_gol(f, c["oid"], list(self.v.corpuri)))]
        inainte = bool(c["lista"])
        self._gol_lista(lista)
        c["pas"] = "forma" if not lista or (adauga and c["multe"]) else "loc"
        r = [q and q.lant[0]["t"] == "C" and q.lant[0]["r"] for q in (self._gol_profil(x["forma"]) for x in lista)]
        if not adauga or not inainte or not r or not all(r):
            p.forma_noua(2 * r[0] if r and all(r) else None)
        else:
            p.diametru = 2 * r[0]                # surubul ales la prima forma ramane
        if lista and self.v.drept_pe(self.doc.plan(self.doc.profil(c["forma"], self.doc.stare(c["oid"])["st"])[0])):
            self.v.priveste("izo", incadreaza=False)
        self._gol_arata()

    def _gol_date(self):
        """Operatiile dupa panou, cate una de fiecare forma, sau None (ceva nu este ales inca)."""
        c, d = self.cmd, self.p_gol.valori()
        if not c["lista"] or d is None or not all(x["loc"] for x in c["lista"]):
            return None
        return [dict(x["forma"], tip="gol", vizibil=True, id=-1 - k if c["oid"] is None else c["oid"], **x["loc"], **d)
                for k, x in enumerate(c["lista"])]

    def _gol_arata(self):
        """Corpul gaurit, unealta, textele panoului."""
        c, p = self.cmd, self.p_gol
        if c is None or c["tip"] != "gol":
            return
        self._t_prev.stop()
        prof = [self._gol_profil(x["forma"]) for x in c["lista"]]
        n = len(prof)
        p.forma.setChecked(c["pas"] == "forma" and not c["multe"])
        p.multe.setChecked(c["pas"] == "forma" and c["multe"])
        if n > 1:
            p.forma.setText(self._cate(n))
        elif n:
            la = c["forma"].get("sursa")
            de = f"muchia de la {self.doc.nume(la['op'])}" if la else self.doc.op(c["forma"]["schita_id"])["nume"]
            p.forma.setText(f"{prof[0].descriere()}  ({de})" if prof[0] else "forma nu mai exista")
        else:
            p.forma.setText("alegeti-o in desen sau pe un corp")
        bune = n > 0 and all(prof)
        p.cerc(bune and all(q.lant[0]["t"] == "C" for q in prof), bune)
        ops, rau, spus, unelte = self._gol_date(), "", "", ()
        fara = [q for x, q in zip(c["lista"], prof) if not x["loc"]]
        c["op"], c["ops"] = None, []
        if not n:
            spus = "Forma: un contur inchis din desen sau marginea altui gol. Se pot alege mai multe."
        elif fara:
            rau = "Forma nu se afla in dreptul niciunui corp vizibil." if n == 1 else (
                f"{'O forma nu se afla' if len(fara) == 1 else f'{len(fara)} forme nu se afla'} in dreptul niciunui corp "
                f"vizibil ({', '.join(q.descriere() if q else '?' for q in fara[:3])}). Ctrl + clic pe ea = se scoate.")
        elif p.fel_ales() is None:
            spus = "Ce fel de gol este? Alegeti mai sus." if n == 1 else f"Ce fel de goluri sunt cele {n}? Alegeti mai sus."
        elif ops is None:
            rau = "Valorile marcate cu rosu nu sunt bune."
        else:
            s = self.doc.stare(c["oid"], ops)
            rele = [(q, s["rele"][o["id"]]) for o, q in zip(ops, prof) if o["id"] in s["rele"]]
            if rele:
                rau = rele[0][1] if n == 1 else "\n".join(f"{q.descriere() if q else 'Forma'}: {t}" for q, t in rele[:3])
            else:
                c["op"], c["ops"] = ops[0], ops
                g = [s["st"][o["id"]] for o in ops]
                unelte = [u for x in g for u in self.doc.unelte(x)]
                texte = list(dict.fromkeys(self._gol_text(x, o) for x, o in zip(g, ops)))
                spus = (f"{n} goluri. " if n > 1 else "") + "\n".join(texte[:3] + ["..."] * (len(texte) > 3))
        p.pune_loc(self._gol_loc(), n > 0 and not fara)
        self.v.evidentiaza()
        self.v.contururi()
        self.v.unealta()
        self._arata_corpuri()
        if unelte:
            self.v.unealta(unelte)
        else:
            st, muchii = self.doc.stare(c["oid"])["st"], []
            for x, q in zip(c["lista"], prof):
                la = x["forma"].get("sursa")
                if la and q:
                    h = self.doc._geo(la["op"], st)
                    muchii.append(h.pct(q.pts, h.h[la["la"]]))
            self.v.contururi(muchii, C_SEL)
            self.v.evidentiaza([(x["forma"]["schita_id"], q) for x, q in zip(c["lista"], prof)
                                if q and not x["forma"].get("sursa")])
        p.b_ok.setEnabled(bool(c["ops"]))
        p.spune(rau or spus, bool(rau))
        self._indica()
        self._stare()
        self.v.randeaza()

    @staticmethod
    def _gol_text(g, o):
        a, b = g["p"]["start"], g["p"]["sfarsit"]
        H = abs(g["h"]["sfarsit"] - g["h"]["start"])
        if o["fel"] == "stanta":
            return (f"{nr(o['drept'])} mm drept, apoi {nr(H - o['drept'])} mm pe unghi de {nr(o['unghi'])}°. "
                    f"Jos forma este mai larga cu {nr(2 * g['k'] * (H - o['drept']))} mm.")
        if o["fel"] == "surub":
            if o["surub"] == "trecere":
                return f"Trecere M{o['filet']}: gaura Ø{nr(o['gaura'])}, {nr(H)} mm."
            if o["surub"] == "lamaj":
                return (f"Trecere M{o['filet']}: lamaj Ø{nr(o['lamaj'])} adanc {nr(o['lamaj_h'])} mm, apoi gaura "
                        f"Ø{nr(o['gaura'])}. Sub cap raman {nr(H - o['lamaj_h'])} mm.")
            pas, burghiu = gauri.FILETE[o["filet"]]
            return f"M{o['filet']} x {nr(pas)}: gaura Ø{nr(burghiu)} pentru tarod, {nr(H)} mm."
        if o["fel"] == "stift":
            return f"Cilindru Ø{nr(2 * a.lant[0]['r'])}, {nr(H)} mm, de sus pana jos."
        return f"{'Strapuns' if g['strapuns'] else 'Adanc'} {nr(H)} mm" + (
            f"; la capat {b.descriere()}." if o["unghi"] else ".")

    def _gol_loc(self):
        """De unde pornesc golurile."""
        t = []
        for x in self.cmd["lista"]:
            f, loc = x["forma"], x["loc"]
            if loc:
                t.append("muchia aleasa" if f.get("sursa") else self._text_baza(
                    dict(schita_id=f["schita_id"], baza=loc["baza"], id=self.cmd["oid"], cu=loc.get("cu"))))
        t = list(dict.fromkeys(t))
        return "; ".join(t[:2]) + ("; ..." if len(t) > 2 else "")

    def _gol_indica(self):
        c = self.cmd
        inca = "Ctrl + clic = inca o forma. " if c["oid"] is None else ""
        if c["pas"] == "forma" and c["multe"]:
            return (f"Gol: {self._cate(len(c['lista']))}. " if c["lista"] else "Gol: alegeti formele. ") + \
                "Clic pe alta = se adauga, inca un clic pe ea = se scoate."
        if c["pas"] == "forma":
            return "Gol: alegeti forma - un contur din desen sau marginea altui gol. " + inca
        if self.p_gol.fel_ales() is None:
            return "Gol: alegeti ce fel de gol este. " + inca
        return "Gol: verificati datele, apoi Enter sau OK. Clic pe o suprafata = porneste de acolo. " + inca + "Esc = renunta."

    def _gol_normala(self, corp, x):
        """Normala desenului formei x (din lista), asa cum sta fata de corp: desenul merge cu piesa montata."""
        n = self.doc.plan(self.doc.op(x["forma"]["schita_id"])).n
        cu = (x["loc"] or {}).get("cu")
        if cu and cu in corp["membri"]:
            return corp["st"][cu]["T"][:3, :3] @ n, {"cu": cu}
        return n, {}

    def _gol_pe(self, corp, normala):
        """Formele carora li se potriveste suprafata aratata: cele din dreptul corpului ei, altfel toate."""
        a = [x for x in self.cmd["lista"] if not x["forma"].get("sursa") and
             abs(normala @ self._gol_normala(corp, x)[0]) > 1 - 1e-9]
        return [x for x in a if x["loc"] and x["loc"]["corp"] in corp["membri"]] or a

    # ---- mouse
    def _gol_sub(self, x, y):
        """Ce se afla sub cursor: ("forma", forma, element sau (sid, profil)) | ("loc", fata) | None."""
        if self.cmd["pas"] == "forma" or self._gol_adauga():
            ln = self.v.linie_la(x, y)
            if not ln:
                cont = {}
                for k, d in self.v.corpuri.items():
                    if "gol" not in d:
                        d["gol"] = self.doc.contururi_gol(d["corp"])
                    cont[k] = d["gol"]
                el = self.v.element_la(x, y, {"contur"}, cont)
                if el:
                    return "forma", {"sursa": el["ref"]}, el
            r = self.v.profil_la(x, y)
            if r and r[1]:
                return "forma", {"schita_id": r[0], "profil": list(r[1].cheie)}, r[:2]
            return None
        f = self.v.fata_la(x, y)
        fp = f and self.v.corpuri[f[0]]["fete"][f[1]]
        return ("loc", f, fp) if fp and self._gol_pe(self.v.corpuri[f[0]]["corp"], fp[1]) else None

    def _gol_peste(self, x, y):
        r = self._gol_sub(x, y) if x >= 0 else None
        if r is None:
            self.v.sub_cursor()
        elif r[0] == "loc":
            self.v.sub_fata(r[1][:2])
        elif isinstance(r[2], dict):
            self.v.sub_element(r[2])
        else:
            self.v.sub_cursor(*r[2])

    def _gol_clic(self, x, y):
        r = self._gol_sub(x, y)
        self.v.sub_cursor()
        if r is None:
            return
        if r[0] == "forma":
            self._gol_forme([r[1]], self._gol_adauga())
            return
        corp = self.v.corpuri[r[1][0]]["corp"]
        b = self.doc.refera(corp, *self._pe_fata(r[1][2], r[2]))
        if b is None:
            return
        pe, lista = self._gol_pe(corp, r[2][1]), []
        for x in self.cmd["lista"]:
            if any(x is q for q in pe):
                n, cu = self._gol_normala(corp, x)
                x = dict(x, loc=dict(corp=b["op"], baza=b, sens="-" if r[2][1] @ n > 0 else "+", **cu))
            lista.append(x)
        self._gol_lista(lista)
        self._gol_arata()

    # ---- panoul
    def _gol_actiune(self, ce):
        c = self.cmd
        if c is None or c["tip"] != "gol":
            return
        if ce in ("forma", "multe"):             # clicul urmator: alta forma in locul celor alese, respectiv inca una
            m = ce == "multe"
            c["pas"] = "loc" if c["pas"] == "forma" and c["multe"] == m and c["forma"] else "forma"
            c["multe"] = m and (c["pas"] == "forma" and (c["forma"] is not None or not c["multe"]))
        elif ce == "intoarce" and c["loc"]:
            def intors(f, loc):
                s = "-" if loc["sens"] == "+" else "+"
                return dict(loc, sens=s) if f.get("sursa") else self.doc.loc_gol(f, c["oid"], [loc["corp"]], s) or loc
            self._gol_lista([dict(x, loc=x["loc"] and intors(x["forma"], x["loc"])) for x in c["lista"]])
        self._gol_arata()

    def _gol_gata(self):
        if self.cmd is None:
            return
        self._gol_arata()
        ops, oid = self.cmd["ops"], self.cmd["oid"]
        if not ops:
            return
        ops = [{k: v for k, v in o.items() if k not in ("id", "tip", "vizibil")} for o in ops]
        o = ops[0]
        if o["fel"] == "stanta":
            self.setari.setValue("gol_drept", o["drept"])
            self.setari.setValue("gol_unghi", o["unghi"])
        try:
            if oid is None:
                oid = (self.doc.gol(**o) if len(ops) == 1 else self.doc.gauri(ops)[-1])["id"]
            else:                                # forma poate trece de la desen la o muchie si invers
                al_lui = {k: o.pop(k, None) for k in ("schita_id", "profil", "baza", "sursa", "cu", "corp", "sens")}
                if self.p_gol.toate.isChecked():
                    self.doc.modifica_gauri(oid, al_lui, True, **o)
                else:
                    self.doc.modifica_gol(oid, **o, **al_lui)
        except EroareSolid as e:
            self.p_gol.spune(str(e), True)
            return
        self.opreste()
        self._pune_ales(oid)
