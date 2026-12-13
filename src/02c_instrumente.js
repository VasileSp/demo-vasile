// ---------- instrumente de masura (tablou si portabile) ----------
const ecran=(g,s,x,y,w,h,v,u,m)=>{if(!s){g.text(u,x,y,m||4,{b:1});return}const q=g.c;g.rect(x-w/2,y-h/2,w,h,'#1f2937');g.c='#a7f3d0';g.text(v,x,y,Math.min(h*.62,(w-1.5)/Math.max(3,String(v).length)*1.5),{b:1});g.c=q};
// instrumente de putere: conductoarele trec prin aparat (curent in serie, tensiune fata de N)
function instrP(tri,id,n,u,f){const X=tri?X4:[-5,5],k=X.length,w=tri?20:11;def(id,n,'Masura','P',X.map((x,i)=>[i<k-1?String(2*i+1):'N',x,-10]).concat(X.map((x,i)=>[i<k-1?String(2*i+2):'N',x,10])),[-w,-10,w,10],{np:k,par:[],
  draw(g,c,s){X.forEach(x=>{g.line(x,-10,x,-6);g.line(x,10,x,6)});g.rect(-w,-6,2*w,12,s?'#f8fafc':null);ecran(g,s,0,s?-1.4:-1,w*1.4,6,s?.st.v||'0',u);g.text(s?u:tri?'3~ + N':'1~',0,3.9,2.2)},
  stamp(S,c){stampPoli(S,c,k,true);for(let i=0;i<k-1;i++)S.ram(c,i,k-1,[1e-5,0])},
  upd(S,c,dt){const s=S.s(c),N=[...Array(k-1).keys()];masoara(S,c,dt,N.map(i=>vN(S,c,i,k-1)),N.map(i=>S.ipin(c,i)),1);s.v=f(s);s.txt=s.v+(u=='cos φ'?'':' '+u)}})}
const fW=s=>fmt((s.P||0)/1000),fQ=s=>fmt((s.Q||0)/1000),fC=s=>s.act?fmt(Math.abs(s.cos))+(s.Q>1?' ind':s.Q<-1?' cap':''):'-';
instrP(0,'WM1','Wattmetru monofazat','kW',fW);instrP(1,'WM3','Wattmetru trifazat','kW',fW);instrP(0,'VAR1','Varmetru monofazat','kvar',fQ);instrP(1,'VAR3','Varmetru trifazat','kvar',fQ);instrP(0,'COS1','Cosfimetru monofazat','cos φ',fC);instrP(1,'COS3','Cosfimetru trifazat','cos φ',fC);
const instr2=(id,n,u,y,f,par,x)=>def(id,n,'Masura','P',[['1',0,-10],['2',0,10]],[-9,-10,9,10],Object.assign({par,draw(g,c,s){g.line(0,-10,0,-5);g.line(0,10,0,5);g.rect(-9,-5,18,10,s?'#f8fafc':null);ecran(g,s,0,s?-1.2:0,14,5,s?.st.v||'0',u);if(s)g.text(u,0,3.2,2)},
  stamp(S,c){S.ram(c,0,1,[y,0],null,0,y>1?'pol':'')},upd(S,c,dt){const s=S.s(c);s.v=f(S,c,s,dt);s.txt=s.v+' '+u}},x||{}));
instr2('FREC','Frecventmetru','Hz',1e-6,(S,c)=>S.u(c,0,1).ac>10?fmt(S.fr(S.nod(c,0)),1):'0',[]);
instr2('AMAX','Ampermetru cu indicator de maxim','A max',1000,(S,c,s)=>{const i=S.imax(c)*raport(c.par.rap);s.mx=Math.max(s.mx||0,i);return fmt(i,1)+'/'+fmt(s.mx,1)},[P('rap','Raport TC (ex. 100/5; 1 = direct)','1','txt')],{click:'reset',reset(S,c){S.s(c).mx=0},info:()=>'\nValoare actuala / maxima. Clic = sterge maximul.'});
instr2('VCC','Voltmetru c.c. (cu polaritate)','V c.c.',1e-6,(S,c)=>fmt(S.dcs(c,0,1),1),[]);
instr2('ACC','Ampermetru c.c. (cu polaritate)','A c.c.',1000,(S,c)=>fmt(S.ipin(c,0)[2],2),[]);
// ohmmetru: injecteaza 1,5 V c.c.; se foloseste numai pe circuit scos de sub tensiune
instr2('OHM','Ohmmetru / tester de continuitate','ohm',1e-3,(S,c,s)=>{const u=S.u(c,0,1),i=S.ir(c,'ohm');if(u.ac>1||u.dc>1.6){if(!s.av){s.av=1;S.ev('def',`${c.tag}: ohmmetrul este legat pe un circuit aflat sub tensiune!`)}return'TENSIUNE'}s.av=0;const r=u.dc/Math.max(1e-12,i);return r>1e6?'OL':r<1?fmt(r,2):r<1e4?fmt(r,1):fmt(r/1000,1)+' k'},[],{stamp(S,c){S.ram(c,0,1,[1e-3,0],null,1.5,'ohm')},info:()=>'\nMasoara numai pe circuit scos de sub tensiune. OL = circuit intrerupt.'});
// instrumente cu comutator: clic = pozitia urmatoare
const pozV=[['L1-L2',0,1],['L2-L3',1,2],['L3-L1',2,0],['L1-N',0,3],['L2-N',1,3],['L3-N',2,3]];
def('VSEL','Voltmetru cu comutator (3F+N)','Masura','P',['L1','L2','L3','N'].map((n,i)=>[n,X4[i],-10]),[-19,-10,19,8],{par:[],click:'reset',
  draw(g,c,s){X4.forEach(x=>g.line(x,-10,x,-6));g.rect(-19,-6,38,14,s?'#f8fafc':null);ecran(g,s,-6,1,20,7,s?.st.v||'0','V');g.circle(12,0,3);g.line(12,0,14,-2);g.text(s?pozV[s.st.k||0][0]:'L-L / L-N',12,5.6,2,{b:1})},
  stamp(S,c){for(let i=0;i<3;i++)S.ram(c,i,3,[1e-6,0])},upd(S,c){const s=S.s(c),q=pozV[s.k||0];s.v=fmt(S.u(c,q[1],q[2]).ac,0);s.txt=q[0]+' '+s.v+' V'},reset(S,c){const s=S.s(c);s.k=((s.k||0)+1)%6;this.upd(S,c)},info:()=>'\nClic = pozitia urmatoare a comutatorului.'});
def('ASEL','Ampermetru cu comutator (3F)','Masura','P',pini3(),[-15,-10,15,10],{np:3,par:[],click:'reset',
  draw(g,c,s){P3.forEach(x=>{g.line(x,-10,x,-6);g.line(x,10,x,6)});g.rect(-15,-6,30,12,s?'#f8fafc':null);ecran(g,s,-4,0,18,6.5,s?.st.v||'0','A');g.circle(10,-1,2.4);g.line(10,-1,11.6,-2.6);g.text(s?'L'+((s.st.k||0)+1):'L1-3',10,3.8,2,{b:1})},
  stamp(S,c){stampPoli(S,c,3,true)},upd(S,c){const s=S.s(c),k=s.k||0;s.v=fmt(Math.hypot(...S.ipin(c,k)),1);s.txt='L'+(k+1)+' '+s.v+' A'},reset(S,c){const s=S.s(c);s.k=((s.k||0)+1)%3;this.upd(S,c)},info:()=>'\nClic = faza urmatoare.'});
def('ISF','Indicator succesiune faze (portabil)','Masura','P',[['L1',-10,-10],['L2',0,-10],['L3',10,-10]],[-14,-10,14,8],{par:[],
  draw(g,c,s){P3.forEach(x=>g.line(x,-10,x,-6));g.rect(-14,-6,28,14,s?'#f8fafc':null);const r=s?s.st.r:1,q=g.c;if(s&&!g.mono)g.c=r>0?'#17a34a':r<0?ACTIV:'#9ca3af';g.arc(0,-.6,3.6,200,500);const a=(r<0?200:140)*Math.PI/180,x=3.6*Math.cos(a),y=-.6+3.6*Math.sin(a);g.circle(x,y,.9,g.c);g.text(s?(r>0?'DREAPTA':r<0?'STANGA':'LIPSA FAZA'):'L1 L2 L3',0,5.4,2.2,{b:1});g.c=q;g.text('L1',-10,-1,2.2);g.text('L3',10,-1,2.2)},
  stamp(S,c){for(const[a,b]of [[0,1],[1,2],[2,0]])S.ram(c,a,b,[1e-5,0])},upd(S,c){const s=S.s(c),V=[[0,1],[1,2],[2,0]].map(([a,b])=>S.dv(S.nod(c,a),S.nod(c,b))),m=V.map(v=>Math.hypot(...v)),mx=Math.max(...m);
    s.r=mx<40||Math.min(...m)<.7*mx?0:mod3(V[0],cmul(A1,V[1]),cmul(A2,V[2]))>mod3(V[0],cmul(A2,V[1]),cmul(A1,V[2]))?1:-1;s.txt=s.r>0?'dreapta':s.r<0?'stanga':'lipsa faza';s.act=s.r!=0}});
def('TAHO','Tahometru (turatia unui motor)','Masura','P',[],[-10,-6,10,6],{par:[P('mot','Eticheta motorului','M1','txt')],val:c=>'la '+c.par.mot,
  draw(g,c,s){g.rect(-10,-6,20,12,s?'#f8fafc':null);ecran(g,s,0,s?-1.6:-.6,16,6,s?.st.v||'0','rpm');g.text(s?'rpm':'n',0,3.9,2)},stamp(){},
  upd(S,c){const s=S.s(c),m=S.comps.find(x=>x.tag==String(c.par.mot).trim()&&DEF[x.tip].motor);if(!m){s.v='?';s.txt='motor inexistent';return}const w=S.s(m).w||0,n=num(m.par.n,1450);s.v=fmt(w*(m.par.cos?ns(n):n),0);s.txt=s.v+' rpm'}});
// transformator de tensiune si sunt
def('TT','Transformator de tensiune','Masura','TT',[['A',-5,-10],['B',5,-10],['a',-5,10],['b',5,10]],[-8,-10,8,10],{par:[P('U1','Primar [V]',6000),P('U','Secundar [V]',100),P('S','Putere [VA]',50)],val:c=>c.par.U1+'/'+c.par.U+' V',draw(g){DEF.TRAFO.draw(g);g.text('TT',0,0,2.2,{b:1})},stamp:DEF.TRAFO.stamp,info:(S,c)=>`\nPrimar ${fmt(S.u(c,0,1).ac,0)} V, secundar ${fmt(S.u(c,2,3).ac,1)} V`});
def('SUNT','Sunt de curent (60 mV)','Masura','RS',[['1',0,-10],['2',0,10],['+',10,-5,'r'],['-',10,5,'r']],[-4,-10,10,10],{pol:[[0,1]],par:[P('I','Curent nominal [A]',100)],val:c=>c.par.I+' A / 60 mV',
  draw(g){g.line(0,-10,0,-4);g.line(0,10,0,4);g.rect(-2,-4,4,8);g.line(0,-5,10,-5);g.line(0,5,10,5)},stamp(S,c){S.ram(c,0,1,[Math.max(1,num(c.par.I,100))/.06,0],null,0,'pol');S.ram(c,0,2,[1000,0],null,0,'pol');S.ram(c,1,3,[1000,0],null,0,'pol')}});
instr2('ASUNT','Ampermetru pentru sunt (60 mV)','A',1e-4,(S,c)=>fmt(S.u(c,0,1).t/.06*num(c.par.I,100),1),[P('I','Curentul nominal al suntului [A]',100)]);
// numarator de impulsuri: contactele comuta la pragul ales
autom('NUMI','Numarator de impulsuri','PC',[P('prag','Prag (contact)',5)],(g,c,s)=>ecran(g,s,0,0,14,6,String(s?.st.n||0),'0000',3.4),(S,c,s,d,dt)=>{if(s.ali&&!s.era)s.n=(s.n||0)+1;s.era=s.ali;d.on=d.q=s.on=(s.n||0)>=num(c.par.prag,5);s.txt=(s.n||0)+' / '+c.par.prag},{click:'reset',reset(S,c){S.s(c).n=0},info:()=>'\nClic = aducere la zero.'});
