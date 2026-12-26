"""Porneste DXF Manager pentru un desen cerut de modelare3d (nu se modifica nimic in DXF Manager):
    python legatura_dxfm.py <folderul DXF Manager> <desen.dxf> [--proba]
"Salveaza" scrie desenul de pe ecran in fisierul dat, de unde il ia modelare3d; la inchidere intreaba daca se trimite.
Se ruleaza separat, nu ca parte din pachetul m3d. --proba: pentru autotest, deseneaza un contur, salveaza si inchide."""
import os
import sys

STRATURI = ("PROIECTIE_3D", "DESEN_3D")           # reperele: se vad si agata mouse-ul, dar nu sunt profile


def main():
    folder, fisier = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    proba = "--proba" in sys.argv
    sys.path[0] = folder                         # nu folderul acesta: are module cu nume din Python (profile)
    os.chdir(folder)
    os.environ["DXF_NO_SYNC"] = "1"              # sincronizarea bazei de desene ramane treaba DXF Manager-ului
    sys.argv = [os.path.join(folder, "dxf_manager.py")]
    import dxf_manager as D
    from tkinter import messagebox
    s = getattr(D, "NON_PROFILE_LAYERS", None)
    if s is not None:
        D.NON_PROFILE_LAYERS = type(s)([*s, *STRATURI])

    class App3D(D.App):
        def trimite(self):
            tmp = fisier + ".tmp"
            self.doc.saveas(tmp)
            os.replace(tmp, fisier)

        def save_changes(self):
            """Salveaza = trimite in modelare3d; un desen din baza se salveaza si in baza."""
            if not self.doc:
                return False
            if self.current_id and not super().save_changes():
                return False
            self.trimite()
            self.modified = False
            self.update_info()
            self.set_status("Trimis in modelare3d. Se poate desena mai departe; fiecare Salveaza il trimite din nou.")
            return True

        def confirm_discard(self):
            if not self.modified:
                return True
            a = messagebox.askyesnocancel("Desen pentru modelare3d", "Trimit desenul in modelare3d?")
            return False if a is None else self.save_changes() if a else True

    if proba:                                    # fereastra nu apare deloc: nu ia tastatura celorlalte programe
        D.tk.Wm.state = D.tk.Wm.deiconify = lambda *a, **k: None
        vechi = D.tk.Tk.__init__
        D.tk.Tk.__init__ = lambda self, *a, **k: (vechi(self, *a, **k), self.withdraw())[0]
    app = App3D()

    def incarca():
        app.load_file(fisier)
        app.title("DXF Manager - desen pentru modelare3d   (Salveaza = trimite in 3D)")
        app.set_status("Liniile albastre sunt repere din modelare3d: corpurile si desenele din plan. Nu se intorc in 3D.  "
                       "Desenati, apoi Salveaza.")
        if proba:
            msp = app.doc.modelspace()
            msp.add_lwpolyline([(10, 10), (60, 10), (60, 40), (10, 40)], close=True)
            msp.add_circle((35, 25), 5)
            app.modified = True
            app.save_changes()
            app.after(300, app.on_close)
        else:
            app.lift()
            app.focus_force()
    app.after(200, incarca)
    app.mainloop()


if __name__ == "__main__":
    main()
