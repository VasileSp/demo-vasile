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
        pass

    def Deactivated(self):
        pass

    def GetClassName(self):
        return "Gui::PythonWorkbench"


FreeCADGui.addWorkbench(StanteWorkbench())
