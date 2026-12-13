// ---------- simulare: rezolvarea reala a circuitului (fazori la 50 Hz + curent continuu), pe toate paginile ----------
class Sim{
  constructor(doc){this.doc=doc;this.N=retele(doc);this.T=aparate(doc);this.B=borne(doc,this.T);this.t=0;this.st={};this.dev={};this.jurnal=[];this.urme={};this.semn='';this.pas=0;
    this.comps=[...this.N.comp.values()].map(x=>x[0]);this.master={};
    for(const c of this.comps){const d=DEF[c.tip];this.s(c);if(c.tag&&!d.faraTag){this.d(c.tag);if(d.master)this.master[c.tag]=c}}
    for(const c of this.comps)DEF[c.tip].ini?.(this,c);
    // reteaua este dimensionata dupa motoare: la pornirea lor caderea de tensiune ramane sub 5 %
    const ip=this.comps.reduce((s,c)=>s+(c.tip=='M3'||c.tip=='M6'?InM(c.par)*num(c.par.kp,7):0),0);this.gs=Math.max(50,ip/11.5);this.isc=Math.max(2000,1.5*ip);this.nn=this.N.L.length;this.int=new Map();this.rezolva();this.urmareste()}
  s(c){return this.st[c.id]??={}}
  d(t){return this.dev[t]??={on:false,q:false,poz:0}}
  // contact actionat? (contactele temporizate urmeaza iesirea temporizata a releului)
  actc(c){const d=this.dev[c.tag];return!!d&&(DEF[c.tip].timp&&this.master[c.tag]&&DEF[this.master[c.tag].tip].master=='bobina'?d.q:this.master[c.tag]?.tip=='TOFF'&&DEF[c.tip].timp?d.q:d.on)}
  ev(g,t){this.jurnal.push({t:this.t,g,m:t});if(this.jurnal.length>400)this.jurnal.shift();this.onev?.(this.jurnal[this.jurnal.length-1])}
  nod(c,i){return this.N.pin.get(c.id+':'+i)}
  nodInt(c){if(!this.int.has(c.id))this.int.set(c.id,this.nn+this.int.size);return this.int.get(c.id)}
  // ramura intre pinii i si j (j=-1: referinta) cu admitanta y=[g,b]; eac=[re,im], edc = surse in serie
  ram(c,i,j,y,eac,edc,fel,ydc){this.R.push({c,i,j,a:this.nod(c,i),b:j<0?-1:this.nod(c,j),y,eac,edc:edc||0,fel,ydc:ydc??y[0]})}
  ramn(c,i,n,y){this.R.push({c,i,j:null,a:this.nod(c,i),b:n,y,edc:0,ydc:y[0]})}
  trafo(c,n,g){this.TR.push({c,n,g,k:[0,1,2,3].map(i=>this.nod(c,i)),v:[1/n,-1/n,-1,1]})}
  rezolva(){const R0=this.R,T0=this.TR;this.R=[];this.TR=[];for(const c of this.comps)DEF[c.tip].stamp?.(this,c);
    const sm=this.R.map(r=>r.c.id+r.i+r.j+r.y[0].toPrecision(5)+','+r.y[1].toPrecision(5)+r.edc+(r.eac&&r.fel!='sursa'?r.eac.map(v=>v.toPrecision(5))+'f'+r.f:'')).join();if(R0&&sm==this.semn){this.R=R0;this.TR=T0;return}this.semn=sm;
    const n=this.nn+this.int.size;const cc=this.R.some(r=>r.edc);
    this.Vr=new Float64Array(n);this.Vi=new Float64Array(n);this.Vd=new Float64Array(n);
    this._lu(n,false);if(cc)this._lu(n,true);
    // curentii ramurilor si injectia pe pini
    this.I=new Map();const add=(c,i,x,y,z)=>{const k=c.id+':'+i;let q=this.I.get(k);if(!q)this.I.set(k,q=[0,0,0]);q[0]+=x;q[1]+=y;q[2]+=z};
    for(const r of this.R){const e=r.eac||[0,0],u=(r.a>=0?this.Vr[r.a]:0)-(r.b>=0?this.Vr[r.b]:0)-e[0],w=(r.a>=0?this.Vi[r.a]:0)-(r.b>=0?this.Vi[r.b]:0)-e[1];
      r.ir=r.y[0]*u-r.y[1]*w;r.ii=r.y[0]*w+r.y[1]*u;r.id=cc?r.ydc*((r.a>=0?this.Vd[r.a]:0)-(r.b>=0?this.Vd[r.b]:0)-r.edc):0;
      add(r.c,r.i,r.ir,r.ii,r.id);if(r.j!=null&&r.j>=0)add(r.c,r.j,-r.ir,-r.ii,-r.id)}
    for(const t of this.TR){let u=0,w=0;t.k.forEach((k,i)=>{u+=t.v[i]*this.Vr[k];w+=t.v[i]*this.Vi[k]});t.k.forEach((k,i)=>add(t.c,i,t.g*u*t.v[i],t.g*w*t.v[i],0))}
    this._vii();this._curFir=null;if(this.armonici)this.armonici()}
  _lu(n,dc){const A=Array.from({length:n},()=>new Float64Array(n)),B=dc?null:Array.from({length:n},()=>new Float64Array(n)),x=new Float64Array(n),z=new Float64Array(n);
    for(let i=0;i<n;i++)A[i][i]=1e-7;
    for(const r of this.R){const g=dc?r.ydc:r.y[0],b=dc?0:r.y[1],p=r.a,q=r.b;A[p][p]+=g;if(b)B[p][p]+=b;if(q>=0){A[q][q]+=g;A[p][q]-=g;A[q][p]-=g;if(b){B[q][q]+=b;B[p][q]-=b;B[q][p]-=b}}
      if(dc){const i=g*r.edc;x[p]+=i;if(q>=0)x[q]-=i}else if(r.eac){const e=r.eac,u=g*e[0]-b*e[1],w=g*e[1]+b*e[0];x[p]+=u;z[p]+=w;if(q>=0){x[q]-=u;z[q]-=w}}}
    if(!dc)for(const t of this.TR)for(let i=0;i<4;i++)for(let j=0;j<4;j++)A[t.k[i]][t.k[j]]+=t.g*t.v[i]*t.v[j];
    // eliminare Gauss (matrice rara, simetrica, dominant diagonala)
    for(let k=0;k<n;k++){const K=A[k],L=B&&B[k],pr=K[k],pi=L?L[k]:0,m=pr*pr+pi*pi;const nz=[];for(let j=k+1;j<n;j++)if(K[j]||(L&&L[j]))nz.push(j);
      for(const i of nz){const R=A[i],Q=B&&B[i],ar=R[k],ai=Q?Q[k]:0;const fr=(ar*pr+ai*pi)/m,fi=(ai*pr-ar*pi)/m;if(!fr&&!fi)continue;
        for(const j of nz){if(B){R[j]-=fr*K[j]-fi*L[j];Q[j]-=fr*L[j]+fi*K[j]}else R[j]-=fr*K[j]}x[i]-=fr*x[k]-fi*z[k];z[i]-=fr*z[k]+fi*x[k]}}
    for(let k=n-1;k>=0;k--){let a=x[k],b=z[k];for(let j=k+1;j<n;j++){const g=A[k][j],h=B?B[k][j]:0;if(g||h){a-=g*x[j]-h*z[j];b-=g*z[j]+h*x[j]}}const pr=A[k][k],pi=B?B[k][k]:0,m=pr*pr+pi*pi;x[k]=(a*pr+b*pi)/m;z[k]=(b*pr-a*pi)/m}
    if(dc)this.Vd=x;else{this.Vr=x;this.Vi=z}}
  // potentiale aflate sub tensiune: legate de o sursa prin contacte inchise
  _vii(){const s=new Set(),leg={};for(const r of this.R){if(r.fel=='pol'){(leg[r.a]??=[]).push(r.b);(leg[r.b]??=[]).push(r.a)}if(r.fel=='sursa'||r.fel=='vfd'){s.add(r.a);if(r.b>=0)s.add(r.b)}}
    for(const t of this.TR)if(Math.hypot(this.Vr[t.k[0]]-this.Vr[t.k[1]],this.Vi[t.k[0]]-this.Vi[t.k[1]])>1){s.add(t.k[2]);s.add(t.k[3])}
    const q=[...s];while(q.length)for(const b of leg[q.pop()]||[])if(!s.has(b)){s.add(b);q.push(b)}this.V=s;
    this.Fr=new Map();for(const r of this.R)if(r.f){const p=[r.a];this.Fr.set(r.a,r.f);while(p.length)for(const b of leg[p.pop()]||[])if(!this.Fr.has(b)){this.Fr.set(b,r.f);p.push(b)}}}
  // frecventa unui potential: 50 Hz, in afara de iesirea unui convertizor
  fr(n){return this.Fr?.get(n)??50}
  viu(n){return this.V.has(n)}
  dv(a,b){return[(a>=0?this.Vr[a]:0)-(b>=0?this.Vr[b]:0),(a>=0?this.Vi[a]:0)-(b>=0?this.Vi[b]:0)]}
  un(a,b){const q=this.dv(a,b),ac=Math.hypot(...q),dc=Math.abs((a>=0?this.Vd[a]:0)-(b>=0?this.Vd[b]:0));return{ac,dc,t:Math.hypot(ac,dc)}}
  u(c,i,j){return this.un(this.nod(c,i),this.nod(c,j))}
  dcs(c,i,j){return this.Vd[this.nod(c,i)]-this.Vd[this.nod(c,j)]}
  ipin(c,i){return this.I.get(c.id+':'+i)||[0,0,0]}
  imax(c){let m=0;for(let i=0;i<DEF[c.tip].pins.length;i++){const q=this.ipin(c,i);m=Math.max(m,Math.hypot(...q))}return m}
  ir(c,fel){for(const r of this.R)if(r.c==c&&r.fel==fel)return Math.hypot(r.ir,r.ii,r.id);return 0}
  // un pas de timp pentru tot proiectul
  step(dt){for(const t in this.dev){const v=this.dev[t];if(v.lasa&&this.t>=v.lasa-1e-9){v.lasa=0;v.on=false;this.semn=''}}
    for(const c of this.comps)DEF[c.tip].upd?.(this,c,dt);this.t+=dt;this.pas++;this.rezolva();this.urmareste();
    let m=0,k=null;for(const r of this.R)if(r.fel=='sursa'&&!r.edc){const i=Math.hypot(r.ir,r.ii);if(i>m){m=i;k=r}}this.imaxS=m;
    if(m>this.isc){this.sc=(this.sc||0)+1;if(this.sc==1)this.ev('sc',`SCURTCIRCUIT la ${this.N.L[k.a].nume}: ${fmt(m/1000,1)} kA`);if(this.sc==5){this.ev('sc','Scurtcircuitul NU este intrerupt de nicio protectie! Simulare oprita.');this.stop=true}}else this.sc=0}
  urmareste(){for(const t in this.dev){const d=this.dev[t],m=this.master[t];if(!m)continue;const b=DEF[m.tip].master,v=m.tip=='SEL3'?d.poz:(m.tip=='TON'||m.tip=='TOFF')?(d.q?2:d.on?1:0):d.on?1:0,u=this.urme[t]??=[];
      if(!u.length||u[u.length-1][1]!=v){if(u.length)this._ev_dev(t,m,b,v,u[u.length-1][1]);u.push([this.t,v]);if(u.length>600)u.shift()}}
    for(const c of this.comps){const d=DEF[c.tip];if(!(d.motor||['Semnalizare','Sarcini'].includes(d.cat))||!c.tag)continue;const v=this.s(c).act?(this.s(c).w<-.02?-1:1):0,u=this.urme[c.tag]??=[];if(!u.length||u[u.length-1][1]!=v){if(u.length)this.ev('is',c.tag+(d.motor?(v?' porneste '+(v<0?'stanga':'dreapta'):' s-a oprit'):v?' alimentat':' stins / oprit'));u.push([this.t,v]);if(u.length>600)u.shift()}}}
  _ev_dev(t,m,b,v,v0){if(b=='bobina'){if(m.tip=='TON'||m.tip=='TOFF'){if((v==2)!=(v0==2))this.ev('rl',t+(v==2?': contacte temporizate actionate':': contacte temporizate revenite'));else{const T=fmt(num(m.par.t,5),1)+' s';this.ev('rl',t+(m.tip=='TON'?(v?` excitat, incepe temporizarea de ${T} (contactele temporizate comuta dupa ${T})`:' dezexcitat'):(v?' excitat, contactele temporizate comuta imediat':` dezexcitat, incepe temporizarea de ${T} (contactele temporizate revin dupa ${T})`)))}}else if(!['CLIP','VFD','SOFT'].includes(m.tip))this.ev('rl',t+(v?' anclansat':' eliberat')+(this.did?(v?`  →  contactele ${t}: NO se inchid, NC se deschid`:`  →  contactele ${t} revin: NO deschise, NC inchise`):''))}
    else if(b=='cmd')this.ev('cm',t+(m.tip=='SEL3'?' pe pozitia '+v:v?' actionat':' eliberat'));else if(b=='aut')this.ev(v?'cm':'cm',t+(v?' inchis':' deschis'))}
  // actiunea utilizatorului asupra unui aparat (jos = apasare, sus = eliberare)
  actiune(c,jos){const d=DEF[c.tip],v=this.d(c.tag),s=this.s(c),m=this.master[c.tag];
    if(d.reset){if(jos)d.reset(this,c);return}
    if(d.click=='mom'){if(jos){v.on=true;v.lasa=0;v.t0=this.t}else if(this.t-v.t0<.12){v.lasa=v.t0+.12;return}else v.on=false}else if(!jos)return;else if(d.click=='sel3')v.poz=[1,2,0][v.poz||0];
    else if(d.click=='tog'){v.on=!v.on;s.decl=0;s.th=0;this.sc=0;this.stop=false}
    else if(d.contact&&!m){v.on=v.q=!v.on}else return;
    this.rezolva();this.urmareste()}
  // curentul prin fiecare portiune de fir (arbore pe punctele retelei), pentru animatie si cleste ampermetric
  curenti(fi){const cf=this._curFir??={};if(cf[fi])return cf[fi];const F=this.doc.foi[fi],pe=[];const inj=new Map();
    F.comps.forEach(c=>DEF[c.tip].pins.forEach((_,i)=>{const q=this.ipin(c,i),k=pinPos(c,i)+'';const z=inj.get(k)||[0,0,0,0];z[0]-=q[0];z[1]-=q[1];z[2]-=q[2];if(DEF[c.tip].eticheta)z[3]=1;inj.set(k,z)}));
    const puncte=[...new Set([...inj.keys(),...F.fire.flatMap(f=>capete(f).map(String))])].map(k=>k.split(',').map(Number));
    const gr={};F.fire.forEach(f=>{const net=this.N.fir.get(f.id);for(let i=1;i<f.p.length;i++){const a=f.p[i-1],b=f.p[i];const p=[a,...puncte.filter(q=>peSeg(q[0],q[1],a,b)&&q+''!=a+''&&q+''!=b+''),b].sort((u,v)=>(Math.abs(u[0]-a[0])+Math.abs(u[1]-a[1]))-(Math.abs(v[0]-a[0])+Math.abs(v[1]-a[1])));
      for(let j=1;j<p.length;j++){const e={a:p[j-1],b:p[j],net,i:[0,0,0]};pe.push(e);(gr[e.a+'']??=[]).push([e,e.b+'',1]);(gr[e.b+'']??=[]).push([e,e.a+'',-1])}}});
    const viz=new Set();const start=[...inj.keys()].filter(k=>inj.get(k)[3]).concat(Object.keys(gr));
    for(const r of start){if(viz.has(r)||!gr[r])continue;const ord=[],st=[r];viz.add(r);const par={};while(st.length){const u=st.pop();ord.push(u);for(const[e,v,sg]of gr[u]||[])if(!viz.has(v)){viz.add(v);par[v]=[e,u,sg];st.push(v)}}
      const sum={};for(let i=ord.length-1;i>0;i--){const v=ord[i],q=inj.get(v)||[0,0,0],s=sum[v]??=[0,0,0];for(let k=0;k<3;k++)s[k]+=q[k];const[e,u,sg]=par[v];e.i=s.map(x=>-sg*x);const w=sum[u]??=[0,0,0];for(let k=0;k<3;k++)w[k]+=s[k]}}
    for(const e of pe){e.I=Math.hypot(...e.i);const pa=e.i[0]*this.Vr[e.net]+e.i[1]*this.Vi[e.net]+e.i[2]*this.Vd[e.net];e.s=pa>=0?1:-1}
    return cf[fi]=pe}
}
