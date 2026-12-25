# -*- coding: utf-8 -*-
"""Porneste FreeCAD (cu fereastra) pe un desktop Windows separat, nevazut, cu un profil de utilizator propriu:
verificarile si capturile workbench-ului nu ocupa ecranul si nu ating setarile FreeCAD ale utilizatorului.

    run(script, home, env, timeout) -> codul de iesire (None = oprit la timeout)
"""
import ctypes
import os
import subprocess
import time
from ctypes import wintypes as W


class _SI(ctypes.Structure):
    _fields_ = [("cb", W.DWORD), ("r1", W.LPWSTR), ("lpDesktop", W.LPWSTR), ("lpTitle", W.LPWSTR), ("dwX", W.DWORD),
                ("dwY", W.DWORD), ("dwXSize", W.DWORD), ("dwYSize", W.DWORD), ("dwXC", W.DWORD), ("dwYC", W.DWORD),
                ("dwFill", W.DWORD), ("dwFlags", W.DWORD), ("wShow", W.WORD), ("cbR2", W.WORD), ("lpR2", W.LPVOID),
                ("hIn", W.HANDLE), ("hOut", W.HANDLE), ("hErr", W.HANDLE)]


class _PI(ctypes.Structure):
    _fields_ = [("hProcess", W.HANDLE), ("hThread", W.HANDLE), ("pid", W.DWORD), ("tid", W.DWORD)]


def run(script, home, env=None, timeout=110, exe=None):
    import freecad_proiect as fp
    exe = exe or fp.find_freecad()
    os.makedirs(home, exist_ok=True)
    e = dict(os.environ, FREECAD_USER_HOME=home, **(env or {}))
    e.pop("STANTA_JSON", None)
    block = "".join(f"{k}={v}\0" for k, v in sorted(e.items(), key=lambda t: t[0].upper())) + "\0"
    u, k = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    u.CreateDesktopW.restype = W.HANDLE
    name = f"stante_test_{os.getpid()}"
    desk = u.CreateDesktopW(name, None, None, 0, 0x10000000, None)
    if not desk:
        raise OSError(ctypes.get_last_error(), "CreateDesktop")
    si, pi = _SI(), _PI()
    si.cb, si.lpDesktop = ctypes.sizeof(si), name
    cmd = ctypes.create_unicode_buffer(subprocess.list2cmdline([exe, script]))
    try:
        if not k.CreateProcessW(None, cmd, None, None, False, 0x400, ctypes.create_unicode_buffer(block, len(block)),
                                os.path.dirname(os.path.abspath(script)), ctypes.byref(si), ctypes.byref(pi)):
            raise OSError(ctypes.get_last_error(), "CreateProcess")
        t0, code = time.time(), W.DWORD(259)
        while time.time() - t0 < timeout:
            k.GetExitCodeProcess(W.HANDLE(pi.hProcess), ctypes.byref(code))
            if code.value != 259:
                return code.value
            time.sleep(0.2)
        k.TerminateProcess(W.HANDLE(pi.hProcess), 1)        # numai procesul pornit aici
        return None
    finally:
        u.CloseDesktop(W.HANDLE(desk))
