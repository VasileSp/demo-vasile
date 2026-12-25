"""Verificarea interfetei ghidate, fara ecran (Qt offscreen): etapele, variantele, tragerea poansoanelor, anularea.
    python test_ghid.py [exemplu | tola]"""
import os
import sys

if "PySide6" not in sys.modules:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def run(part="exemplu"):
    from PySide6.QtWidgets import QApplication, QMessageBox
    from matplotlib.backend_bases import MouseEvent
    import gui
    import stanta_calc as sc
    import tole
    boxes = []
    for k in ("critical", "information", "warning"):
        setattr(QMessageBox, k, staticmethod(lambda *a, **kw: boxes.append(a[-1])))
    app = QApplication.instance() or QApplication(["test"])
    app.setStyle("Fusion")
    app.setStyleSheet(gui.STYLE)
    w = gui.Main(with3d=False)
    w.resize(1500, 950)
    w.show()
    n = [0]

    def ok(c, t):
        assert c, t
        n[0] += 1

    def ev(name, x, y, button=1):
        ax = w.cv_plan.fig.axes[0]
        px, py = ax.transData.transform((x, y))
        w.cv_plan.callbacks.process(name, MouseEvent(name, w.cv_plan, px, py, button))
        app.processEvents()

    def drag(oid, k):
        r = w.res
        o = next(q for q in r["ops"] if q["id"] == oid)
        P = sc.segs_poly(o["cut"]).representative_point()
        x = P.x + (o["step"] - 1) * r["p"]
        ev("button_press_event", x, P.y)
        ok(w._drag and w._drag["op"]["id"] == oid, "poansonul de sub mouse: " + oid)
        x2 = (k - 1) * r["p"]
        ev("motion_notify_event", (x + x2) / 2, P.y)
        ev("motion_notify_event", x2, P.y)
        lvl = w._drag["chk"][k][0]
        ev("button_release_event", x2, P.y)
        return lvl
    step = lambda i: next(q["step"] for q in w.res["ops"] if q["id"] == i)

    if part == "tola":
        return tola_part(w, ok, drag, sc, tole, n, boxes)
    w.set_stage(3)
    ok(w.stage == 0, "fara piesa ramane la prima etapa")
    ok(not w.steps.btn[1].isEnabled() and not w.b_next.isEnabled(), "etapele sunt blocate fara piesa")
    w.load_demo()
    ok(w.res and w.res["nst"] == 2 and w.stage == 0, "exemplul calculat")
    ok(all(b.isEnabled() for b in w.steps.btn), "etapele deblocate")
    ok(not w.fold_mat.body.isVisible() and w.v["s"].isVisible(), "campurile tehnice sunt ascunse")
    w.b_next.click()
    ok(w.stage == 1 and w.lst_var.count() >= 2 and w.lst_var.currentRow() == 0, "variantele de asezare")
    p0 = w.res["p"]
    w.on_variant(w.lst_var.item(1))
    ok(abs(w.res["p"] - w.variants[1]["p"]) < 1e-6 and w.lst_var.currentRow() == 1, "varianta 2 aplicata")
    w.on_variant(w.lst_var.item(0))
    ok(w.v["ang"].text() == "auto" and w.res["p"] == p0, "inapoi la varianta recomandata")
    w.b_next.click()
    ok(w.stage == 2 and w.ops_box.isVisible(), "tabelul operatiilor numai la Pasii")
    app.processEvents()
    ok(drag("P1", 2) == "ok" and step("P1") == 2 and step("D1") == 3, "P1 in pasul 2, decuparea in 3")
    ok(not w.res["errs"], w.res["errs"])
    ok(w.b_undo.isEnabled(), "se poate anula")
    ok(drag("D1", 1) == "bad" and step("D1") == 3, "decuparea inaintea gaurilor: refuzata")
    w.undo_move()
    ok(step("P1") == 1 and step("D1") == 2 and not w.b_undo.isEnabled(), "anularea mutarii")
    ok(w.check_move("C", 2)[0] == "bad", "cutitul de pas ramane in pasul 1")
    ok(drag("P1", 2) == "ok" and drag("P1", 1) == "ok" and step("D1") == 2, "dus-intors: nu ramane pas gol")
    w.auto()
    lim = w.cv_plan.fig.axes[0].get_xlim()
    ax = w.cv_plan.fig.axes[0]
    px, py = ax.transData.transform((10, 30))
    w.cv_plan.callbacks.process("scroll_event", MouseEvent("scroll_event", w.cv_plan, px, py, "up", step=1))
    lim2 = w.cv_plan.fig.axes[0].get_xlim()
    ok(lim2[1] - lim2[0] < lim[1] - lim[0], "marirea cu rotita")
    w.set_stage(4)
    ok(w.tabs.currentIndex() == 2 and w.lst_draw.count() >= 8, "lista desenelor")
    w.lst_draw.setCurrentRow(1)
    ok(w.cv_draw.fig.axes, "desenul afisat")
    w.b_rep.click()
    ok(w.tabs.currentIndex() == 3 and w.stage == 4 and "Fisa" in w.report.toPlainText(), "fisa de calcul")
    w.set_stage(2)
    w.cb_post.setCurrentIndex(1)
    ok(w.res["comb"] and w.cb_presa.isEnabled(), "stanta combinata + presa")
    w.cb_presa.setCurrentIndex(1)
    w.set_stage(1)
    ok(w.res["blank"] and not w.lst_var.isEnabled(), "presa manuala: fara variante de banda")
    w.cb_presa.setCurrentIndex(0)
    w.cb_post.setCurrentIndex(0)
    ok(not boxes, boxes)
    w.close()
    return f"{n[0]} verificari (etape, variante, tragere, anulare, desene)"


def tola_part(w, ok, drag, sc, tole, n, boxes):
    # tola: grupul de crestaturi se trage impreuna
    w.cb_mat.setCurrentIndex([m[0] for m in sc.MATERIALE].index("Tabla electrotehnica (M400-50)"))
    w.v["s"].setText("0,5")
    w.set_piece(sc.piece_from_doc(tole.stator_doc(tole.stator_default())), "tola")
    ok(w.stage == 0 and w.res["nst"] == 5, "tola: 5 pasi")
    w.set_stage(2)
    cr = max((o for o in w.res["ops"] if o["kind"] == "crest"), key=lambda o: o["step"])
    m = len(w.group_ids(cr["id"]))
    s0 = cr["step"]
    lvl = drag(cr["id"], s0 + 1)
    moved = sum(1 for o in w.res["ops"] if o["kind"] == "crest" and o["step"] == s0 + 1)
    ok((lvl == "bad" and moved == 0) or moved == m, ("grupul de crestaturi", lvl, m, moved))
    ok(not boxes, boxes)
    w.close()
    return f"{n[0]} verificari (grupul de crestaturi tras cu mouse-ul: {lvl})"


if __name__ == "__main__":
    print(run(*sys.argv[1:2]))
