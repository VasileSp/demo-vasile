// ---------- biblioteca de simboluri (IEC 60617) ----------
// pini: [nume, x, y, directie]; toate pe grila de 5 mm. S = simularea
const CULORI_CAT={Alimentare:'#8a4b08',Protectii:'#c2410c',Bobine:'#1d4ed8',Contacte:'#6d28d9',Supraveghere:'#be185d',Masura:'#4d7c0f',Compensare:'#0e7490',Automatizari:'#7c3aed',Actionari:'#b45309',Comanda:'#0f766e',Semnalizare:'#a16207',Sarcini:'#0369a1',Componente:'#475569',Diverse:'#374151'};
const CATEG=Object.keys(CULORI_CAT);
const ACTIV='#e11d2e';
const DEF={};
const P=(k,l,d,t='num',o)=>({k,l,d,t,o});
const def=(id,n,cat,pre,pins,box,x)=>{DEF[id]=Object.assign({id,n,cat,pre,pins,box,par:[]},x)};
function pol(g,x,k,act,q){
  g.line(x,-10,x,-4);g.line(x,10,x,4);
  const c=g.c,w=g.w;if(act&&!g.mono)g.st(ACTIV);g.w=.55;
  if(k=='nc')act?g.line(x,4,x+6,-2.6):g.line(x,4,x+2.8,-5.2);else act?g.line(x,4,x,-4):g.line(x,4,x-4,-4.4);
  g.st(c,w);if(k=='nc')g.line(x,-4,x+3.2,-4);
  if(q=='c')g.arc(x,-5.2,1.2,90,270);
  if(q=='x'){g.line(x-1.2,-5.2,x+1.2,-2.8);g.line(x-1.2,-2.8,x+1.2,-5.2)}
  if(q=='d')g.line(x-1.6,-4,x+1.6,-4);
  if(q=='s'){g.line(x-1.6,-4,x+1.6,-4);g.circle(x,-3,1)}
}
const mij=(k,a)=>k=='nc'?(a?3:1.4):(a?0:-2);
const punct=(g,x1,y1,x2,y2)=>{const d=g.d;g.d=[1,.9];g.line(x1,y1,x2,y2);g.d=d};
const P3=[-10,0,10];
const pini3=()=>P3.map((x,i)=>[String(2*i+1),x,-10]).concat(P3.map((x,i)=>[String(2*i+2),x,10]));
function tri(g,act,q){P3.forEach(x=>pol(g,x,'no',act,q));const m=mij('no',act);punct(g,-10+m,0,10+m,0)}
// organe de comanda (la stanga contactului)
const ORG={
  buton(g,m){punct(g,m,0,-9,0);g.poly([[-7,-2.6],[-9,-2.6],[-9,2.6],[-7,2.6]])},
  ciuperca(g,m){punct(g,m,0,-8,0);g.arc(-7,0,3.2,110,250);g.line(-8.1,-3,-8.1,3);g.poly([[-5.6,0],[-5,-1.3],[-4.4,0]])},
  selector(g,m){punct(g,m,0,-8,0);g.line(-8,-2.6,-8,2.6);g.line(-8,-2.6,-10,-2.6);g.line(-8,2.6,-6,2.6)},
  cheie(g,m){punct(g,m,0,-7.4,0);g.circle(-9,0,1.6);g.line(-9,1.6,-9,3.6)},
  limita(g,m,k){const s=k=='nc'?1:-1;g.poly([[s*.3+m*.5,2],[m,-.6],[m+s*2.4,1.4]],true)},
  presostat(g,m){punct(g,m,0,-6,0);g.rect(-10,-2.2,4,4.4);g.text('p',-8,0,2.8)},
  termostat(g,m){punct(g,m,0,-6,0);g.rect(-10,-2.2,4,4.4);g.text('θ',-8,0,2.8)},
  flotor(g,m){punct(g,m,0,-7,0);g.circle(-8.7,0,1.7);g.line(-10.4,0,-7,0)},
  termic(g,m){punct(g,m,0,-5.5,0);g.poly([[-5.5,0],[-5.5,-1.6],[-8,-1.6],[-8,1.6],[-5.5,1.6],[-5.5,3]])},
  ton(g,m){g.line(m,-.6,-7.6,-.6);g.line(m,.6,-7.6,.6);g.arc(-5.6,0,2.6,115,245)},
  toff(g,m){g.line(m,-.6,-6.2,-.6);g.line(m,.6,-6.2,.6);g.arc(-8.4,0,2.6,-65,65)}
};
// ---- Alimentare ----
const surse1={L1:['Faza L1',0],L2:['Faza L2',-120],L3:['Faza L3',120],N:['Nul N',null],PE:['Pamant PE',null]};
const fazor=(u,gr)=>[u*Math.cos(gr*Math.PI/180),u*Math.sin(gr*Math.PI/180)];
const stampSursa=(S,c,pi,n)=>{const gr=surse1[n][1];S.ram(c,pi,-1,gr==null?[2*S.gs,0]:[S.gs,0],gr==null?null:fazor(num(c.par.U,400)/Math.sqrt(3),gr),0,'sursa')};
for(const n in surse1)def(n,surse1[n][0],'Alimentare','',[[n,0,5]],[-5,-5,5,5],{surse:[n],faraTag:1,par:surse1[n][1]==null?[]:[P('U','Tensiune de linie [V]',400)],
  draw(g){if(n=='PE'){g.line(0,5,0,0);g.line(-3,0,3,0);g.line(-2,-1.1,2,-1.1);g.line(-1,-2.2,1,-2.2);g.text('PE',0,-4,2.6,{b:1})}else{g.line(0,5,0,1.2);g.circle(0,0,1.2);g.text(n,0,-3.4,3,{b:1})}},
  stamp(S,c){stampSursa(S,c,0,n)}});
const retea=(id,nume,L)=>{const w=(L.length-1)*5;def(id,nume,'Alimentare','',L.map((n,i)=>[n,-w+i*10,5]),[-w-4,-5,w+4,5],{surse:L,faraTag:1,par:[P('U','Tensiune de linie [V]',400)],
  draw(g){L.forEach((n,i)=>{const x=-w+i*10;g.line(x,5,x,1.2);g.circle(x,0,1.2);g.text(n,x,-3.4,3,{b:1})})},stamp(S,c){L.forEach((n,i)=>stampSursa(S,c,i,n))}})};
retea('RET3','Retea 3F (L1 L2 L3)',['L1','L2','L3']);retea('RET5','Retea 3F+N+PE',['L1','L2','L3','N','PE']);retea('RET1','Retea 1F (L1 N PE)',['L1','N','PE']);
def('BAT','Sursa c.c. (baterie)','Alimentare','GB',[['+',0,-10],['-',0,10]],[-5,-10,5,10],{par:[P('U','Tensiune [V]',24)],iesire:{0:'+',1:'-'},
  draw(g){g.line(0,-10,0,-1);g.line(-4,-1,4,-1);g.w=.8;g.line(-2,1,2,1);g.w=.35;g.line(0,1,0,10);g.text('+',3.4,-4,2.6)},stamp(S,c){S.ram(c,0,1,[20,0],null,num(c.par.U,24),'sursa')}});
def('PSU','Sursa 230Vca / 24Vcc','Alimentare','G',[['L',-5,-10],['N',5,-10],['+',-5,10],['-',5,10]],[-10,-10,10,10],{par:[P('U1','Tensiune intrare [V]',230),P('U','Tensiune iesire [V]',24),P('I','Curent nominal [A]',5)],iesire:{2:'+',3:'-'},click:'reset',
  draw(g,c,s){g.rect(-10,-6,20,12,s?.act?'#fff1c4':s?.st.def?'#ffd9d9':null);g.line(-10,6,10,-6);g.line(-5,-10,-5,-6);g.line(5,-10,5,-6);g.line(-5,10,-5,6);g.line(5,10,5,6);g.text('~',-5,-2.6,4);g.text('=',5,2.8,4)},
  stamp(S,c){const s=S.s(c),u=num(c.par.U,24),i=num(c.par.I,5);S.ram(c,0,1,[u*i*.3/num(c.par.U1,230)**2,0]);if(s.act)S.ram(c,2,3,[25,0],null,u,'sursa')},
  upd(S,c){const s=S.s(c),v=S.u(c,0,1).ac,i=S.ir(c,'sursa');if(s.act&&i>2.5*num(c.par.I,5)){s.def=1;S.ev('def',c.tag+': scurtcircuit pe iesirea de c.c., sursa s-a blocat (click pe ea = rearmare)')}
    s.act=!s.def&&v>=.75*num(c.par.U1,230)},reset(S,c){S.s(c).def=0}});
def('TRAFO','Transformator de comanda','Alimentare','T',[['1',-5,-10],['2',5,-10],['3',-5,10],['4',5,10]],[-8,-10,8,10],{par:[P('U1','Primar [V]',400),P('U','Secundar [V]',24),P('S','Putere [VA]',100)],iesire:{2:'T',3:'T0'},
  draw(g){g.circle(0,-2.4,4);g.circle(0,2.4,4);g.poly([[-5,-10],[-5,-2.4],[-4,-2.4]]);g.poly([[5,-10],[5,-2.4],[4,-2.4]]);g.poly([[-5,10],[-5,2.4],[-4,2.4]]);g.poly([[5,10],[5,2.4],[4,2.4]])},
  stamp(S,c){const u=num(c.par.U,24),z=.06*u*u/num(c.par.S,100);S.trafo(c,num(c.par.U1,400)/u,1/z)}});
// ---- Protectii ----
const parIni=P('ini','Inchis la pornirea simularii',true,'bool');
const parAut=[P('In','Curent nominal [A]',16),P('curba','Curba','C','sel',['B','C','D']),parIni];
const stampPoli=(S,c,n,inchis)=>{if(inchis)for(let i=0;i<n;i++)S.ram(c,i,i+n,[1000,0],null,0,'pol')};
function updProt(S,c,dt,o){const s=S.s(c),d=S.d(c.tag);if(!d.on)return s.th=Math.max(0,(s.th||0)*(1-Math.min(1,dt/60)));
  const I=S.imax(c),In=num(c.par.In,16),k=I/In;s.th=(s.th||0)+Math.min(1,dt/o.tau)*(k*k-(s.th||0));
  if(k>o.mag||s.th>1.9){const sc=k>o.mag;d.on=false;s.decl=1;s.th=0;S.ev('def',`${c.tag} ${o.verb}: ${fmt(I,1)} A (${sc?'scurtcircuit':'suprasarcina'}, In=${In} A)`)}}
const magn={B:5,C:10,D:14};
const iniAut=(S,c)=>{S.d(c.tag).on=c.par.ini!==false};
const semnDecl=(g,s,a,x,y)=>{if(s?.st.decl&&!a){g.st(ACTIV);g.text('!',x,y,5,{b:1})}};
function aut(id,n,np,extra){const xs=np==1?[0]:np==2?[-5,5]:np==3?P3:[-15,-5,5,15];const pins=xs.map((x,i)=>[String(2*i+1),x,-10]).concat(xs.map((x,i)=>[String(2*i+2),x,10]));
  if(np==4){pins[3][0]='N';pins[7][0]='N'}
  def(id,n,'Protectii','Q',pins,[xs[0]-5,-10,xs[np-1]+3,10],Object.assign({par:parAut,master:'aut',click:'tog',np,
  draw(g,c,s){const a=s?s.act:0;xs.forEach(x=>pol(g,x,'no',a,'x'));const m=mij('no',a);if(np>1)punct(g,xs[0]+m,0,xs[np-1]+m,0);semnDecl(g,s,a,xs[0]-6,-6)},
  ini:iniAut,stamp(S,c){stampPoli(S,c,np,S.d(c.tag).on)},upd(S,c,dt){updProt(S,c,dt,{tau:150,mag:magn[c.par.curba]||10,verb:'a declansat'})}},extra||{}))}
aut('MCB1','Intrerupator automat 1P',1);aut('MCB2','Intrerupator automat 2P',2);aut('MCB3','Intrerupator automat 3P',3);aut('MCB4','Intrerupator automat 4P',4);
def('DISJ','Disjunctor motor (magneto-termic)','Protectii','Q',pini3(),[-17,-10,13,10],{par:[P('In','Reglaj termic [A]',10),P('gama','Gama de reglaj [A]','','txt'),parIni],master:'aut',click:'tog',np:3,
  draw(g,c,s){const a=s?s.act:0;tri(g,a,'x');g.rect(-17,-2.4,5,4.8,'#fff');g.text('I>',-14.5,0,2.1);semnDecl(g,s,a,-14.5,-6)},
  ini:iniAut,stamp(S,c){stampPoli(S,c,3,S.d(c.tag).on)},upd(S,c,dt){updProt(S,c,dt,{tau:230,mag:13,verb:'a declansat'})}});
function sig(id,n,np){const xs=np==1?[0]:P3;def(id,n,'Protectii','F',xs.map((x,i)=>[String(2*i+1),x,-10]).concat(xs.map((x,i)=>[String(2*i+2),x,10])),[xs[0]-3,-10,xs[np-1]+3,10],{par:[P('In','Calibru fuzibil [A]',16),P('tip','Tip','gG','sel',['gG','aM'])],master:'sig',click:'tog',np,
  draw(g,c,s){const a=s?s.act:1;xs.forEach(x=>{const q=g.c;g.rect(x-2,-5,4,10,a?null:'#ffd9d9');g.line(x,-10,x,a?10:-5);if(!a){g.line(x,5,x,10);g.st(ACTIV,.5);g.line(x-1.6,-3,x+1.6,3);g.line(x+1.6,-3,x-1.6,3);g.st(q,.35)}})},
  ini(S,c){S.d(c.tag).on=true},stamp(S,c){stampPoli(S,c,np,S.d(c.tag).on)},upd(S,c,dt){updProt(S,c,dt,{tau:c.par.tip=='aM'?400:150,mag:c.par.tip=='aM'?12:10,verb:'s-a ars'})}})}
sig('SIG1','Siguranta fuzibila 1P',1);sig('SIG3','Sigurante fuzibile 3P',3);
def('RT','Releu termic 3P','Protectii','F',pini3(),[-14,-10,14,10],{par:[P('In','Reglaj [A]',10),P('gama','Gama de reglaj [A]','','txt')],master:'termic',click:'tog',np:3,
  draw(g,c,s){g.rect(-14,-5,28,10,s?.act?'#ffd9d9':null);P3.forEach(x=>g.poly([[x,-10],[x,-2.4],[x-3,-2.4],[x-3,2.4],[x,2.4],[x,10]]))},
  stamp(S,c){stampPoli(S,c,3,true)},upd(S,c,dt){const s=S.s(c),d=S.d(c.tag),k=S.imax(c)/num(c.par.In,10);s.th=(s.th||0)+Math.min(1,dt/300)*(k*k-(s.th||0));
    if(!d.on&&s.th>1.32){d.on=true;S.ev('def',`${c.tag}: releul termic a declansat la ${fmt(k,2)} x Ir (click pe el = rearmare)`)}}});
aut('SEP3','Separator general 3P',3,{par:[P('In','Curent nominal [A]',40),parIni],upd:null,box:[-17,-10,13,10],
  draw(g,c,s){const a=s?s.act:0;tri(g,a,'s');punct(g,-10+mij('no',a),0,-17,0);g.line(-17,-2.5,-17,2.5)}});
const X4=[-15,-5,5,15];
def('RCD','Diferential 4P (DDR)','Protectii','Q',X4.map((x,i)=>[i<3?String(2*i+1):'N',x,-10]).concat(X4.map((x,i)=>[i<3?String(2*i+2):'N',x,10])),[-24,-10,18,10],{par:[P('In','Curent nominal [A]',40),P('Id','I diferential [mA]',30),parIni],master:'aut',click:'tog',np:4,
  draw(g,c,s){const a=s?s.act:0;X4.forEach(x=>pol(g,x,'no',a,'d'));punct(g,-18,0,15+mij('no',a),0);g.rect(-24,-2.5,6,5);g.text('IΔ',-21,0,2.2);semnDecl(g,s,a,-21,-6)},
  ini:iniAut,stamp(S,c){stampPoli(S,c,4,S.d(c.tag).on)},
  upd(S,c){const d=S.d(c.tag);if(!d.on)return;let a=0,b=0;for(let i=0;i<4;i++){const q=S.ipin(c,i);a+=q[0];b+=q[1]}const I=Math.hypot(a,b)*1000;if(I>num(c.par.Id,30)*.75){d.on=false;S.s(c).decl=1;S.ev('def',`${c.tag}: protectia diferentiala a declansat (${fmt(I,0)} mA)`)}}});
// ---- Bobine ----
const parBob=[P('U','Tensiune bobina [V]',230,'sel',[12,24,48,110,230,400]),P('S','Consum mentinere [VA]',7)];
function bob(id,n,pre,par,ic,log){def(id,n,'Bobine',pre,[['A1',0,-10],['A2',0,10]],[-6,-10,6,10],{par:parBob.concat(par),master:'bobina',
  draw(g,c,s){g.line(0,-10,0,-4);g.line(0,10,0,4);g.rect(-6,-4,12,8,s?.st.ali?'#ffe08a':null);ic&&ic(g,c,s)},
  stamp(S,c){const u=num(c.par.U,230);S.ram(c,0,1,[num(c.par.S,7)/u/u,0])},
  upd(S,c,dt){const s=S.s(c),d=S.d(c.tag),U=num(c.par.U,230),v=S.u(c,0,1).t,era=s.ali;s.ali=era?v>.45*U:v>=.8*U;
    if(v>1.3*U){s.sup=(s.sup||0)+dt;if(s.sup>.3&&!s.av){s.av=1;S.ev('def',`${c.tag}: supratensiune pe bobina (${fmt(v,0)} V la Un=${U} V)`)}}
    else if(v>.25*U&&!s.ali){s.sub=(s.sub||0)+dt;if(s.sub>.3&&!s.av2){s.av2=1;S.ev('def',`${c.tag}: tensiune insuficienta pe bobina (${fmt(v,0)} V la Un=${U} V)`)}}else s.sup=s.sub=0;
    log(S,c,s,d,dt,era)}})}
const simplu=(S,c,s,d)=>{d.on=d.q=s.ali};
bob('BOB','Bobina contactor','KM',[],null,simplu);
bob('BOBR','Bobina releu intermediar','K',[],null,simplu);
const parT=[P('t','Timp [s]',5)];
// starea unui releu de timp in simulare: faza (repaus / numara / gata / excitat), fractiunea scursa si timpul ramas
function stareT(tip,c,st,dv){const t=Math.max(1e-6,num(c.par.t,tip=='SCARA'?10:5)),q=!!dv?.q;let f=0,faza='repaus',rest=0;
  if(tip=='TON'){if(st.ali&&!q){faza='numara';f=(st.tm||0)/t}else if(st.ali){faza='gata';f=1}}
  else if(tip=='TOFF'){if(st.ali)faza='excitat';else if(q){faza='numara';f=(st.tm||0)/t}}
  else if((st.rest||0)>1e-6){faza='numara';f=1-st.rest/t}
  f=Math.min(1,Math.max(0,f));if(faza=='numara')rest=t*(1-f);return{t,f,faza,rest,tip}}
const aratT=(g,c,s)=>{const k=s&&stareT(c.tip,c,s.st,{q:s.q}),q=g.c,m=g.mono;
  if(!k){g.text(fmt(num(c.par.t,5),1)+'s',1.8,0,2.3);return}
  const nr=k.faza=='numara',cul=m?'#000':nr?'#c2410c':k.faza=='gata'?'#15803d':q;
  g.c=cul;g.text((nr?fmt(k.rest,1):fmt(k.t,1))+'s',1.8,0,nr?2.8:2.3,{b:nr});
  // bara de progres langa bobina: se umple cat timp releul numara
  const w=g.w;g.st('#94a3b8',.2);g.rect(7,-4,1.6,8,'#fff');if(k.f>0){g.st(cul,.01);g.rect(7,4-8*k.f,1.6,8*k.f,cul)}g.st(q,w)}
bob('TON','Releu de timp, intarziere la actionare','KT',parT,(g,c,s)=>{g.line(-2.6,-4,-2.6,4);g.line(-6,-4,-2.6,4);g.line(-6,4,-2.6,-4);aratT(g,c,s)},
  (S,c,s,d,dt)=>{d.on=s.ali;s.tm=s.ali?(s.tm||0)+dt:0;d.q=s.ali&&s.tm>=num(c.par.t,5)-1e-6;s.rest=s.ali&&!d.q?num(c.par.t,5)-s.tm:0});
bob('TOFF','Releu de timp, intarziere la revenire','KT',parT,(g,c,s)=>{g.rect(-6,-4,3.4,8,g.c);aratT(g,c,s)},
  (S,c,s,d,dt)=>{d.on=s.ali;if(s.ali){d.q=true;s.tm=0}else if(d.q){s.tm=(s.tm||0)+dt;if(s.tm>=num(c.par.t,5)-1e-6)d.q=false}s.rest=!s.ali&&d.q?num(c.par.t,5)-s.tm:0});
bob('CLIP','Releu intermitent (clipitor)','KC',[P('t','Timp inchis [s]',1),P('t2','Timp deschis [s]',1)],g=>g.poly([[-4.5,2],[-4.5,-2],[-2,-2],[-2,2],[.5,2],[.5,-2],[3,-2],[3,2],[4.5,2]]),
  (S,c,s,d,dt)=>{if(!s.ali){s.tm=0;d.on=d.q=false;return}s.tm=(s.tm||0)+dt;const a=num(c.par.t,1),b=num(c.par.t2,1);d.on=d.q=(s.tm-dt+1e-6)%(a+b)<a});
bob('IMP','Releu pas cu pas (impuls)','KI',[],g=>g.poly([[-3,2],[-3,-2],[0,-2],[0,2],[3,2]]),(S,c,s,d,dt,era)=>{if(s.ali&&!era)d.on=d.q=!d.on});
// ---- Contacte ----
const contact=(id,n,cat,pre,k,org,x={})=>def(id,n,cat,pre,[['1',0,-10],['2',0,10]],[org?(org=='limita'?-5:-10.5):-5,-10,k=='nc'?6:3,10],Object.assign({k,org,contact:1,
  draw(g,c,s){const a=!!(s&&s.act),o=org=='timp'?(g.toff?'toff':'ton'):org;pol(g,0,k,a,x.q);if(o)ORG[o](g,mij(k,a),k);
    // contact temporizat in simulare: cat timp releul numara, arata timpul ramas langa contact
    if(s?.kt?.faza=='numara'){const q=g.c,w=g.w,cu=g.mono?'#000':'#c2410c',x0=k=='nc'?7:4.5;g.c=cu;g.text(fmt(s.kt.rest,1)+'s',x0,-1,2.4,{al:'l',b:1});g.st('#94a3b8',.15);g.rect(x0,1.4,6,1.1,'#fff');g.st(cu,.01);g.rect(x0,1.4,6*s.kt.f,1.1,cu);g.st(q,w)}},
  stamp(S,c){const a=S.actc(c);if(k=='nc'?!a:a)S.ram(c,0,1,[1000,0],null,0,'pol')}},x));
contact('NO','Contact normal deschis (NO)','Contacte','KM','no');contact('NC','Contact normal inchis (NC)','Contacte','KM','nc');
contact('TNO','Contact temporizat NO','Contacte','KT','no','timp',{timp:1});contact('TNC','Contact temporizat NC','Contacte','KT','nc','timp',{timp:1});
contact('FNO','Contact releu termic NO (97-98)','Contacte','F','no','termic',{fix:['97','98']});contact('FNC','Contact releu termic NC (95-96)','Contacte','F','nc','termic',{fix:['95','96']});
def('CO','Contact comutator (NO+NC)','Contacte','K',[['1',0,10],['2',5,-10],['4',-5,-10]],[-6,-10,7,10],{contact:1,k:'co',
  draw(g,c,s){const a=!!(s&&s.act),q=g.c;g.line(0,10,0,4);g.poly([[5,-10],[5,-4],[2,-4]]);g.poly([[-5,-10],[-5,-4],[-3.6,-4]]);if(a&&!g.mono)g.st(ACTIV);g.w=.55;a?g.line(0,4,-3.8,-4.6):g.line(0,4,2.8,-4.8);g.st(q,.35)},
  stamp(S,c){S.ram(c,0,S.actc(c)?2:1,[1000,0],null,0,'pol')}});
def('KP3','Contacte principale contactor 3P','Contacte','KM',pini3(),[-15,-10,13,10],{contact:1,k:'p3',np:3,par:[P('In','Curent AC-3 [A]',9)],
  draw(g,c,s){tri(g,s?s.act:0,'c')},stamp(S,c){stampPoli(S,c,3,S.actc(c))}});
def('KP1','Contact principal contactor 1P','Contacte','KM',[['1',0,-10],['2',0,10]],[-5,-10,3,10],{contact:1,k:'p1',np:1,par:[P('In','Curent AC-1 [A]',20)],
  draw(g,c,s){pol(g,0,'no',s?s.act:0,'c')},stamp(S,c){stampPoli(S,c,1,S.actc(c))}});
// ---- Comanda ----
const parTasta=P('tasta','Tasta in simulare','','txt');
const cmd=(id,n,k,org,click,x)=>contact(id,n,'Comanda','S',k,org,Object.assign({master:'cmd',click,par:[parTasta]},x||{}));
cmd('BNO','Buton de pornire (NO)','no','buton','mom');cmd('BNC','Buton de oprire (NC)','nc','buton','mom');cmd('STOP','Oprire de urgenta (ciuperca)','nc','ciuperca','tog');
cmd('SEL','Selector 0-1','no','selector','tog');cmd('SELNC','Selector 0-1 (contact NC)','nc','selector','tog');cmd('KEY','Comutator cu cheie','no','cheie','tog');
def('SEL3','Selector 1-0-2','Comanda','S',[['13',-5,-10],['23',5,-10],['14',-5,10],['24',5,10]],[-15,-10,8,10],{master:'cmd',click:'sel3',
  draw(g,c,s){const p=s?s.poz:0;pol(g,-5,'no',p==1);pol(g,5,'no',p==2);punct(g,-5+mij('no',p==1),0,-13,0);g.line(-13,-2.6,-13,2.6);g.line(-13,-2.6,-15,-2.6);g.line(-13,2.6,-11,2.6);
    ['1','0','2'].forEach((t,i)=>{const q=g.c,o=s&&p==[1,0,2][i];if(o)g.c=ACTIV;g.text(t,-14.5+i*2.6,-5,o?3:2,{b:o});g.c=q})},
  stamp(S,c){const p=S.d(c.tag).poz||0;if(p)S.ram(c,p-1,p+1,[1000,0],null,0,'pol')}});
cmd('LNO','Limitator de cursa NO','no','limita','tog');cmd('LNC','Limitator de cursa NC','nc','limita','tog');
const pB={pre:'B'};
cmd('PRES','Presostat NO','no','presostat','tog',pB);cmd('PRESNC','Presostat NC','nc','presostat','tog',pB);cmd('TERM','Termostat NC','nc','termostat','tog',pB);cmd('FLOT','Flotor / nivel NO','no','flotor','tog',pB);cmd('FLOTNC','Flotor / nivel NC','nc','flotor','tog',pB);
def('SENZ','Senzor inductiv PNP (3 fire)','Comanda','B',[['1+',-5,-10],['4',5,10],['3-',-5,10]],[-9,-10,9,10],{master:'cmd',click:'tog',par:[parTasta],
  draw(g,c,s){g.rect(-9,-6,18,12,s?.act?'#c9f7d5':null);g.line(-5,-10,-5,-6);g.line(-5,10,-5,6);g.line(5,10,5,6);g.poly([[-4,-3],[-1,0],[-4,3],[-7,0]],true);g.text('PNP',4,-2,2.3);if(s?.act)g.circle(5.5,2.4,1,'#f59e0b')},
  stamp(S,c){S.ram(c,0,2,[.0004,0]);if(S.d(c.tag).on&&S.s(c).ali)S.ram(c,0,1,[10,0],null,0,'pol')},upd(S,c){S.s(c).ali=S.u(c,0,2).dc>9}});
// ---- Semnalizare ----
const CUL={rosu:'#ef2b2d',verde:'#17a34a',galben:'#f2b705',albastru:'#2563eb',alb:'#f3f4f6',portocaliu:'#f97316'};
const doi=(id,n,cat,pre,par,box,d,x)=>def(id,n,cat,pre,[['1',0,-10],['2',0,10]],box,Object.assign({par,draw:d,stamp(S,c){const u=num(c.par.U,230);S.ram(c,0,1,[num(c.par.P,5)/u/u,0])},
  upd(S,c){const s=S.s(c),v=S.u(c,0,1).t/num(c.par.U,230);s.act=v>.5;if(v>1.3&&!s.av){s.av=1;S.ev('def',`${c.tag}: supratensiune (${fmt(v*num(c.par.U,230),0)} V la Un=${c.par.U} V)`)}}},x||{}));
const parU=p=>[P('U','Tensiune [V]',230,'sel',[12,24,48,110,230,400]),P('P','Putere [W]',p)];
doi('LAMPA','Lampa de semnalizare','Semnalizare','H',[P('cul','Culoare','verde','sel',Object.keys(CUL)),...parU(3)],[-5,-10,5,10],(g,c,s)=>{const q=CUL[c.par.cul]||CUL.verde,a=s?.st.act;g.line(0,-10,0,-5);g.line(0,10,0,5);
  if(a){const w=g.w;g.w=0;g.circle(0,0,8,q+'38');g.w=w}
  g.circle(0,0,5,g.mono?null:s?(a?q:'#eceff3'):q+'30');g.line(-3.5,-3.5,3.5,3.5);g.line(-3.5,3.5,3.5,-3.5)});
doi('HUPA','Hupa / sonerie','Semnalizare','H',parU(5),[-5,-10,8,10],(g,c,s)=>{const a=s?.st.act;g.line(0,-10,0,-3.5);g.line(0,10,0,3.5);g.rect(-3,-3.5,6,7,a?'#ffd1d1':null);g.poly([[3,-2],[6,-4.5],[6,4.5],[3,2]]);if(a){g.st(ACTIV,.5);g.arc(5,0,4,-35,35);g.arc(5,0,6,-35,35)}});
doi('CONT','Contor ore functionare','Semnalizare','P',parU(1),[-6,-10,6,10],(g,c,s)=>{g.line(0,-10,0,-4);g.line(0,10,0,4);g.rect(-6,-4,12,8,s?.st.act?'#fff1c4':null);g.text(s?fmt(s.st.h||0,0)+' s':'h',0,0,2.8)},{upd(S,c,dt){const s=S.s(c);s.act=S.u(c,0,1).t>.7*num(c.par.U,230);if(s.act)s.h=(s.h||0)+dt}});
// ---- Sarcini: modelul motorului asincron (componente simetrice, curba Kloss) ----
const parM=[P('P','Putere [kW]',4),P('U','Tensiune nominala [V]',400),P('cos','cos φ',.82),P('eta','Randament [%]',88.6),P('n','Turatie nominala [rot/min]',1450),P('kp','Ip / In',7),P('sarc','Incarcare [%]',80),P('tp','Timp de pornire [s]',1.5),P('Lc','Lungime cablu [m]',30),P('cab','Cablu (gol = calculat automat)','','txt')];
const InM=p=>num(p.P)*1000/(Math.sqrt(3)*num(p.U,400)*num(p.cos,.8)*num(p.eta,85)/100);
const ns=n=>{for(const x of [3000,1500,1000,750,600,500])if(n<x&&n>x*.8)return x;return n*1.04};
const alunecare=p=>{const n=num(p.n,1450);return Math.max(.005,1-n/ns(n))};
// fk = frecventa / 50: la U/f constant curentul depinde de alunecarea absoluta fk - w
function motY(p,w,dir,fk=1){fk=Math.max(.02,fk);const sn=alunecare(p),cf=num(p.cos,.8),kp=num(p.kp,7);const s=Math.min(1,Math.max(0,fk-dir*w));
  const s0=5*sn,sk=s0+(Math.max(.6,s0)-s0)*s,Kn=cf*(s0*s0+sn*sn)/(sn*s0),K=Kn+(1.166*kp-Kn)*s,q=sk*sk+s*s;
  const bm=Math.max(.15,Math.sqrt(1-cf*cf)-Kn*sn*sn/(s0*s0+sn*sn));return[(K*s*sk/q+.02)/fk,-(K*s*s/q+bm*.9)/fk]}
function cuplu(p,s){const s0=5*alunecare(p),sg=s<0?-1:1;s=Math.max(1e-4,Math.abs(s));const sk=s0+(Math.max(.6,s0)-s0)*Math.min(1,s);return sg*5.2/(s/sk+sk/s)}
const cmul=(a,b)=>[a[0]*b[0]-a[1]*b[1],a[0]*b[1]+a[1]*b[0]];
const A1=[-.5,Math.sqrt(3)/2],A2=[-.5,-Math.sqrt(3)/2];
const mod3=(a,b,c)=>Math.hypot(a[0]+b[0]+c[0],a[1]+b[1]+c[1])/3;
function updMot(S,c,dt,V,Uw,fk=1,p=c.par){fk=Math.max(.02,fk);const s=S.s(c),Tq=w=>(vd*vd*cuplu(p,fk-w)-vi*vi*cuplu(p,fk+w))/fk/fk,wm=1.02*Math.max(1,fk);
  const vd=mod3(V[0],cmul(A1,V[1]),cmul(A2,V[2]))/Uw,vi=mod3(V[0],cmul(A2,V[1]),cmul(A1,V[2]))/Uw;
  s.w=s.w||0;s.dir=vd>=vi?1:-1;const T=Tq(s.w),L=num(p.sarc,80)/100*(s.supra?1.7:1);
  const r=L*(.25+.75*s.w*s.w)+.04,jt=Math.max(.05,num(p.tp,1.5))*1.6;
  if(s.bloc)s.w=0;else if(Math.abs(s.w)<.01&&Math.abs(T)<=r)s.w=0;
  else{const sg=Math.abs(s.w)<.01?Math.sign(T):Math.sign(s.w),n=Math.max(1,Math.ceil(dt/jt/.01));let w=s.w;
    for(let i=0;i<n;i++){const t=i?Tq(w):T;const v=w+dt/n/jt*(t-sg*r);w=(v*w<0&&Math.abs(t)<r)?0:Math.max(-wm,Math.min(wm,v))}s.w=w}
  s.ang=(s.ang||0)+s.w*dt*400;s.v=Math.max(vd,vi);s.act=Math.abs(s.w)>.02;s.I=S.imax(c);
  if(s.v>.2&&Math.min(vd,vi)>.25){s.ld=(s.ld||0)+dt;if(s.ld>.15&&!s.av){s.av=1;S.ev('def',`${c.tag}: alimentare in doua faze (lipseste o faza)`)}}else{s.ld=0;s.av=0}}
function motDraw(g,c,s,txt,r=8,xt=0,yt=null,al='c'){g.circle(0,0,r,s?(s.st.act?'#d7f5df':'#f3f5f8'):null);g.text('M',0,-2,4.6,{b:1});g.text(txt,0,2.8,3);
  if(!s)return;const st=s.st,n=num(c.par.n,1450);let y=yt==null?r+4.5:yt;
  if(st.act){g.st('#17a34a',.7);const d=st.w>0?1:-1;for(const k of [0,180]){const a=(st.ang||0)+k;g.arc(0,0,r+1.8,a,a+70*d);const e=(a+70*d)*Math.PI/180;g.circle((r+1.8)*Math.cos(e),(r+1.8)*Math.sin(e),.8,'#17a34a')}
    g.st('#14532d',.35);g.text(fmt(ns(n)*Math.abs(st.w),0)+' rpm '+(st.w>0?'dreapta':'stanga'),xt,y,2.4,{b:1,al});y+=3.4}
  if(st.I>.01){g.st('#9a3412');g.text(fmt(st.I,1)+' A',xt,y,2.4,{b:1,al});y+=3.4}
  if(st.bloc||st.supra){g.st(ACTIV);g.text(st.bloc?'ROTOR BLOCAT':'SUPRASARCINA',xt,y,2.2,{b:1,al})}}
def('M3','Motor trifazat (3 borne)','Sarcini','M',[['U1',-10,-15],['V1',0,-15],['W1',10,-15],['PE',15,0,'r']],[-10,-15,15,10],{par:parM,motor:1,
  draw(g,c,s){g.poly([[-10,-15],[-10,-11],[-5.7,-5.7]]);g.line(0,-15,0,-8);g.poly([[10,-15],[10,-11],[5.7,-5.7]]);g.line(8,0,15,0);motDraw(g,c,s,'3~',8,0,13)},
  stamp(S,c){const s=S.s(c),y=motY(c.par,Math.round((s.w||0)*300)/300,s.dir||1,S.fr(S.nod(c,0))/50),k=InM(c.par)/(num(c.par.U,400)/Math.sqrt(3)),st=S.nodInt(c);for(let i=0;i<3;i++)S.ramn(c,i,st,[y[0]*k,y[1]*k])},
  upd(S,c,dt){const n=S.nodInt(c);updMot(S,c,dt,[0,1,2].map(i=>S.dv(S.nod(c,i),n)),num(c.par.U,400)/Math.sqrt(3),S.fr(S.nod(c,0))/50)}});
const INF=[[0,4],[1,5],[2,3]];
def('M6','Motor trifazat (6 borne, Y/Δ)','Sarcini','M',[['U1',-10,-15],['V1',0,-15],['W1',10,-15],['W2',-10,15],['U2',0,15],['V2',10,15],['PE',15,0,'r']],[-10,-15,15,15],{par:parM,motor:1,
  draw(g,c,s){for(const q of [-1,1]){g.poly([[-10,q*15],[-10,q*11],[-5.7,q*5.7]]);g.line(0,q*15,0,q*8);g.poly([[10,q*15],[10,q*11],[5.7,q*5.7]])}g.line(8,0,15,0);motDraw(g,c,s,'3~',8,17,-9,'l')},
  stamp(S,c){const s=S.s(c),y=motY(c.par,Math.round((s.w||0)*300)/300,s.dir||1,S.fr(S.nod(c,0))/50),k=InM(c.par)/Math.sqrt(3)/num(c.par.U,400);INF.forEach(([a,b])=>S.ram(c,a,b,[y[0]*k,y[1]*k]))},
  upd(S,c,dt){updMot(S,c,dt,INF.map(([a,b])=>S.dv(S.nod(c,a),S.nod(c,b))),num(c.par.U,400),S.fr(S.nod(c,0))/50)}});
// ---- motor Dahlander: o singura infasurare cu prize la mijloc; turatia mica in triunghi (1U 1V 1W), turatia mare in dublu stea (2U 2V 2W, cu 1U 1V 1W scurtcircuitate) ----
const parMD=[P('P','Putere la turatia mare [kW]',3),P('U','Tensiune nominala [V]',400),P('cos','cos φ la turatia mare',.88),P('eta','Randament la turatia mare [%]',84),P('n','Turatie mare [rot/min]',2880),P('P1','Putere la turatia mica [kW]',2.2),P('cos1','cos φ la turatia mica',.8),P('eta1','Randament la turatia mica [%]',82),P('n1','Turatie mica [rot/min]',1440),P('kp','Ip / In',6),P('sarc','Incarcare [%]',80),P('tp','Timp de pornire [s]',1.5),P('Lc','Lungime cablu [m]',30),P('cab','Cablu (gol = calculat automat)','','txt')];
const mdLent=p=>({...p,P:p.P1,n:p.n1,cos:p.cos1,eta:p.eta1});
const InMD1=p=>InM(mdLent(p));
// jumatatile de infasurare: 2U la mijlocul laturii 1U-1V, 2V la mijlocul 1V-1W, 2W la mijlocul 1W-1U
const MDJ=[[0,3],[3,1],[1,4],[4,2],[2,5],[5,0]];
const mdRap=p=>ns(num(p.n,2880))/ns(num(p.n1,1440));
def('MD','Motor Dahlander (2 turatii, Δ / YY)','Sarcini','M',[['1U',-10,-15],['1V',0,-15],['1W',10,-15],['2U',-10,15],['2V',0,15],['2W',10,15],['PE',15,0,'r']],[-10,-15,15,15],{par:parMD,motor:1,
  draw(g,c,s){for(const q of [-1,1]){g.poly([[-10,q*15],[-10,q*11],[-5.7,q*5.7]]);g.line(0,q*15,0,q*8);g.poly([[10,q*15],[10,q*11],[5.7,q*5.7]])}g.line(8,0,15,0);motDraw(g,c,s,'3~',8,17,-9,'l');g.text('Δ/YY',0,5.9,1.7);
    if(s?.st.act){g.st('#1d4ed8');g.text(s.st.mode==2?'turatie mare (YY)':'turatie mica (Δ)',17,4.6,2.2,{b:1,al:'l'})}},
  stamp(S,c){const s=S.s(c),p=c.par,U=num(p.U,400),hi=s.mode==2,q=hi?p:mdLent(p),y=motY(q,Math.round((s.w||0)*(hi?1:mdRap(p))*300)/300,s.dir||1,S.fr(S.nod(c,0))/50),k=hi?InM(p)*S3/(2*U):2*InM(q)/(S3*U);
    MDJ.forEach(([a,b])=>S.ram(c,a,b,[y[0]*k,y[1]*k]))},
  // conexiunea se recunoaste dupa tensiuni: triunghi = tensiune intre 1U 1V 1W; dublu stea = 1U 1V 1W la acelasi potential, tensiune pe 2U 2V 2W
  upd(S,c,dt){const s=S.s(c),p=c.par,U=num(p.U,400),d=(a,b)=>S.dv(S.nod(c,a),S.nod(c,b)),L=[d(0,1),d(1,2),d(2,0)],H=[d(3,4),d(4,5),d(5,3)],m=V=>V.reduce((a,v)=>a+Math.hypot(...v),0),ul=m(L),uh=m(H);
    const mod=uh>.3*U&&ul<.3*uh?2:ul>.3*U?1:s.mode||1;if(s.mode&&mod!=s.mode&&s.act)S.ev('is',`${c.tag}: trece pe turatia ${mod==2?'mare (dublu stea)':'mica (triunghi)'}`);s.mode=mod;
    const r=mdRap(p),fk=S.fr(S.nod(c,0))/50;if(mod==2)updMot(S,c,dt,H,U,fk);else{s.w=(s.w||0)*r;updMot(S,c,dt,L,U,fk,mdLent(p));s.w/=r}},
  info:(S,c)=>{const s=S.s(c);return`\nTuratia mica: ${c.par.P1} kW, ${c.par.n1} rot/min, In = ${fmt(InMD1(c.par))} A (triunghi, alimentat pe 1U 1V 1W)\nTuratia mare: ${c.par.P} kW, ${c.par.n} rot/min, In = ${fmt(InM(c.par))} A (dublu stea, alimentat pe 2U 2V 2W, cu 1U 1V 1W legate intre ele)`+(s.act?`\nAcum: ${s.mode==2?'turatia mare':'turatia mica'}, ${Math.round(Math.abs(s.w)*ns(num(c.par.n,2880)))} rot/min, ${fmt(s.I,1)} A`:'')}});
// ---- motor asincron cu rotor bobinat (cu inele): rotorul iese la bornele K L M; curentul rotoric il da circuitul exterior (rezistente de pornire, scurtcircuitare) ----
const parMRB=[P('P','Putere [kW]',7.5),P('U','Tensiune nominala [V]',400),P('cos','cos φ',.83),P('eta','Randament [%]',88),P('n','Turatie nominala [rot/min]',1440),P('U2','Tensiune rotorica cu inelele deschise [V]',250),P('sarc','Incarcare [%]',80),P('tp','Timp de pornire [s]',1.5),P('Lc','Lungime cablu [m]',30),P('cab','Cablu (gol = calculat automat)','','txt')];
// schema echivalenta: R2 si X2 (pe faza, in marimi rotorice) din puterea, cos φ si alunecarea nominala; ym = curentul de magnetizare
function rbDate(p){const U=num(p.U,400),U2=Math.max(10,num(p.U2,250)),In=InM(p),cf=num(p.cos,.8),sn=alunecare(p),sk=Math.min(.6,5*sn),a=U/U2,E=U2/S3,I2=a*In*cf,R2=sn*E/I2/Math.hypot(1,sn/sk),X2=R2/sk,
  Im=Math.max(.1*In,In*(Math.sqrt(Math.max(0,1-cf*cf))-cf*sn/sk)),Pn=3*(sn*E)**2*R2/(R2*R2+(sn*X2)**2)/sn;return{U,a,E,In,I2,R2,X2,sn,sk,ym:Im/(U/S3),Pn}}
// cuplul raportat la cel nominal, la alunecarea s; ze = impedanta exterioara a rotorului pe faza, E0 = tensiunile de faza ale statorului
function cupluRB(d,s,ze,E0){const sa=(s<0?-1:1)*Math.max(1e-4,Math.abs(s));let P=0;for(let k=0;k<3;k++){const R=d.R2+ze[k][0],X=sa*d.X2+ze[k][1],e=sa*E0[k]/d.a;P+=e*e*R/(R*R+X*X)}return P/sa/d.Pn}
const cdiv=(a,b)=>{const m=b[0]*b[0]+b[1]*b[1];return[(a[0]*b[0]+a[1]*b[1])/m,(a[1]*b[0]-a[0]*b[1])/m]};
const ZDESC=[1e9,0];
def('MRB','Motor trifazat cu rotor bobinat (inele)','Sarcini','M',[['U1',-10,-15],['V1',0,-15],['W1',10,-15],['K',-10,15],['L',0,15],['M',10,15],['PE',15,0,'r']],[-10,-15,15,15],{par:parMRB,motor:1,
  draw(g,c,s){g.poly([[-10,-15],[-10,-11],[-5.7,-5.7]]);g.line(0,-15,0,-8);g.poly([[10,-15],[10,-11],[5.7,-5.7]]);g.poly([[-10,15],[-10,11],[-5.7,5.7]]);g.line(0,15,0,8);g.poly([[10,15],[10,11],[5.7,5.7]]);g.line(8,0,15,0);
    const st=g.c,w=g.w;motDraw(g,c,s,'3~',8,17,-9,'l');g.c=st;g.w=.3;g.circle(0,0,6.6);g.line(-5.7,5.7,-4.67,4.67);g.line(0,8,0,6.6);g.line(5.7,5.7,4.67,4.67);g.w=w;g.c=st;
    if(s?.st.I2>.01){g.st('#7c2d12');g.text('rotor '+fmt(s.st.I2,1)+' A',17,4.6,2.2,{b:1,al:'l'})}},
  stamp(S,c){const s=S.s(c),d=rbDate(c.par),n=S.nodInt(c),nr=S.nodInt({id:c.id+'#r'}),sl=s.sl??1,se=(sl<0?-1:1)*Math.max(.003,Math.abs(sl)),Y=s.yl||[[0,0],[0,0],[0,0]],V=s.v1||[[0,0],[0,0],[0,0]],
      z=d.R2*d.R2+(se*d.X2)**2,yr=[d.R2/z,-se*d.X2/z],q=se/d.a/d.a;s.se=se;
    for(let k=0;k<3;k++){S.ramn(c,k,n,[Y[k][0]*q,-d.ym+Y[k][1]*q]);S.R.push({c,i:3+k,j:null,a:S.nod(c,3+k),b:nr,y:yr,eac:[V[k][0]*se/d.a,V[k][1]*se/d.a],edc:0,ydc:1/d.R2})}},
  upd(S,c,dt){const s=S.s(c),p=c.par,d=rbDate(p),n=S.nodInt(c),V=[0,1,2].map(k=>S.dv(S.nod(c,k),n)),E0=V.map(v=>Math.hypot(...v)),Uf=d.U/S3;
    // admitanta circuitului rotoric pe fiecare faza = curent rotoric / t.e.m. rotorica; de aici impedanta exterioara (rezistentele de pornire)
    s.yl=s.yl||[[0,0],[0,0],[0,0]];s.ze=s.ze||[ZDESC,ZDESC,ZDESC];let i2=0;
    for(const r of S.R)if(r.c==c&&r.eac&&r.i>=3){const k=r.i-3,I=[-r.ir,-r.ii];i2=Math.max(i2,Math.hypot(...I));if(Math.hypot(...r.eac)>1e-3*d.E*Math.abs(s.se||1)){const y=cdiv(I,r.eac);s.yl[k]=y;
      if(Math.hypot(...y)<1e-7)s.ze[k]=ZDESC;else{const z=cdiv([1,0],y);s.ze[k]=[Math.max(0,z[0]-d.R2),z[1]-s.se*d.X2]}}}
    const vd=mod3(V[0],cmul(A1,V[1]),cmul(A2,V[2])),vi=mod3(V[0],cmul(A2,V[1]),cmul(A1,V[2])),dir=vd>=vi?1:-1;s.dir=dir;s.w=s.w||0;
    const Tq=w=>dir*cupluRB(d,1-dir*w,s.ze,E0),L=num(p.sarc,80)/100*(s.supra?1.7:1),r=L*(.25+.75*s.w*s.w)+.04,jt=Math.max(.05,num(p.tp,1.5))*1.6,T=Tq(s.w);
    if(s.bloc)s.w=0;else if(Math.abs(s.w)<.01&&Math.abs(T)<=r)s.w=0;
    else{const sg=Math.abs(s.w)<.01?Math.sign(T):Math.sign(s.w),m=Math.max(1,Math.ceil(dt/jt/.01));let w=s.w;
      for(let i=0;i<m;i++){const t=i?Tq(w):T;const v=w+dt/m/jt*(t-sg*r);w=(v*w<0&&Math.abs(t)<r)?0:Math.max(-1.02,Math.min(1.02,v))}s.w=w}
    s.sl=1-dir*s.w;s.v1=V;s.ang=(s.ang||0)+s.w*dt*400;s.v=Math.max(vd,vi)/Uf;s.act=Math.abs(s.w)>.02;s.I=Math.max(...[0,1,2].map(k=>Math.hypot(...S.ipin(c,k))));s.I2=i2;
    s.Rx=s.ze.reduce((a,z)=>a+z[0],0)/3;
    if(vd>.5*Uf&&i2<.02*d.I2&&Math.abs(s.w)<.05){s.ld=(s.ld||0)+dt;if(s.ld>.5&&!s.av){s.av=1;S.ev('def',`${c.tag}: circuitul rotoric (K L M) este deschis - motorul nu dezvolta cuplu si nu porneste`)}}else{s.ld=0;s.av=0}},
  info:(S,c)=>{const s=S.s(c),d=rbDate(c.par);return`\nRotor: ${fmt(d.I2,1)} A nominal, R2 = ${fmt(d.R2,3)} Ω/faza, X2 = ${fmt(d.X2,3)} Ω/faza (la 50 Hz)`+(s.v>.2?`\nAcum: stator ${fmt(s.I,1)} A, rotor ${fmt(s.I2||0,1)} A, alunecare ${fmt(s.sl*100,1)} %, rezistenta exterioara ${s.Rx>1e6?'circuit deschis':fmt(s.Rx,2)+' Ω/faza'}`:'')}});
const rotor2=(id,n,t,par,cc)=>doi(id,n,'Sarcini','M',par,[-8,-10,8,10],(g,c,s)=>{g.line(0,-10,0,-7);g.line(0,10,0,7);motDraw(g,c,s,t,7,10,-2,'l')},{motor:1,upd(S,c,dt){const s=S.s(c),v=(cc?S.dcs(c,0,1):S.u(c,0,1).ac)/num(c.par.U,230),z=Math.max(-1.1,Math.min(1.1,Math.abs(v)<.3?0:v));s.w=(s.w||0)+(z-(s.w||0))*Math.min(1,dt/.4);s.ang=(s.ang||0)+s.w*dt*400;s.act=Math.abs(s.w)>.03;s.I=S.imax(c)}});
rotor2('M1','Motor monofazat','1~',[P('U','Tensiune [V]',230),P('P','Putere absorbita [W]',750),P('n','Turatie [rot/min]',1400)]);
rotor2('MCC','Motor de curent continuu','=',[P('U','Tensiune [V]',24),P('P','Putere absorbita [W]',100),P('n','Turatie [rot/min]',2850)],1);
doi('REZ','Rezistenta de incalzire','Sarcini','E',[P('U','Tensiune [V]',230),P('P','Putere [W]',1000)],[-3,-10,3,10],(g,c,s)=>{g.line(0,-10,0,-6);g.line(0,10,0,6);g.rect(-2.2,-6,4.4,12,s?.st.act?'#ffb38a':null);for(const y of [-3,0,3])g.line(-2.2,y,2.2,y)});
def('REZ3','Incalzitor trifazat (stea)','Sarcini','E',[['1',-10,-10],['2',0,-10],['3',10,-10]],[-13,-10,13,10],{par:[P('U','Tensiune de linie [V]',400),P('P','Putere totala [W]',6000)],
  draw(g,c,s){P3.forEach(x=>{g.line(x,-10,x,-6);g.rect(x-2.2,-6,4.4,12,s?.st.act?'#ffb38a':null);g.line(x,6,x,9)});g.line(-10,9,10,9)},
  stamp(S,c){const n=S.nodInt(c),y=num(c.par.P)/num(c.par.U,400)**2;for(let i=0;i<3;i++)S.ramn(c,i,n,[y,0])},upd(S,c){S.s(c).act=S.imax(c)>.1*num(c.par.P)/(1.732*num(c.par.U,400))}});
doi('EV','Electrovalva','Sarcini','Y',parU(10),[-6,-10,11,10],(g,c,s)=>{const a=s?.st.act,f=a?'#60a5fa':null;g.line(0,-10,0,-4);g.line(0,10,0,4);g.rect(-4,-4,8,8,a?'#ffe08a':null);g.line(4,0,7,0);g.poly([[7,0],[5,-3],[9,-3]],true,f);g.poly([[7,0],[5,3],[9,3]],true,f)});
doi('FRANA','Frana electromagnetica','Sarcini','Y',parU(40),[-6,-10,9,10],(g,c,s)=>{const a=s?.st.act,x=a?2.6:3.4;g.line(0,-10,0,-4);g.line(0,10,0,4);g.rect(-6,-4,8,8,a?'#ffe08a':null);g.circle(6,0,2.6);g.line(x,-3,x,3)});
// ---- Diverse ----
def('CLEMA','Clema (sir de cleme)','Diverse','X1:',[['',0,0]],[-2,-2,2,2],{draw(g){g.circle(0,0,1.2,'#ffffff')},stamp(){},clema:1});
def('POT','Eticheta de potential (trimitere intre pagini)','Diverse','',[['',0,0]],[-5,-6,5,0],{faraTag:1,eticheta:1,par:[P('nume','Nume potential','A','txt')],
  draw(g,c){const w=latText(c.par.nume||'?',2.6,1)/2+1.6;if(g.r%180){g.poly([[0,0],[-2,-1.6],[-2,-1.6-2*w],[2,-1.6-2*w],[2,-1.6]],true,g.mono?null:'#fff7d6');g.text(c.par.nume||'?',0,-1.6-w,2.6,{b:1});return}g.poly([[0,0],[-1.6,-1.6],[-w,-1.6],[-w,-5.6],[w,-5.6],[w,-1.6],[1.6,-1.6]],true,g.mono?null:'#fff7d6');g.text(c.par.nume||'?',0,-3.6,2.6,{b:1})},bx(c){const w=latText(c.par.nume||'?',2.6,1)/2+1.6;return c.r%180?[-2,-1.6-2*w,2,0]:[-w,-5.6,w,0]},stamp(){}});
doi('RZ','Rezistor','Componente','R',[P('R','Rezistenta [ohm]',1000)],[-3,-10,3,10],g=>{g.line(0,-10,0,-5);g.line(0,10,0,5);g.rect(-1.8,-5,3.6,10)},{stamp(S,c){S.ram(c,0,1,[1/Math.max(1e-3,num(c.par.R,1000)),0])},upd:null});
doi('CND','Condensator','Componente','C',[P('C','Capacitate [µF]',10)],[-4,-10,4,10],g=>{g.line(0,-10,0,-1);g.line(0,10,0,1);g.w=.6;g.line(-3.5,-1,3.5,-1);g.line(-3.5,1,3.5,1);g.w=.35},{stamp(S,c){S.ram(c,0,1,[1e-6,314.16e-6*num(c.par.C,10)],null,0,'',1e-9)},upd:null});
doi('DIODA','Dioda','Diverse','V',[],[-4,-10,4,10],g=>{g.line(0,-10,0,10);g.poly([[-2.8,-2.5],[2.8,-2.5],[0,2.5]],true);g.line(-2.8,2.5,2.8,2.5)},{stamp(S,c){if(S.s(c).cd)S.ram(c,0,1,[50,0],null,0,'pol')},upd(S,c){const s=S.s(c),v=S.dcs(c,0,1);s.cd=s.cd?v>-.001:v>.5}});
def('TEXT','Text','Diverse','',[],[0,-3,20,3],{faraTag:1,text:1,par:[P('txt','Text','Text','multi'),P('h','Inaltime [mm]',3.5),P('b','Ingrosat',false,'bool'),P('cul','Culoare','#111827','culoare')],
  draw(g,c){const h=num(c.par.h,3.5);g.c=g.mono?'#000':c.par.cul;String(c.par.txt).split('\n').forEach((t,i)=>g.text(t,0,i*h*1.5,h,{al:'l',b:c.par.b===true}))},
  bx(c){const h=num(c.par.h,3.5),r=String(c.par.txt).split('\n');return[0,-h*.7,Math.max(4,...r.map(t=>latText(t,h,c.par.b===true))),(r.length-1)*h*1.5+h*.7]}});
def('ZONA','Chenar de zona (punctat)','Diverse','',[],[0,0,60,40],{faraTag:1,zona:1,par:[P('w','Latime [mm]',60),P('hh','Inaltime [mm]',40),P('txt','Titlu','Zona','txt'),P('cul','Culoare','#2563eb','culoare')],
  draw(g,c){g.st(g.mono?'#000':c.par.cul,.3,[3,1.5,.6,1.5]);g.rect(0,0,num(c.par.w,60),num(c.par.hh,40));g.d=null;g.text(c.par.txt,1.5,3,2.8,{al:'l',b:1})},bx(c){return[0,0,num(c.par.w,60),num(c.par.hh,40)]}});
