"""Verificari: Linie paralela cu o linie data (linie, latura de polilinie, axa, linie de constructie, linie infinita).
Rulare invizibila: python manual/verificari_paralela.py"""
import sys, math, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dxf_manager as dm
from matplotlib.backend_bases import MouseEvent as _ME
for n in ("askyesno","askyesnocancel","askokcancel","showinfo","showwarning","showerror"):
    setattr(dm.messagebox,n,lambda *a,**k: True)
a=dm.App(); a.confirm_discard=lambda *x,**k: True; a.attributes("-alpha",0.0); a.update()
ok=[0,0]
def chk(name,cond,info=""):
    ok[0 if cond else 1]+=1; print(("OK  " if cond else "FAIL"),name,"" if cond else info)
def new():
    a.modified=False; a.new_drawing(); return a.doc.modelspace()
def show():
    a.collect_geometry(); a.render(); a.ax.set_xlim(-40,140); a.ax.set_ylim(-40,80); a.canvas.draw(); a.update()
def mv(x,y):
    px,py=a.ax.transData.transform((x,y))
    a.canvas.callbacks.process("motion_notify_event",_ME("motion_notify_event",a.canvas,px,py)); a._motion_flush()
def clk(x,y):
    mv(x,y); px,py=a.ax.transData.transform((x,y))
    for n_ in ("button_press_event","button_release_event"):
        a.canvas.callbacks.process(n_,_ME(n_,a.canvas,px,py,button=1))
    a.update()
def typ(t): a.cmd.set(t); a.on_input(); a.update()
def P(e): return tuple(round(v,6)+0.0 for v in (e.dxf.start.x,e.dxf.start.y,e.dxf.end.x,e.dxf.end.y))
def added(n0): return list(a.doc.modelspace())[n0:]
F=lambda L,w: tuple(round(v,6)+0.0 for p in dm.parallel_line(*L,w) for v in p)

msp=new(); msp.add_line((0,0),(80,60),dxfattribs={"color":3}); show(); a.set_line_kind("parl"); n=len(msp)
clk(40,30); mv(20,50); typ("10"); r=added(n)
chk("linie oblica, 10 pe partea mouse-ului, aceeasi lungime si culoare",
    len(r)==1 and P(r[0])==(-6,8,74,68) and r[0].dxf.color==3, [P(e) for e in r])
n=len(msp); clk(40,30); mv(20,50); typ("-10"); r=added(n)
chk("-10 = partea opusa", len(r)==1 and P(r[0])==(6,-8,86,52), [P(e) for e in r])
n=len(msp); clk(40,30); mv(60,10); typ("5;12,5"); r=added(n)
chk("5;12,5 = doua paralele", [P(e) for e in r]==[F(((0,0),(80,60)),-5),F(((0,0),(80,60)),-12.5)], [P(e) for e in r])
a.undo_dim(); chk("un singur Ctrl+Z le scoate pe amandoua", len(msp)==n, len(msp))
n=len(msp); clk(40,30); typ("s20"); r=added(n)
chk("s20 = de ambele parti", sorted(P(e) for e in r)==sorted([F(((0,0),(80,60)),20),F(((0,0),(80,60)),-20)]), [P(e) for e in r])
n=len(msp); clk(40,30); typ("abc"); typ("0"); chk("valori gresite: nimic nou, linia data ramane aleasa", len(msp)==n and a.plr is not None)
a.cancel_pick(); chk("Esc = renunta la linia data", a.plr is None and not a.picks)
typ("10"); chk("distanta fara linie data: nimic", len(msp)==n)

msp=new(); msp.add_line((0,0),(100,0)); msp.add_point((30,25)); show(); a.set_line_kind("parl"); n=len(msp)
clk(60,0); mv(30.3,25.3); xs,ys,info=a.parl_preview(*a._cursor,*a._raw_cursor)
chk("previzualizare agatata pe punct", abs(ys[3]-25)<1e-9 and "25" in info, (ys,info))
clk(30.3,25.3); r=added(n)
chk("click pe un punct: paralela trece prin el", len(r)==1 and P(r[0])==(0,25,100,25), [P(e) for e in r])

msp=new(); msp.add_lwpolyline([(0,0),(50,0),(50,30),(0,30)],close=True); show(); a.set_line_kind("parl"); n=len(msp)
clk(50,12); mv(70,12); typ("8"); r=added(n)
chk("latura de polilinie", len(r)==1 and r[0].dxftype()=="LINE" and {P(r[0])[0],P(r[0])[2]}=={58.0}, [P(e) for e in r])

msp=new(); dm.ensure_cons_layer(a.doc); msp.add_line((0,0),(100,0),dxfattribs={"layer":dm.CONS_LAYER}); show()
a.set_line_kind("parl"); n=len(msp); clk(40,0); mv(40,30); typ("15"); r=added(n)
chk("linie de constructie: paralela tot de constructie", len(r)==1 and P(r[0])==(0,15,100,15) and dm.is_cons_entity(r[0]), [P(e) for e in r])

msp=new(); dm.ensure_cons_layer(a.doc); u=(math.cos(0.5),math.sin(0.5))
X=msp.add_xline((0,0),u,dxfattribs={"layer":dm.CONS_LAYER}); show(); a.set_line_kind("parl"); n=len(msp)
clk(30*u[0],30*u[1]); mv(0,40); a.parl_preview(*a._cursor,*a._raw_cursor); typ("12"); r=added(n)
chk("linie infinita: paralela infinita la 12", len(r)==1 and r[0].dxftype()=="XLINE" and r[0].dxf.layer==dm.CONS_LAYER
    and abs(dm.xline_dist(r[0],(0,0))-12)<1e-9 and math.dist(dm.xline_pd(r[0])[1],u)<1e-9)
msp=new(); dm.ensure_cons_layer(a.doc); msp.add_ray((10,10),(1,0),dxfattribs={"layer":dm.CONS_LAYER}); show()
a.set_line_kind("parl"); n=len(msp); clk(60,10); mv(60,-20); typ("7"); r=added(n)
chk("semi-infinita: tot semi-infinita, acelasi inceput", len(r)==1 and r[0].dxftype()=="RAY" and dm.xline_pd(r[0])==((10,3),(1,0)))

msp=new(); msp.add_line((-20,0),(120,0),dxfattribs={"layer":dm.AXES_LAYER}); show(); a.set_line_kind("parl")
n=len(msp); clk(50,0); mv(50,20); typ("10"); r=added(n)
chk("axa: paralela e linie obisnuita (strat 0)", len(r)==1 and r[0].dxf.layer=="0" and r[0].dxf.start.y==10, r)

msp=new(); show(); a.set_line_kind("parl"); clk(40,30); chk("click in gol: nimic", len(msp)==0 and a.plr is None)
# caseta de langa mouse (tastare reala prin campul ei)
msp=new(); msp.add_line((0,0),(100,0)); show(); a.set_line_kind("parl"); n=len(msp); clk(50,0); mv(50,30)
chk("caseta de valori se arata", a.di.kind=="gen" and a.di.visible, (a.di.kind,a.di.visible))
a.cmd.set("9"); a.di.commit(); a.update(); r=added(n)
chk("valoarea din caseta", len(r)==1 and P(r[0])==(0,9,100,9), [P(e) for e in r])
a.modified=False; a.destroy()
print(f"\n{ok[0]} corecte, {ok[1]} gresite"); sys.exit(1 if ok[1] else 0)
