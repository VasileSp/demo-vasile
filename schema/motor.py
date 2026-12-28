"""ngspice 47 (biblioteca partajata), rulat intr-un proces separat."""
import ctypes as C
import multiprocessing as mp
import os
import re
import threading
import time

import numpy as np

from .biblioteci import BAZA

DLL = os.path.join(BAZA, 'ngspice', 'Spice64_dll')


class _VI(C.Structure):
    _fields_ = [('n', C.c_char_p), ('t', C.c_int), ('f', C.c_short), ('r', C.POINTER(C.c_double)), ('c', C.POINTER(C.c_double)), ('l', C.c_int)]


class _VV(C.Structure):
    _fields_ = [('nume', C.c_char_p), ('re', C.c_double), ('im', C.c_double), ('scala', C.c_bool), ('cplx', C.c_bool)]


class _VA(C.Structure):
    _fields_ = [('n', C.c_int), ('i', C.c_int), ('v', C.POINTER(C.POINTER(_VV)))]


def _nume(b):
    """ngspice scrie nodurile numerice ca V(3)"""
    n = b.decode('latin1').lower()
    return n[2:-1] if n.startswith('v(') and n.endswith(')') else n


class Ng:
    """Legatura directa cu ngspice.dll (se foloseste numai in procesul de lucru)."""

    def __init__(self, pasi=False):
        os.environ['SPICE_SCRIPTS'] = os.path.join(DLL, 'gol')      # fara spinit-ul care cauta C:/Spice64
        self._d = os.add_dll_directory(os.path.join(DLL, 'dll-vs'))
        self.d = d = C.CDLL(os.path.join(DLL, 'dll-vs', 'ngspice.dll'))
        self.jurnal, self.ext, self.la_date, self.rau, self._mic = [], {}, None, False, {}
        PR = C.CFUNCTYPE(C.c_int, C.c_char_p, C.c_int, C.c_void_p)
        self._cb = [PR(self._scrie), PR(lambda *a: 0),
                    C.CFUNCTYPE(C.c_int, C.c_int, C.c_bool, C.c_bool, C.c_int, C.c_void_p)(self._iesire),
                    C.CFUNCTYPE(C.c_int, C.POINTER(_VA), C.c_int, C.c_int, C.c_void_p)(self._date),
                    C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_int, C.c_void_p)(lambda *a: 0),
                    C.CFUNCTYPE(C.c_int, C.c_bool, C.c_int, C.c_void_p)(lambda *a: 0)]
        d.ngSpice_Init(*self._cb, None)
        self._vs = C.CFUNCTYPE(C.c_int, C.POINTER(C.c_double), C.c_double, C.c_char_p, C.c_int, C.c_void_p)(self._sursa)
        self._id = C.c_int(0)
        self.la_pas = None
        self._ps = C.CFUNCTYPE(C.c_int, C.c_double, C.POINTER(C.c_double), C.c_double, C.c_int, C.c_int, C.c_int, C.c_void_p)(self._pas)
        d.ngSpice_Init_Sync(self._vs, None, self._ps if pasi else None, C.byref(self._id), None)
        d.ngGet_Vec_Info.restype = C.POINTER(_VI)
        d.ngSpice_CurPlot.restype = C.c_char_p
        d.ngSpice_AllVecs.restype = C.POINTER(C.c_char_p)
        d.ngSpice_running.restype = C.c_bool
        for m in ('spice2poly', 'analog', 'digital', 'xtradev', 'xtraevt', 'table'):
            self.cmd('codemodel ' + os.path.join(DLL, 'lib', 'ngspice', m + '.cm').replace('\\', '/'))
        self.cmd('set ngbehavior=ltpsa')
        self.cmd('set num_threads=1')
        self.cmd('set no_mem_check')

    def _scrie(self, s, i, u):
        self.jurnal.append(s.decode('latin1'))
        if len(self.jurnal) > 4000:
            del self.jurnal[:2000]
        return 0

    def _iesire(self, *a):
        self.rau = True
        return 0

    def _sursa(self, v, t, nume, i, u):
        x = self.ext.get(nume)
        if x is None:
            x = self.ext.get(self._mic.get(nume) or self._mic.setdefault(nume, nume.decode('latin1').lower()), 0.0)
        v[0] = x(t) if callable(x) else x
        return 0

    def _pas(self, t, delta, vechi, refa, i, loc, u):
        """ngspice intreaba ce pas sa faca (loc 0, inainte de pas)"""
        if loc == 0 and not refa and self.la_pas:
            delta[0] = self.la_pas(t, delta[0])
        return 0

    def _date(self, va, n, i, u):
        if self.la_date:
            self.la_date(va.contents)
        return 0

    def cmd(self, s):
        return self.d.ngSpice_Command(s.encode('latin1', 'replace'))

    def circuit(self, linii):
        self.cmd('remcirc') if getattr(self, '_are', False) else None
        self.cmd('destroy all')
        self.jurnal.clear()
        a = (C.c_char_p * (len(linii) + 1))(*[x.encode('latin1', 'replace') for x in linii], None)
        r = self.d.ngSpice_Circ(a)
        self._are = r == 0
        return r == 0 and not self.rau

    def date(self):
        p = self.d.ngSpice_CurPlot()
        out = {}
        if not p or p == b'const':
            return out
        l = self.d.ngSpice_AllVecs(p)
        k = 0
        while l and l[k]:
            n = l[k]
            v = self.d.ngGet_Vec_Info(p + b'.' + n)
            k += 1
            n = _nume(n)
            if not v or v.contents.l <= 0:
                continue
            v = v.contents
            if v.r:
                out[n] = np.ctypeslib.as_array(v.r, (v.l,)).copy()
            elif v.c:
                q = np.ctypeslib.as_array(v.c, (v.l * 2,)).copy()
                out[n] = q[::2] + 1j * q[1::2]
        return out

    def ruleaza(self, linii, comanda):
        """o analiza completa -> dict de vectori (gol = nereusita)"""
        if not self.circuit(linii):
            return {}
        self.cmd('destroy all')
        self.cmd(comanda)
        return self.date()

    def erori(self):
        t = [re.sub(r'^std(err|out) ', '', a) for a in self.jurnal]
        e = [a for a in t if re.search(r'(?i)error|singular|no convergence|too small|unknown|can.?t find|failed|aborted', a)
             and not re.search(r'(?i)no compat|^note', a)]
        return list(dict.fromkeys(e))[:12]


# ------------------------------------------------------------------ proces
def _lucrator(con, pasi=False):
    try:
        ng = Ng(pasi)
    except Exception as e:
        con.send(('mort', str(e)))
        return
    con.send(('gata', None))
    while True:
        try:
            m = con.recv()
        except EOFError:
            os._exit(0)
        if m[0] == 'ruleaza':
            r = ng.ruleaza(m[1], m[2])
            con.send(('rezultat', r, ng.erori() if not r or m[3] else []))
        elif m[0] == 'viu':
            _viu(ng, con, *m[1:])
        if ng.rau:
            os._exit(1)


def _viu(ng, con, linii, ext, pas, viteza, placi=(), salt=False):
    """Simulare interactiva: tranzitoriu fara sfarsit, franat la viteza ceruta.
    Trimite pachete ('d', nume, matrice[nr, 1+n]); primeste ('ext', {..}) ('viteza', v) ('stop',)."""
    ng.ext = dict(ext)
    if not ng.circuit(linii):
        con.send(('eroare', ng.erori() or ['Circuitul nu a putut fi citit.']))
        return
    tampon, nume, loc, stare = [], [], [], dict(t=0.0, v=viteza, t0=0.0, w0=time.perf_counter(), stop=False)
    lac = threading.Lock()
    mesaje = []
    from .arduino import Rulare
    rul = {p['ref']: Rulare(p['cod'], p, ng.ext, mesaje.append, min(1e-3, 4 * pas)) for p in placi}
    led = {}
    noduri = {n for p in placi for n in [p['vcc'], p['gnd'], *p['io'].values()] if n != '0'}

    if rul:
        def cere(t, d):
            z, s = zip(*(q.urmator(t) for q in rul.values()))
            if any(s):
                d = min(d, 1e-6)
            elif salt and t - stare.get('ta', t) > 1e-9:
                d = min(max(d, 8 * (t - stare['ta'])), pas)
            stare['ta'] = t
            return max(min(d, min(z) - t), 1e-9)
        ng.la_pas = cere

    def primit(va):
        if not nume:                                  # ngspice pastreaza aceleasi adrese toata rularea
            for k in range(va.n):
                nume.append(_nume(va.v[k].contents.nume))
                loc.append(C.c_double.from_address(C.addressof(va.v[k].contents) + _VV.re.offset))
        r = [x.value for x in loc]
        with lac:
            tampon.append(r)
        stare['n'] = stare.get('n', 0) + len(r)
        if rul:
            if 'poz' not in stare:
                stare['it'] = nume.index('time')
                stare['poz'] = {n: nume.index(n) for n in noduri}
            volti = {n: r[i] for n, i in stare['poz'].items()}
            volti['0'] = 0.0
            for q in rul.values():
                q.pas(r[stare['it']], volti)
        stare['t'] = t = r[nume.index('time')] if 'time' in nume else 0.0
        while not stare['stop'] and t - stare['t0'] > (time.perf_counter() - stare['w0']) * stare['v'] + 0.02 * stare['v']:
            time.sleep(0.002)
    ng.la_date = primit
    # sub 2^31 pasi estimati, ngspice cere toata memoria dinainte; peste, o mareste treptat
    com = f'tran {pas:g} {max(1e6, 1e10 * pas):g} 0 {pas:g}' + (' uic' if rul else '')
    threading.stack_size(32 << 20)
    fir = threading.Thread(target=ng.cmd, args=(com,), daemon=True)      # fir Python: apelurile inapoi sunt de cateva ori mai ieftine decat din bg_tran
    fir.start()
    threading.stack_size(0)
    trimis = time.perf_counter()
    pauza = 0
    while True:
        while con.poll(0.01):
            try:
                m = con.recv()
            except EOFError:
                os._exit(0)
            if m[0] == 'ext':
                ng.ext.update(m[1])
            elif m[0] == 'viteza':
                stare.update(v=m[1], t0=stare['t'], w0=time.perf_counter())
            elif m[0] == 'serial':
                if m[1] in rul:
                    rul[m[1]].rx += list(m[2])
            elif m[0] == 'stop':
                stare['stop'] = True
        # daca nu tine pasul, nu incerca sa recupereze
        rest = (time.perf_counter() - stare['w0']) * stare['v'] - (stare['t'] - stare['t0'])
        if rest > 0.2 * stare['v']:
            stare.update(t0=stare['t'], w0=time.perf_counter())
        if time.perf_counter() - trimis > 0.03 or stare['stop']:
            with lac:
                b, tampon[:] = tampon[:], []
            if b:
                con.send(('d', list(nume), np.array(b)))
            trimis = time.perf_counter()
        lot = {}
        for _ in range(len(mesaje)):
            m = mesaje.pop(0)
            if m[0] == 'serial':
                lot[m[1]] = lot.get(m[1], '') + m[2]
            else:
                con.send(m)
        for a, b in lot.items():
            con.send(('serial', a, b))
        l = {a: q.led() for a, q in rul.items()}
        if l != led:
            led = l
            con.send(('led', l))
        if stare.get('n', 0) > 3.5e8:                 # ~3 GB tinuti de ngspice
            con.send(('eroare', ['Simularea a rulat foarte mult si a umplut memoria rezervata. Porneste-o din nou.']))
            os._exit(0)
        if stare['stop']:
            # memoria ngspice creste cat timp ruleaza -> procesul se inchide, cel nou porneste curat
            con.send(('oprit', None))
            con.close()
            os._exit(0)
        if not fir.is_alive():
            pauza += 1
            if pauza > 10:
                con.send(('eroare', ng.erori() or ['Simularea s-a oprit (nu converge).']))
                ng.la_date = None
                return
        else:
            pauza = 0


class Motor:
    """Folosit de interfata / teste. Reporneste singur procesul daca ngspice cade."""

    def __init__(self):
        self.p = None

    def porneste(self, pasi=False):
        """pasi = pasul de calcul e condus si de programele placilor"""
        if self.p is not None and self.p.is_alive() and not self.con.closed and self.pasi == pasi:
            return
        self.inchide()
        self.pasi = pasi
        self.con, alt = mp.get_context('spawn').Pipe()
        self.p = mp.get_context('spawn').Process(target=_lucrator, args=(alt, pasi), daemon=True)
        self.p.start()
        alt.close()
        if not self.con.poll(40):
            raise RuntimeError('ngspice nu porneste')
        m = self.con.recv()
        if m[0] == 'mort':
            raise RuntimeError('ngspice nu porneste: ' + m[1])

    def inchide(self):
        if self.p is not None:
            self.p.kill()
            self.p.join(3)
            self.con.close()
            self.p = None

    def ruleaza(self, linii, comanda, timp=20.0, erori=False):
        """-> (vectori, erori)"""
        self.porneste()
        try:
            self.con.send(('ruleaza', linii, comanda, erori))
            if not self.con.poll(timp):
                self.inchide()
                return {}, [f'Analiza a depasit {timp:g} secunde.']
            m = self.con.recv()
            return m[1], m[2]
        except (EOFError, OSError):
            self.inchide()
            return {}, ['ngspice s-a oprit neasteptat la acest circuit.']
