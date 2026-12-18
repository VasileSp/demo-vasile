"""Verificari: constrangeri (tangent, paralel, perpendicular, simetric) si tangentele pastrate la editarea cotelor.
Rulare invizibila: python manual/verificari_constrangeri.py"""
import sys, math, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dxf_manager as dm
for n in ("askyesno","askyesnocancel","askokcancel","showinfo","showwarning","showerror"):
    setattr(dm.messagebox,n,lambda *a,**k: True)
a=dm.App(); a.confirm_discard=lambda *x,**k: True; a.attributes("-alpha",0.0); a.update()
ok=[0,0]
def chk(name,cond,info=""):
    ok[0 if cond else 1]+=1; print(("OK  " if cond else "FAIL"),name,info)
def new():
    a.modified=False; a.new_drawing(); return a.doc.modelspace()
def errs():
    return [dm.cstr_error(it["c"],dm.cstr_prim(it["a"]),dm.cstr_prim(it["b"]),dm.cstr_prim(it["x"])) for it in dm.cstr_all(a.doc)]
def L(e): return [(round(p.x,4),round(p.y,4)) for p in (e.dxf.start,e.dxf.end)]
# 0 tangentele fara constrangeri se refac la editarea razei / distantei dintre centre
def tang_err():
    C=[(tuple(e.dxf.center)[:2],e.dxf.radius) for e in a.doc.modelspace() if e.dxftype() in ("CIRCLE","ARC")]
    m=0
    for e in a.doc.modelspace():
        if e.dxftype()!="LINE": continue
        p,q=tuple(e.dxf.start)[:2],tuple(e.dxf.end)[:2]; n=math.dist(p,q)
        for c,r in C:
            t=((c[0]-p[0])*(q[0]-p[0])+(c[1]-p[1])*(q[1]-p[1]))/n**2
            f=(p[0]+t*(q[0]-p[0]),p[1]+t*(q[1]-p[1]))
            if math.dist(f,p)<1e-3*r+1e-6 or math.dist(f,q)<1e-3*r+1e-6 or abs(math.dist(f,c)-r)<0.5:
                m=max(m,abs(math.dist(f,c)-r))
    return m
for nm,val,side in (("Ø40->50",40,None),("Ø20->30",20,None),("dist cap 2",80,"2"),("dist cap 1",80,"1"),("dist simetric",80,"sym")):
    msp=new(); msp.add_circle((0,0),20); msp.add_circle((80,0),10)
    for t in dm.tangent_lines((0,0),20,(80,0),10)[:2]: msp.add_line(*t)
    a.create_linear("horiz",(0,0),(80,0),(40,-40))
    for c,r,an in (((0,0),20,135),((80,0),10,45)):
        ov=msp.add_diameter_dim(center=c,radius=r,angle=an,dimstyle="EZDXF",override=a.dim_override(),dxfattribs={"layer":"COTE"}); a._finish_dim(ov)
    d=[x for x in a.doc.modelspace() if x.dxftype()=="DIMENSION" and abs(dm.dim_geom(x)["value"]-val)<1e-6][0]
    a.edit_dimension(d, val+(10 if val<80 else 20), **({"side":side} if side else {})); a.update()
    chk("tangente pastrate fara constrangeri: "+nm, tang_err()<1e-6, tang_err())
# 1 paralel
msp=new(); l1=msp.add_line((0,0),(100,0)); l2=msp.add_line((0,20),(100,40))
a.cstr_add("par",(l1,0),(l2,0)); e=errs()
chk("paralel", e and e[0]<1e-7, e)
lines=[x for x in a.doc.modelspace() if x.dxftype()=="LINE"]
chk("paralel: referinta pe loc", any(L(x)==[(0,0),(100,0)] for x in lines), [L(x) for x in lines])
a.undo_dim(); lines=[x for x in a.doc.modelspace() if x.dxftype()=="LINE"]
chk("undo", len(dm.cstr_all(a.doc))==0 and any(L(x)==[(0,20),(100,40)] for x in lines), [L(x) for x in lines])
# 1b perpendicular: rotire rigida in jurul intersectiei (reale sau pe prelungiri)
for nm_,b_ in (("reala",((50,-10),(60,50))),("imaginara",((120,10),(150,60)))):
    msp=new(); l1=msp.add_line((0,0),(100,0)); l2=msp.add_line(*b_)
    P_=dm._line_cross((0,0),(100,0),*b_); d_=sorted(math.dist(P_,q) for q in b_)
    a.cstr_add("perp",(l1,0),(l2,0))
    L2=[[(p.x,p.y) for p in (x.dxf.start,x.dxf.end)] for x in a.doc.modelspace() if x.dxftype()=="LINE"
        and not (abs(x.dxf.start.y)<1e-6 and abs(x.dxf.end.y)<1e-6)][0]
    d2=sorted(math.dist(P_,q) for q in L2)
    chk("perpendicular in jurul intersectiei "+nm_, all(abs(q[0]-P_[0])<1e-7 for q in L2) and
        all(abs(u-v)<1e-7 for u,v in zip(d_,d2)), (P_, L2))
# 2b caseta Offset in zona fixa de jos (nu peste desen)
msp=new(); msp.add_lwpolyline([(0,0),(30,0),(30,18),(0,18)],close=True)
a.render(); a.update()
t_=a.offset_target(30,9); a.off_box.open(30,9,target=t_); a.update()
f_=a.off_box.f
chk("caseta Offset in zona de jos", f_.winfo_manager()=="pack" and f_.master is a.input_zone
    and f_.winfo_reqheight() <= a.input_zone.winfo_height(), (f_.winfo_manager(), f_.winfo_reqheight(), a.input_zone.winfo_height()))
a.off_box.close()
# 1c polilinii vechi (POLYLINE, ca in desenele R12 din baza): cerc din doua arce + contur deschis
msp=new()
pc=msp.add_polyline2d([(80,0,1.0),(40,0,1.0)], format="xyb", close=True)        # cerc R20, centrul 60;0
pl=msp.add_polyline2d([(0,40,0),(100,40,0),(100,80,0)], format="xyb")
ln=msp.add_line((20,30),(90,30))
a.cstr_add("tan",(ln,0),(pc,0))
pc=[x for x in a.doc.modelspace() if x.dxftype()=="POLYLINE" and x.is_closed][0]
pr=dm.ent_prims(pc)
chk("tangent la cerc POLYLINE (doua arce = acelasi cerc)", errs()[0]<1e-6 and math.dist(pr[0][1],pr[1][1])<1e-7
    and abs(pr[0][2]-20)<1e-6, (errs(), pr))
ob=a.doc.modelspace().add_line((110,50),(150,70))
pl=[x for x in a.doc.modelspace() if x.dxftype()=="POLYLINE" and not x.is_closed][0]
a.cstr_add("perp",(pl,1),(ob,0))
chk("perpendicular pe latura unei POLYLINE", all(v<1e-6 for v in errs()), errs())
# 2 perpendicular
msp=new(); l1=msp.add_line((0,0),(100,10)); l2=msp.add_line((50,0),(60,50))
a.cstr_add("perp",(l1,0),(l2,0)); e=errs(); chk("perpendicular", e[0]<1e-7, e)
# 3 tangent linie-cerc
msp=new(); l=msp.add_line((0,30),(100,25)); c=msp.add_circle((50,0),20)
a.cstr_add("tan",(c,0),(l,0)); e=errs(); chk("tangent linie-cerc", e[0]<1e-7, e)
# 4 tangent cerc-cerc
msp=new(); c1=msp.add_circle((0,0),20); c2=msp.add_circle((45,5),10)
a.cstr_add("tan",(c1,0),(c2,0)); e=errs(); chk("tangent cerc-cerc", e[0]<1e-7, e)
# 5 simetric
msp=new(); ax=msp.add_line((0,-50),(0,50)); c1=msp.add_circle((-30,10),8); c2=msp.add_circle((25,14),10)
a.cstr_add("sym",(c1,0),(c2,0),(ax,0)); e=errs(); chk("simetric cercuri", e[0]<1e-7, e)
chk("axa pe loc", any(x.dxftype()=="LINE" and L(x)==[(0,-50),(0,50)] for x in a.doc.modelspace()))
msp=new(); ax=msp.add_line((0,-50),(0,50)); p=msp.add_line((-30,0),(-10,20)); q=msp.add_line((12,1),(31,22))
a.cstr_add("sym",(p,0),(q,0),(ax,0)); e=errs(); chk("simetric linii", e[0]<1e-7, e)
# 6 refuzuri
msp=new(); l1=msp.add_line((0,0),(10,0)); c=msp.add_circle((0,0),5)
try: a.cstr_add("par",(l1,0),(c,0)); chk("refuz paralel cu cerc", False)
except ValueError as ex: chk("refuz paralel cu cerc", True, str(ex))
# 7 pastrare la editarea cotei: doua linii paralele + cota de lungime pe prima
msp=new(); l1=msp.add_line((0,0),(100,0)); l2=msp.add_line((0,20),(100,40))
a.cstr_add("par",(l1,0),(l2,0))
# perpendicular intre linia 2 si o linie 3 legata de capat
l2n=[x for x in a.doc.modelspace() if x.dxftype()=="LINE" and abs(x.dxf.start.y)>1][0]
end=(l2n.dxf.end.x,l2n.dxf.end.y); l3=a.doc.modelspace().add_line(end,(end[0]+30,end[1]+5))
a.cstr_add("perp",(l2n,0),(l3,0)); e=errs(); chk("doua constrangeri", all(x<1e-7 for x in e), e)
# capatul comun pastrat
ls=[x for x in a.doc.modelspace() if x.dxftype()=="LINE"]
ends=[tuple(round(v,6) for v in (p.x,p.y)) for x in ls for p in (x.dxf.start,x.dxf.end)]
chk("capat comun pastrat", any(ends.count(k)==2 for k in ends), ends)
chk("prima linie pe loc", (0.0,0.0) in ends and (100.0,0.0) in ends, ends)
# 8 cerc + tangente cu constrangeri, editare raza
msp=new(); c1=msp.add_circle((0,0),20); c2=msp.add_circle((80,0),10)
T=dm.tangent_lines((0,0),20,(80,0),10)[:2]
t1=msp.add_line(*T[0]); t2=msp.add_line(*T[1])
for t in (t1,t2):
    cur={x.dxftype()+str(i):x for i,x in enumerate(a.doc.modelspace())}
a.cstr_add("tan",(c1,0),(t1,0)); c1=[x for x in a.doc.modelspace() if x.dxftype()=="CIRCLE" and abs(x.dxf.radius-20)<1e-9][0]
t2=[x for x in a.doc.modelspace() if x.dxftype()=="LINE" and x.dxf.start.y<0][0]
a.cstr_add("tan",(c1,0),(t2,0))
cs=[x for x in a.doc.modelspace() if x.dxftype()=="CIRCLE"]; c2=[x for x in cs if abs(x.dxf.radius-10)<1e-9][0]
for t in [x for x in a.doc.modelspace() if x.dxftype()=="LINE"]:
    a.cstr_add("tan",(c2,0),(t,0)); c2=[x for x in a.doc.modelspace() if x.dxftype()=="CIRCLE" and abs(x.dxf.radius-10)<1e-9][0]
ov=a.doc.modelspace().add_diameter_dim(center=(80,0),radius=10,angle=45,dimstyle="EZDXF",override=a.dim_override(),dxfattribs={"layer":"COTE"}); a._finish_dim(ov)
d=[x for x in a.doc.modelspace() if x.dxftype()=="DIMENSION"][0]
a.edit_dimension(d,36); a.update()
e=errs(); chk("4 tangente dupa Ã˜20->36", len(e)==4 and all(x<1e-6 for x in e), e)
chk("raza noua", any(x.dxftype()=="CIRCLE" and abs(x.dxf.radius-18)<1e-9 for x in a.doc.modelspace()))
a.undo_dim(); e=errs(); chk("undo cota", any(x.dxftype()=="CIRCLE" and abs(x.dxf.radius-10)<1e-9 for x in a.doc.modelspace()) and all(x<1e-6 for x in e), e)
a.create_linear("horiz",(0,0),(80,0),(40,-40))
dd=[x for x in a.doc.modelspace() if x.dxftype()=="DIMENSION" and abs(dm.dim_geom(x)["value"]-80)<1e-6][0]
a.edit_dimension(dd,110,side="2"); a.update()
e=errs(); chk("4 tangente dupa distanta 80->110", len(e)==4 and all(x<1e-6 for x in e), e)
chk("centrul mutat", any(x.dxftype()=="CIRCLE" and abs(x.dxf.center.x-110)<1e-6 for x in a.doc.modelspace()))
a.undo_dim(); a.undo_dim()
# conflict: paralel cu o cota unghiulara... cota impusa care cere alt unghi -> anulare
msp=new(); l1=msp.add_line((0,0),(100,0)); l2=msp.add_line((0,20),(100,20)); l3=msp.add_line((100,20),(100,60))
a.cstr_add("perp",(l2,0),(l3,0))
n0=len(a.added_dims)
l2=[x for x in a.doc.modelspace() if x.dxftype()=="LINE" and abs(x.dxf.start.y-20)<1e-9 and abs(x.dxf.end.y-20)<1e-9][0]
a.replace_entities([l2],[(("L",(0,20),(100,30)),{})]); a.update()
e=errs(); chk("dupa mutarea liniei (operatie oarecare) perpendiculara refacuta", e and e[0]<1e-6, e)
# 9 salvare / citire
fn=os.path.join(os.environ["TEMP"],"cst_test.dxf"); a.doc.saveas(fn)
import ezdxf; d2=ezdxf.readfile(fn); chk("pastrate in DXF", len(dm.cstr_all(d2))>=1, len(dm.cstr_all(d2)))
# 10 tab
a.show_panel("cstr"); a.update(); chk("tab lista", len(a.cstr_tab.tree.get_children())>=1, a.panel_current())
# Trim pe polilinii (cerc din 2 arce, canal) intre doua tangente: taietura trece peste varfuri
msp=new()
cp=msp.add_polyline2d([(-313.5,-100),(-278.5,-100)],close=True)
for v,b in zip(cp.vertices,(1,1)): v.dxf.bulge=b
sp=msp.add_polyline2d([(-219,-105),(-231,-105),(-231,-171),(-219,-171)],close=True)
for v,b in zip(sp.vertices,(1,0,1,0)): v.dxf.bulge=b
T1=dm.tangent_lines((-296,-100),17.5,(-225,-105),6.0); T2=dm.tangent_lines((-296,-100),17.5,(-225,-171),6.0)
top=max(T1[:2],key=lambda t:t[0][1]); bot=min(T2[:2],key=lambda t:t[0][1])
msp.add_line(*top); msp.add_line(*bot); a.render(); a.update()
a.trim_at(-219,-140)
P=[x for x in a.doc.modelspace() if x.dxftype()=="POLYLINE" and any(q[0]=="L" for q in dm.ent_prims(x))]
chk("Trim canal: o singura polilinie deschisa intre tangente", len(P)==1 and len(dm.ent_prims(P[0]))==3 and not P[0].is_closed,
    [dm.ent_prims(x) for x in P])
a.trim_at(-296+17.5,-100)
C=[x for x in a.doc.modelspace() if x.dxftype()=="POLYLINE" and all(q[0]=="A" and abs(q[2]-17.5)<1e-6 for q in dm.ent_prims(x))]
on=lambda ang: len(C)==1 and any(dm.prim_dist(q,(-296+17.5*math.cos(math.radians(ang)),-100+17.5*math.sin(math.radians(ang))))<1e-6 for q in dm.ent_prims(C[0]))
chk("Trim cerc-polilinie: arcul dintre tangente scos peste varf", len(C)==1 and not on(0) and not on(-20) and not on(20) and on(180), [dm.ent_prims(x) for x in C])
msp=new(); cp=msp.add_polyline2d([(-313.5,-100),(-278.5,-100)],close=True)
for v in cp.vertices: v.dxf.bulge=1
msp.add_line((-330,-90),(-296,-90)); a.render(); a.update()
a.trim_at(-296,-82.5)
chk("Trim contur inchis cu o singura taietura: cere a doua taietura", "mai trebuie" in a.status.cget("text"), a.status.cget("text"))
# Prelungire pana la punctul de tangenta (rotunjiri la raze mari)
import random
random.seed(1); bad=0
for k_ in range(100):
    c_=(537.3,-12.9); an=math.radians(random.uniform(165,195)); R_=random.uniform(5,3000)
    T_=(c_[0]+R_*math.cos(an), c_[1]+R_*math.sin(an)); u_=(-math.sin(an), math.cos(an))
    P_=("L",(T_[0]-u_[0]*80,T_[1]-u_[1]*80),(T_[0]-u_[0]*30,T_[1]-u_[1]*30))
    r_=dm.extend_to(P_,"e",[("A",c_,R_,160.0,200.0,False)])
    bad += isinstance(r_,str) or math.dist(r_[1],T_)>1e-6
    r_=dm.extend_to(P_,"e",[("A",c_,R_,0.0,10.0,False)])          # punct de tangenta pe prelungirea arcului
    bad += isinstance(r_,str) or math.dist(r_[1],T_)>1e-6
chk("Prelungire pana la punctul de tangenta (real si pe prelungirea arcului)", bad==0, bad)
print("TOTAL", ok, "corecte" if not ok[1] else "GRESITE")
a.destroy()
sys.exit(1 if ok[1] else 0)
