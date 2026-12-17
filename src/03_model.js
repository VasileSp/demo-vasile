// ---------- documentul ----------
const FORMATE={A3:['A3 orizontal',420,297],A4L:['A4 orizontal',297,210],A4P:['A4 vertical',210,297],A2:['A2 orizontal',594,420]};
const CAMPURI=[['firma','Firma'],['beneficiar','Beneficiar'],['proiect','Denumire proiect'],['nrdesen','Nr. desen'],['proiectat','Proiectat'],['desenat','Desenat'],['verificat','Verificat'],['aprobat','Aprobat'],['data','Data'],['faza','Faza'],['rev','Revizia'],['scara','Scara']];
const azi=()=>{const d=new Date();return String(d.getDate()).padStart(2,'0')+'.'+String(d.getMonth()+1).padStart(2,'0')+'.'+d.getFullYear()};
const foaieNoua=(n='Plansa 1',f='A3')=>({id:idNou(),nume:n,fmt:f,comps:[],fire:[]});
const docNou=()=>({v:1,ind:{firma:'SC LINEX WOLF srl',beneficiar:'',proiect:'Proiect nou',nrdesen:'SE-001',proiectat:'',desenat:'',verificat:'',aprobat:'',data:azi(),faza:'PT',rev:'0',scara:'-'},foi:[foaieNoua()],calc:[]});
const compNou=(tip,x,y,par={},x2={})=>{const c=Object.assign({id:idNou(),tip,x,y,r:0,m:0,tag:'',desc:'',par:{}},x2);DEF[tip].par.forEach(p=>c.par[p.k]=par[p.k]??p.d);return c};
const _g=new G();
const pinPos=(c,i)=>{const p=DEF[c.tip].pins[i];return _g.loc(c.x,c.y,c.r,c.m).p(p[1],p[2])};
const dirV={u:[0,-1],d:[0,1],l:[-1,0],r:[1,0]};
const pinDir=(c,i)=>{const p=DEF[c.tip].pins[i];const d=p[3]||(p[2]<0?'u':p[2]>0?'d':'');if(!d)return null;return _g.loc(0,0,c.r,c.m).p(...dirV[d]).map(v=>v||0)};
const cutie=c=>{const d=DEF[c.tip],b=d.bx?d.bx(c):d.box;_g.loc(c.x,c.y,c.r,c.m);const p=_g.p(b[0],b[1]),q=_g.p(b[2],b[3]);return[Math.min(p[0],q[0]),Math.min(p[1],q[1]),Math.max(p[0],q[0]),Math.max(p[1],q[1])]};
const peSeg=(x,y,a,b)=>a[0]==b[0]?x==a[0]&&y>=Math.min(a[1],b[1])&&y<=Math.max(a[1],b[1]):a[1]==b[1]?y==a[1]&&x>=Math.min(a[0],b[0])&&x<=Math.max(a[0],b[0]):Math.abs((b[0]-a[0])*(y-a[1])-(b[1]-a[1])*(x-a[0]))<1e-6&&x>=Math.min(a[0],b[0])&&x<=Math.max(a[0],b[0]);
const peFir=(x,y,f)=>{for(let i=1;i<f.p.length;i++)if(peSeg(x,y,f.p[i-1],f.p[i]))return i;return 0};
const capete=f=>[f.p[0],f.p[f.p.length-1]];
const poliPereche=c=>{const d=DEF[c.tip];if(d.pol)return d.pol;if(d.np)return[...Array(d.np).keys()].map(i=>[i,i+d.np]);if(c.tip=='CO')return[[0,1],[0,2]];if(c.tip=='SEL3')return[[0,2],[1,3]];return d.contact?[[0,1]]:[]};

// ---------- potentiale (retele electrice) pe TOATE paginile proiectului ----------
const CUL_STD={L1:'#8b4513',L2:'#1f2937',L3:'#7b8794',N:'#0288d1',PE:'#2e9e3f','+':'#d32f2f','-':'#283593',T:'#c2185b',T0:'#5d4037'};
const PALETA=['#e6194b','#f07800','#2a9d3a','#8e24aa','#00897b','#d81b9a','#9a6324','#4363d8','#7a9a01','#c79100','#00a0c8','#7b4fd0','#b23a48','#1b998b'];
function retele(doc){
  const par=[],nod=()=>par.push(par.length)-1,rad=i=>{while(par[i]!=i)i=par[i]=par[par[i]];return i},un=(a,b)=>{a=rad(a);b=rad(b);if(a!=b)par[Math.max(a,b)]=Math.min(a,b)};
  const pin=new Map(),fir=new Map(),pot={},grade=[];
  doc.foi.forEach((F,fi)=>{
    const pct=new Map(),grad=new Map();const add=(q,n)=>{const k=q[0]+','+q[1];if(pct.has(k))un(pct.get(k),n);else pct.set(k,n)};const gr=(q,v)=>{const k=q[0]+','+q[1];grad.set(k,(grad.get(k)||0)+v)};
    F.fire.forEach(f=>{const n=nod();fir.set(f.id,n);capete(f).forEach(q=>{add(q,n);gr(q,1)})});
    F.comps.forEach(c=>DEF[c.tip].pins.forEach((p,i)=>{const n=nod(),q=pinPos(c,i);pin.set(c.id+':'+i,n);add(q,n);gr(q,1);if(DEF[c.tip].eticheta){const k=String(c.par.nume).trim();if(k in pot)un(pot[k],n);else pot[k]=n}}));
    for(const[k,n]of pct){const[x,y]=k.split(',').map(Number);for(const f of F.fire){const s=peFir(x,y,f);if(s){un(n,fir.get(f.id));const c=capete(f);if(!c.some(q=>q[0]==x&&q[1]==y))grad.set(k,grad.get(k)+2)}}}
    grade[fi]=grad});
  const idx=new Map(),L=[];const net=i=>{const r=rad(i);if(!idx.has(r)){idx.set(r,L.length);L.push({i:L.length,surse:new Set(),pini:[],fire:[],anc:[1e9,1e9,1e9],cul:null})}return idx.get(r)};
  const N={pin:new Map(),fir:new Map(),L,grade,comp:new Map()};
  const anc=(n,a)=>{const b=L[n].anc;for(let i=0;i<3;i++)if(a[i]!=b[i]){if(a[i]<b[i])L[n].anc=a;return}};
  doc.foi.forEach((F,fi)=>{
    F.comps.forEach(c=>{const d=DEF[c.tip];N.comp.set(c.id,[c,fi]);d.pins.forEach((p,i)=>{const n=net(pin.get(c.id+':'+i));N.pin.set(c.id+':'+i,n);L[n].pini.push([c,i,fi]);anc(n,[fi,...pinPos(c,i)]);
      if(d.surse)L[n].surse.add(d.surse[i]);if(d.iesire&&d.iesire[i])L[n].surse.add(d.iesire[i]);if(d.eticheta)L[n].pot=c.par.nume})});
    F.fire.forEach(f=>{const n=net(fir.get(f.id));N.fir.set(f.id,n);L[n].fire.push([f,fi]);if(f.cul)L[n].cul=f.cul;f.p.forEach(q=>anc(n,[fi,...q]))})});
  let k=0,t=0;[...L].sort((a,b)=>a.anc[0]-b.anc[0]||a.anc[1]-b.anc[1]||a.anc[2]-b.anc[2]).forEach(n=>{const s=[...n.surse][0];
    n.nume=s?(n.pot&&!CUL_STD[n.pot]?n.pot:s=='T'?'T1':s=='T0'?'T0':s=='+'?'+24V':s=='-'?'0V':s):n.pot||(n.fire.length?String(++k):'');
    n.culS=n.cul||(s&&CUL_STD[s])||CUL_STD[n.pot]||(n.pini.some(p=>DEF[p[0].tip].pins[p[1]][0]=='PE')?CUL_STD.PE:PALETA[t++%PALETA.length]);n.pe=s=='PE'||n.culS==CUL_STD.PE&&!n.cul});
  // culoare dupa functie: se propaga de la surse prin contacte si protectii
  const viz=new Map();let q=[];L.forEach(n=>{const s=[...n.surse][0];if(s){viz.set(n.i,n.cul||CUL_STD[s]);q.push(n.i)}});
  const leg={};for(const[c]of N.comp.values())for(const[a,b]of poliPereche(c)){const x=N.pin.get(c.id+':'+a),y=N.pin.get(c.id+':'+b);(leg[x]??=[]).push(y);(leg[y]??=[]).push(x)}
  while(q.length){const u=[];for(const a of q)for(const b of leg[a]||[])if(!viz.has(b)){viz.set(b,L[b].cul||viz.get(a));u.push(b)}q=u}
  L.forEach(n=>n.culF=viz.get(n.i)||n.cul||'#6b7280');
  return N}

// ---------- aparate: legatura dintre elementul de comanda si contactele lui, pe toate paginile ----------
function aparate(doc){const T={};doc.foi.forEach((F,fi)=>F.comps.forEach(c=>{const d=DEF[c.tip];if(d.faraTag||!c.tag)return;const t=T[c.tag]??={tag:c.tag,master:[],contacte:[],alte:[]};
  if(d.master)t.master.push([c,fi]);if(d.contact&&d.master!='cmd')t.contacte.push([c,fi]);if(!d.master&&!d.contact)t.alte.push([c,fi])}));return T}
function borne(doc,T=aparate(doc)){const B=new Map();
  doc.foi.forEach(F=>F.comps.forEach(c=>B.set(c.id,DEF[c.tip].pins.map(p=>p[0]))));
  for(const t in T){const g=[...T[t].contacte,...T[t].master.filter(m=>DEF[m[0].tip].contact)].sort((a,b)=>a[1]-b[1]||a[0].x-b[0].x||a[0].y-b[0].y);let i=0;
    for(const[c]of g){const d=DEF[c.tip];if(d.fix)B.set(c.id,d.fix);else if(d.np||!['no','nc','co'].includes(d.k))continue;else{i++;
      B.set(c.id,d.k=='co'?[i+'1',i+'2',i+'4']:d.k=='no'?(d.timp?[i+'7',i+'8']:[i+'3',i+'4']):(d.timp?[i+'5',i+'6']:[i+'1',i+'2']))}}}
  doc.foi.forEach(F=>F.comps.forEach(c=>{if(c.brn)String(c.brn).split(/[ ,;]+/).forEach((b,i)=>{const L=[...B.get(c.id)];if(b&&i<L.length){L[i]=b;B.set(c.id,L)}})}));return B}
const MARG=[20,10,10,10];
function pozitie(doc,c,fi){const[,W,H]=FORMATE[doc.foi[fi].fmt];const k=Math.min(9,Math.max(0,Math.floor((c.x-20)/((W-30)/10)))),r=Math.min(5,Math.max(0,Math.floor((c.y-10)/((H-20)/6))));return(fi+1)+'.'+(k+1)+'ABCDEF'[r]}
// urmatoarea eticheta libera
function tagNou(doc,tip){const d=DEF[tip];if(d.faraTag)return'';const T=aparate(doc);
  if(tip=='KP3'||tip=='KP1'){for(const t in T)if(T[t].master.some(m=>m[0].tip=='BOB')&&!T[t].contacte.some(m=>DEF[m[0].tip].np))return t}
  else if(tip=='BOB'){for(const t in T)if(!T[t].master.length&&T[t].contacte.some(m=>DEF[m[0].tip].np))return t}
  else if(d.contact&&!d.master){const tp=d.timp?['TON','TOFF','TIMP','SCARA']:d.org=='termic'?['RT']:Object.keys(DEF).filter(k=>DEF[k].master=='bobina');
    if(doc._ultim&&T[doc._ultim]?.master.some(m=>tp.includes(m[0].tip)))return doc._ultim;
    let u='';for(const t in T)if(T[t].master.some(m=>tp.includes(m[0].tip)))u=t;return u||d.pre+'1'}
  let n=1;if(d.clema){while(T['X1:'+n])n++;return'X1:'+n}
  while(T[d.pre+n])n++;return d.pre+n}
const valoare=c=>{const p=c.par;switch(c.tip){case'MCB1':case'MCB2':case'MCB3':case'MCB4':return p.curba+p.In+' A';case'SIG1':case'SIG3':return p.tip+' '+p.In+' A';case'DISJ':case'RT':return(p.gama?p.gama+' A':p.In+' A');case'SEP3':case'KP3':case'KP1':return p.In+' A';case'RCD':return p.In+' A / '+p.Id+' mA';
  case'M3':case'M6':case'MRB':return p.P+' kW';case'MD':return p.P1+' / '+p.P+' kW';case'M1':case'MCC':case'REZ':case'REZ3':return p.P+' W';case'PSU':return p.U1+'/'+p.U+' V '+p.I+' A';case'TRAFO':return p.U1+'/'+p.U+' V '+p.S+' VA';case'BAT':return p.U+' V';case'RZ':return p.R+' Ω';case'CND':return p.C+' µF';case'LAMPA':case'HUPA':case'EV':case'FRANA':case'BOB':case'BOBR':case'TON':case'TOFF':case'CLIP':case'IMP':return p.U+' V'}return DEF[c.tip].val?.(c)||(p.U?p.U+' V':'')};

// ---------- desenarea unei planse (aceeasi pentru ecran, PDF, DXF) ----------
const indPoz=(W,H)=>[W-190,H-46];
// celulele indicatorului: [cheie, x, y, latime, inaltime, eticheta, marime text]
const INDIC=[['proiectat',22,0,38,7,'Proiectat',2.4],['desenat',22,7,38,7,'Desenat',2.4],['verificat',22,14,38,7,'Verificat',2.4],['aprobat',22,21,38,7,'Aprobat',2.4],['data',22,28,38,8,'Data',2.4],
  ['firma',60,0,80,10,'',4],['beneficiar',60,10,80,8,'Beneficiar',2.6],['proiect',60,18,80,9,'Proiect',3],['titlu',60,27,80,9,'Plansa',3],
  ['nrdesen',140,0,40,10,'Nr. desen',3.4],['faza',140,10,20,8,'Faza',2.6],['rev',160,10,20,8,'Rev.',2.6],['scara',140,18,20,9,'Scara',2.6],['fmt',160,18,20,9,'Format',2.6],['pag',140,27,40,9,'Plansa nr.',3]];
function valInd(doc,fi,k){const F=doc.foi[fi];return k=='titlu'?F.nume:k=='fmt'?F.fmt.slice(0,2):k=='pag'?(fi+1)+' / '+(doc._tot||doc.foi.length):doc.ind[k]||''}
const incape=(s,h,w,b)=>{const l=latText(s,h,b);return l>w?h*w/l:h};
function deseneazaCadru(g,doc,fi,W,H,fara){g.loc(0,0);g.st('#000',.25);g.rect(5,5,W-10,H-10);g.w=.7;g.rect(20,10,W-30,H-20);g.w=.25;
  const cw=(W-30)/10,rh=(H-20)/6;for(let i=0;i<10;i++){const x=20+i*cw;if(i){g.line(x,5,x,10);g.line(x,H-10,x,H-5)}g.text(i+1,x+cw/2,7.5,2.4);g.text(i+1,x+cw/2,H-7.5,2.4)}
  for(let i=0;i<6;i++){const y=10+i*rh;if(i){g.line(W-10,y,W-5,y);g.line(15,y,20,y)}g.text('ABCDEF'[i],17.5,y+rh/2,2.4);g.text('ABCDEF'[i],W-7.5,y+rh/2,2.4)}
  const[x0,y0]=indPoz(W,H);g.w=.6;g.rect(x0,y0,180,36,'#ffffff');g.w=.25;
  for(const[k,x,y,w,h,e,m]of INDIC){const st=x==22;g.rect(x0+(st?0:x),y0+y,st?60:w,h);if(st){g.line(x0+22,y0+y,x0+22,y0+y+h);g.text(e,x0+1.2,y0+y+h/2,2.1,{al:'l'})}else if(e)g.text(e,x0+x+1,y0+y+1.8,1.6,{al:'l'});
    if(fara)continue;const v=valInd(doc,fi,k),b=['firma','titlu','nrdesen','proiect'].includes(k),hh=incape(v,m,w-3,b);g.text(v,st?x0+x+1.5:x0+x+w/2,y0+y+h/2+(e&&!st?1.2:0),hh,{al:st?'l':'c',b})}}
function eticheta(c,doc,o){const d=DEF[c.tip];if(d.faraTag)return null;const b=cutie(c),r=[];
  r.push([c.tag,d.clema?2:2.8,1]);if(!d.clema){const v=valoare(c);if(v)r.push([v,2,0]);if(eMotor3(c)){const k=c.par.cab||cablu(InM(c.par),num(c.par.U,400),num(c.par.cos,.85),num(c.par.Lc,30))?.t;if(k)r.push(['Cablu '+k,2,0])}if(c.desc)c.desc.split('\n').forEach(t=>r.push([t,2,0]));
    if(d.contact&&!d.master&&o.T){const m=o.T[c.tag]?.master[0];if(m&&o.ref!==false)r.push(['('+pozitie(doc,m[0],m[1])+')',1.8,0])}}
  const h=r.reduce((s,t)=>s+t[1]*1.35,0),w=Math.max(...r.map(t=>latText(t[0],t[1],t[2])));
  const oriz=c.r%180!=0;let x,y,al;if(d.clema){x=c.x+1.6;y=c.y-2.6;al='l'}else if(oriz){x=(b[0]+b[2])/2;y=b[1]-h;al='c'}else if(d.motor||d.np>=3&&!d.master){x=b[0]-1;y=c.y-h/2;al='r'}else{x=b[0]-.8;y=c.y-h/2;al='r'}
  x+=c.lx||0;y+=c.ly||0;return{x,y,al,r,bx:[al=='r'?x-w:al=='c'?x-w/2:x,y,al=='r'?x:al=='c'?x+w/2:x+w,y+h]}}
function culoareNet(n,o){return o.cul=='mono'?'#000':o.cul=='func'?n.culF:n.culS}
function deseneazaFir(g,f,n,c,w,mono){g.loc(0,0);g.st(c,w);g.poly(f.p);if(n.pe&&!mono){g.st('#f5d90a',w,[2,2]);g.poly(f.p);g.d=null}}
function deseneazaPlansa(g,doc,fi,o){
  const F=doc.foi[fi],[,W,H]=FORMATE[F.fmt],N=o.N||retele(doc),T=o.T||aparate(doc),B=o.B||borne(doc,T),S=o.sim,mono=o.cul=='mono';o={...o,N,T,B};g.mono=mono;
  deseneazaCadru(g,doc,fi,W,H,o.faraInd);
  const comp=c=>{const d=DEF[c.tip];g.loc(c.x,c.y,c.r,c.m).st(mono||!CULORI_CAT[d.cat]?'#000':CULORI_CAT[d.cat],.35);
    g.toff=d.timp&&!!T[c.tag]?.master.some(m=>m[0].tip=='TOFF');
    let s=null;if(S){const dv=S.dev[c.tag],st=S.st[c.id]||{};s={st,act:d.contact?S.actc(c):['aut','sig','termic','cmd'].includes(d.master)?!!dv?.on:!!st.act,poz:dv?.poz||0,q:!!dv?.q};const mt=d.timp&&S.master[c.tag];if(mt&&['TON','TOFF','TIMP','SCARA'].includes(mt.tip))s.kt=stareT(mt.tip,mt,S.st[mt.id]||{},dv)}
    d.draw(g,c,s)};
  F.comps.filter(c=>DEF[c.tip].zona).forEach(comp);
  for(const f of F.fire){const n=N.L[N.fir.get(f.id)];let c=culoareNet(n,o),w=.45;if(S){const v=S.viu(n.i);if(v)w=.7;else c=n.pe?c:'#b9c0c9'}deseneazaFir(g,f,n,c,w,mono)}
  for(const[k,v]of N.grade[fi])if(v>=3){const[x,y]=k.split(',').map(Number);const f=F.fire.find(f=>peFir(x,y,f));if(f){const n=N.L[N.fir.get(f.id)];g.loc(0,0).st(S&&!S.viu(n.i)&&!n.pe?'#b9c0c9':culoareNet(n,o),.1);g.circle(x,y,.85,g.c)}}
  F.comps.filter(c=>!DEF[c.tip].zona).forEach(comp);
  for(const c of F.comps){const d=DEF[c.tip],e=eticheta(c,doc,o);g.loc(0,0).st(mono?'#000':'#111827',.2);
    if(e){let y=e.y;for(const[t,h,b]of e.r){g.text(t,e.x,y+h*.6,h,{al:e.al,b:!!b});y+=h*1.35}}
    if(!d.surse&&!d.eticheta&&!d.clema){const b=B.get(c.id);g.c=mono?'#000':'#6b7280';d.pins.forEach((p,i)=>{const q=pinPos(c,i),v=pinDir(c,i);if(!v)return;if(v[0])g.text(b[i],q[0]-v[0]*1.5,q[1]-1.4,1.7,{al:v[0]>0?'r':'l'});else g.text(b[i],q[0]+.7,q[1]-v[1]*1.5,1.7,{al:'l'})})}}
  if(o.nr!==false){const seg=F.fire.flatMap(f=>f.p.slice(1).map((q,i)=>[...f.p[i],...q])),cut=F.comps.filter(c=>!DEF[c.tip].zona).map(cutie).concat(F.comps.map(c=>eticheta(c,doc,o)?.bx).filter(Boolean));for(const n of N.L){if(!n.nume)continue;let best=null,bl=0;for(const[f,k]of n.fire)if(k==fi)for(let i=1;i<f.p.length;i++){const a=f.p[i-1],b=f.p[i],l=Math.abs(a[0]-b[0])+Math.abs(a[1]-b[1]);if(l>bl){bl=l;best=[a,b]}}
    if(!best||bl<5)continue;const[a,b]=best,oz=a[1]==b[1],lt=latText(n.nume,1.9,1);let pz=null,bun=1e9;
    for(const t of [.5,.35,.65,.2,.8,.1,.9]){const x=a[0]+(b[0]-a[0])*t,y=a[1]+(b[1]-a[1])*t,q=oz?[x-lt/2-.4,y-2.7,x+lt/2+.4,y-.3]:[x+.4,y-1.2,x+1.2+lt,y+1.2];let k=Math.abs(t-.5);
      for(const s of seg)if(Math.min(s[0],s[2])<q[2]&&Math.max(s[0],s[2])>q[0]&&Math.min(s[1],s[3])<q[3]&&Math.max(s[1],s[3])>q[1])k+=10;for(const s of cut)if(s[0]<q[2]&&s[2]>q[0]&&s[1]<q[3]&&s[3]>q[1])k+=5;if(k<bun){bun=k;pz=[x,y]}}
    g.loc(0,0).st(culoareNet(n,o));oz?g.text(n.nume,pz[0],pz[1]-1.5,1.9,{b:1}):g.text(n.nume,pz[0]+.8,pz[1],1.9,{al:'l',b:1})}}
  // oglinda contactelor sub bobine (referinte incrucisate intre pagini)
  if(o.ref!==false){const[x0,y0]=indPoz(W,H);for(const t in T){const m=T[t].master.find(m=>m[1]==fi&&['bobina','termic','aut'].includes(DEF[m[0].tip].master));if(!m||!T[t].contacte.length)continue;const c=m[0];if(DEF[c.tip].np&&T[t].contacte.length<1)continue;
      const r=T[t].contacte.map(([k,f])=>{const d=DEF[k.tip],b=B.get(k.id);return(d.np?'P ':d.k=='co'?'CO ':d.k.toUpperCase()+' ')+(d.np?'1-'+2*d.np:b[0]+'-'+b[b.length-1])+'  '+pozitie(doc,k,f)});
      if(DEF[c.tip].master!='bobina')continue;const jos=c.x+14>x0?y0-2:H-12,y=jos-r.length*2.7;g.loc(0,0).st(mono?'#000':'#1d4ed8',.2);g.text(t,c.x-8,y-1.6,2.2,{al:'l',b:1});g.line(c.x-8,y,c.x+13,y);g.c=mono?'#000':'#374151';r.forEach((s,i)=>g.text(s,c.x-8,y+1.8+i*2.7,1.8,{al:'l'}))}}
}

// ---------- prelucrarea firelor ----------
function simplif(p){const r=[];for(const q of p){const n=r.length;if(n&&r[n-1][0]==q[0]&&r[n-1][1]==q[1])continue;if(n>1){const a=r[n-2],b=r[n-1];if((a[0]==b[0]&&b[0]==q[0])||(a[1]==b[1]&&b[1]==q[1])){r[n-1]=[...q];if(r[n-1][0]==a[0]&&r[n-1][1]==a[1])r.pop();continue}}r.push([...q])}return r}
function mutaCapat(p,care,dx,dy){if(!care)p.reverse();const n=p.length,a=p[n-2],b=p[n-1],v=a[0]==b[0],B=[b[0]+dx,b[1]+dy];
  if(v&&dx){if(n>2)a[0]+=dx;else{const m=snap((a[1]+B[1])/2);p.splice(1,0,[a[0],m],[B[0],m])}}else if(!v&&dy){if(n>2)a[1]+=dy;else{const m=snap((a[0]+B[0])/2);p.splice(1,0,[m,a[1]],[m,B[1]])}}
  p[p.length-1]=B;if(!care)p.reverse()}
// muta selectia; firele neselectate se intind dupa aparate (raman legate)
function mutaSel(F,sel,dx,dy){if(!dx&&!dy)return;const pini=new Set();F.comps.forEach(c=>{if(sel.has(c.id))DEF[c.tip].pins.forEach((_,i)=>pini.add(pinPos(c,i)+''))});
  const ficsi=new Set();F.comps.forEach(c=>{if(!sel.has(c.id))DEF[c.tip].pins.forEach((_,i)=>ficsi.add(pinPos(c,i)+''))});
  const vechi=F.fire.map(f=>({id:f.id,p:clona(f.p)})),schimb=new Set(),cap=F.fire.map(()=>[0,0]);
  F.fire.forEach((f,i)=>{if(sel.has(f.id)){f.p.forEach(q=>{q[0]+=dx;q[1]+=dy});schimb.add(i);cap[i]=[1,1]}});
  F.fire.forEach((f,i)=>{if(sel.has(f.id))return;const at=capete(f).map(q=>!ficsi.has(q+'')&&(pini.has(q+'')||vechi.some((w,j)=>sel.has(w.id)&&peFir(q[0],q[1],w))));
    if(at[0]&&at[1])f.p.forEach(q=>{q[0]+=dx;q[1]+=dy});else if(at[0])mutaCapat(f.p,0,dx,dy);else if(at[1])mutaCapat(f.p,1,dx,dy);else return;schimb.add(i);cap[i]=at.map(Number)});
  // derivatiile prinse pe un fir care s-a deplasat il urmeaza
  for(let t=0;t<3;t++)F.fire.forEach((f,i)=>[0,1].forEach(e=>{if(cap[i][e])return;const q=capete(vechi[i])[e];if(ficsi.has(q+''))return;const now=capete(f)[e];
    for(const j of schimb){if(j==i||!peFir(q[0],q[1],vechi[j])||peFir(now[0],now[1],F.fire[j]))continue;if([...F.fire.keys()].some(k=>k!=i&&!schimb.has(k)&&peFir(now[0],now[1],F.fire[k])))continue;
      let b=null,bd=1e9;const w=F.fire[j].p;for(let k=1;k<w.length;k++){const A=w[k-1],C=w[k],x=Math.max(Math.min(A[0],C[0]),Math.min(Math.max(A[0],C[0]),now[0])),y=Math.max(Math.min(A[1],C[1]),Math.min(Math.max(A[1],C[1]),now[1])),D=Math.abs(x-now[0])+Math.abs(y-now[1]);if(D<bd){bd=D;b=[x,y]}}
      if(b){mutaCapat(f.p,e,b[0]-now[0],b[1]-now[1]);cap[i][e]=1;schimb.add(i)}break}}));
  F.comps.forEach(c=>{if(sel.has(c.id)){c.x+=dx;c.y+=dy}});F.fire.forEach(f=>f.p=simplif(f.p));F.fire=F.fire.filter(f=>f.p.length>1)}
function mutaSegment(F,f,s,dx,dy){const a=f.p[s-1],b=f.p[s],v=a[0]==b[0];if(v)dy=0;else dx=0;if(!dx&&!dy)return;const n=f.p.length;const A=[a[0]+dx,a[1]+dy],B=[b[0]+dx,b[1]+dy];const inc=s==1,sf=s==n-1;
  const p=[...f.p.slice(0,inc?1:s-1),A,B,...f.p.slice(sf?n-1:s+1)];f.p=simplif(p)}
// aparat pus peste un fir: firul se taie automat intre bornele lui
function insereaza(F,c){let m=0;for(const[a,b]of poliPereche(c).concat(DEF[c.tip].pins.length==2&&!DEF[c.tip].contact&&!DEF[c.tip].np?[[0,1]]:[])){const A=pinPos(c,a),B=pinPos(c,b);
  for(const f of [...F.fire]){const i=peFir(A[0],A[1],f),j=peFir(B[0],B[1],f);if(!i||!j)continue;let s=0;for(let k=1;k<f.p.length;k++)if(peSeg(A[0],A[1],f.p[k-1],f.p[k])&&peSeg(B[0],B[1],f.p[k-1],f.p[k]))s=k;if(!s)continue;
    const p=f.p[s-1],d=q=>Math.abs(q[0]-p[0])+Math.abs(q[1]-p[1]);const[x,y]=d(A)<=d(B)?[A,B]:[B,A];const u=simplif([...f.p.slice(0,s),x]),w=simplif([y,...f.p.slice(s)]);
    F.fire=F.fire.filter(k=>k!=f);for(const z of [u,w])if(z.length>1)F.fire.push({id:idNou(),p:z,...(f.cul?{cul:f.cul}:{})});m++}}return m}
// auto-cablare: borna libera se leaga de borna sau bara din fata ei
function autoLeaga(F,c,max=60){const d=DEF[c.tip];let n=0;d.pins.forEach((_,i)=>{const v=pinDir(c,i);if(!v)return;const P=pinPos(c,i);
  if(F.fire.some(f=>peFir(P[0],P[1],f))||F.comps.some(k=>k!=c&&DEF[k.tip].pins.some((_,j)=>pinPos(k,j)+''==P+'')))return;
  for(let s=PASI;s<=max;s+=PASI){const x=P[0]+v[0]*s,y=P[1]+v[1]*s;let ok=0,stop=0;
    for(const k of F.comps){if(k==c||DEF[k.tip].text||DEF[k.tip].zona)continue;const j=DEF[k.tip].pins.findIndex((_,j)=>{const q=pinPos(k,j);return q[0]==x&&q[1]==y});
      if(j>=0){const w=pinDir(k,j);if(!w||(w[0]==-v[0]&&w[1]==-v[1]))ok=1;else stop=1}else{const b=cutie(k);if(x>b[0]&&x<b[2]&&y>b[1]&&y<b[3])stop=1}}
    if(!ok&&!stop&&F.fire.some(f=>peFir(x,y,f))){if((d.np||0)<3&&!d.motor)ok=1;else stop=1}
    if(ok){F.fire.push({id:idNou(),p:[P,[x,y]]});n++;break}if(stop)break}});return n}
// uneste bucatile de fir care se continua si scoate dublurile
function curata(F){for(const f of F.fire)f.p=simplif(f.p);F.fire=F.fire.filter(f=>f.p.length>1);const pin=new Set();F.comps.forEach(c=>DEF[c.tip].pins.forEach((_,i)=>pin.add(pinPos(c,i)+'')));
  F.fire=F.fire.filter((f,i)=>!F.fire.some((g,j)=>j!=i&&f.p.length==2&&peFir(...f.p[0],g)&&peFir(...f.p[0],g)==peFir(...f.p[1],g)&&(g.p.length>2||j<i||Math.hypot(g.p[0][0]-g.p[1][0],g.p[0][1]-g.p[1][1])>Math.hypot(f.p[0][0]-f.p[1][0],f.p[0][1]-f.p[1][1]))));
  for(let m=1;m;){m=0;sus:for(const a of F.fire)for(const b of F.fire){if(a==b)continue;for(const ea of [0,1])for(const eb of [0,1]){const q=capete(a)[ea];if(q+''!=capete(b)[eb]+''||pin.has(q+''))continue;if(F.fire.some(f=>f!=a&&f!=b&&peFir(q[0],q[1],f)))continue;
    const p=ea?a.p:[...a.p].reverse(),r=eb?[...b.p].reverse():b.p;a.p=simplif([...p,...r]);F.fire=F.fire.filter(f=>f!=b&&f.p.length>1);m=1;break sus}}}}

// ---------- rutare automata (A*): ocoleste aparatele, evita suprapunerile, putine coturi ----------
function ruteaza(F,a,b,da){const[,W,H]=FORMATE[F.fmt],nx=W/PASI|0,ny=H/PASI|0,K=(x,y)=>y*nx+x,bloc=new Uint8Array(nx*ny),ho=new Uint8Array(nx*ny),ve=new Uint8Array(nx*ny),col=new Uint8Array(nx*ny);
  const ax=a[0]/PASI,ay=a[1]/PASI,bx=b[0]/PASI,by=b[1]/PASI;if(ax==bx&&ay==by)return[a,b];
  for(const c of F.comps){const d=DEF[c.tip];if(d.text||d.zona)continue;const q=cutie(c);for(let y=Math.ceil(q[1]/PASI+.01);y*PASI<q[3];y++)for(let x=Math.ceil(q[0]/PASI+.01);x*PASI<q[2];x++)if(x>=0&&y>=0&&x<nx&&y<ny)bloc[K(x,y)]=1;d.pins.forEach((_,i)=>{const p=pinPos(c,i);bloc[K(p[0]/PASI,p[1]/PASI)]=1})}
  for(const f of F.fire){for(let i=1;i<f.p.length;i++){const p=f.p[i-1],q=f.p[i],v=p[0]==q[0];for(let t=Math.min(v?p[1]:p[0],v?q[1]:q[0]);t<=Math.max(v?p[1]:p[0],v?q[1]:q[0]);t+=PASI)(v?ve:ho)[v?K(p[0]/PASI,t/PASI):K(t/PASI,p[1]/PASI)]=1}for(const q of f.p)col[K(q[0]/PASI,q[1]/PASI)]=1}
  const D=[[1,0],[0,1],[-1,0],[0,-1]],g=new Float64Array(nx*ny*4).fill(1e9),de=new Int32Array(nx*ny*4).fill(-1),h=[];
  const push=(f,s)=>{h.push([f,s]);let i=h.length-1;while(i){const p=(i-1)>>1;if(h[p][0]<=h[i][0])break;[h[p],h[i]]=[h[i],h[p]];i=p}};
  const pop=()=>{const r=h[0],u=h.pop();if(h.length){h[0]=u;let i=0;for(;;){let c=2*i+1;if(c>=h.length)break;if(c+1<h.length&&h[c+1][0]<h[c][0])c++;if(h[i][0]<=h[c][0])break;[h[c],h[i]]=[h[i],h[c]];i=c}}return r};
  for(let d=0;d<4;d++){const s=K(ax,ay)*4+d;g[s]=da&&(da[0]!=D[d][0]||da[1]!=D[d][1])?30:0;push(g[s],s)}
  const T=K(bx,by);let fin=-1;while(h.length){const[,s]=pop(),c=s>>2,d=s&3;if(c==T){fin=s;break}const x=c%nx,y=c/nx|0;
    for(let e=0;e<4;e++){if(e==(d+2)%4)continue;const X=x+D[e][0],Y=y+D[e][1];if(X<4||Y<2||X>=nx-1||Y>=ny-1)continue;const k=K(X,Y);let w=1+(e!=d?4:0);if(k!=T){if(bloc[k])w+=300;if(col[k])w+=25;const l=e%2?ve:ho,o=e%2?ho:ve;if(l[k])w+=20;if(o[k])w+=1.5}
      const t=g[s]+w,z=k*4+e;if(t<g[z]){g[z]=t;de[z]=s;push(t+Math.abs(X-bx)+Math.abs(Y-by),z)}}}
  if(fin<0)return simplif([a,[b[0],a[1]],b]);const p=[];for(let s=fin;s>=0;s=de[s]){const c=s>>2;p.push([c%nx*PASI,(c/nx|0)*PASI])}return simplif(p.reverse())}

// ---------- aparate suprapuse: par legate, dar bornele lor nu se ating ----------
const axe=c=>{const p=poliPereche(c);return p.length?p:DEF[c.tip].pins.length==2?[[0,1]]:[]};
const corp=c=>{const d=DEF[c.tip];return !d.text&&!d.zona&&!d.eticheta&&!d.clema};
function pesteEl(a,b){const pa=DEF[a.tip].pins.map((_,i)=>pinPos(a,i)),pb=DEF[b.tip].pins.map((_,i)=>pinPos(b,i)),ax=axe(b),q=cutie(b);
  return pa.some(p=>!pb.some(k=>k[0]==p[0]&&k[1]==p[1])&&(ax.length?ax.some(([i,j])=>peSeg(p[0],p[1],pb[i],pb[j])):p[0]>q[0]&&p[0]<q[2]&&p[1]>q[1]&&p[1]<q[3]))}
const identic=(a,b)=>{const t=c=>DEF[c.tip].pins.map((_,i)=>pinPos(c,i)+'').sort().join(';');return DEF[a.tip].pins.length>1&&t(a)==t(b)};
const suprapus=(F,c)=>corp(c)&&F.comps.find(k=>k!=c&&corp(k)&&(pesteEl(c,k)||pesteEl(k,c)||identic(c,k)))||null;
// cea mai mica deplasare in lungul aparatului care il scoate din suprapunere (bornele ajung cap la cap)
function corecteaza(F,c){const k=suprapus(F,c);if(!k||identic(c,k))return null;const v=c.r%180?[1,0]:[0,1],x=c.x,y=c.y;let gasit=null;
  for(let s=PASI;s<=60&&!gasit;s+=PASI)for(const z of [s,-s]){c.x=x+v[0]*z;c.y=y+v[1]*z;if(!suprapus(F,c)){gasit=[v[0]*z,v[1]*z];break}}c.x=x;c.y=y;if(!gasit)return null;mutaSel(F,new Set([c.id]),...gasit);return k}

// ---------- verificarea schemei ----------
function verifica(doc){const R=[],N=retele(doc),T=aparate(doc);const add=(g,t,c,fi)=>R.push({g,t,c,fi});
  for(const n of N.L){const s=[...n.surse];if(s.length>1&&!(s.length==2&&s.includes('PE')&&(s.includes('N')||s.includes('-')||s.includes('T0'))))add('er',`Surse diferite legate direct: ${s.join(' + ')} (scurtcircuit)`,n.pini[0]?.[0],n.anc[0])}
  doc.foi.forEach((F,fi)=>{const vz=new Set();F.comps.forEach(c=>{if(vz.has(c.id))return;const k=suprapus(F,c);if(!k)return;vz.add(c.id).add(k.id);const n=x=>x.tag||DEF[x.tip].n;add('er',`${n(c)} si ${n(k)} sunt suprapuse: bornele par legate, dar nu se ating`,k,fi);R[R.length-1].rep=identic(c,k)?null:[c.id,k.id]})});
  doc.foi.forEach((F,fi)=>{F.comps.forEach(c=>{const d=DEF[c.tip];d.pins.forEach((p,i)=>{const n=N.L[N.pin.get(c.id+':'+i)];if(n.pini.length<2&&!n.fire.length&&!d.surse&&!d.clema&&!d.optional?.includes(p[0]))add(p[0]=='PE'?'at':'at',`${c.tag||d.n}: borna ${p[0]} nelegata`,c,fi)})
      if(d.eticheta&&N.L[N.pin.get(c.id+':0')].pini.filter(p=>DEF[p[0].tip].eticheta).length<2)add('at',`Eticheta de potential "${c.par.nume}" apare o singura data`,c,fi)});
    for(const f of F.fire)for(const q of capete(f))if(N.grade[fi].get(q+'')==1)add('at',`Capat de fir liber (potential ${N.L[N.fir.get(f.id)].nume})`,{x:q[0],y:q[1]},fi)});
  for(const t in T){const a=T[t];const m=a.master.filter(x=>DEF[x[0].tip].master!='cmd');if(m.length>1)add('er',`${t}: eticheta folosita de ${m.length} aparate de comanda`,m[1][0],m[1][1]);
    if(a.alte.length>1||a.alte.length&&a.master.length)add('er',`${t}: eticheta dubla`,a.alte[0][0],a.alte[0][1]);
    if(a.contacte.length&&!a.master.length)add('er',`${t}: contact fara bobina sau element de comanda`,a.contacte[0][0],a.contacte[0][1]);
    if(m.some(x=>DEF[x[0].tip].cat=='Bobine')&&!a.contacte.length)add('in',`${t}: bobina fara contacte folosite`,m[0][0],m[0][1])}
  // aparate subdimensionate fata de motorul pe care il alimenteaza
  // releu cu intarziere la revenire folosit ca la stea-triunghi (are si contact temporizat NO si NC): comuta imediat, nu temporizeaza la pornire
  for(const t in T){const m=T[t].master.find(x=>x[0].tip=='TOFF');if(!m)continue;const k=T[t].contacte.map(x=>x[0].tip);if(k.includes('TNO')&&k.includes('TNC'))add('at',`${t}: este releu cu intarziere la REVENIRE - contactele temporizate comuta imediat la alimentare. Pentru stea-triunghi / pornire temporizata alegeti in proprietati "Tip releu de timp: intarziere la actionare"`,m[0],m[1])}
  for(const[c,L]of aparatajMotoare(doc)){const I=L.reduce((s,[k,f])=>s+InM(k.par)*f,0);if(['KP3','SIG3','MCB3','MCB4','SEP3','RCD','VFD','SOFT','RT','DISJ'].includes(c.tip)&&num(c.par.In)<I*.95){add('at',`${c.tag}: ${fmt(num(c.par.In))} A este prea mic, ${L.map(x=>x[0].tag).join(' + ')} cere ${fmt(I,1)} A`,c,N.comp.get(c.id)[1]);R[R.length-1].mot=L[0][0]}}
  // releele de supraveghere stau anclansate cand totul este corect
  for(const t in T){const m=T[t].master.find(x=>['RSF','RAS','RTU3','RTU1','RPTC'].includes(x[0].tip)),k=T[t].contacte;if(m&&k.length&&k.every(x=>DEF[x[0].tip].k=='nc'))add('at',`${t}: contactul NC este deschis cand totul e corect; pentru a permite pornirea folositi un contact NO`,k[0][0],k[0][1])}
  if(!N.L.some(n=>n.surse.size))add('er','Schema nu are nicio sursa de alimentare',null,0);
  return R}

// ---------- lista de aparate si lista de conexiuni ----------
function listaAparate(doc){const T=aparate(doc),R=[];for(const t of Object.keys(T).sort((a,b)=>a.localeCompare(b,'ro',{numeric:true}))){const a=T[t],tot=[...a.master,...a.alte],m=tot[0]||a.contacte[0],c=m[0],d=DEF[c.tip];
  const pw=a.contacte.find(x=>DEF[x[0].tip].np)?.[0];let n=d.n,v=valoare(c);if(c.tip=='BOB'&&pw){n='Contactor '+DEF[pw.tip].np+'P';v=`${pw.par.In} A, bobina ${c.par.U} V`}else if(d.master=='cmd'&&a.master.length>1)n=a.master.map(x=>DEF[x[0].tip].n).join(' + ');
  if(c.tip=='TON'||c.tip=='TOFF')v+=`, t=${c.par.t} s`;if(c.tip=='LAMPA')v=c.par.cul+', '+v;if(d.motor&&c.par.cos)v=c.tip=='MD'?`${c.par.P1} / ${c.par.P} kW, ${c.par.U} V, ${c.par.n1} / ${c.par.n} rpm, In=${fmt(InMD1(c.par))} / ${fmt(InM(c.par))} A`:`${c.par.P} kW, ${c.par.U} V, ${c.par.n} rpm, In=${fmt(InM(c.par))} A`+(c.tip=='MRB'?`, rotor ${c.par.U2} V / ${fmt(rbDate(c.par).I2,1)} A`:'');
  const aux=a.contacte.filter(x=>!DEF[x[0].tip].np),q={};aux.forEach(x=>{const k=DEF[x[0].tip].k.toUpperCase();q[k]=(q[k]||0)+1});
  R.push([t,n,v,Object.entries(q).map(([k,z])=>z+k).join(' + ')||'-',c.desc.replace(/\n/g,' '),pozitie(doc,c,m[1])])}return R}
function listaConexiuni(doc){const N=retele(doc),B=borne(doc),R=[];for(const n of N.L){if(!n.fire.length)continue;const p=n.pini.filter(x=>!DEF[x[0].tip].surse&&!DEF[x[0].tip].eticheta).map(x=>(x[0].tag||'?')+(DEF[x[0].tip].clema?'':':'+B.get(x[0].id)[x[1]]));if(p.length)R.push([n.nume,p.join('  -  '),[...new Set(n.fire.map(f=>f[1]+1))].join(', ')])}
  return R.sort((a,b)=>String(a[0]).localeCompare(String(b[0]),'ro',{numeric:true}))}
