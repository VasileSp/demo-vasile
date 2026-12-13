// ---------- magistrala: mai multe conductoare trase odata pe acelasi traseu ----------
// un grup = {fel:'pin'|'fir', L:[{q,nume,c,i}|{k,nume,a,b}], d:directia de iesire (pin) , v:orientarea firelor (fir)}
E.mag=null;E.mnr=0;E.mpas=5;E.minv=false;
const NUME_FIX=['L1','L2','L3','N','PE','+','-'];
function grupPini(c,i){const d=pinDir(c,i);if(!d)return null;const L=DEF[c.tip].pins.map((p,k)=>({q:pinPos(c,k),nume:p[0],c,i:k})).filter(x=>pinDir(c,x.i)+''==d+''&&(d[0]?x.q[0]==pinPos(c,i)[0]:x.q[1]==pinPos(c,i)[1]));return{fel:'pin',d,L,c}}
function grupFire(F,N,x,y){const f0=firLa(F,x,y,2.6);if(!f0)return null;const a0=f0.f.p[f0.s-1],b0=f0.f.p[f0.s],v=a0[0]==b0[0],t=snap(v?y:x),S=[];
  for(const f of F.fire)for(let i=1;i<f.p.length;i++){const a=f.p[i-1],b=f.p[i];if((a[0]==b[0])!=v)continue;const m=v?1:0,lo=Math.min(a[m],b[m]),hi=Math.max(a[m],b[m]);if(t<lo||t>hi)continue;const n=N.fir.get(f.id),k=a[1-m];if(!S.some(s=>s.k==k))S.push({k,a:lo,b:hi,n,nume:N.L[n].nume})}
  S.sort((p,q)=>p.k-q.k);let i=S.findIndex(s=>s.k==(v?a0[0]:a0[1])),s=i,e=i;if(i<0)return null;while(s>0&&S[s].k-S[s-1].k<=10)s--;while(e<S.length-1&&S[e+1].k-S[e].k<=10)e++;
  const L=[];for(const q of S.slice(s,e+1))if(!L.some(z=>z.n==q.n))L.push(q);return{fel:'fir',v,t,L:ordFaze(N,L)}}
// un fascicul care a cotit are fazele in ordine inversa pe plansa: se revine la ordinea L1 L2 L3 (ordinea potentialelor)
const ordFaze=(N,L)=>{if(L.length<2)return L;const a=N.L[L[0].n].anc,b=N.L[L[L.length-1].n].anc,ia=NUME_FIX.indexOf(L[0].nume),ib=NUME_FIX.indexOf(L[L.length-1].nume);const inv=ia>=0&&ib>=0?ia>ib:a[0]-b[0]||a[1]-b[1]||a[2]-b[2];return (inv===true||inv>0)?[...L].reverse():L};
// capetele libere ale unor fire paralele: magistrala se poate continua de acolo
function grupCapete(F,N,fi,x,y){const G=N.grade[fi],L=[];let b=null,bd=2.8;for(const f of F.fire)for(const e of [0,1]){const p=e?[...f.p].reverse():f.p,q=p[0];if(G.get(q+'')!=1)continue;const d=[Math.sign(q[0]-p[1][0]),Math.sign(q[1]-p[1][1])],n=N.fir.get(f.id),z={q,d,n,nume:N.L[n].nume},h=Math.hypot(q[0]-x,q[1]-y);L.push(z);if(h<bd){bd=h;b=z}}
  if(!b)return null;const m=b.d[0]?1:0,A=L.filter(z=>z.d+''==b.d+''&&z.q[1-m]==b.q[1-m]).sort((p,q)=>p.q[m]-q.q[m]);let s=A.indexOf(b),e=s;while(s>0&&A[s].q[m]-A[s-1].q[m]<=10)s--;while(e<A.length-1&&A[e+1].q[m]-A[e].q[m]<=10)e++;return{fel:'pin',d:b.d,L:ordFaze(N,A.slice(s,e+1))}}
function grupLa(F,N,x,y){const k=grupCapete(F,N,E.doc.foi.indexOf(F),x,y);if(k&&k.L.length>1)return k;const p=pinLa(F,x,y,2.8);if(p){const g=grupPini(p.c,p.i);if(g)return g}return grupFire(F,N,x,y)}
// perechile de conductoare: acelasi nume cu acelasi nume (N la N), restul in ordinea bornelor
function perechi(A,B,nr,inv){let a=[...A.L],b=[...B.L];const R=[];for(const n of NUME_FIX){const i=a.findIndex(x=>x.nume==n),j=b.findIndex(x=>x.nume==n);if(i>=0&&j>=0){R.push([a[i],b[j]]);a.splice(i,1);b.splice(j,1)}}
  if(a.length>b.length)a=a.filter(x=>!['N','PE'].includes(x.nume)).concat(a.filter(x=>['N','PE'].includes(x.nume)));if(b.length>a.length)b=b.filter(x=>!['N','PE'].includes(x.nume)).concat(b.filter(x=>['N','PE'].includes(x.nume)));
  for(let i=0;i<Math.min(a.length,b.length);i++)R.push([a[i],b[i]]);R.sort((p,q)=>A.L.indexOf(p[0])-A.L.indexOf(q[0]));if(nr)R.length=Math.min(R.length,nr);
  if(inv){const f=R.filter(p=>!['N','PE'].includes(p[0].nume)),d=f.map(p=>p[1]).reverse();f.forEach((p,i)=>p[1]=d[i])}return R}
const obst=F=>{const pin=[],cap=[],seg=[];F.comps.forEach(c=>DEF[c.tip].pins.forEach((_,i)=>pin.push(pinPos(c,i))));F.fire.forEach(f=>{capete(f).forEach(q=>cap.push(q));for(let i=1;i<f.p.length;i++)seg.push([f.p[i-1],f.p[i]])});return{cut:F.comps.filter(corp).map(cutie),pct:[...pin,...cap],seg}};
// din traseul conductorului din mijloc face toate conductoarele; alege ordinea cu cele mai putine incrucisari
// sg = partea pe care se aseaza conductoarele pe fiecare portiune; portiunile fixate de utilizator o pastreaza
function fascicul(O,lead,A,B,PR,pas,fix){lead=simplif(lead);const n=lead.length-1,N=PR.length,nf=fix?.sg?.length||0,of=PR.map((p,i)=>fix?fix.ord.indexOf(p[0])-fix.m:i-((N-1)>>1));if(n<1)return null;const S=[];for(let j=0;j<n;j++){const v=lead[j][0]==lead[j+1][0];S.push({v,c:v?lead[j][0]:lead[j][1]})}
  const f0=A.fel=='pin',fn=B?.fel=='pin';if(f0&&S[0].v!=!!A.d[1])return null;if(!f0&&S[0].v==A.v)return null;if(B&&(fn?S[n-1].v!=!!B.d[1]:S[n-1].v==B.v))return null;
  const lib=[];for(let j=0;j<n;j++)if(j>=nf&&!(j==0&&f0)&&!(j==n-1&&fn))lib.push(j);let best=null;
  for(let k=0;k<1<<Math.min(6,lib.length);k++){const sg=S.map((_,j)=>j<nf?fix.sg[j]:k>>lib.indexOf(j)&1&&lib.includes(j)?-1:1);const co=(j,i)=>{if(j==0&&f0)return PR[i][0].q[S[0].v?0:1];if(j==n-1&&fn)return PR[i][1].q[S[j].v?0:1];return S[j].c+sg[j]*of[i]*pas};
    let cost=n*2,ok=true;const W=[];
    for(let i=0;i<N&&ok;i++){const p=[];p.push(f0?PR[i][0].q:S[0].v?[co(0,i),PR[i][0].k]:[PR[i][0].k,co(0,i)]);for(let j=1;j<n;j++)p.push(S[j].v?[co(j,i),co(j-1,i)]:[co(j-1,i),co(j,i)]);
      if(fn)p.push(PR[i][1].q);else if(B)p.push(S[n-1].v?[co(n-1,i),PR[i][1].k]:[PR[i][1].k,co(n-1,i)]);else p.push(S[n-1].v?[co(n-1,i),lead[n][1]]:[lead[n][0],co(n-1,i)]);
      for(let j=1;j<p.length;j++)if(p[j][0]!=p[j-1][0]&&p[j][1]!=p[j-1][1])ok=false;if(!ok)break;
      const sens=(a,b,d)=>Math.sign(b[0]-a[0])*d[0]+Math.sign(b[1]-a[1])*d[1]>0;if(f0&&!sens(p[0],p[1],A.d)||fn&&!sens(p[p.length-1],p[p.length-2],B.d)){ok=false;break}
      if(!f0){const z=p[0][A.v?1:0];if(z<PR[i][0].a||z>PR[i][0].b){ok=false;break}}if(B&&!fn){const z=p[p.length-1][B.v?1:0];if(z<PR[i][1].a||z>PR[i][1].b){ok=false;break}}W.push(p)}
    if(!ok)continue;let rau=false;
    for(let i=0;i<N;i++){const p=W[i],e0=p[0]+'',e1=p[p.length-1]+'';for(let j=1;j<p.length;j++){const a=p[j-1],b=p[j],x1=Math.min(a[0],b[0]),x2=Math.max(a[0],b[0]),y1=Math.min(a[1],b[1]),y2=Math.max(a[1],b[1]),v=x1==x2;cost+=(x2-x1+y2-y1)*.02;
        for(const q of O.cut)if(x1<q[2]&&x2>q[0]&&y1<q[3]&&y2>q[1])cost+=60;
        for(const q of O.pct)if(q[0]>=x1&&q[0]<=x2&&q[1]>=y1&&q[1]<=y2&&q+''!=e0&&q+''!=e1){cost+=200;rau=true}
        for(const[s,t]of O.seg){const u=s[0]==t[0];if(u==v){if(v?s[0]==x1&&Math.min(s[1],t[1])<y2&&Math.max(s[1],t[1])>y1:s[1]==y1&&Math.min(s[0],t[0])<x2&&Math.max(s[0],t[0])>x1)cost+=40}else if(v?Math.min(s[0],t[0])<x1&&Math.max(s[0],t[0])>x1&&s[1]>y1&&s[1]<y2:Math.min(s[1],t[1])<y1&&Math.max(s[1],t[1])>y1&&s[0]>x1&&s[0]<x2)cost+=.5}
        for(let h=0;h<N;h++){if(h==i)continue;const w=W[h];for(const q of [w[0],w[w.length-1]])if(peSeg(q[0],q[1],a,b)){cost+=300;rau=true}if(h>i)for(let g=1;g<w.length;g++){const s=w[g-1],t=w[g],u=s[0]==t[0];if(u==v){if(v?s[0]==x1&&Math.min(s[1],t[1])<=y2&&Math.max(s[1],t[1])>=y1:s[1]==y1&&Math.min(s[0],t[0])<=x2&&Math.max(s[0],t[0])>=x1){cost+=300;rau=true}}else if(v?Math.min(s[0],t[0])<=x1&&Math.max(s[0],t[0])>=x1&&s[1]>=y1&&s[1]<=y2:Math.min(s[1],t[1])<=y1&&Math.max(s[1],t[1])>=y1&&s[0]>=x1&&s[0]<=x2)cost+=3}}}}
    if(!best||cost<best.cost)best={W,cost,rau,sg,lead}}
  return best}
// propuneri de traseu intre doua puncte, pornind si sosind pe directii date
function* trasee(P,vP,Q,vQ,larg){const x=(v,m)=>v?1:0,ga=(a,b,e)=>{const r=[];for(let t=Math.min(a,b)-e;t<=Math.max(a,b)+e;t+=PASI)r.push(t);return r};
  if(vP==vQ){const k=vP?1:0;if(P[1-k]==Q[1-k])yield[P,Q];for(const m of ga(P[k],Q[k],40))yield vP?[P,[P[0],m],[Q[0],m],Q]:[P,[m,P[1]],[m,Q[1]],Q];
    if(larg)for(const a of [-40,-25,-15,15,25,40])for(const b of [-40,-25,-15,15,25,40])for(let m=Math.min(P[1-k],Q[1-k])-50;m<=Math.max(P[1-k],Q[1-k])+50;m+=10)yield vP?[P,[P[0],P[1]+a],[m,P[1]+a],[m,Q[1]+b],[Q[0],Q[1]+b],Q]:[P,[P[0]+a,P[1]],[P[0]+a,m],[Q[0]+b,m],[Q[0]+b,Q[1]],Q]}
  else{yield vP?[P,[P[0],Q[1]],Q]:[P,[Q[0],P[1]],Q];if(larg)for(const a of [-40,-25,-15,15,25,40])for(const b of [-40,-25,-15,15,25,40])yield vP?[P,[P[0],P[1]+a],[Q[0]+b,P[1]+a],[Q[0]+b,Q[1]],Q]:[P,[P[0]+a,P[1]],[P[0]+a,Q[1]+b],[Q[0],Q[1]+b],Q]}}
// punctul din mijloc al unui grup, pentru perechile alese
const mijloc=(g,L,t)=>{const x=L[(L.length-1)>>1];return g.fel=='pin'?x.q:g.v?[x.k,t??g.t]:[t??g.t,x.k]};
// calculeaza magistrala de la grupul A, prin punctele fixate, la grupul B (sau la punctul liber q)
// via = traseul deja fixat prin clicuri (al conductorului din mijloc), sg = asezarea lui
function calcMag(F,A,via,B,q,o,sg){const O=obst(F),pas=o.pas;let PR=B?perechi(A,B,o.nr,o.inv):A.L.slice(0,o.nr||99).map(x=>[x,null]);if(!PR.length)return null;const ord=A.L.slice(0,o.nr||99),fx=via.length?{sg,ord,m:(ord.length-1)>>1}:null;const P=mijloc(A,via.length?ord:PR.map(p=>p[0])),vA=A.fel=='pin'?!!A.d[1]:!A.v;let best=null;
  const intors=l=>{const p=l.filter((q,i)=>!i||q+''!=l[i-1]+'');for(let i=2;i<p.length;i++)if((p[i][0]-p[i-1][0])*(p[i-1][0]-p[i-2][0])+(p[i][1]-p[i-1][1])*(p[i-1][1]-p[i-2][1])<0)return true;return false};
  const proba=l=>{if(intors(l))return;const r=fascicul(O,l,A,B,PR,pas,fx);if(r&&(!best||r.cost<best.cost)){best=r;best.PR=PR}};
  const fix=via.map(p=>[...p]);if(fix.length&&fix[0]+''==P+'')fix.shift();const st=[P,...fix],u=st[st.length-1];
  if(!B){if(!fix.length)for(const l of trasee(P,vA,q,!vA,0))proba(l);if(!fix.length)for(const l of trasee(P,vA,q,vA,0))if(l.length<4||!best)proba(l);
    if(fix.length&&q+''==u+'')proba(st);else if(fix.length)for(const c of [[u[0],q[1]],[q[0],u[1]]])proba([...st,c,q]);return best}
  const Q=mijloc(B,PR.map(p=>p[1])),vB=B.fel=='pin'?!!B.d[1]:!B.v;
  for(const larg of [0,1]){for(const v of fix.length?[true,false]:[vA])for(const l of trasee(u,v,Q,vB,larg))proba([...st.slice(0,-1),...l]);if(best&&!best.rau&&best.cost<60)break}return best}

// ---- interactiunea ----
const optMag=()=>({nr:E.mnr,pas:E.mpas,inv:E.minv});
let _mk='',_mv=null;
function traseuMag(){const F=FO(),N=date_().N,M=E.mag,q=[snap(E.m[0]),snap(E.m[1])];const k=[E.m.map(v=>Math.round(v)),M.via.join(';'),E.mag.sg,E.mnr,E.mpas,E.minv,E.fi].join('|');if(k==_mk&&_mv?.N==N&&_mv.M==M)return _mv;
  let B=grupLa(F,N,...E.m);if(B&&(B.fel=='pin'&&M.A.fel=='pin'&&(B.c?B.c==M.A.c&&B.d+''==M.A.d+'':B.L.some(x=>M.A.L.some(y=>y.n==x.n)))||B.fel=='fir'&&B.L.some(x=>M.A.fel=='fir'?M.A.L.some(y=>y.n==x.n):M.A.L.some(y=>(y.n??N.pin.get(y.c.id+':'+y.i))==x.n))))B=null;
  const r=calcMag(F,M.A,M.via,B,q,optMag(),M.sg);_mk=k;return _mv={r,B,q,N,M}}
function clicMag(e){const F=FO(),N=date_().N;if(!E.mag){const A=grupLa(F,N,...E.m);if(!A)return toast('Porniti de pe o borna sau de pe un fir al grupului.');if(A.L.length<2)return toast('Aici este un singur conductor. Folositi unealta Fir.');E.mag={A,via:[]};E.jos={fel:'mag',x:e.clientX,y:e.clientY};redes();return}
  const t=traseuMag(),u=E.mag.via.at(-1);if(t.B)return gataMag();if(u&&u+''==t.q+'')return opresteMag();
  // clic in gol: traseul se opreste exact aici si nu se mai misca; urmatoarea portiune porneste din acest punct
  if(!t.r)return toast('Magistrala nu poate ajunge acolo. Alegeti alt punct.','er');if(t.r.rau)return toast('Traseul ar atinge alte borne sau fire. Alegeti alt traseu.','er');E.mag.via=t.r.lead;E.mag.sg=t.r.sg;redes()}
// incheie magistrala la ultimul punct fixat (dublu clic, clic dreapta, Enter)
function opresteMag(){const M=E.mag;if(!M)return;if(!M.via.length)return esc();gataMag({B:null,r:calcMag(FO(),M.A,M.via,null,M.via.at(-1),optMag(),M.sg)})}
function gataMag(t=traseuMag()){if(!t.r)return toast('Nu am gasit traseu. Fixati un punct intermediar cu un clic.','er');if(t.r.rau)return toast('Traseul ar atinge alte borne sau fire. Alegeti alt traseu.','er');const F=FO(),A=E.mag.A,n=t.r.W.length;let pe=0;
  modif(()=>{for(const p of t.r.W)F.fire.push({id:idNou(),p:simplif(p)});
    // PE al motorului, aflat pe alta latura, se leaga si el daca sursa are PE
    if(t.B?.c&&!E.mnr){const a=A.L.find(x=>x.nume=='PE'&&!t.r.PR.some(p=>p[0]==x)),i=DEF[t.B.c.tip].pins.findIndex(p=>p[0]=='PE');if(a&&a.q&&i>=0&&!t.B.L.some(x=>x.i==i)&&!F.fire.some(f=>peFir(...pinPos(t.B.c,i),f)))F.fire.push({id:idNou(),p:ruteaza(F,a.q,pinPos(t.B.c,i),A.d)}),pe=1}curata(F)});
  E.mag=null;toast(`Magistrala: ${n} conductoare trase${pe?' + PE':''}`,'ok');redes()}
function unealtaMag(){E.pune=E.fir=E.mag=null;E.un=E.un=='mag'?'sel':'mag';E.sel.clear();actualizeaza();redes()}
function desenMag(){const F=FO(),N=date_().N,pct=g=>{cx.strokeStyle='#f97316';cx.lineWidth=.6;for(const x of g.L){const q=g.fel=='pin'?x.q:g.v?[x.k,g.t]:[g.t,x.k];cx.beginPath();cx.arc(q[0],q[1],1.5,0,7);cx.stroke()}};
  if(!E.mag){const g=grupLa(F,N,...E.m);if(g&&g.L.length>1)pct(E.mnr?{...g,L:g.L.slice(0,E.mnr)}:g);return}
  const t=traseuMag(),M=E.mag;if(t.B)pct(t.B);
  // portiunea oprita prin clic ramane plina, continuarea este punctata
  if(M.via.length){const f=calcMag(F,M.A,M.via,null,M.via.at(-1),optMag(),M.sg);if(f)f.W.forEach((p,i)=>{cx.strokeStyle=CUL_STD[f.PR[i][0].nume]||PALETA[i%PALETA.length];cx.lineWidth=1;linie(p);const q=p[p.length-1];cx.fillStyle=cx.strokeStyle;cx.fillRect(q[0]-.9,q[1]-.9,1.8,1.8)});cx.setLineDash([1.6,1.2])}
  if(!t.r){cx.setLineDash([]);return}t.r.W.forEach((p,i)=>{const x=t.r.PR[i][0];cx.strokeStyle=t.r.rau?'#dc2626':CUL_STD[x.nume]||PALETA[i%PALETA.length];cx.lineWidth=.8;linie(p);if(t.B){const q=p[p.length-1];cx.fillStyle=cx.strokeStyle;cx.beginPath();cx.arc(q[0],q[1],1,0,7);cx.fill()}});cx.setLineDash([])}
function panouMag(){const ch=f=>v=>{f(v);redes()};return[el('h3',{textContent:'Magistrala'}),el('p',{className:'nota',textContent:'1. Clic pe o borna sau pe un fir al grupului. 2. Clic in gol: magistrala se opreste acolo; mai departe continua din acel punct. 3. Clic pe borna sau pe firele de destinatie. Dublu clic, clic dreapta sau Enter: se termina la ultimul punct. Esc renunta. Din capetele libere se poate continua oricand.'}),
  camp('Conductoare',alegeL([[0,'Toate din grup'],[2,'2'],[3,'3 (L1 L2 L3)'],[4,'4 (cu N)'],[5,'5 (cu N si PE)']],E.mnr,ch(v=>E.mnr=+v))),camp('Distanta intre conductoare',alegeL([[5,'5 mm'],[10,'10 mm']],E.mpas,ch(v=>E.mpas=+v))),
  el('label',{className:'bif'},el('input',{type:'checkbox',id:'minv',checked:E.minv,onchange:e=>{E.minv=e.target.checked;redes()}}),'Inverseaza fazele la sosire (X)')]}
