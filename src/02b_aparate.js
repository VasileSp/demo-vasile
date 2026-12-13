// ---------- aparate de supraveghere, masura si automatizari ----------
// releele de supraveghere sunt "master": contactele NO/NC cu aceeasi eticheta urmeaza S.d(tag).on
const VERDE_='#c9f7d5',ROSU_='#ffd9d9',GALB_='#ffe08a';
const caseta=(g,s,x1,y1,x2,y2)=>{g.rect(x1,y1,x2-x1,y2-y1,s?(s.st.on?VERDE_:s.st.rau?ROSU_:null):null)};
const starea=(g,s,x,y,h=2.2)=>{if(s?.st.txt){const q=g.c;if(!g.mono)g.c=s.st.rau?ACTIV:'#14532d';g.text(s.st.txt,x,y,h,{b:1});g.c=q}};
// comutare cu intarziere; intoarce true cand starea s-a schimbat
function comuta(S,c,vrea,dt,ton,toff){const s=S.s(c),d=S.d(c.tag);if(!!vrea==!!d.on){s.tc=0;s.on=d.on;return false}s.tc=(s.tc||0)+dt;if(s.tc<(vrea?ton:toff)-1e-6)return false;s.tc=0;d.on=d.q=s.on=!!vrea;return true}
// ---- relee trifazate: succesiune, lipsa faza, asimetrie, tensiune ----
function releu3F(id,n,sim,par,o){def(id,n,'Supraveghere','KF',[['L1',-10,-10],['L2',0,-10],['L3',10,-10]],[-14,-10,14,10],{par:[P('U','Tensiune de linie [V]',400),...par,P('t','Intarziere la declansare [s]',.2)],master:'bobina',val:c=>c.par.U+' V',
  draw(g,c,s){P3.forEach(x=>g.line(x,-10,x,-5));caseta(g,s,-14,-5,14,5);g.text(sim,0,-1.8,3,{b:1});if(s)starea(g,s,0,2.4);else g.text('3~',0,2.4,2.4);g.circle(11.5,2.8,1,s?(s.st.on?'#17a34a':'#ef2b2d'):null)},
  stamp(S,c){for(const[a,b]of [[0,1],[1,2],[2,0]])S.ram(c,a,b,[1e-5,0])},
  upd(S,c,dt){const s=S.s(c),p=c.par,U=num(p.U,400),V=[[0,1],[1,2],[2,0]].map(([a,b])=>S.dv(S.nod(c,a),S.nod(c,b))),m=V.map(v=>Math.hypot(...v)),mx=Math.max(...m),mn=Math.min(...m),med=(m[0]+m[1]+m[2])/3;
    const vd=mod3(V[0],cmul(A1,V[1]),cmul(A2,V[2])),vi=mod3(V[0],cmul(A2,V[1]),cmul(A1,V[2]));let r='';
    if(mx<.2*U)r='fara tensiune';else if(mn<.7*mx)r='lipsa faza';else if(vi>vd)r='succesiune inversa';
    else if(o.asim&&vi/vd*100>num(p.asim,10))r='asimetrie '+fmt(vi/vd*100,0)+' %';else if(o.niv&&med<U*num(p.min,85)/100)r='tensiune minima';else if(o.niv&&med>U*num(p.max,110)/100)r='tensiune maxima';
    s.rau=!!r;s.txt=r||'L1-L2-L3 OK';if(r!=s.r0&&r&&r!='fara tensiune')S.ev('def',`${c.tag}: ${r}`);s.r0=r;comuta(S,c,!r,dt,.1,num(p.t,.2))},
  info:(S,c)=>'\nReleul sta anclansat cat timp reteaua este corecta.'})}
const pAs=P('asim','Asimetrie maxima [%]',10),pMin=P('min','Prag minim [%]',85),pMax=P('max','Prag maxim [%]',110);
releu3F('RSF','Detector succesiune si lipsa faza','L1>L2>L3',[],{});
releu3F('RAS','Releu de asimetrie si lipsa faza','U1 U2 U3',[pAs],{asim:1});
releu3F('RTU3','Releu de tensiune trifazat (min / max)','U< U>',[pAs,pMin,pMax],{asim:1,niv:1});
const a12=[['A1',0,-10],['A2',0,10]],fire12=g=>{g.line(0,-10,0,-5);g.line(0,10,0,5)};
def('RTU1','Releu de tensiune monofazat (min / max)','Supraveghere','KF',a12,[-9,-10,9,10],{par:[P('U','Tensiune nominala [V]',230),pMin,pMax,P('t','Intarziere la declansare [s]',.5)],master:'bobina',val:c=>c.par.U+' V',
  draw(g,c,s){fire12(g);caseta(g,s,-9,-5,9,5);g.text('U< U>',0,-1.8,2.8,{b:1});starea(g,s,0,2.4)},stamp(S,c){S.ram(c,0,1,[1e-5,0])},
  upd(S,c,dt){const s=S.s(c),p=c.par,v=S.u(c,0,1).t,k=v/num(p.U,230)*100,r=k<num(p.min,85)?'U min':k>num(p.max,110)?'U max':'';if(r!=s.r0&&r&&k>10)S.ev('def',`${c.tag}: ${r=='U min'?'tensiune minima':'tensiune maxima'} (${fmt(v,0)} V)`);s.r0=r;s.rau=!!r;s.txt=fmt(v,0)+' V';comuta(S,c,!r,dt,.1,num(p.t,.5))}});
// ---- relee de curent: conductorul trece prin aparat ----
function releuI(id,n,np,sim,par,vrea){const xs=np==1?[0]:P3,a=xs[0]-5,b=xs[np-1]+5;def(id,n,'Supraveghere','KF',xs.map((x,i)=>[String(2*i+1),x,-10]).concat(xs.map((x,i)=>[String(2*i+2),x,10])),[a,-10,b,10],{np,par:[...par,P('t','Intarziere [s]',.5)],master:'bobina',val:c=>c.par.Ip+' A',
  draw(g,c,s){xs.forEach(x=>{g.line(x,-10,x,-5);g.line(x,10,x,5)});caseta(g,s,a,-5,b,5);g.text(sim,0,-1.8,3,{b:1});starea(g,s,0,2.4)},
  stamp(S,c){stampPoli(S,c,np,true)},upd(S,c,dt){const s=S.s(c),I=S.imax(c),on=S.d(c.tag).on;s.txt=fmt(I,1)+' A';const t=num(c.par.t,.5);if(comuta(S,c,vrea(I,num(c.par.Ip,10),on,c),dt,t,.1))S.ev('rl',`${c.tag}: ${s.on?'prag atins':'revenit'}, I = ${fmt(I)} A`)}})}
const pI=v=>P('Ip','Prag de curent [A]',v);const pesteI=(I,p,on)=>I>(on?.9*p:p);
releuI('RC1','Detector de curent (I > prag)',1,'I>',[pI(5)],pesteI);
releuI('RC3','Detector de curent trifazat (I > prag)',3,'3 x I>',[pI(5)],pesteI);
releuI('RCS','Releu de subcurent (mers in gol)',3,'I<',[pI(3)],(I,p,on)=>I>.02&&I<(on?1.1*p:p));
def('RDT','Releu diferential cu tor (scurgere la pamant)','Supraveghere','KF',X4.map((x,i)=>[i<3?String(2*i+1):'N',x,-10]).concat(X4.map((x,i)=>[i<3?String(2*i+2):'N',x,10])),[-20,-10,20,10],{np:4,par:[P('Id','Prag I diferential [mA]',300),P('t','Intarziere [s]',.2)],master:'bobina',click:'reset',val:c=>c.par.Id+' mA',
  draw(g,c,s){X4.forEach(x=>g.line(x,-10,x,10));g.rect(-19,-3.5,38,2,s?.st.on?ROSU_:null);g.text('IΔ>',-10,2,2.6,{b:1});if(s?.st.txt)starea(g,s,10,2)},
  stamp(S,c){stampPoli(S,c,4,true)},upd(S,c,dt){let a=0,b=0;for(let i=0;i<4;i++){const q=S.ipin(c,i);a+=q[0];b+=q[1]}const s=S.s(c),I=Math.hypot(a,b)*1000,d=S.d(c.tag);s.txt=fmt(I,0)+' mA';s.rau=d.on;if(!d.on&&comuta(S,c,I>num(c.par.Id,300),dt,num(c.par.t,.2),0))S.ev('def',`${c.tag}: scurgere la pamant ${fmt(I,0)} mA (clic pe releu = rearmare)`)},
  reset(S,c){const d=S.d(c.tag);d.on=d.q=S.s(c).on=false;S.s(c).tc=0}});
def('RPTC','Releu cu termistori PTC (temperatura motor)','Supraveghere','KF',a12,[-9,-10,9,10],{par:[parBob[0]],master:'bobina',click:'reset',val:c=>c.par.U+' V',
  draw(g,c,s){fire12(g);caseta(g,s,-9,-5,9,5);g.text('PTC',0,-1.8,3,{b:1});starea(g,s,0,2.4)},stamp(S,c){S.ram(c,0,1,[1e-4,0])},
  upd(S,c,dt){const s=S.s(c);s.ali=S.u(c,0,1).t>.8*num(c.par.U,230);s.rau=!!s.cald;s.txt=s.cald?'CALD':'RECE';comuta(S,c,s.ali&&!s.cald,dt,.05,.05)},
  reset(S,c){const s=S.s(c);s.cald=!s.cald;S.ev(s.cald?'def':'cm',`${c.tag}: motor ${s.cald?'supraincalzit':'racit'}`)},info:()=>'\nClic = motor cald / rece. Anclansat cat timp motorul este rece.'});
def('SIGUR','Releu de siguranta (oprire de urgenta)','Supraveghere','KS',[['A1',-10,-10],['S11',0,-10],['S12',10,-10],['A2',-10,10],['S33',0,10],['S34',10,10]],[-14,-10,14,10],{par:[P('U','Tensiune alimentare [V]',230,'sel',[24,110,230])],master:'bobina',val:c=>c.par.U+' V',
  draw(g,c,s){P3.forEach(x=>{g.line(x,-10,x,-5);g.line(x,10,x,5)});caseta(g,s,-14,-5,14,5);g.text('SIGURANTA',0,-1.8,2.6,{b:1});if(s)starea(g,s,0,2);else g.text('S12 urgenta / S34 rearmare',0,2,1.6)},
  stamp(S,c){const u=num(c.par.U,230);S.ram(c,0,3,[3/u/u,0]);if(S.s(c).ali){S.ram(c,1,2,[.01,0],null,24,'buc1');S.ram(c,4,5,[.01,0],null,24,'buc2')}},
  upd(S,c,dt){const s=S.s(c),d=S.d(c.tag),b=s.ali&&S.ir(c,'buc1')>.1,r=s.ali&&S.ir(c,'buc2')>.1;s.ali=S.u(c,0,3).t>.8*num(c.par.U,230);if(!s.ali||!b)d.on=false;else if(r&&!s.r0)d.on=true;s.r0=r;d.q=s.on=d.on;s.rau=!d.on;s.txt=!s.ali?'nealimentat':!b?'bucla deschisa':d.on?'ARMAT':'asteapta rearmare'},
  info:()=>'\nCiupercile NC in serie intre S11 si S12, butonul de rearmare (NO) intre S33 si S34.'});
// ---- Masura ----
const aparatM=(id,n,lit,y,txt,par)=>def(id,n,'Masura','P',[['1',0,-10],['2',0,10]],[-5,-10,5,10],{par,draw(g,c,s){g.line(0,-10,0,-5);g.line(0,10,0,5);g.circle(0,0,5,s?.st.act?'#e0f2fe':null);if(s){g.text(s.st.v||'0',0,-1,2.6,{b:1});g.text(lit,0,2.4,2)}else g.text(lit,0,0,4.6,{b:1})},
  stamp(S,c){S.ram(c,0,1,[y,0],null,0,y>1?'pol':'')},upd(S,c){const s=S.s(c),v=txt(S,c);s.v=fmt(v,v<10?2:1);s.act=v>.01}});
aparatM('AMP','Ampermetru','A',1000,(S,c)=>S.imax(c)*raport(c.par.rap),[P('rap','Raport TC (ex. 100/5; 1 = direct)','1','txt')]);
aparatM('VOLT','Voltmetru','V',1e-6,(S,c)=>S.u(c,0,1).t,[]);
function raport(t){const p=String(t??1).split('/').map(x=>num(x,NaN));const r=p.length>1?p[0]/p[1]:p[0];return isFinite(r)&&r>0?r:1}
const parWh=[P('ini','Index initial [kWh]',0),P('tarif','Tarif [lei/kWh]',1.3),P('acc','Accelerare contorizare (x)',1)];
function masoara(S,c,dt,V,I,k){const s=S.s(c);let p=0,q=0;V.forEach((v,i)=>{p+=v[0]*I[i][0]+v[1]*I[i][1];q+=v[1]*I[i][0]-v[0]*I[i][1]});p*=k;q*=k;if(Math.abs(p)<.5)p=0;s.P=p;s.Q=q;const a=Math.hypot(p,q);s.cos=a>1?p/a:0;s.act=Math.abs(p)>0;const e=p*dt*num(c.par.acc,1)/3.6e6;if(e>0)s.e=(s.e||0)+e;else s.ex=(s.ex||0)-e;s.qe=(s.qe||0)+Math.max(0,q*dt*num(c.par.acc,1)/3.6e6);s.U=Math.hypot(...V[0]);s.I=Math.max(...I.map(x=>Math.hypot(x[0],x[1])))*k;s.txt=fmt(p/1000)+' kW';
  if(p<-5&&!s.av){s.av=1;S.ev('def',`${c.tag}: putere negativa, sensul curentului este inversat (intrare-iesire sau TC)`)}}
const infoWh=(S,c)=>{const s=S.s(c);return`\nP = ${fmt((s.P||0)/1000,3)} kW, Q = ${fmt((s.Q||0)/1000,3)} kvar, cos = ${fmt(s.cos||0)}\nActiv consumat ${fmt(s.e||0,4)} kWh, reactiv ${fmt(s.qe||0,4)} kvarh`+(s.ex>1e-6?`\nActiv debitat ${fmt(s.ex,4)} kWh`:'')+`\nCost ${fmt((s.e||0)*num(c.par.tarif,0),3)} lei`};
function fataWh(g,c,s,w,tip,x=0){g.rect(x-w,-7,2*w,14,s?'#f8fafc':null);if(!s){g.text('kWh',x,-1.6,4.4,{b:1});g.text(tip,x,3.6,2.4);return}const t=s.st,q=g.c;g.rect(x-w+2,-5.6,2*w-4,4.8,'#1f2937');g.c='#a7f3d0';g.text((num(c.par.ini,0)+(t.e||0)).toFixed(4),x,-3.2,w<14?2.8:3.4,{b:1});g.c=q;g.text(fmt((t.P||0)/1000)+' kW',x,1.4,2.6,{b:1});g.text('cos '+fmt(t.cos||0),x,4.8,2.2);if(t.act&&Math.floor((t.e||0)*4000)%2==0)g.circle(x+w-2,4.8,.8,'#ef2b2d')}
const vN=(S,c,i,n)=>S.dv(S.nod(c,i),S.nod(c,n));
def('WH1','Contor de energie monofazat','Masura','P',[['1',-5,-10],['N',5,-10],['2',-5,10],['N',5,10]],[-12,-10,12,10],{np:2,par:parWh,
  draw(g,c,s){for(const x of [-5,5]){g.line(x,-10,x,-7);g.line(x,10,x,7)}fataWh(g,c,s,12,'1~')},stamp(S,c){stampPoli(S,c,2,true);S.ram(c,0,1,[1e-5,0])},upd(S,c,dt){masoara(S,c,dt,[vN(S,c,0,1)],[S.ipin(c,0)],1)},info:infoWh});
const pin4=()=>X4.map((x,i)=>[i<3?String(2*i+1):'N',x,-10]).concat(X4.map((x,i)=>[i<3?String(2*i+2):'N',x,10]));
const contor4=(id,n,par,fata,info)=>def(id,n,'Masura','P',pin4(),[-20,-10,20,10],{np:4,par,draw(g,c,s){X4.forEach(x=>{g.line(x,-10,x,-7);g.line(x,10,x,7)});fata(g,c,s)},stamp(S,c){stampPoli(S,c,4,true);for(let i=0;i<3;i++)S.ram(c,i,3,[1e-5,0])},
  upd(S,c,dt){masoara(S,c,dt,[0,1,2].map(i=>vN(S,c,i,3)),[0,1,2].map(i=>S.ipin(c,i)),1)},info});
contor4('WH3','Contor de energie trifazat (direct)',parWh,(g,c,s)=>fataWh(g,c,s,20,'3~ + N'),infoWh);
contor4('ANR','Analizor de retea (U, I, P, cos)',[],(g,c,s)=>{g.rect(-20,-7,40,14,s?'#0f172a':null);if(!s){g.text('U I P cos',0,-1,3.6,{b:1});g.text('3~ + N',0,3.8,2.4);return}const t=s.st,q=g.c;g.c='#7dd3fc';[['U '+fmt((t.U||0)*Math.sqrt(3),0)+' V',-10,-3],['I '+fmt(t.I||0,1)+' A',10,-3],['P '+fmt((t.P||0)/1000)+' kW',-10,3],['cos '+fmt(t.cos||0),10,3]].forEach(([a,x,y])=>g.text(a,x,y,2.8,{b:1}));g.c=q},infoWh);
// contor semidirect: curentii vin de la transformatoarele de curent (bornele 1-3, 4-6, 7-9), tensiunile direct (2, 5, 8, 11)
def('WHT','Contor trifazat semidirect (cu TC)','Masura','P',['1','2','3','4','5','6','7','8','9','11'].map((n,i)=>[n,-20+5*i,-10]),[-24,-10,29,10],{par:[P('rap','Raport TC','100/5','txt'),...parWh],val:c=>'TC '+c.par.rap,
  draw(g,c,s){for(let i=0;i<10;i++)g.line(-20+5*i,-10,-20+5*i,-7);fataWh(g,c,s,26.5,'3~ semidirect',2.5)},stamp(S,c){for(const i of [0,3,6]){S.ram(c,i,i+2,[100,0]);S.ram(c,i+1,9,[1e-5,0])}},
  upd(S,c,dt){masoara(S,c,dt,[1,4,7].map(i=>vN(S,c,i,9)),[0,3,6].map(i=>S.ipin(c,i)),raport(c.par.rap))},info:infoWh});
def('TC','Transformator de curent','Masura','TC',[['P1',0,-10],['P2',0,10],['S1',10,-5,'r'],['S2',10,5,'r']],[-5,-10,10,10],{pol:[[0,1]],par:[P('I1','Curent primar [A]',100),P('I2','Curent secundar [A]',5)],val:c=>c.par.I1+'/'+c.par.I2+' A',
  draw(g,c,s){g.line(0,-10,0,10);g.circle(0,0,4);g.poly([[10,-5],[5,-5],[2.8,-2.8]]);g.poly([[10,5],[5,5],[2.8,2.8]]);g.circle(-2,-6.5,.6,g.c)},
  // secundarul = sursa de curent (Norton); in gol tensiunea creste periculos, ca in realitate
  stamp(S,c){const J=S.s(c).J||[0,0];S.ram(c,0,1,[1000,0],null,0,'pol');S.ram(c,2,3,[.01,0],[J[0]/.01,J[1]/.01],0,'tc')},
  upd(S,c){const s=S.s(c),q=S.ipin(c,0),k=num(c.par.I2,5)/Math.max(1,num(c.par.I1,100));s.J=[q[0]*k,q[1]*k];if(S.u(c,2,3).ac>40&&!s.av){s.av=1;S.ev('def',`${c.tag}: secundar deschis sub sarcina! Apare tensiune periculoasa; scurtcircuitati S1-S2.`)}},
  info:(S,c)=>{const q=S.ipin(c,0),I=Math.hypot(q[0],q[1]);return`\nPrimar ${fmt(I)} A, secundar ${fmt(I*num(c.par.I2,5)/num(c.par.I1,100),3)} A`}});
// ---- Automatizari ----
function autom(id,n,pre,par,ic,log,x){def(id,n,'Automatizari',pre,a12,[-9,-10,9,10],Object.assign({par:[parBob[0],...par],master:'bobina',val:c=>c.par.U+' V',
  draw(g,c,s){fire12(g);caseta(g,s,-9,-5,9,5);ic(g,c,s)},stamp(S,c){const u=num(c.par.U,230);S.ram(c,0,1,[3/u/u,0])},
  upd(S,c,dt){const s=S.s(c);s.ali=S.u(c,0,1).t>.8*num(c.par.U,230);log(S,c,s,S.d(c.tag),dt)}},x||{}))}
autom('RNIV','Releu de nivel cu electrozi (umplere)','KN',[],(g,c,s)=>{const z=s?s.st.niv||0:1;g.rect(-7.5,-3.5,6,7);g.rect(-7.5,3.5-[.6,3.2,6.4][z],6,[.6,3.2,6.4][z],g.mono?null:'#93c5fd');g.line(-5.6,-3.5,-5.6,0);g.line(-3.6,-3.5,-3.6,2.6);g.text(s?['GOL','MEDIU','PLIN'][z]:'NIVEL',3.4,0,2.3,{b:1})},
  (S,c,s,d,dt)=>{const z=s.niv||0;if(z==0)s.ump=true;if(z==2)s.ump=false;comuta(S,c,s.ali&&s.ump,dt,.1,.1)},{click:'reset',reset(S,c){const s=S.s(c);s.niv=((s.niv||0)+1)%4;if(s.niv==3){s.niv=1;s.cob=1}else if(s.cob&&s.niv==2){s.niv=0;s.cob=0}S.ev('cm',`${c.tag}: nivel ${['sub minim','mediu','maxim'][s.niv]}`)},info:()=>'\nClic = schimba nivelul. Anclansat cat timp trebuie umplut (de la minim pana la maxim).'});
autom('CREP','Releu crepuscular','KL',[P('t','Intarziere [s]',1)],(g,c,s)=>{const z=s&&!s.st.noapte;g.circle(-4,0,2,z?'#fde047':null);for(let i=0;i<8;i++){const a=i*Math.PI/4;g.line(-4+2.6*Math.cos(a),2.6*Math.sin(a),-4+3.6*Math.cos(a),3.6*Math.sin(a))}g.text(s?(z?'ZI':'NOAPTE'):'LUX',4,0,1.9,{b:1})},
  (S,c,s,d,dt)=>comuta(S,c,s.ali&&s.noapte,dt,num(c.par.t,1),s.ali?num(c.par.t,1):0),{click:'reset',reset(S,c){const s=S.s(c);s.noapte=!s.noapte;S.ev('cm',`${c.tag}: ${s.noapte?'noapte':'zi'}`)},info:()=>'\nClic = zi / noapte.'});
autom('PROG','Programator orar (ceas)','KC',[P('h1','Ora pornire',7),P('h2','Ora oprire',19),P('h0','Ora la inceputul simularii',6),P('sph','Secunde simulate pentru o ora',1)],(g,c,s)=>{g.circle(-4.6,0,3.4);const h=s?s.st.h??0:10,a=(h/12*360-90)*Math.PI/180;g.line(-4.6,0,-4.6+2.4*Math.cos(a),2.4*Math.sin(a));g.text(s?String(Math.floor(h)).padStart(2,'0')+':'+String(Math.floor(h%1*60)).padStart(2,'0'):c.par.h1+'-'+c.par.h2,4,0,2.3,{b:1})},
  (S,c,s,d,dt)=>{s.h=((s.h??num(c.par.h0,6))+dt/Math.max(.01,num(c.par.sph,1)))%24;const a=num(c.par.h1,7),b=num(c.par.h2,19);comuta(S,c,s.ali&&(a<=b?s.h>=a&&s.h<b:s.h>=a||s.h<b),dt,0,0)});
bob('TIMP','Releu de timp, impuls la actionare','KT',parT,(g,c,s)=>{g.poly([[-5,2],[-5,-2],[-2.4,-2],[-2.4,2]]);aratT(g,c,s)},(S,c,s,d,dt,era)=>{if(s.ali&&!era)s.rest=num(c.par.t,5);else s.rest=s.ali?Math.max(0,(s.rest||0)-dt):0;d.on=d.q=s.rest>1e-6});
bob('SCARA','Automat de scara','KT',[P('t','Timp [s]',10)],(g,c,s)=>{g.poly([[-5.4,2.6],[-5.4,.8],[-3.8,.8],[-3.8,-1],[-2.2,-1],[-2.2,-2.6],[-.6,-2.6]]);aratT(g,c,s)},(S,c,s,d,dt,era)=>{if(s.ali)s.rest=num(c.par.t,10);else s.rest=Math.max(0,(s.rest||0)-dt);d.on=d.q=s.rest>1e-6});
def('BIST','Releu bistabil (set / reset)','Bobine','KB',[['S',-5,-10],['R',5,-10],['A2',0,10]],[-9,-10,9,10],{par:parBob,master:'bobina',
  draw(g,c,s){g.line(-5,-10,-5,-4);g.line(5,-10,5,-4);g.line(0,10,0,4);caseta(g,s,-9,-4,9,4);g.line(0,-4,0,4);g.text('S',-4.5,0,3.4,{b:1});g.text('R',4.5,0,3.4,{b:1})},
  stamp(S,c){const u=num(c.par.U,230),y=num(c.par.S,7)/u/u;S.ram(c,0,2,[y,0]);S.ram(c,1,2,[y,0])},upd(S,c){const s=S.s(c),d=S.d(c.tag),U=.8*num(c.par.U,230);if(S.u(c,1,2).t>U)d.on=false;else if(S.u(c,0,2).t>U)d.on=true;d.q=s.on=d.on}});
// ---- Protectii si sarcini in plus ----
const ddr2=(id,n,par,txt,extra)=>def(id,n,'Protectii','Q',[['1',-5,-10],['N',5,-10],['2',-5,10],['N',5,10]],[-17,-10,9,10],{par,master:'aut',click:'tog',np:2,val:c=>(c.par.curba||'')+c.par.In+' A / '+c.par.Id+' mA',
  draw(g,c,s){const a=s?s.act:0;[-5,5].forEach(x=>pol(g,x,'no',a,txt));punct(g,-11,0,5+mij('no',a),0);g.rect(-17,-2.5,6,5);g.text('IΔ',-14,0,2.2);semnDecl(g,s,a,-14,-6)},ini:iniAut,stamp(S,c){stampPoli(S,c,2,S.d(c.tag).on)},
  upd(S,c,dt){const d=S.d(c.tag);if(d.on){const a=S.ipin(c,0),b=S.ipin(c,1),I=Math.hypot(a[0]+b[0],a[1]+b[1])*1000;if(I>num(c.par.Id,30)*.75){d.on=false;S.s(c).decl=1;S.ev('def',`${c.tag}: protectia diferentiala a declansat (${fmt(I,0)} mA)`);return}}extra&&extra(S,c,dt)}});
const pId=P('Id','I diferential [mA]',30);
ddr2('RCD2','Diferential 2P (DDR)',[P('In','Curent nominal [A]',25),pId,parIni],'d');
ddr2('RCBO','Automat cu diferential 1P+N (RCBO)',[...parAut.slice(0,2),pId,parIni],'x',(S,c,dt)=>updProt(S,c,dt,{tau:150,mag:magn[c.par.curba]||10,verb:'a declansat'}));
def('SPD','Descarcator de supratensiuni 3P+N','Protectii','FV',[...['L1','L2','L3','N'].map((n,i)=>[n,X4[i],-10]),['PE',0,10]],[-18,-10,18,10],{par:[P('clasa','Tip','T2','sel',['T1','T1+T2','T2','T3']),P('Uc','Uc [V]',275)],val:c=>c.par.clasa+' '+c.par.Uc+' V',
  draw(g){X4.forEach(x=>{g.line(x,-10,x,-5);g.rect(x-2,-5,4,8);g.poly([[x,-5],[x,-1]]);g.poly([[x-1,-1.6],[x,.2],[x+1,-1.6]],true,g.c);g.line(x,3,x,6)});g.line(-15,6,15,6);g.line(0,6,0,10)},stamp(){}});
doi('BEC','Corp de iluminat','Sarcini','E',[P('U','Tensiune [V]',230),P('P','Putere [W]',60)],[-5,-10,5,10],(g,c,s)=>{const a=s?.st.act;g.line(0,-10,0,-5);g.line(0,10,0,5);if(a){const w=g.w;g.w=0;g.circle(0,0,9,'#fde04755');g.w=w}g.circle(0,0,5,a?'#fde047':null);g.line(-3.5,-3.5,3.5,3.5);g.line(-3.5,3.5,3.5,-3.5)});
def('PRIZA','Priza monofazata cu PE (consumator)','Sarcini','XS',[['L',-5,-10],['N',5,-10],['PE',0,10]],[-8,-10,8,10],{par:[P('U','Tensiune [V]',230),P('P','Consumator conectat [W]',500)],val:c=>c.par.P+' W',
  draw(g,c,s){g.line(-5,-10,-5,-5);g.line(5,-10,5,-5);g.rect(-8,-5,16,10,s?.st.act?VERDE_:null);g.circle(0,0,4);g.circle(-1.8,0,.6,g.c);g.circle(1.8,0,.6,g.c);g.line(0,10,0,3);g.line(-1,3,1,3)},
  stamp(S,c){const u=num(c.par.U,230);S.ram(c,0,1,[num(c.par.P,500)/u/u,0])},upd(S,c){S.s(c).act=S.u(c,0,1).t>.5*num(c.par.U,230)}});
// ---- senzori si comenzi in plus ----
const litera=(t,w=5)=>(g,m)=>{punct(g,m,0,-10+w,0);g.rect(-10,-2.4,w,4.8);g.text(t,-10+w/2,0,t.length>1?1.9:3)};
Object.assign(ORG,{foto:(g,m)=>{punct(g,m,0,-5,0);g.rect(-10,-2.4,5,4.8);g.poly([[-9,0],[-6.4,0]]);g.poly([[-7.4,-1],[-6.2,0],[-7.4,1]],true,g.c)},debit:litera('Q'),fum:litera('FUM',6),miscare:litera('PIR',6),turatie:litera('n'),vibr:litera('VIB',6),
  pedala:(g,m)=>{punct(g,m,0,-7,0);g.line(-9.6,2.4,-5.6,-2);g.line(-9.6,2.4,-6,2.4)},cablu:(g,m)=>{punct(g,m,0,-8,0);g.line(-8,-2,-8,4.4);g.circle(-8,5,.8)},usa:(g,m)=>{punct(g,m,0,-6,0);g.rect(-8,-2.6,2,5.2);g.rect(-10,-2.6,1.4,5.2,g.c)}});
cmd('FOTO','Bariera fotoelectrica NO','no','foto','tog',pB);cmd('FOTONC','Bariera fotoelectrica NC','nc','foto','tog',pB);cmd('DEBIT','Detector de debit NO','no','debit','tog',pB);cmd('PIR','Detector de miscare NO','no','miscare','tog',pB);
cmd('FUM','Detector de fum NC','nc','fum','tog',pB);cmd('TURA','Detector de turatie NO','no','turatie','tog',pB);cmd('VIBR','Detector de vibratii NC','nc','vibr','tog',pB);cmd('USA','Contact magnetic de usa NO','no','usa','tog',pB);
cmd('PEDALA','Pedala de picior NO','no','pedala','mom');cmd('CABLU','Oprire de urgenta cu cablu NC','nc','cablu','tog');
