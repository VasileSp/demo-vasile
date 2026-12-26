"""Comanda Gol: scade dintr-un corp o forma din desen sau muchia altui gol. Parte din Fereastra.

Se alege forma, programul intreaba ce fel de gol este, apoi se vede corpul gaurit. Golul porneste de pe fata cea mai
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
        o, sel = self.doc.op(oid), self.sel
        self.cmd = {"tip": "gol", "oid": oid, "pas": "forma", "forma": None, "loc": None, "op": None}
        self._arata_corpuri()
        if not self.v.corpuri:
            self.opreste()
            self._indica("Pentru un gol trebuie intai un corp vizibil.")
            return
        self.p_gol.titlu.setText("Gol" if o is None else "Modifica " + o["nume"])
        self.p_gol.pune(o, float(self.setari.value("gol_drept", 5.0)), float(self.setari.value("gol_unghi", 1.0)))
        self.panou.setCurrentWidget(self.p_gol)
        if o:
            self.cmd["forma"] = {k: o[k] for k in ("schita_id", "profil", "sursa") if o.get(k) is not None}
            self.cmd["loc"] = {k: o[k] for k in ("corp", "sens", "baza", "cu") if o.get(k) is not None}
            self.cmd["pas"] = "loc"
        elif sel:
            self._gol_forma({"schita_id": sel[0], "profil": list(sel[1].cheie)})
            return
        self._gol_arata()

    def _gol_profil(self):
        """Profilul formei alese sau None."""
        f = self.cmd["forma"]
        if not f:
            return None
        try:
            return self.doc.profil(f, self.doc.stare(self.cmd["oid"])["st"])[1]
        except EroareSolid:
            return None

    def _gol_forma(self, forma):
        c = self.cmd
        c.update(forma=forma, pas="loc", loc=None)
        p = self._gol_profil()
        self.p_gol.forma_noua(p.lant[0]["r"] * 2 if p and p.lant[0]["t"] == "C" else None)
        c["loc"] = self.doc.loc_gol(forma, c["oid"], [k for k in self.v.corpuri])
        if self.v.drept_pe(self.doc.plan(self.doc.profil(forma, self.doc.stare(c["oid"])["st"])[0])):
            self.v.priveste("izo", incadreaza=False)
        self._gol_arata()

    def _gol_date(self):
        """Operatia dupa panou sau None (ceva nu este ales inca)."""
        c, d = self.cmd, self.p_gol.valori()
        if not c["forma"] or not c["loc"] or d is None:
            return None
        o = dict(c["forma"], tip="gol", vizibil=True, **c["loc"], **d)
        return o if c["oid"] is None else dict(o, id=c["oid"])

    def _gol_arata(self):
        """Corpul gaurit, unealta, textele panoului."""
        c, p = self.cmd, self.p_gol
        if c is None or c["tip"] != "gol":
            return
        self._t_prev.stop()
        prof = self._gol_profil()
        p.forma.setChecked(c["pas"] == "forma")
        if c["forma"]:
            la = c["forma"].get("sursa")
            de = f"muchia de la {self.doc.nume(la['op'])}" if la else self.doc.op(c["forma"]["schita_id"])["nume"]
            p.forma.setText(f"{prof.descriere()}  ({de})" if prof else "forma nu mai exista")
        else:
            p.forma.setText("alegeti-o in desen sau pe un corp")
        p.cerc(prof is not None and prof.lant[0]["t"] == "C", prof is not None)
        o, rau, spus, unelte = self._gol_date(), "", "", ()
        c["op"] = None
        if not c["forma"]:
            spus = "Forma: un contur inchis din desen sau marginea altui gol."
        elif not c["loc"]:
            rau = "Forma nu se afla in dreptul niciunui corp vizibil."
        elif p.fel_ales() is None:
            spus = "Ce fel de gol este? Alegeti mai sus."
        elif o is None:
            rau = "Valorile marcate cu rosu nu sunt bune."
        else:
            o.setdefault("id", -1)
            s = self.doc.stare(c["oid"], o)
            rau = s["rele"].get(o["id"], "")
            if not rau:
                c["op"] = o
                g = s["st"][o["id"]]
                unelte = self.doc.unelte(g)
                spus = self._gol_text(g, o)
        p.pune_loc(self._gol_loc(), c["loc"] is not None)
        self.v.evidentiaza()
        self.v.contururi()
        self.v.unealta()
        self._arata_corpuri()
        if unelte:
            self.v.unealta(unelte)
        elif prof is not None:
            st = self.doc.stare(c["oid"])["st"]
            la = c["forma"].get("sursa")
            if la:
                h = self.doc._geo(la["op"], st)
                self.v.contur(h.pct(prof.pts, h.h[la["la"]]), C_SEL)
            else:
                self.v.evidentiaza(c["forma"]["schita_id"], prof)
        p.b_ok.setEnabled(c["op"] is not None)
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
        c = self.cmd
        if not c["loc"]:
            return ""
        if c["forma"].get("sursa"):
            return "muchia aleasa"
        b = c["loc"]["baza"]
        return self._text_baza(dict(schita_id=c["forma"]["schita_id"], baza=b, id=c["oid"], cu=c["loc"].get("cu")))

    def _gol_indica(self):
        c = self.cmd
        if c["pas"] == "forma":
            return "Gol: alegeti forma - un contur din desen sau marginea altui gol."
        if self.p_gol.fel_ales() is None:
            return "Gol: alegeti ce fel de gol este."
        return "Gol: verificati datele, apoi Enter sau OK. Clic pe o suprafata = porneste de acolo. Esc = renunta."

    def _gol_normala(self, corp):
        """Normala desenului formei, asa cum sta fata de corp: desenul merge cu piesa montata."""
        n = self.doc.plan(self.doc.op(self.cmd["forma"]["schita_id"])).n
        cu = (self.cmd["loc"] or {}).get("cu")
        if cu and cu in corp["membri"]:
            return corp["st"][cu]["T"][:3, :3] @ n, {"cu": cu}
        return n, {}

    # ---- mouse
    def _gol_sub(self, x, y):
        """Ce se afla sub cursor: ("forma", forma, element sau (sid, profil)) | ("loc", fata) | None."""
        if self.cmd["pas"] == "forma":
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
        if self.cmd["forma"].get("sursa"):
            return None
        f = self.v.fata_la(x, y)
        fp = f and self.v.corpuri[f[0]]["fete"][f[1]]
        n = f and self._gol_normala(self.v.corpuri[f[0]]["corp"])[0]
        return ("loc", f, fp) if fp and abs(fp[1] @ n) > 1 - 1e-9 else None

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
            self._gol_forma(r[1])
            return
        corp = self.v.corpuri[r[1][0]]["corp"]
        b = self.doc.refera(corp, *self._pe_fata(r[1][2], r[2]))
        if b is None:
            return
        n, cu = self._gol_normala(corp)
        self.cmd["loc"] = dict(corp=b["op"], baza=b, sens="-" if r[2][1] @ n > 0 else "+", **cu)
        self._gol_arata()

    # ---- panoul
    def _gol_actiune(self, ce):
        c = self.cmd
        if c is None or c["tip"] != "gol":
            return
        if ce == "forma":
            c["pas"] = "loc" if c["pas"] == "forma" and c["forma"] else "forma"
        elif ce == "intoarce" and c["loc"]:
            s = "-" if c["loc"]["sens"] == "+" else "+"
            c["loc"] = dict(c["loc"], sens=s) if c["forma"].get("sursa") else \
                self.doc.loc_gol(c["forma"], c["oid"], [c["loc"]["corp"]], s) or c["loc"]
        self._gol_arata()

    def _gol_gata(self):
        if self.cmd is None:
            return
        self._gol_arata()
        o, oid = self.cmd["op"], self.cmd["oid"]
        if o is None:
            return
        o = {k: v for k, v in o.items() if k not in ("id", "tip", "vizibil")}
        if o["fel"] == "stanta":
            self.setari.setValue("gol_drept", o["drept"])
            self.setari.setValue("gol_unghi", o["unghi"])
        if oid is None:
            oid = self.doc.gol(**o)["id"]
        else:
            for k in ("schita_id", "profil", "baza", "sursa", "cu"):   # forma poate trece de la desen la o muchie si invers
                o.setdefault(k, None)
            self.doc.modifica_gol(oid, **o)
        self.opreste()
        self._pune_ales(oid)
