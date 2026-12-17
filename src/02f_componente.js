// ---------- componente pasive R, L, C (mono si trifazate), consumatori neliniari, analizor de armonici ----------
const rezD=(g,x,y)=>g.rect(x-1.6,y-3.5,3.2,7);
const capD=(g,x,y)=>{g.line(x-2.6,y-.8,x+2.6,y-.8);g.line(x-2.6,y+.8,x+2.6,y+.8)};
const indD=(g,x,y)=>{for(let i=0;i<3;i++)g.arc(x,y-2.4+2.4*i,1.2,-90,90)};
const capB=c=>2*Math.PI*50*num(c.par.C,10)*1e-6;
// admitanta R + jωL la frecventa retelei
const yRL=(S,c,R,L)=>{const X=2*Math.PI*S.fr(S.nod(c,0))*L,m=R*R+X*X;return m?[R/m,-X/m]:[1e6,0]};
doi('IND','Bobina (inductanta)','Componente','L',[P('L','Inductanta [mH]',10),P('R','Rezistenta proprie [ohm]',.1)],[-3,-10,3,10],g=>{g.line(0,-10,0,-3.6);g.line(0,10,0,3.6);indD(g,0,0)},
  {val:c=>c.par.L+' mH',stamp(S,c){S.ram(c,0,1,yRL(S,c,num(c.par.R,.1),num(c.par.L,10)/1000),null,0,'',1/Math.max(1e-3,num(c.par.R,.1)))},upd:null,
   info:(S,c)=>`\nXL = ω·L = ${fmt(2*Math.PI*50*num(c.par.L,10)/1000,3)} Ω la 50 Hz (creste proportional cu frecventa)\nU = ${fmt(S.u(c,0,1).ac,1)} V, I = ${fmt(S.imax(c),2)} A, curentul este in urma tensiunii cu aproape 90°.`});
// trei elemente in stea; borna N (punctul de stea) poate ramane libera
function trei(id,n,pre,par,dr,y,val,info){def(id,n,'Componente',pre,[['L1',-10,-10],['L2',0,-10],['L3',10,-10],['N',0,10]],[-13,-10,13,10],{par,optional:['N'],val,info,
  draw(g){[-10,0,10].forEach(x=>{g.line(x,-10,x,-5.6);g.line(x,1.6,x,4);dr(g,x,-2)});g.line(-10,4,10,4);g.line(0,4,0,10)},
  stamp(S,c){const n=S.nodInt(c);for(let i=0;i<3;i++)S.ramn(c,i,n,...y(S,c));if(S.nod(c,3)!=null)S.R.push({c,i:3,j:null,a:S.nod(c,3),b:n,y:[1000,0],edc:0,ydc:1000,fel:'pol'})}})}
trei('RZ3','Rezistente trifazate in stea','R',[P('R','Rezistenta pe faza [ohm]',100)],rezD,(S,c)=>[[1/Math.max(1e-3,num(c.par.R,100)),0]],c=>c.par.R+' Ω',
  (S,c)=>`\nI = ${fmt(S.imax(c),2)} A, P = ${fmt(3*S.imax(c)**2*num(c.par.R,100)/1000,2)} kW (curent in faza cu tensiunea)`);
trei('CND3','Condensatoare trifazate in stea','C',[P('C','Capacitate pe faza [µF]',50)],capD,(S,c)=>[[1e-6,capB(c)]],c=>c.par.C+' µF',
  (S,c)=>`\nXC = 1/(ω·C) = ${fmt(1/capB(c),2)} Ω la 50 Hz (scade cu frecventa: atrage armonicile)\nI = ${fmt(S.imax(c),2)} A, Q = ${fmt(3*S.imax(c)**2/capB(c)/1000,2)} kvar, curentul este inaintea tensiunii cu 90°.`);
trei('IND3','Bobine trifazate in stea (reactor)','L',[P('L','Inductanta pe faza [mH]',1),P('R','Rezistenta pe faza [ohm]',.01)],indD,(S,c)=>[yRL(S,c,num(c.par.R,.01),num(c.par.L,1)/1000)],c=>c.par.L+' mH',
  (S,c)=>`\nXL = ${fmt(2*Math.PI*50*num(c.par.L,1)/1000,4)} Ω la 50 Hz, I = ${fmt(S.imax(c),2)} A`);
// trepte de rezistente pentru circuitul rotoric: trei rezistente separate (1-2, 3-4, 5-6), se leaga in serie cu alte trepte sau cu o stea RZ3
def('RR3','Rezistente trifazate in serie (trepte de pornire rotorica)','Componente','R',pini3(),[-13,-10,13,10],{par:[P('R','Rezistenta pe faza [ohm]',2)],val:c=>c.par.R+' Ω',
  draw(g,c,s){const a=s?.st.act&&!g.mono;P3.forEach(x=>{g.line(x,-10,x,-5.6);g.line(x,10,x,5.6);g.rect(x-1.6,-5.6,3.2,11.2,a?'#ffb38a':null)})},
  stamp(S,c){const y=1/Math.max(1e-3,num(c.par.R,2));for(let i=0;i<3;i++)S.ram(c,i,i+3,[y,0])},upd(S,c){S.s(c).act=S.imax(c)>.2},
  info:(S,c)=>`\nI = ${fmt(S.imax(c),1)} A, P = ${fmt(3*S.imax(c)**2*num(c.par.R,2)/1000,2)} kW (cat timp sunt in circuit se incalzesc)`});
// ---- consumatori neliniari: absorb si curenti armonici (spectre tipice, fractiune din fundamentala) ----
const SP={'6 pulsuri fara bobina':{5:.60,7:.38,11:.08,13:.06,17:.04,19:.03,23:.02,25:.02},'6 pulsuri cu bobina de retea':{5:.30,7:.10,11:.06,13:.04,17:.03,19:.02,23:.015,25:.01},'12 pulsuri':{11:.08,13:.05,23:.02,25:.015},
  'monofazat (PC, LED, surse)':{3:.75,5:.5,7:.27,9:.12,11:.07,13:.05,15:.04,17:.03,19:.02,21:.015,23:.01,25:.01}};
const thdSP=sp=>Math.sqrt(Object.values(sp).reduce((a,k)=>a+k*k,0))*100;
// armonica h a curentului unei borne: amplitudinea din spectru, faza = h x faza fundamentalei
const armH=(q,h,k)=>{const a=Math.atan2(q[1],q[0])*h,m=Math.hypot(q[0],q[1])*k;return[m*Math.cos(a),m*Math.sin(a)]};
const inj3=sp=>(S,c,h)=>{const k=sp(c)[h]||0;return k?[0,1,2].map(i=>[i,...armH(S.ipin(c,i),h,k)]):[]};
const fataNL=(g,s,w)=>{g.rect(-w,-5,2*w,12,s?.st.act&&!g.mono?'#fde68a':null);g.line(-w,7,w,-5);g.text('~',-w/2,-1.6,4);g.text('=',w/2,3.6,4)};
def('NL3','Consumator neliniar trifazat (redresor, convertizor)','Sarcini','E',[['L1',-10,-10],['L2',0,-10],['L3',10,-10]],[-13,-10,13,7],{par:[P('P','Putere activa [kW]',50),P('U','Tensiune [V]',400),P('cos','cos φ (defazaj)',.95),P('sp','Tip redresor','6 pulsuri cu bobina de retea','sel',['6 pulsuri fara bobina','6 pulsuri cu bobina de retea','12 pulsuri'])],
  val:c=>c.par.P+' kW',draw(g,c,s){[-10,0,10].forEach(x=>g.line(x,-10,x,-5));fataNL(g,s,12)},
  stamp(S,c){const U=num(c.par.U,400),cs=Math.min(1,Math.max(.1,num(c.par.cos,.95))),y=num(c.par.P,50)*1000/U/U,n=S.nodInt(c);for(let i=0;i<3;i++)S.ramn(c,i,n,[y,-y*tgf(cs)])},
  upd(S,c){const s=S.s(c);s.act=S.imax(c)>.05*num(c.par.P,50)*1000/(S3*num(c.par.U,400))},armInj:inj3(c=>SP[c.par.sp]||SP['6 pulsuri cu bobina de retea']),
  info:(S,c)=>{const sp=SP[c.par.sp]||{};return`\nI = ${fmt(S.imax(c),1)} A. Absoarbe si curenti armonici: ${Object.entries(sp).slice(0,4).map(([h,k])=>'h'+h+' '+fmt(k*100,0)+'%').join(', ')} ...\nTHD curent ≈ ${fmt(thdSP(sp),0)} %`}});
def('NL1','Consumator neliniar monofazat (PC, LED, surse in comutatie)','Sarcini','E',[['L',-5,-10],['N',5,-10]],[-9,-10,9,7],{par:[P('P','Putere activa [W]',2000),P('U','Tensiune [V]',230)],
  val:c=>c.par.P+' W',draw(g,c,s){[-5,5].forEach(x=>g.line(x,-10,x,-5));fataNL(g,s,8)},
  stamp(S,c){const U=num(c.par.U,230),y=num(c.par.P,2000)/U/U;S.ram(c,0,1,[y,-y*.2])},upd(S,c){S.s(c).act=S.u(c,0,1).ac>.5*num(c.par.U,230)},
  armInj:(S,c,h)=>{const k=SP['monofazat (PC, LED, surse)'][h]||0;if(!k)return[];const j=armH(S.ipin(c,0),h,k);return[[0,...j],[1,-j[0],-j[1]]]},
  info:(S,c)=>`\nI = ${fmt(S.imax(c),2)} A. Armonica 3 (150 Hz) = 75 % din fundamentala, THD curent ≈ ${fmt(thdSP(SP['monofazat (PC, LED, surse)']),0)} %.\nPe nul, armonicile 3, 9, 15 ale celor trei faze se ADUNA.`});
const HARM=[2,3,4,5,7,9,11,13,15,17,19,21,23,25];
// ---- analizor de armonici 3F+N: conductoarele trec prin aparat ----
const LIM_U={2:2,3:5,4:1,5:6,7:5,9:1.5,11:3.5,13:3,15:.5,17:2,19:1.5,21:.5,23:1.5,25:1.5};// SR EN 50160 / SR EN 61000-2-2, % din Un
const mC=q=>q?Math.hypot(q[0],q[1]):0;
function calcArm(S,c){const s=S.s(c),o=S.armRes?.get(c.id)||{U:{},I:{}},U1=[0,1,2].map(k=>vN(S,c,k,3)),I1=[0,1,2,3].map(k=>S.ipin(c,k).slice(0,2));
  const thd=(f,b,k)=>b>1e-3?Math.sqrt(HARM.reduce((a,h)=>a+mC(f[h]?.[k])**2,0))/b*100:0;
  Object.assign(s,{o,U1,I1,thdU:[0,1,2].map(k=>mC(U1[k])>1?thd(o.U,mC(U1[k]),k):0),thdI:[0,1,2].map(k=>thd(o.I,mC(I1[k]),k)),act:mC(U1[0])>1||mC(U1[1])>1});
  s.Irms=[0,1,2,3].map(k=>Math.sqrt(mC(I1[k])**2+HARM.reduce((a,h)=>a+mC(o.I[h]?.[k])**2,0)))}
def('ARM','Analizor de armonici (3F+N)','Masura','P',pin4(),[-20,-10,20,10],{np:4,arm:1,par:[P('Un','Tensiune nominala fata de N [V]',230)],
  draw(g,c,s){X4.forEach(x=>{g.line(x,-10,x,-7);g.line(x,10,x,7)});g.rect(-20,-7,40,14,g.mono?null:'#0f172a');const q=g.c,t=s?.st,bars=[2,6,4,1.5,2.5,1.8,1.2,1];
    if(!t?.act){if(!g.mono)g.c='#e2e8f0';g.text('ANALIZOR',-9,-2.6,2.4,{b:1});g.text('ARMONICI',-9,.6,2.4,{b:1});bars.forEach((b,i)=>g.rect(2+i*2,4.5-b,1.3,b,g.mono?null:'#38bdf8'));g.c=q;return}
    const b=mC(t.I1[0]);g.c='#7dd3fc';g.text(`THDi ${fmt(Math.max(...t.thdI),0)}%`,-9.5,-3.6,2.3,{b:1});g.c='#fdba74';g.text(`THDu ${fmt(Math.max(...t.thdU),1)}%`,-9.5,-.2,2.3,{b:1});g.c='#94a3b8';g.text('I L1: h2...25',-9.5,3.6,1.6);
    HARM.forEach((h,i)=>{const v=b>1e-3?mC(t.o.I[h]?.[0])/b:0,hh=Math.min(10,v*14);g.rect(.8+i*1.35,5.8-hh,.9,Math.max(.15,hh),v>.15?'#f87171':'#38bdf8')});g.c=q},
  stamp(S,c){stampPoli(S,c,4,true);for(let i=0;i<3;i++)S.ram(c,i,3,[1e-6,0])},upd(S,c){calcArm(S,c)},
  reset(S,c){dlgArmonici(c)},
  info:(S,c)=>{const s=S.s(c);if(!s.act)return'\nFara tensiune.';return`\nTHD tensiune: ${s.thdU.map((v,i)=>'L'+(i+1)+' '+fmt(v,1)+'%').join(', ')}\nTHD curent: ${s.thdI.map((v,i)=>'L'+(i+1)+' '+fmt(v,0)+'%').join(', ')}\nCurent efectiv in nul (cu armonici): ${fmt(s.Irms[3],1)} A\nClic pe analizor = grafice si tabel complet.`}});
// convertizorul de frecventa absoarbe si el curenti armonici (redresor cu 6 pulsuri, fara bobina)
DEF.VFD.armInj=inj3(()=>SP['6 pulsuri fara bobina']);
