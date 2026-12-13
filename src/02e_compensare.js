// ---------- compensarea factorului de putere: condensatoare, contactoare speciale, regulator, baterie automata ----------
const LQ=[1,1.5,2,2.5,3,4,5,6,7.5,10,12.5,15,20,25,30,40,50,60,75,100];
const LKC=[12.5,20,25,33,40,50,60,80,100];// contactoare pentru condensatoare [kvar la 400 V]
const LTC=[50,75,100,150,200,250,300,400,500,600,800,1000,1250,1500,2000,2500,3000,4000];
const tgf=c=>Math.sqrt(Math.max(0,1-c*c))/Math.max(.05,c);
// trepte in raport 1:2:2:2... ; exact = fara rotunjire la valori standard
function trepteBaterie(Q,n,exact){Q=+Q;if(!(Q>0))return[];n=Math.max(1,Math.min(12,n||(Q<=15?3:Q<=40?4:Q<=80?5:6)));const b=Q/(2*n-1),q=exact?b:urm(LQ,b)||Math.ceil(b/25)*25;return[q,...Array(n-1).fill(2*q)]}
function dimBaterie(o={}){const P=num(o.P,100),c1=Math.min(.999,Math.max(.1,num(o.cos1,.75))),c2=Math.min(1,Math.max(c1,num(o.cos2,.95))),U=num(o.U,400),p=num(o.p,0);
  const Qnec=Math.max(0,P*(tgf(c1)-tgf(c2))),Q=num(o.Q,0)>0?num(o.Q):Qnec,tr=trepteBaterie(Q,num(o.n,0)),Qi=tr.reduce((a,b)=>a+b,0),Ir=q=>q*1000/(S3*U);
  const st=tr.map(q=>{const I=Ir(q);return{q,I,F:urm(CAL,1.6*I)||1600,K:LKC.find(k=>k*1000/(S3*400)>=I*.999)||Math.ceil(q),s:SECT.find(s=>(iz('PVC','B2',1,s,30,1)||0)>=1.43*I)||240,C:q*1000/(3*2*Math.PI*50*U*U)*1e6}});
  const Iinst=P*1000/(S3*U*c1),Qr=Math.max(0,P*tgf(c1)-Qi),cosF=P/Math.hypot(P,Qr);
  return{P,c1,c2,U,p,Qnec,Q,tr,Qi,st,Itot:Ir(Qi),Iinst,Ifin:P*1000/(S3*U*cosF),cosF,TC:urm(LTC,1.2*Iinst)||4000,Q0:urm(CAL,1.43*Ir(Qi))||1600,s0:SECT.find(s=>(iz('PVC','B2',1,s,30,1)||0)>=1.43*Ir(Qi))}}
// logica regulatorului: masoara P si Q din U(L2-L3) si I(L1), conecteaza / deconecteaza treptele
function regCos(S,c,dt,u23,i1,tr){const s=S.s(c),U=num(c.par.U,400);s.on??=[];s.bl??=[];tr.forEach((_,i)=>{s.on[i]??=0;s.bl[i]=Math.max(0,(s.bl[i]||0)-dt)});
  const stinge=m=>{if(s.on.some(Boolean)){s.on.forEach((o,i)=>{if(o)s.bl[i]=num(c.par.tb,10)});s.on=s.on.map(()=>0);S.ev('is',`${c.tag}: ${m}, toate treptele deconectate`)}};
  if(Math.hypot(...u23)<.7*U){stinge('fara tensiune de masura');s.act=0;s.txt='';s.P=s.Q=0;s.rest=0;return}
  s.act=1;const u1=[-u23[1]/S3,u23[0]/S3],P=3*(u1[0]*i1[0]+u1[1]*i1[1]),Q=3*(u1[1]*i1[0]-u1[0]*i1[1]),a=Math.hypot(P,Q);s.P=P;s.Q=Q;s.cos=a>50?Math.abs(P)/a:1;
  if(s.man){stinge('oprit manual');s.txt='OPRIT';s.rest=0;return}
  if(P<-200&&!s.avP){s.avP=1;S.ev('def',`${c.tag}: puterea activa masurata este negativa. Inversati S1-S2 la TC sau verificati: TC pe L1, tensiunea de masura L2-L3.`)}
  const ct=Math.min(1,Math.max(.5,num(c.par.cos,.95))),Qt=Math.abs(P)*tgf(ct),dQ=(Q-Qt)/1000;let k=-1,ac=0;
  if(dQ>0)tr.forEach((q,i)=>{if(!s.on[i]&&s.bl[i]<=0&&.65*q<dQ&&(k<0||q>tr[k]))k=i,ac=1});
  else tr.forEach((q,i)=>{if(s.on[i]&&.65*q<-dQ&&(k<0||q>tr[k]))k=i,ac=0});
  const td=num(c.par.td,3),cand=k<0?'':k+'/'+ac;if(cand&&cand==s.cand)s.tc=(s.tc||0)+dt;else{s.cand=cand;s.tc=0}s.rest=cand?Math.max(0,td-s.tc):0;s.urm=cand?`treapta ${k+1} (${fmt(tr[k])} kvar) se ${ac?'conecteaza':'deconecteaza'} in ${fmt(s.rest,1)} s`:'';
  if(cand&&s.tc>=td-1e-9){s.on[k]=ac;if(!ac)s.bl[k]=num(c.par.tb,10);s.tc=0;s.cand='';S.ev('rl',`${c.tag}: treapta ${k+1} (${fmt(tr[k])} kvar) ${ac?'CONECTATA':'DECONECTATA'}: cos φ era ${fmt(s.cos)} ${Q>0?'inductiv':'capacitiv'}, tinta ${fmt(ct)}`)}
  s.txt=fmt(s.cos)+(Q>100?' ind':Q<-100?' cap':'')}
const infoReg=(S,c,tr)=>{const s=S.s(c);if(!s.act)return'\nFara tensiune de masura (L2-L3).';const ct=num(c.par.cos,.95);return`\nP = ${fmt((s.P||0)/1000,1)} kW, Q = ${fmt((s.Q||0)/1000,1)} kvar ${s.Q>0?'(inductiv)':'(capacitiv)'}\ncos φ = ${fmt(s.cos)}, tinta ${fmt(ct)}\nQ de compensat pana la tinta: ${fmt(Math.max(0,((s.Q||0)-Math.abs(s.P||0)*tgf(ct))/1000),1)} kvar\nTrepte: ${tr.map((q,i)=>`${i+1}:${fmt(q)}${s.on?.[i]?' PORNITA':s.bl?.[i]>0?' (descarcare '+fmt(s.bl[i],0)+' s)':''}`).join(', ')}${s.urm?'\nUrmeaza: '+s.urm:''}\nRegula: o treapta se conecteaza cand lipsesc peste 65 % din puterea ei.\nClic pe regulator = automat / oprit.`};
const resetReg=(S,c)=>{const s=S.s(c);s.man=!s.man;S.ev('cm',`${c.tag}: ${s.man?'oprit manual':'regim automat'}`)};
// fata regulatorului: afisaj cos φ si LED-uri pentru trepte
function fataReg(g,s,x1,x2,LED){g.rect(x1,-6,x2-x1,12,s?'#f8fafc':null);const q=g.c,t=s?.st;
  if(!s){g.text('cos φ',x1+8,-2,3,{b:1})}else{g.rect(x1+1.2,-5,15,5.6,'#1f2937');g.c=t.man?'#fca5a5':'#a7f3d0';g.text(t.txt||'---',x1+8.7,-2.2,2.6,{b:1});g.c=q}
  if(s&&t.rest>0){g.text(fmt(t.rest,1)+' s',x2-6,-2.2,2.2,{b:1})}else g.text(s?'':'REG',x2-6,-2.2,2.4,{b:1});
  LED.forEach((x,i)=>g.circle(x,3.4,1.1,s?.st.on?.[i]&&!g.mono?'#22c55e':g.mono?null:'#e2e8f0'))}
const trepteReg=c=>String(c.par.tr||'').split('/').map(x=>num(x,0)).filter(x=>x>0).slice(0,6);
const OUT=['1','2','3','4','5','6'];
def('RFP','Regulator automat de factor de putere (6 trepte)','Compensare','A',[['L2',-15,-10],['L3',-5,-10],['S1',5,-10],['S2',15,-10],['C',-15,10],...OUT.map((n,i)=>[n,-10+5*i,10])],[-20,-10,20,10],
  {par:[P('rap','Raport TC (pe L1)','100/5','txt'),P('cos','cos φ dorit',.95),P('tr','Trepte [kvar], in ordinea iesirilor','10/20/20/20/20/20','txt'),P('td','Intarziere conectare [s]',3),P('tb','Blocare reconectare (descarcare) [s]',10),P('U','Tensiune retea [V]',400)],
  optional:OUT,iesiri:Object.assign(OUT.map((_,i)=>5+i),{c:4}),click:'reset',val:c=>'TC '+c.par.rap+'  cos '+c.par.cos,
  draw(g,c,s){[-15,-5,5,15].forEach(x=>g.line(x,-10,x,-6));[-15,...OUT.map((_,i)=>-10+5*i)].forEach(x=>g.line(x,10,x,6));fataReg(g,s,-20,20,OUT.map((_,i)=>-10+5*i))},
  stamp(S,c){S.ram(c,2,3,[100,0]);S.ram(c,0,1,[1e-5,0]);(S.s(c).on||[]).forEach((o,i)=>{if(o&&i<6)S.ram(c,4,5+i,[1000,0],null,0,'pol')})},
  upd(S,c,dt){const q=S.ipin(c,2),k=raport(c.par.rap);regCos(S,c,dt,S.dv(S.nod(c,0),S.nod(c,1)),[q[0]*k,q[1]*k],trepteReg(c))},
  reset:resetReg,info:(S,c)=>infoReg(S,c,trepteReg(c))});
// treapta de condensatoare (3 condensatoare in triunghi, rezistente de descarcare incluse)
const placi=(g,x1,x2,y,f)=>{const m=(x1+x2)/2,w=g.w;g.line(x1,y,m-.8,y);g.line(m+.8,y,x2,y);if(f)g.rect(m-.8,y-2.4,1.6,4.8,f);g.w=.6;g.line(m-.8,y-2.6,m-.8,y+2.6);g.line(m+.8,y-2.6,m+.8,y+2.6);g.w=w};
const parCap=[P('Q','Putere reactiva [kvar]',10),P('U','Tensiune nominala [V]',400),P('p','Bobina de dezacord [%]',0,'sel',[0,5.67,7,14]),P('td','Timp de descarcare [s]',10)];
function stampCap(S,c,Q,U,p){const B=Q*1000/(3*U*U),g=B*(p?.006:.0005);for(const[i,j]of [[0,1],[1,2],[2,0]]){S.ram(c,i,j,[g,B],null,0,'',1e-9);S.R[S.R.length-1].det=p/100}}
function updCap(S,c,dt,U){const s=S.s(c),u=S.u(c,0,1).ac,era=s.act;s.act=u>.5*U;s.I=S.imax(c);const B=num(c.par.Q,10)*1000/(3*U*U);s.Qr=B*(u*u+S.u(c,1,2).ac**2+S.u(c,2,0).ac**2);
  if(s.act&&!era){if((s.rez||0)>.1)S.ev('def',`${c.tag}: reconectata inainte de descarcare (inca ${fmt(s.rez*U,0)} V pe condensatoare)! Curent de soc mare: asteptati descarcarea.`);S.ev('is',`${c.tag} conectata: ${fmt(s.Qr/1000,1)} kvar capacitiv, ${fmt(s.I,1)} A`)}
  if(!s.act&&era)S.ev('is',`${c.tag} deconectata, condensatoarele se descarca prin rezistente`);
  s.rez=s.act?1:(s.rez||0)*Math.exp(-dt*5/Math.max(.5,num(c.par.td,10)));s.txt=s.act?fmt(s.Qr/1000,1)+' kvar':''}
def('BCAP3','Treapta de condensatoare trifazata (triunghi)','Compensare','C',[['L1',-10,-10],['L2',0,-10],['L3',10,-10]],[-13,-10,13,10],{par:parCap,val:c=>c.par.Q+' kvar'+(+c.par.p?' p='+c.par.p+'%':''),
  draw(g,c,s){const a=s?.st.act,f=a&&!g.mono?'#7dd3fc':null;g.line(-10,-10,-10,4);g.line(0,-10,0,-6);g.line(10,-10,10,4);placi(g,-10,0,-6,f);placi(g,0,10,-6,f);placi(g,-10,10,4,f);g.circle(-10,-6,.5,g.c);g.circle(10,-6,.5,g.c);
    if(+c.par.p)[-10,0,10].forEach(x=>g.rect(x-.9,-9.6,1.8,2.4,g.mono?null:'#334155'));if(s?.st.rez>.1&&!a){const q=g.c;if(!g.mono)g.c=ACTIV;g.text(fmt(s.st.rez*num(c.par.U,400),0)+' V',0,8.4,2.2,{b:1});g.c=q}else g.text(fmt(num(c.par.Q,10))+' kvar',0,8.4,2.2)},
  stamp(S,c){stampCap(S,c,num(c.par.Q,10),num(c.par.U,400),num(c.par.p,0))},upd(S,c,dt){updCap(S,c,dt,num(c.par.U,400))},
  info:(S,c)=>{const s=S.s(c),U=num(c.par.U,400);return`\nQ = ${fmt((s.Qr||0)/1000,2)} kvar (capacitiv), I = ${fmt(s.I||0,1)} A\nC pe faza (triunghi) = ${fmt(num(c.par.Q,10)*1000/(3*2*Math.PI*50*U*U)*1e6,1)} µF`+(!s.act&&s.rez>.01?`\nTensiune ramasa: ${fmt(s.rez*U,0)} V (se descarca)`:'')+'\nCurentul condensatorului este defazat cu 90° inaintea tensiunii: compenseaza curentul inductiv al motoarelor.'}});
def('KC3','Contacte contactor pentru condensatoare (cu rezistente de amortizare)','Compensare','KM',pini3(),[-15,-10,16,10],{contact:1,k:'p3',np:3,par:[P('Qn','Putere nominala [kvar la 400 V]',25)],val:c=>c.par.Qn+' kvar',
  draw(g,c,s){tri(g,s?s.act:0,'c');for(const x of P3){g.line(x,-7,x+3.4,-7);g.line(x+3.4,-7,x+3.4,-4.5);g.rect(x+2.6,-4.5,1.6,5);g.line(x+3.4,.5,x+3.4,7);g.line(x+3.4,7,x,7)}},
  stamp(S,c){stampPoli(S,c,3,S.actc(c))}});
def('RL3','Consumator trifazat inductiv (P, cos φ)','Compensare','E',[['L1',-10,-10],['L2',0,-10],['L3',10,-10]],[-13,-10,13,10],{par:[P('P','Putere activa [kW]',100),P('cos','cos φ',.75),P('U','Tensiune [V]',400)],val:c=>c.par.P+' kW, cos '+c.par.cos,
  draw(g,c,s){const a=s?.st.act;[-10,0,10].forEach(x=>g.line(x,-10,x,-5));g.rect(-12,-5,24,13,a&&!g.mono?'#ffe08a':null);g.rect(-9,-3,5,3);[0,1,2].forEach(i=>g.arc(3+2*i,-1.5,1,180,360));g.text('cos φ '+fmt(num(c.par.cos,.75)),0,4.4,2.3)},
  stamp(S,c){const U=num(c.par.U,400),cs=Math.min(1,Math.max(.1,num(c.par.cos,.75))),y=num(c.par.P,100)*1000/U/U,n=S.nodInt(c);for(let i=0;i<3;i++)S.ramn(c,i,n,[y,-y*tgf(cs)])},
  upd(S,c){const s=S.s(c),U=num(c.par.U,400);s.I=S.imax(c);s.act=s.I>.05*num(c.par.P,100)*1000/(S3*U)},
  info:(S,c)=>{const U=S.u(c,0,1).ac,y=num(c.par.P,100)*1000/num(c.par.U,400)**2,t=tgf(num(c.par.cos,.75));return`\nP = ${fmt(y*U*U/1000,1)} kW, Q = ${fmt(y*t*U*U/1000,1)} kvar inductiv\nCurentul este defazat in urma tensiunii (cos φ ${c.par.cos}).`}});
// baterie automata compacta: dulap cu regulator, contactoare si condensatoare intr-un singur aparat
const trepteBA=c=>trepteBaterie(num(c.par.Q,50),num(c.par.n,5),1);
def('BATA','Baterie automata de compensare (dulap complet)','Compensare','C',[['L1',-10,-10],['L2',0,-10],['L3',10,-10],['S1',25,-5,'r'],['S2',25,5,'r']],[-20,-10,25,12],
  {par:[P('Q','Putere totala [kvar]',50),P('n','Numar de trepte (1:2:2...)',5),P('rap','Raport TC (pe L1)','100/5','txt'),P('cos','cos φ dorit',.95),P('td','Intarziere conectare [s]',3),P('tb','Blocare reconectare [s]',10),P('U','Tensiune retea [V]',400)],
  click:'reset',val:c=>c.par.Q+' kvar, '+c.par.n+' trepte',
  draw(g,c,s){[-10,0,10].forEach(x=>g.line(x,-10,x,-6));g.line(25,-5,20,-5);g.line(25,5,20,5);const n=trepteBA(c).length;fataReg(g,s,-20,20,[...Array(n).keys()].map(i=>-17+34*(i+.5)/n));g.text(fmt(num(c.par.Q,50))+' kvar',0,9.6,2.2)},
  stamp(S,c){S.ram(c,3,4,[100,0]);const U=num(c.par.U,400),tr=trepteBA(c),q=(S.s(c).on||[]).reduce((a,o,i)=>a+(o?tr[i]||0:0),0);if(q)stampCap(S,c,q,U,0);else S.ram(c,0,1,[1e-6,0])},
  upd(S,c,dt){const q=S.ipin(c,3),k=raport(c.par.rap);regCos(S,c,dt,S.dv(S.nod(c,1),S.nod(c,2)),[q[0]*k,q[1]*k],trepteBA(c))},
  reset:resetReg,info:(S,c)=>infoReg(S,c,trepteBA(c))});
