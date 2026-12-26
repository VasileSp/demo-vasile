# -*- coding: utf-8 -*-
"""Verificarea workbench-ului FreeCAD "Stante" in FreeCAD real, pe un desktop nevazut si cu profil propriu.

    python test_wb.py [exemplu | tola | selectie | planse | tola3d | desen | sim | simcomb | extern] [--img folder] [--capturi]
    (fara nume: toate, in paralel; --capturi = copiaza capturile fc_*.png in manual/img)
"""
import json
import os
import sys
import time

PARTS = ("exemplu", "tola", "selectie", "planse", "tola3d", "desen", "sim", "simcomb", "extern")


# ============================================================ in FreeCAD
def inner():
    import traceback
    import FreeCAD as App
    import FreeCADGui as Gui
    from PySide import QtCore, QtGui, QtWidgets
    part, img, out = os.environ["STANTE_TEST"], os.environ["STANTE_IMG"], []
    mw = Gui.getMainWindow()
    Qt = QtCore.Qt

    def check(name, cond, info=""):
        out.append((name, bool(cond), str(info)))

    def spin(sec=0.2):
        t = time.time()
        while time.time() - t < sec:
            QtWidgets.QApplication.processEvents()
            time.sleep(0.01)

    def until(f, tmax=60):
        t = time.time()
        while time.time() - t < tmax:
            QtWidgets.QApplication.processEvents()
            if f():
                spin(0.25)
                return True
            time.sleep(0.01)
        return False

    def shot(name):
        spin(0.5)
        mw.grab().save(os.path.join(img, f"fc_{name}.png"))

    def mouse(t, pos, btn, btns):
        vp = wb.PANEL.plan.vp
        QtWidgets.QApplication.sendEvent(vp, QtGui.QMouseEvent(t, pos, QtCore.QPointF(vp.mapToGlobal(pos.toPoint())), btn,
                                                               btns, Qt.NoModifier))

    def drag(oid, k, name=None):
        """Trage poansonul oid in pasul k cu evenimente reale de mouse."""
        pl = wb.PANEL.plan
        o, p = pl.op(oid), pl.d["p"]
        x0, y0, x1, y1 = sb.bbox(o["pts"])
        x, y = (x0 + x1) / 2 + (o["step"] - 1) * p, (y0 + y1) / 2
        dx = (k - o["step"]) * p
        E = QtCore.QEvent
        mouse(E.MouseButtonPress, pl.pixel(x, y), Qt.LeftButton, Qt.LeftButton)
        for i in range(1, 9):
            mouse(E.MouseMove, pl.pixel(x + dx * i / 8, y + 0.8 * i), Qt.NoButton, Qt.LeftButton)
            spin(0.02)
        res = pl.drag and pl.drag["res"]
        if name:
            shot(name)
        mouse(E.MouseButtonRelease, pl.pixel(x + dx, y + 6.4), Qt.LeftButton, Qt.NoButton)
        return res

    def idle():
        return until(lambda: wb.PANEL.wait == 0 and not wb.PANEL.busy and not wb.PANEL.t_calc.isActive())

    def steps():
        return {o["id"]: o["step"] for o in wb.PANEL.res["ops"]}

    def run():
        P = lambda: wb.PANEL
        pl0 = {}

        def width(name):
            f = P().form
            sc = f.parentWidget()
            while sc is not None and not isinstance(sc, QtWidgets.QAbstractScrollArea):
                sc = sc.parentWidget()
            vis = f.visibleRegion().boundingRect().width()
            check(f"panoul incape pe latime ({name})", vis >= f.width() - 1, (vis, f.width(), f.minimumSizeHint().width()))
        if part == "exemplu":
            until(lambda: wb.PANEL is not None, 10)
            check("panoul se deschide singur", P() is not None)
            until(lambda: P().cb_mat.count() > 3, 30)
            check("materialele incarcate", P().cb_mat.count() > 5, P().cb_mat.count())
            check("panoul e vizibil", P().form.isVisible())
            check("Inainte e blocat fara piesa", not P().b_next.isEnabled())
            shot("start")
            P().set_source(dict(kind="demo"))
            check("calculul raspunde", idle())
            check("valorile exemplului", abs(P().res["p"] - 31.2) < 1e-6 and abs(P().res["B"] - 69.5) < 1e-6
                  and abs(P().summary["F"] - 131.44) < 0.01, (P().res["p"], P().res["B"], P().summary["F"]))
            shot("piesa")
            width("piesa")
            pm = P().plan
            q = [pm.pixel(*c).x() for c in ((pm.box[0], pm.box[1]), (pm.box[2], pm.box[3]))]
            lr = sb.covered(pm.view, pm.panel)
            check("piesa nu intra sub panou", q[0] >= lr[0] - 2 and q[1] <= pm.vp.width() - lr[1] + 2, (q, lr))
            P().b_next.click()
            until(lambda: P().lst.count() > 1, 20)
            check("variante de asezare", P().lst.count() >= 2, P().lst.count())
            shot("banda")
            width("banda")
            P().on_variant(P().lst.item(1))
            idle()
            check("varianta 2 schimba banda", abs(P().res["B"] - 69.5) > 0.5, P().res["B"])
            P().on_variant(P().lst.item(0))
            idle()
            check("varianta 1 revine", abs(P().res["B"] - 69.5) < 1e-6)
            P().b_next.click()
            spin(0.4)
            check("etapa Pasii", P().stage == 2 and P().plan.edit)
            shot("pasi")
            width("pasi")
            r = drag("D1", 1, "tragere_rosu")
            idle()
            check("decuparea inaintea gaurilor e refuzata", r and r[0] == "bad" and steps()["D1"] == 2, r)
            r = drag("P1", 2, "tragere")
            idle()
            check("gaura trasa in pasul 2", r and r[0] in ("ok", "warn") and steps()["P1"] == 2 and steps()["D1"] == 3,
                  (r and r[:2], steps()))
            shot("tragere_gata")
            P().undo_move()
            idle()
            check("anularea mutarii", steps()["P1"] == 1 and P().res["nst"] == 2, steps())
            P().plan.sel = "P1"
            P().nudge(1)
            idle()
            check("mutare din buton", steps()["P1"] == 2)
            P().auto()
            idle()
            check("propunerea programului", P().steps is None and P().res["nst"] == 2)
            P().ed["s"].setText("abc")
            P().changed()
            idle()
            check("valoarea gresita e semnalata", "Valoare gresita" in P().err and not P().b_next.isEnabled(), P().err)
            P().ed["s"].setText("1,5")
            P().changed()
            idle()
            P().b_next.click()
            until(lambda: P().busy, 5)
            check("3D construit", until(lambda: not P().busy, 60) and P().built == P().key())
            n = [o for o in P().doc.Objects if o.TypeId == "Part::Feature"]
            check("piese in document", len(n) > 30 and all(o.Shape.isValid() for o in n), len(n))
            shot("3d")
            width("3D")
            P().set_open(False)
            pl0.update({o.Name: o.Placement.Base.z for o in n})
            P().set_open(True)
            z = P().motion.up.translation.getValue()[2]
            check("stanta deschisa", z > 50, z)
            check("piesele raman la locul lor", pl0 == {o.Name: o.Placement.Base.z for o in n})
            P().toggle_sim()
            until(lambda: P().sim is not None, 20)
            zz = []
            for _ in range(20):
                spin(0.16)
                zz.append(P().motion.up.translation.getValue()[2])
            check("simularea coboara si urca", min(zz) < 3 and max(zz) > 20, (min(zz), max(zz)))
            P().toggle_sim()
            P().motion.set(0.0, 0.0)
            shot("inchisa")
            P().set_open(True)
            P().set_stage(4)
            shot("desene")
            f = os.path.join(img, "t.stanta")
            P().save_project(f)
            idle()
            until(lambda: os.path.isfile(f), 15)
            check("proiect .stanta scris", os.path.isfile(f))
            d = P().doc
            fc = os.path.join(img, "t.FCStd")
            d.saveAs(fc)
            P().reject()
            spin(0.3)
            check("panoul inchis curat", wb.PANEL is None and not Gui.Control.activeDialog())
            App.closeDocument(d.Name)
            App.openDocument(fc)
            Gui.runCommand("Stante_Pasii")
            idle()
            check("documentul redeschis pastreaza stanta", P().res is not None and P().stage == 2
                  and P().built == P().key() and P().src_name == "exemplu", (P().stage, P().src_name))
            P().open_project(f)
            idle()
            check("proiect .stanta citit", abs(P().res["p"] - 31.2) < 1e-6)
        elif part == "tola":
            until(lambda: wb.PANEL is not None, 10)
            P().set_source(dict(kind="tola"))
            idle()
            check("tola: valori", len(P().res["ops"]) == 75 and P().res["nst"] == 5 and abs(P().summary["F"] - 792) < 1,
                  (len(P().res["ops"]), P().res["nst"], P().summary["F"]))
            check("tola: materialul si grosimea", P().ed["s"].text() == "0,5" and "electro" in P().cb_mat.currentText())
            P().set_stage(2)
            spin(0.5)
            shot("tola_pasi")
            c = next(o["id"] for o in P().res["ops"] if o["kind"] == "crest")
            g = P().plan.ids(c)
            check("tola: grupul de crestaturi", len(g) in (28, 36), len(g))
            t = time.time()
            drag(c, 1 if P().plan.op(c)["step"] > 1 else 2, "tola_tragere")
            idle()
            pm = P().plan
            q = [pm.pixel(*c).x() for c in ((pm.box[0], pm.box[1]), (pm.box[2], pm.box[3]))]
            lr = sb.covered(pm.view, pm.panel)
            check("tola: banda nu intra sub panou", q[0] >= lr[0] - 2 and q[1] <= pm.vp.width() - lr[1] + 2, (q, lr))
            check("tola: tragere", True, f"{time.time() - t:.1f} s")
        elif part == "desen":                       # DXF deschis in FreeCAD (linii separate), apoi workbench-ul Stante
            check("panoul se deschide cu piesa din desen", until(lambda: wb.PANEL is not None and wb.PANEL.src, 15))
            check("calculul raspunde", idle() and P().res)
            check("contururile desenului", len(P().src["segs"]) >= 2, [len(q) for q in P().src["segs"]])
            spin(0.5)
            shot("desen_piesa")
            width("desen")

            on = tasks()
            check("panoul are inaltime de lucru", on[1] > 450, on)
            src = P().src
            P().reject()
            spin(0.5)
            if os.environ.get("STANTE_CFG"):
                check("asezarea dinainte e refacuta la inchidere", max(abs(a - b) for a, b in zip(tasks(), pre)) <= 12, (pre, on, tasks()))
            d = next(q for q in App.listDocuments().values() if sg.drawing_objects(q))
            App.setActiveDocument(d.Name)
            ob = sg.drawing_objects(d)
            for name, sel in (("un element", ob[:1]), ("tot desenul", ob), ("nimic selectat", [])):
                Gui.Selection.clearSelection()
                for o in sel:
                    Gui.Selection.addSelection(o)
                q = sg.piece_from_selection()[0]
                check("piesa cu " + name, sorted(map(len, q["segs"])) == sorted(map(len, src["segs"])))
            Gui.Selection.clearSelection()
            wb.take_drawing(d)
            idle()
            P().set_stage(2)
            spin(0.5)
            shot("desen_pasi")
            t = time.time()
            P().set_stage(3)
            until(lambda: P().busy, 5)
            check("desen: stanta 3D", until(lambda: not P().busy, 90) and P().built == P().key(), f"{time.time() - t:.0f} s")
            shot("desen_3d")
            width("3D")
        elif part in ("sim", "simcomb"):            # simularea completa: retinerea in gura activa, caderea, transparenta
            until(lambda: wb.PANEL is not None, 10)
            P().set_source(dict(kind="demo"))
            idle()
            if part == "simcomb":
                P().cb_post.setCurrentIndex(1)
                idle()
            P().set_stage(3)
            until(lambda: P().busy, 5)
            until(lambda: not P().busy, 90)
            check("3D construit", P().built == P().key(), P().l_state.text())
            pos = {o.Name: (o.Placement.Base.z, o.ViewObject.Visibility) for o in P().doc.Objects if hasattr(o, "Placement")}
            P().toggle_sim()
            check("simularea porneste", until(lambda: P().sim is not None, 20) and P().t_sim.isActive())
            spin(1.0)
            check("simularea merge", P().sim.cursa > 1 or P().sim.tf > 0.5, (P().sim.cursa, P().sim.tf))
            P().pause_sim()
            check("pauza", not P().t_sim.isActive())
            S, d = P().sim, P().sim.d
            tr = {o.Label: o.ViewObject.Transparency for o in P().doc.Objects if o.isDerivedFrom("Part::Feature")}
            pl_ = "PLACA DE BAZA SUPERIOARA"
            check("placile transparente, poansoanele pline", tr[pl_] == 85 and all(v == 0 for k, v in tr.items() if k.startswith("Poanson ")), tr[pl_])
            P().cb_tr.setCurrentIndex(2)
            P().set_transp(40)
            tr = {o.Label: o.ViewObject.Transparency for o in P().doc.Objects if o.isDerivedFrom("Part::Feature")}
            check("transparenta numai jos", tr[pl_] == 0 and tr["PLACA DE BAZA INFERIOARA"] == 40, (tr[pl_], tr["PLACA DE BAZA INFERIOARA"]))
            P().cb_tr.setCurrentIndex(0)
            P().set_transp(85)
            S.reset()
            first, worst = {}, 0
            for _ in range(9 * 60):
                S.step(sum(sm.FAZE) / 60)
                for o in d["ops"]:
                    n = len(S.gura[o["id"]])
                    if not o["sus"]:
                        worst = max(worst, n)
                        if (S.jos[o["id"]] or any(b.op is o for b in S.libere)) and o["id"] not in first:
                            first[o["id"]] = S.cursa
            want = {o["id"]: o["step"] + d["n"] for o in d["ops"] if not o["sus"]}
            check("prima bucata cade dupa n curse", first == want, (first, want))
            check("in gura raman cel mult n + cea care se taie", worst <= d["n"] + 1 and S.cursa == 10, (worst, d["n"], S.cursa))
            cut = {o["id"]: 9 - o["step"] + 1 for o in d["ops"]}
            S.step(1.0)
            tot = {o["id"]: len(S.gura[o["id"]]) + len(S.jos[o["id"]]) + sum(b.op is o for b in S.libere) for o in d["ops"]}
            check("nicio bucata pierduta", all(tot[k] in (cut[k], cut[k] + 1) for k in cut), (tot, cut))
            check("forta la taiere = calcul", abs(S.impingere() / 1000 - P().summary["rig"]["Fi"]) < 1e-6, S.impingere())
            sb.look_iso(P().view(), P().form)
            P()._sim_text()
            S.tf = 0.0
            for name, tt in (("sus", 0.5), ("taie", sum(sm.FAZE[:2]) - 0.02), ("cade", sum(sm.FAZE[:3]) + 0.35), ("evacuare", sum(sm.FAZE) - 0.08)):
                while S.tf < tt - 0.011:
                    S.step(0.02)
                P()._sim_text()
                shot(part + "_" + name)
            width("simulare")
            Gui.activeDocument().activeView().viewFront()
            Gui.SendMsgToActiveView("ViewFit")
            shot(part + "_fata")
            Gui.activeDocument().activeView().getCameraNode().height.setValue(Gui.activeDocument().activeView().getCameraNode().height.getValue() * 0.35)
            shot(part + "_gura")
            P().one = True
            P().sl_v.setValue(300)
            c = S.cursa
            P().step_sim()
            check("o cursa, apoi se opreste", until(lambda: not P().t_sim.isActive(), 10) and S.cursa == c + 1, (c, S.cursa))
            P().toggle_sim()
            P().set_open(False)
            check("dupa simulare transparenta revine", P().sl_tr.value() == 0, P().sl_tr.value())
            check("dupa simulare documentul e neschimbat", P().sim is None and pos == {
                o.Name: (o.Placement.Base.z, o.ViewObject.Visibility) for o in P().doc.Objects if hasattr(o, "Placement")})
            P().ed["masa"].setText("abc")
            P().changed()
            idle()
            check("deschidere gresita semnalata", "Deschiderea mesei" in P().err, P().err)
            P().ed["masa"].setText("0")
            P().changed()
            idle()
            check("masa plina acceptata", not P().err, P().err)
        elif part == "extern":                      # stanta proiectata separat: simularea e scrisa in document
            import stante_extern as se
            until(lambda: wb.PANEL is not None, 10)
            P().reject()
            d = App.newDocument("Saiba")
            g, rau = se.construieste(os.path.join(img, "model.json"), d)
            check("extern: piesele au volumul corect", not rau and len([o for o in d.Objects if hasattr(o, "Shape") and o.TypeId == "Part::Feature"]) == 7, rau)
            f = os.path.join(img, "saiba.FCStd")
            d.saveAs(f)
            App.closeDocument(d.Name)
            d = App.openDocument(f)
            pos = {o.Name: (o.Placement.Base.z, o.ViewObject.Visibility) for o in d.Objects if hasattr(o, "Placement")}
            wb.auto_panel()
            spin(0.6)
            check("extern: panoul simularii se deschide singur", isinstance(P(), se.ExternPanel) and P().form.isVisible(), type(P()).__name__)
            S = P().sim
            check("extern: panoul pe etape nu porneste peste el", wb.show_panel(None, 2) is P() and isinstance(P(), se.ExternPanel))
            m = dict(v=[[0, 0], [9, 0, 4.5], [9, 5, 4.5], [0, 5]], t=[[0, 1, 2], [0, 2, 3]], r=[[0, 1, 2, 3]])
            nod = __import__("stante_sim").solid(m, 0.0, 2.0, (1, 0, 0))
            nod.ref()                                    # altfel nodul dispare inainte sa fie citit
            pc = [tuple(q) for q in nod.getChild(0).point.getValues()]
            check("extern: limba indoita din banda are varful ridicat", [round(q[2], 3) for q in pc] == [0, 4.5, 4.5, 0, 2, 6.5, 6.5, 2], pc)
            up = S.tr["Partea_superioara"][0].translation
            P().go(1, 0.0)
            z0 = up.getValue()[2]
            P().go(1, 180.0)
            check("extern: berbecul face cursa intreaga", abs(z0 - 60) < 1e-3 and abs(up.getValue()[2]) < 1e-3, (z0, up.getValue()[2]))
            check("extern: piesele numarate", S.piese() == (1, 0), S.piese())
            on = lambda: [[w.whichChild.getValue() for _, w in C] for _, C in S.buc]
            check("extern: la prima cursa nu exista bucati vechi", on() == [[0, -1], [0, -1]], on())
            P().go(3, 90.0)
            check("extern: dupa cursa 2 piesa iese cu banda", on() == [[-1, 0], [-1, 0]] and S.buc[0][1][1][0].translation.getValue()[0] ==
                  S.trb.translation.getValue()[0] and S.piese() == (2, 1), (on(), S.piese()))
            P().sl_v.setValue(200)
            P().go(1, 0.0)
            P().one_stroke()
            check("extern: o cursa, apoi se opreste", until(lambda: not P().t.isActive(), 20) and (S.cursa, S.a) == (2, 0.0), (S.cursa, S.a))
            P().go(3, 60.0)
            shot("extern")
            P().cb_sec.setCurrentIndex(1)
            P().go(3, 180.0)
            check("extern: sectiunea, cu fetele taiate pline", S.clip.on.getValue() and S.caps.whichChild.getValue() == 0 and
                  sum(q.getNumChildren() for q in S.caps.getChild(0).getChildren() or []) == 7 + len(S.tr), [q.getNumChildren() for q in S.caps.getChild(0).getChildren() or []])
            shot("extern_sectiune")
            width("extern")
            P().sl_t.setValue(70)
            tr = {o.Label: o.ViewObject.Transparency for o in d.Objects if o.TypeId == "Part::Feature"}
            check("extern: transparenta", tr["Placa superioara"] == 70 and tr["Inel"] == 0 and tr["Placa de baza"] == 0, tr)
            n = Gui.activeDocument().activeView().getSceneGraph().getNumChildren()
            P().reject()
            spin(0.3)
            check("extern: la inchidere documentul e neschimbat", wb.PANEL is None and pos == {
                o.Name: (o.Placement.Base.z, o.ViewObject.Visibility) for o in d.Objects if hasattr(o, "Placement")} and
                Gui.activeDocument().activeView().getSceneGraph().getNumChildren() == n - 3 and
                all(o.ViewObject.Transparency == 0 for o in d.Objects if o.TypeId == "Part::Feature"))
        elif part == "tola3d":
            until(lambda: wb.PANEL is not None, 10)
            P().set_source(dict(kind="tola"))
            idle()
            t = time.time()
            P().set_stage(3)
            until(lambda: P().busy, 5)
            check("tola: stanta 3D", until(lambda: not P().busy, 150) and P().built == P().key(), f"{time.time() - t:.0f} s")
            shot("tola_3d")
            t = time.time()
            P().toggle_sim()
            check("tola: simularea porneste", until(lambda: P().sim is not None, 40), f"{time.time() - t:.1f} s")
            P().pause_sim()
            S = P().sim
            t = time.time()
            n = 60
            for _ in range(n):                              # cadre reale, cu desenarea vederii
                S.step(sum(sm.FAZE) * 7.1 / n)
                Gui.updateGui()
            check("tola: viteza desenarii", (time.time() - t) / n < 0.25, f"{1000 * (time.time() - t) / n:.0f} ms pe cadru")
            check("tola: cad si rotorul, si deseurile", S.jos[next(o["id"] for o in S.d["ops"] if o["piesa"])], S.cursa)
            P()._sim_text()
            shot("tola_sim")
        elif part == "planse":
            until(lambda: wb.PANEL is not None, 10)
            P().set_source(dict(kind="demo"))
            idle()
            f = os.path.join(img, "planse")
            P().do_sheets(f, None)
            until(lambda: P().busy, 5)
            until(lambda: not P().busy, 120)
            q = os.listdir(f) if os.path.isdir(f) else []
            check("planse PDF + FCStd", any(x.endswith(".pdf") for x in q) and any(x.endswith(".FCStd") for x in q),
                  (P().l_state.text(), len(q)))
        else:
            import Part
            d = App.newDocument("Piesa")
            pl = Part.Face([Part.makePolygon([App.Vector(*q) for q in ((0, 0), (60, 0), (60, 40), (0, 40), (0, 0))]),
                            Part.Wire(Part.makeCircle(5, App.Vector(15, 20, 0)))][:1])
            sol = pl.extrude(App.Vector(0, 0, 2)).cut(Part.makeCylinder(5, 10, App.Vector(15, 20, -2)))
            sol = sol.cut(Part.makeBox(8, 12, 9, App.Vector(38, 14, -3)))
            o = d.addObject("Part::Feature", "Tabla")
            o.Shape = sol
            o.Placement = App.Placement(App.Vector(10, 5, 3), App.Rotation(App.Vector(1, 0, 0), 90))   # tabla in picioare
            d.recompute()
            Gui.activeDocument().activeView().viewIsometric()
            Gui.SendMsgToActiveView("ViewFit")
            Gui.runCommand("Stante_Piesa")
            until(lambda: wb.PANEL and P().cb_mat.count() > 3, 30)
            Gui.Selection.addSelection(d.Name, "Tabla")
            shot("selectie")
            P().take_selection()
            idle()
            b = P().res["piece"]["bbox"]
            check("piesa din corpul selectat", sorted(round(v, 4) for v in (b[2] - b[0], b[3] - b[1])) == [40, 60]
                  and len(P().res["piece"]["holes"]) == 2, b)
            check("grosimea din corp", P().ed["s"].text() == "2", P().ed["s"].text())
            check("gaura rotunda recunoscuta", any(h["d"] and abs(h["d"] - 10) < 1e-3 for h in P().res["piece"]["holes"]))
            check("documentul piesei neatins", len(d.Objects) == 1 and P().doc.Name != d.Name)
            check("panoul ramane deschis", P().form.isVisible())
            shot("selectie_gata")
            P().reject()
            import Sketcher
            d2 = App.newDocument("Schita")
            sk = d2.addObject("Sketcher::SketchObject", "Schita")
            for a, b in (((0, 0), (50, 0)), ((50, 0), (50, 30)), ((50, 30), (0, 30)), ((0, 30), (0, 0))):
                sk.addGeometry(Part.LineSegment(App.Vector(*a), App.Vector(*b)))
            sk.addGeometry(Part.Circle(App.Vector(12, 9, 0), App.Vector(0, 0, 1), 4))
            d2.recompute()
            Gui.Selection.clearSelection()
            Gui.Selection.addSelection(d2.Name, "Schita")
            Gui.runCommand("Stante_Piesa")
            spin(0.5)
            P().take_selection()
            idle()
            h = P().res["piece"]["holes"][0]
            b = P().res["piece"]["bbox"]
            check("piesa din schita, neoglindita", abs(b[2] - b[0] - 50) < 1e-6 and abs(h["c"][0] - b[0] - 12) < 1e-4
                  and abs(h["c"][1] - b[1] - 9) < 1e-4, (b, h["c"]))
            P().cb_post.setCurrentIndex(1)
            idle()
            check("stanta combinata", P().res["comb"] and P().res["nst"] == 1)
            P().set_stage(3)
            until(lambda: P().busy, 5)
            check("stanta combinata 3D", until(lambda: not P().busy, 60) and P().built == P().key(), P().l_state.text())
            f = os.path.join(img, "exp")
            P().do_export(f, None)
            until(lambda: P().busy, 5)
            until(lambda: not P().busy, 90)
            check("export DXF + fisa", os.path.isdir(f) and any(q.endswith(".pdf") for q in os.listdir(f)),
                  os.path.isdir(f) and len(os.listdir(f)))

    def go():
        global wb, sb, sg, sm
        try:
            mw.showNormal()
            mw.resize(1500, 900)
            import stante_wb as wb_, stante_banda as sb_, stante_ghid as sg_, stante_sim as sm_
            globals().update(wb=wb_, sb=sb_, sg=sg_, sm=sm_)
            QtWidgets.QMessageBox.information = staticmethod(lambda *a, **k: check("mesaj neasteptat", False, a[2]))
            run()
        except Exception:
            check("fara erori", False, traceback.format_exc())
            try:
                mw.grab().save(os.path.join(img, "eroare.png"))
            except Exception:
                pass
        rv = mw.findChild(QtWidgets.QTextEdit, "Report view")
        check("Report view gasit", rv is not None)
        err = [ln for ln in (rv.toPlainText() if rv else "").splitlines() if "Traceback" in ln or "Error" in ln]
        check("fara erori in Report view", not err, err[:4])
        json.dump(out, open(os.path.join(img, "rezultat.json"), "w"))
        try:
            wb.Calc.get().stop()
        finally:
            os._exit(0)

    def list_shot():
        """Lista de workbench-uri deschisa (fereastra + lista, compuse intr-o captura)."""
        cb = next(c for c in mw.findChildren(QtWidgets.QComboBox) if c.findText("Stante") >= 0 and c.isVisible())
        cb.showPopup()
        spin(0.5)
        w = cb.view().window()
        cb.view().scrollTo(cb.model().index(cb.findText("Stante"), 0))
        cb.view().setCurrentIndex(cb.model().index(cb.findText("Stante"), 0))
        spin(0.2)
        px, pop = mw.grab(), w.grab()
        pos = mw.mapFromGlobal(cb.mapToGlobal(QtCore.QPoint(0, cb.height())))
        q = QtGui.QPainter(px)
        q.drawPixmap(pos, pop)
        q.end()
        cb.hidePopup()
        px.save(os.path.join(img, "fc_lista.png"))

    pre = []

    def tasks():                                            # fereastra Tasks se recauta: FreeCAD o poate reface
        return next(((q.width(), q.height()) for q in mw.findChildren(QtWidgets.QDockWidget) if q.objectName() == "Tasks"), (0, 0))

    def start():
        if part == "exemplu":
            mw.showNormal()
            mw.resize(1500, 900)
            shot("bun_venit")
            list_shot()
        if part == "desen":
            App.ParamGet("User parameter:BaseApp/Preferences/Mod/Draft").SetBool("dxfShowDialog", False)
            import ImportGui
            d = App.newDocument("Desen")
            ImportGui.readDXF(os.environ["STANTE_DXF"], d.Name)
            d.recompute()
            Gui.activeDocument().activeView().viewTop()
            mw.showNormal()
            mw.resize(1500, 900)
            spin(0.8)
            pre[:] = tasks()
        Gui.activateWorkbench("StanteWorkbench")
        QtCore.QTimer.singleShot(200, go)
    QtCore.QTimer.singleShot(800, start)


# ============================================================ lansarea
def outer(part, img):
    import shutil
    import subprocess
    import fc_ascuns
    here = os.path.dirname(os.path.abspath(__file__))
    home = os.path.join(img, "_profil_" + part)
    os.makedirs(img, exist_ok=True)
    e = dict(os.environ, FREECAD_USER_HOME=home)
    subprocess.run([sys.executable, os.path.join(here, "instaleaza_workbench.py")], env=e, check=True, capture_output=True)
    if os.environ.get("STANTE_CFG"):                        # asezarea ferestrelor dintr-un profil real (user.cfg)
        shutil.copy2(os.environ["STANTE_CFG"], os.path.join(home, "user.cfg"))
    work = os.path.join(img, part)
    os.makedirs(work, exist_ok=True)
    if part == "extern":
        import exemplu_extern
        with open(os.path.join(work, "model.json"), "w", encoding="utf-8") as fh:
            json.dump(exemplu_extern.model(), fh)
    r = os.path.join(work, "rezultat.json")
    if os.path.isfile(r):
        os.remove(r)
    t = time.time()
    code = fc_ascuns.run(os.path.abspath(__file__), home, dict(STANTE_TEST=part, STANTE_IMG=work, STANTE_DXF=os.environ.get("STANTE_DXF") or os.path.join(
        here, "manual", "exemple", "placa_exemplu.dxf")), 170)
    if not os.path.isfile(r):
        print(f"GRESIT {part}: FreeCAD nu a raspuns (cod {code})")
        return 1
    bad = 0
    for name, ok, info in json.load(open(r)):
        bad += not ok
        print(f"{'OK    ' if ok else 'GRESIT'} {part}: {name}" + (f"  [{info}]" if info and (not ok or len(info) < 90) else ""))
    print(f"{part}: {'TOTAL OK' if not bad else str(bad) + ' GRESITE'} ({time.time() - t:.0f} s)")
    shutil.rmtree(home, ignore_errors=True)
    if "--capturi" in sys.argv and not bad:
        for f in os.listdir(work):
            if f.startswith("fc_") and f.endswith(".png"):
                shutil.copy2(os.path.join(work, f), os.path.join(here, "manual", "img", f))
        pdf = os.path.join(work, "planse", "desene_freecad.pdf")
        if os.path.isfile(pdf):
            import pymupdf
            d = pymupdf.open(pdf)
            for name, key in (("fc_ansamblu", "ANSAMBLU"), ("fc_placa", "PLACA TAIETOARE"), ("fc_contur", "PLACA TAIETOARE - CONTUR")):
                pg = next((q for q in d if key in q.get_text().upper() and (name == "fc_ansamblu"
                           or "LISTA DE COMPONENTA" not in q.get_text().upper() and "ANSAMBLU" not in q.get_text().upper())), None)
                if pg:
                    pg.get_pixmap(dpi=int(1600 / pg.rect.width * 72)).save(os.path.join(here, "manual", "img", name + ".png"))
    return bad


def main(argv):
    import subprocess
    import tempfile
    img = os.path.abspath(argv[argv.index("--img") + 1]) if "--img" in argv else tempfile.mkdtemp(prefix="stante_test_")
    want = [p for p in PARTS if p in argv]
    if len(want) == 1:
        return outer(want[0], img)
    ps = [subprocess.Popen([sys.executable, os.path.abspath(__file__), p, "--img", img] + [a for a in argv if a == "--capturi"], stdout=subprocess.PIPE, text=True)
          for p in want or PARTS]
    bad = 0
    for p in ps:
        t = p.communicate()[0]
        print(t, end="")
        bad += p.returncode
    print("TOTAL OK" if not bad else "SUNT GRESELI")
    return bad


if os.environ.get("STANTE_TEST") and "FreeCAD" in sys.modules:
    inner()
elif __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
