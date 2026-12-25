# -*- coding: utf-8 -*-
"""Workbench-ul "Stante" (Stanta Studio in FreeCAD): proiectarea stantelor de decupare si perforare.
Atentie: FreeCAD executa acest fisier astfel incat functiile de la nivelul modulului nu se vad din corpul
clasei - totul se calculeaza pe loc."""
import FreeCADGui


class StanteWorkbench(FreeCADGui.Workbench):
    import os as _os
    import FreeCAD as _App
    MenuText = "Stante"
    ToolTip = "Proiectarea stantelor de decupare si perforare (Stanta Studio)"
    Icon = _os.path.join(_App.getUserAppDataDir(), "Mod", "Stante", "icons", "stante.svg")

    def Initialize(self):
        import stante_wb
        cmds = stante_wb.register()
        self.appendToolbar("Stante", cmds)
        self.appendMenu("Stante", cmds)

    def Activated(self):
        # fara document, sau cu un desen 2D deschis (DXF): panoul porneste singur la etapa 1, cu piesa din desen
        import FreeCAD
        from PySide import QtCore
        import stante_wb

        def go():
            if stante_wb.PANEL is None and not FreeCADGui.Control.activeDialog():
                stante_wb.auto_panel()
        QtCore.QTimer.singleShot(300, go)

    def Deactivated(self):
        pass

    def GetClassName(self):
        return "Gui::PythonWorkbench"


FreeCADGui.addWorkbench(StanteWorkbench())
