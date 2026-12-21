# -*- coding: utf-8 -*-
"""Geometria rolei si calculul patrunderii pentru randalina 74 dinti / O35.28."""
from math import *
ZP, DK, Z, DA, RT, RR = 74, 35.28, 63, 29.71, 0.08, 0.15
R = DA/2; de = 2*pi/Z; al = pi/4 - de/2           # semiunghi dinte (golul are 90 grade)
Rs = R + RT*(1/sin(al) - 1)                       # varf teoretic ascutit
# flancul din varful S pana la axa golului
Sx, Sy = 0, Rs
gx, gy = sin(de/2), cos(de/2)                     # axa golului
dx, dy = sin(al), -cos(al)
# Sx+t*dx = q*gx ; Sy+t*dy = q*gy
q = (Sy*dx)/(gy*dx - gx*dy); Rv = q
RF = Rv + RR*(1/sin(pi/4) - 1); DF = 2*RF; HT = R - RF
ct = (0, Rs - RT/sin(al)); qr = Rv + RR/sin(pi/4); cr = (qr*gx, qr*gy)
# puncte tangenta pe flanc (dreapta)
def foot(c):
    t = (c[0]-Sx)*dx + (c[1]-Sy)*dy; return (Sx+t*dx, Sy+t*dy)
P1, P2 = foot(ct), foot(cr)
def w(h):                                         # latimea dintelui la distanta h de varful real
    if h <= 0: return 0
    hs = h + (Rs-R); yt = Rs - P1[1]
    if hs >= yt: return 2*hs*tan(al)
    return 2*sqrt(max(0, RT**2 - (RT-h)**2))
def integ(f, a, b, n=400):
    s = (b-a)/n; return s*sum(f(a+(i+.5)*s) for i in range(n))
def patr(D0, DK=DK):
    x = (DK-D0)/2; p = pi*D0/ZP; lo, hi = 0, .7
    for _ in range(50):
        h = (lo+hi)/2
        if integ(w, 0, h) < integ(lambda y: p - w(h+y), 0, x): lo = h
        else: hi = h
    return dict(D0=D0, x=x, p=p, h=h, tot=h+x, X=D0-2*h, crest=pi*DK/ZP - w(h+x), arie=integ(w, 0, h), w=w(h))
BW, CA, CU = 10, 1.5, 30                          # latime rola, tesitura axiala, unghi
def latime(h): return BW - 2*CA + 2*h/tan(radians(CU))
if __name__ == '__main__':
    print('unghi dinte', degrees(2*al), 'Rs', Rs, 'Rv', Rv, 'DF', DF, 'HT', HT, 'pas varf', pi*DA/Z, 'mic', R*(1+cos(de/2)))
    for D0 in (34.84, 34.92, 35.00):
        for k in (35.23, 35.28, 35.33):
            r = patr(D0, k); print(k, {a: round(b, 3) for a, b in r.items()}, 'L', round(latime(r['h']), 2), 'n0', round(D0*Z/DA, 2), 'std1.5', round(pi*D0/1.5, 2))
    r = patr(34.92); Rq = R*17.46/(R+17.46)
    for rev in (6, 10, 15):
        L = sqrt(2*r['h']/rev*Rq); A = L*r['w']/r['p']*latime(r['h']); print(rev, 'L', round(L, 2), 'A', round(A, 2), 'F kN @1800', round(A*1.8, 2))
