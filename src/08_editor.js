// ---------- editorul ----------
const E={doc:docNou(),fi:0,sel:new Set(),z:3,ox:20,oy:20,un:'sel',cul:'succ',nr:true,ref:true,autoc:true,actm:true,toate:false,grila:true,sim:null,vit:1,undo:[],redo:[],mod:false,fir:null,pune:null,jos:null,mas:[],m:[0,0]};
const FO=()=>E.doc.foi[E.fi];
let cv,cx,_murd=true;const redes=()=>{_murd=true};
let _cache=null;const date_=()=>_cache||(_cache={N:retele(E.doc),T:aparate(E.doc),B:null},_cache.B=borne(E.doc,_cache.T),_cache);
// asezarea paginilor: una singura sau toate, in grila care umple cel mai bine fereastra
const grila=()=>{const n=E.doc.foi.length,w=Math.max(...E.doc.foi.map(f=>FORMATE[f.fmt][1]))+25,h=Math.max(...E.doc.foi.map(f=>FORMATE[f.fmt][2]))+25;let b=1,bz=0;for(let c=1;c<=n;c++){const z=Math.min(cv.clientWidth/(c*w),cv.clientHeight/(Math.ceil(n/c)*h));if(z>bz*1.02){bz=z;b=c}}return{c:b,w,h}};
const offs=i=>{if(!E.toate)return[0,0];const g=grila();return[i%g.c*g.w,(i/g.c|0)*g.h]};
const local=(w,i)=>{const o=offs(i);return[w[0]-o[0],w[1]-o[1]]};
const foaieLa=w=>{if(!E.toate)return E.fi;const g=grila(),i=Math.max(0,Math.min(g.c-1,Math.floor((w[0]+12)/g.w)))+g.c*Math.max(0,Math.floor((w[1]+12)/g.h));return i<E.doc.foi.length?i:E.fi};
const lume=e=>{const r=cv.getBoundingClientRect();return[(e.clientX-r.left-E.ox)/E.z,(e.clientY-r.top-E.oy)/E.z]};
// istoric: starea dinaintea fiecarei modificari
const stare=()=>JSON.stringify(E.doc);
function pas(){E.undo.push(stare());if(E.undo.length>200)E.undo.shift();E.redo=[]}
function gata(){_cache=null;E.mod=true;redes();salveazaAuto();window.actualizeaza?.()}
function modif(f){pas();f();gata()}
function inapoi(a,b){if(E.sim||!a.length)return;b.push(stare());E.doc=JSON.parse(a.pop());E.fi=Math.min(E.fi,E.doc.foi.length-1);E.sel.clear();E.fir=E.mag=null;gata();window.refaFoi?.()}

// ---------- randare ----------
function randare(){const w=cv.clientWidth,h=cv.clientHeight,d=devicePixelRatio||1;if(cv.width!=w*d||cv.height!=h*d){cv.width=w*d;cv.height=h*d}
  cx.setTransform(d,0,0,d,0,0);cx.fillStyle='#39465a';cx.fillRect(0,0,w,h);const D=E.sim?{N:E.sim.N,T:E.sim.T,B:E.sim.B}:date_();
  for(let i=0;i<E.doc.foi.length;i++){if(!E.toate&&i!=E.fi)continue;const[,W,H]=FORMATE[E.doc.foi[i].fmt],of=offs(i);const X=E.ox+of[0]*E.z,Y=E.oy+of[1]*E.z;if(X>w||X+W*E.z<0||Y>h||Y+H*E.z<0)continue;
    cx.setTransform(d*E.z,0,0,d*E.z,d*X,d*Y);cx.shadowColor='#0008';cx.shadowBlur=14;cx.fillStyle='#fff';cx.fillRect(0,0,W,H);cx.shadowBlur=0;
    if(E.toate&&i==E.fi){cx.strokeStyle='#f59e0b';cx.lineWidth=2.5/E.z;cx.setLineDash([]);cx.strokeRect(0,0,W,H)}
    if(E.toate){cx.fillStyle='#fff';cx.font='bold 9px SchemaFont';cx.textAlign='left';cx.textBaseline='alphabetic';cx.fillText((i+1)+'. '+E.doc.foi[i].nume,0,-4)}
    if(E.grila&&!E.sim&&E.z>1.6){cx.fillStyle='#c3ccd6';const s=.8/E.z;for(let x=25;x<W-10;x+=PASI)for(let y=15;y<H-10;y+=PASI)cx.fillRect(x-s/2,y-s/2,s,s)}
    if(i==E.fi)sub(i,D);
    const g=new GCanvas(cx);deseneazaPlansa(g,E.doc,i,{cul:E.cul,nr:E.nr,ref:E.ref,sim:E.sim,...D});
    if(E.sim){flux(i);if(E.did)didactic(i)}if(i==E.fi)peste(i)}
}
// evidentierea potentialului de sub mouse si a selectiei (dedesubtul desenului)
function sub(i,D){const F=E.doc.foi[i];cx.setLineDash([]);cx.lineCap='round';
  if(E.hnet!=null){cx.strokeStyle='#fde04799';cx.lineWidth=3;for(const f of F.fire)if(D.N.fir.get(f.id)==E.hnet)linie(f.p)}
  cx.strokeStyle='#60a5fa88';cx.lineWidth=2.6;for(const f of F.fire)if(E.sel.has(f.id))linie(f.p);
  for(const c of F.comps)if(E.sel.has(c.id)){const b=cutie(c);cx.fillStyle='#3b82f622';cx.strokeStyle='#3b82f6';cx.lineWidth=.3;cx.beginPath();cx.roundRect(b[0]-1.5,b[1]-1.5,b[2]-b[0]+3,b[3]-b[1]+3,1.5);cx.fill();cx.stroke()}}
const linie=p=>{cx.beginPath();p.forEach((q,i)=>i?cx.lineTo(...q):cx.moveTo(...q));cx.stroke()};
function flux(i){cx.lineCap='round';const t=performance.now()/1000;for(const e of E.sim.curenti(i)){if(e.I<.002)continue;const v=Math.min(26,9+5*Math.log10(1+e.I*10));cx.strokeStyle=E.did?'#fff7c2':'#ffffffd0';cx.lineWidth=E.did?Math.min(.95,.42+.14*Math.log10(1+e.I*10)):.38;cx.setLineDash([.01,3]);cx.lineDashOffset=-e.s*((t*v)%3);linie([e.a,e.b])}cx.setLineDash([]);cx.lineDashOffset=0}
function peste(i){const F=FO();cx.setLineDash([]);
  if(!E.sim){const N=date_().N;for(const c of F.comps)DEF[c.tip].pins.forEach((_,k)=>{const n=N.L[N.pin.get(c.id+':'+k)];if(n.pini.length<2&&!n.fire.length){const q=pinPos(c,k);cx.strokeStyle='#ef4444';cx.lineWidth=.25;cx.beginPath();cx.arc(q[0],q[1],.9,0,7);cx.stroke()}})}
  if(E.fir){const p=traseu();cx.strokeStyle='#f97316';cx.lineWidth=.7;linie(p);cx.fillStyle='#f97316';const q=p[p.length-1];cx.beginPath();cx.arc(q[0],q[1],1,0,7);cx.fill()}
  if(E.pune){const g=new GCanvas(cx);cx.globalAlpha=.65;for(const c of E.pune.comps){g.loc(c.x,c.y,c.r,c.m).st(CULORI_CAT[DEF[c.tip].cat],.35);DEF[c.tip].draw(g,c,null)}g.loc(0,0).st('#555',.4);for(const f of E.pune.fire)g.poly(f.p);cx.globalAlpha=1;
    // linii de aliniere cu aparatele existente
    if(E.pune.comps.length==1){const c=E.pune.comps[0];cx.strokeStyle='#06b6d4';cx.lineWidth=.2;cx.setLineDash([1.5,1]);const a=F.comps.filter(k=>!DEF[k.tip].text&&!DEF[k.tip].zona);const v=a.filter(k=>k.x==c.x),o=a.filter(k=>k.y==c.y);if(v.length)linie([[c.x,Math.min(c.y,...v.map(k=>k.y))],[c.x,Math.max(c.y,...v.map(k=>k.y))]]);if(o.length)linie([[Math.min(c.x,...o.map(k=>k.x)),c.y],[Math.max(c.x,...o.map(k=>k.x)),c.y]]);cx.setLineDash([])}}
  if(!E.sim){const D=date_();D.sup??=E.doc.foi.map(f=>f.comps.filter(c=>suprapus(f,c)).map(c=>c.id));for(const c of F.comps)if(D.sup[i]?.includes(c.id)){const b=cutie(c);cx.strokeStyle='#dc2626';cx.fillStyle='#dc262622';cx.lineWidth=.5;cx.beginPath();cx.rect(b[0],b[1],b[2]-b[0],b[3]-b[1]);cx.fill();cx.stroke()}}
  if(E.un=='mag'&&!E.sim)desenMag();
  if(E.hpin&&!E.sim&&!E.pune&&E.un!='mag'){cx.strokeStyle='#f97316';cx.lineWidth=.5;cx.beginPath();cx.arc(...E.hpin,1.5,0,7);cx.stroke()}
  if(E.jos?.fel=='cadru'){const a=E.jos.p,b=E.m;cx.strokeStyle='#3b82f6';cx.fillStyle='#3b82f61c';cx.lineWidth=.25;cx.beginPath();cx.rect(a[0],a[1],b[0]-a[0],b[1]-a[1]);cx.fill();cx.stroke()}
  E.mas.forEach((q,k)=>{if(q.fi!=i)return;cx.fillStyle=k?'#1f2937':'#dc2626';cx.beginPath();cx.arc(q.x,q.y,1.3,0,7);cx.fill();cx.font='bold 3px SchemaFont';cx.textAlign='left';cx.fillText(k?'COM':'V',q.x+2,q.y-1)})}

// ---------- ce se afla sub mouse ----------
function pinLa(F,x,y,r=1.8){let b=null,d=r;for(const c of F.comps)for(let i=0;i<DEF[c.tip].pins.length;i++){const q=pinPos(c,i),k=Math.hypot(q[0]-x,q[1]-y);if(k<d){d=k;b={c,i,q}}}return b}
function compLa(F,x,y){let b=null;for(const c of F.comps){const q=cutie(c),m=DEF[c.tip].clema?.5:0;if(DEF[c.tip].zona){const pe=(Math.abs(x-q[0])<1.5||Math.abs(x-q[2])<1.5)&&y>q[1]-1&&y<q[3]+1||(Math.abs(y-q[1])<1.5||Math.abs(y-q[3])<1.5)&&x>q[0]-1&&x<q[2]+1;if(pe&&!b)b=c;continue}if(x>=q[0]-m&&x<=q[2]+m&&y>=q[1]-m&&y<=q[3]+m)b=c}return b}
function firLa(F,x,y,r=1.4){let b=null,d=r;for(const f of F.fire)for(let i=1;i<f.p.length;i++){const[a,c]=[f.p[i-1],f.p[i]];const X=Math.max(Math.min(a[0],c[0]),Math.min(Math.max(a[0],c[0]),x)),Y=Math.max(Math.min(a[1],c[1]),Math.min(Math.max(a[1],c[1]),y)),k=Math.hypot(X-x,Y-y);if(k<d){d=k;b={f,s:i,q:[X,Y]}}}return b}
function etLa(F,x,y){for(const c of F.comps){const e=eticheta(c,E.doc,{T:date_().T,ref:E.ref});if(e&&x>=e.bx[0]-.3&&x<=e.bx[2]+.3&&y>=e.bx[1]&&y<=e.bx[3])return c}return null}

// ---------- desenarea firelor ----------
const tinta=()=>{const F=FO(),[x,y]=E.m,p=pinLa(F,x,y,2.6);if(p)return{q:p.q,fin:1};const q=[snap(x),snap(y)];return{q,fin:F.fire.some(f=>peFir(q[0],q[1],f))}};
function traseu(){const a=E.fir.p,u=a[a.length-1],{q}=tinta();if(u[0]==q[0]&&u[1]==q[1])return[...a];const r=E.fir.shift?(E.fir.vert?[u,[u[0],q[1]],q]:[u,[q[0],u[1]],q]):ruteaza(FO(),u,q,a.length==1?E.fir.dir:null);return simplif([...a.slice(0,-1),...r])}
function clicFir(){if(!E.fir){const F=FO(),p=pinLa(F,...E.m,2.6),q=p?p.q:[snap(E.m[0]),snap(E.m[1])];E.fir={p:[q],dir:p?pinDir(p.c,p.i):null};redes();return}
  const t=tinta(),p=traseu();const u=E.fir.p[E.fir.p.length-1];if(t.fin&&(t.q[0]!=u[0]||t.q[1]!=u[1])||(t.q[0]==u[0]&&t.q[1]==u[1]))gataFir(p);else E.fir.p=p;redes()}
function gataFir(p){E.fir=null;p=simplif(p);if(p.length>1)modif(()=>{FO().fire.push({id:idNou(),p});curata(FO())});redes()}

// ---------- plasare ----------
function alege(tip){if(E.sim)opresteSim();const c=compNou(tip,snap(E.m[0]),snap(E.m[1]));E.un='sel';E.fir=E.mag=null;E.sel.clear();E.pune={comps:[c],fire:[],nou:1};window.actualizeaza?.();redes();cv.focus()}
function mutaPune(x,y){const P=E.pune;const a=P.comps[0]?[P.comps[0].x,P.comps[0].y]:P.fire[0].p[0];const dx=snap(x)-a[0],dy=snap(y)-a[1];P.comps.forEach(c=>{c.x+=dx;c.y+=dy});P.fire.forEach(f=>f.p.forEach(q=>{q[0]+=dx;q[1]+=dy}))}
function rotPune(m){const P=E.pune;const[X,Y]=P.comps[0]?[P.comps[0].x,P.comps[0].y]:P.fire[0].p[0];roteste(P.comps,P.fire,X,Y,m)}
function roteste(comps,fire,X,Y,m){const t=(x,y)=>m?[2*X-x,y]:[X-(y-Y),Y+(x-X)];comps.forEach(c=>{[c.x,c.y]=t(c.x,c.y);if(DEF[c.tip].text)return;if(m){c.m=c.m?0:1;c.r=(360-c.r)%360}else c.r=(c.r+90)%360;c.lx=c.ly=0});fire.forEach(f=>f.p=f.p.map(q=>t(...q)))}
// aparat lasat peste altul: se aseaza singur cap la cap
function dreg(F,c){const n=x=>x.tag||DEF[x.tip].n,k=corecteaza(F,c);if(k)window.toast?.(`${n(c)} era suprapus cu ${n(k)}: l-am asezat cap la cap`,'ok');else{const s=suprapus(F,c);if(s)window.toast?.(`${n(c)} este suprapus cu ${n(s)}. Mutati-l.`,'er')}}
function corecteazaTot(x){modif(()=>{const F=E.doc.foi[x.fi];for(const id of [...x.rep].reverse()){const c=F.comps.find(k=>k.id==id);if(c&&suprapus(F,c)&&corecteaza(F,c))break}curata(F)});const F=E.doc.foi[x.fi],s=F.comps.find(k=>k.id==x.rep[1]);aratta(s,x.fi);window.toast?.(x.rep.some(i=>suprapus(F,F.comps.find(k=>k.id==i)))?'Nu am gasit loc liber: mutati aparatul cu mouse-ul.':'Corectat: bornele se ating acum.','ok')}
function lasaPune(){const P=E.pune,F=FO();if(P.comps.length==1&&F.comps.some(k=>corp(P.comps[0])&&identic(P.comps[0],k)))return window.toast?.('Aici exista deja un aparat.','er');modif(()=>{const ids=[];for(const c of P.comps){const k=clona(c);k.id=idNou();if(P.nou){k.tag=tagNou(E.doc,k.tip);if(DEF[k.tip].contact&&!DEF[k.tip].master&&!aparate(E.doc)[k.tag]?.master.length){}}
      else if(P.copie&&DEF[k.tip].master||P.copie&&!DEF[k.tip].contact){const t=P.harta[k.tag]??=tagNou(E.doc,k.tip);k.tag=DEF[k.tip].faraTag?'':t}else if(P.copie&&P.harta[k.tag])k.tag=P.harta[k.tag];
      F.comps.push(k);ids.push(k);if(DEF[k.tip].master&&DEF[k.tip].master!='cmd')E.doc._ultim=k.tag}
    for(const f of P.fire)F.fire.push({...clona(f),id:idNou()});if(P.comps.length==1&&!P.fire.length){const k=ids[0];dreg(F,k);if(!insereaza(F,k)&&E.autoc)autoLeaga(F,k)}curata(F);E.sel=new Set(ids.map(k=>k.id))});
  if(!P.nou){E.pune=null}window.actualizeaza?.()}
function copiaza(){const F=FO(),c=F.comps.filter(k=>E.sel.has(k.id)),f=F.fire.filter(k=>E.sel.has(k.id));if(c.length||f.length)E.clip=clona({comps:c,fire:f})}
function lipeste(){if(!E.clip||E.sim)return;const c=clona(E.clip);c.comps.sort((a,b)=>(DEF[b.tip].master?1:0)-(DEF[a.tip].master?1:0));E.pune={...c,copie:1,harta:{}};mutaPune(...E.m);E.sel.clear();redes()}
function sterge(){if(E.sim||!E.sel.size)return;modif(()=>{const F=FO();F.comps=F.comps.filter(c=>!E.sel.has(c.id));F.fire=F.fire.filter(f=>!E.sel.has(f.id));E.sel.clear();curata(F)})}

// ---------- mouse ----------
function initMouse(){
  cv.addEventListener('pointerdown',e=>{if(_txt){e.preventDefault();inchideText();cv.focus();return}cv.focus();ascundeMeniu();let w=lume(e);if(e.button==1||(e.button==0&&E.spatiu)||(e.button==2&&!E.sim)){E.jos={fel:'pan',x:e.clientX,y:e.clientY,ox:E.ox,oy:E.oy,b:e.button};cv.setPointerCapture(e.pointerId);return}
    const fi=foaieLa(w);if(fi!=E.fi&&!E.pune&&!E.fir&&!E.mag){E.fi=fi;E.sel.clear();window.refaFoi?.()}w=local(w,E.fi);E.m=w;const F=FO();cv.setPointerCapture(e.pointerId);
    if(E.sim)return josSim(e,F,w);if(e.button)return;
    if(E.un=='text'){e.preventDefault();const c=compLa(F,...w);return scrieText(c&&DEF[c.tip].text?c:null,...w)}
    if(E.pune){mutaPune(...w);return lasaPune()}if(E.un=='mag')return clicMag(e);if(E.un=='fir'||E.fir){E.jos={fel:'fir',x:e.clientX,y:e.clientY};if(!E.fir)clicFir();else clicFir();return}
    const p=pinLa(F,...w);if(p&&!e.shiftKey){clicFir();E.jos={fel:'fir',x:e.clientX,y:e.clientY};return}
    const et=etLa(F,...w),c=compLa(F,...w);if(et&&!c){E.sel=new Set([et.id]);pas();E.jos={fel:'et',c:et,p:w,lx:et.lx||0,ly:et.ly||0};window.actualizeaza?.();redes();return}
    const f=!c&&firLa(F,...w),id=c?.id||f?.f?.id;
    if(id){if(e.shiftKey||e.ctrlKey){E.sel.has(id)?E.sel.delete(id):E.sel.add(id)}else if(!E.sel.has(id))E.sel=new Set([id]);E.jos={fel:'muta',p:w,org:clona({comps:F.comps,fire:F.fire}),st:stare(),seg:f&&E.sel.size==1?f.s:0,fid:f?.f?.id}}
    else{if(!e.shiftKey)E.sel.clear();E.jos={fel:'cadru',p:w}}window.actualizeaza?.();redes()});
  cv.addEventListener('pointermove',e=>{const j=E.jos;if(j?.fel=='pan'){E.ox=j.ox+e.clientX-j.x;E.oy=j.oy+e.clientY-j.y;if(Math.hypot(e.clientX-j.x,e.clientY-j.y)>4)j.mis=1;redes();return}
    let w=lume(e);const fi=j?E.fi:foaieLa(w);const W=local(w,fi);
    if(E.mag){E.m=local(w,E.fi);redes();return}
    if(fi!=E.fi&&!j){if(E.pune||E.fir&&0){E.fi=fi;window.refaFoi?.()}else{E.hnet=null;E.hpin=null;info(fi,W,e);return}}
    E.m=W;const F=FO();if(E.pune){mutaPune(...W);redes();return}if(E.fir){E.fir.shift=e.shiftKey;redes();return}
    if(j?.fel=='muta'){const dx=snap(W[0]-j.p[0]),dy=snap(W[1]-j.p[1]);if(dx==j.dx&&dy==j.dy||(!dx&&!dy&&!j.mis))return;j.dx=dx;j.dy=dy;j.mis=1;const o=clona(j.org);F.comps=o.comps;F.fire=o.fire;
      if(j.seg){const f=F.fire.find(k=>k.id==j.fid);const T=new Map();F.fire.forEach(k=>capete(k).forEach((q,i)=>T.set(k.id+i,[...q])));const a=clona(f.p[j.seg-1]),b=clona(f.p[j.seg]),v=a[0]==b[0];mutaSegment(F,f,j.seg,dx,dy);
        // derivatiile de pe segmentul mutat il urmeaza
        for(const k of F.fire)if(k!=f)[0,1].forEach(i=>{const q=T.get(k.id+i);if(peSeg(q[0],q[1],a,b)&&!(q+''==a+''||q+''==b+'')&&!pinLa(F,q[0],q[1],.1))mutaCapat(k.p,i,v?dx:0,v?0:dy)});F.fire.forEach(k=>k.p=simplif(k.p));F.fire=F.fire.filter(k=>k.p.length>1)}
      else mutaSel(F,E.sel,dx,dy);_cache=null;redes();return}
    if(j?.fel=='et'){j.c.lx=+(j.lx+W[0]-j.p[0]).toFixed(1);j.c.ly=+(j.ly+W[1]-j.p[1]).toFixed(1);j.mis=1;redes();return}if(j?.fel=='cadru'){redes();return}
    info(fi,W,e)});
  cv.addEventListener('pointerup',e=>{const j=E.jos;E.jos=null;if(!j)return;const F=FO();
    if(j.fel=='pan'){if(j.b==2&&!j.mis){if(E.mag)opresteMag();else if(E.fir||E.pune)esc();else meniu(e)}return}
    if(j.fel=='sim'){if(j.c&&!j.tine)E.sim?.actiune(j.c,false);redes();return}
    if(j.fel=='mag'){if(E.mag&&Math.hypot(e.clientX-j.x,e.clientY-j.y)>12){E.m=local(lume(e),E.fi);if(traseuMag().B)gataMag()}return}
    if(j.fel=='fir'){if(E.fir&&Math.hypot(e.clientX-j.x,e.clientY-j.y)>12){const t=tinta();t.fin?gataFir(traseu()):0}return}
    if(j.fel=='muta'&&j.mis){E.undo.push(j.st);E.redo=[];if(E.sel.size==1){const c=F.comps.find(k=>E.sel.has(k.id));if(c){dreg(F,c);const N=retele(E.doc);if(DEF[c.tip].pins.every((_,i)=>N.L[N.pin.get(c.id+':'+i)].pini.length<2||1)&&!F.fire.some(f=>capete(f).some(q=>DEF[c.tip].pins.some((_,i)=>pinPos(c,i)+''==q+''))))if(!insereaza(F,c)&&E.autoc)autoLeaga(F,c)}}curata(F);gata()}
    if(j.fel=='et'){if(!j.mis)E.undo.pop();else gata()}
    if(j.fel=='cadru'){const[a,b]=[j.p,E.m],x1=Math.min(a[0],b[0]),x2=Math.max(a[0],b[0]),y1=Math.min(a[1],b[1]),y2=Math.max(a[1],b[1]);if(x2-x1>1||y2-y1>1){const tot=b[0]>=a[0];for(const c of F.comps){const q=cutie(c);if(tot?q[0]>=x1&&q[2]<=x2&&q[1]>=y1&&q[3]<=y2:q[2]>=x1&&q[0]<=x2&&q[3]>=y1&&q[1]<=y2)E.sel.add(c.id)}for(const f of F.fire){const i=q=>q[0]>=x1&&q[0]<=x2&&q[1]>=y1&&q[1]<=y2;if(tot?f.p.every(i):f.p.some(i))E.sel.add(f.id)}}window.actualizeaza?.()}
    redes()});
  cv.addEventListener('dblclick',e=>{let w=lume(e);w=local(w,E.fi);if(E.sim||E.un=='mag')return;if(E.fir)return gataFir(traseu());const[,W,H]=FORMATE[FO().fmt],[x,y]=indPoz(W,H);if(w[0]>x&&w[1]>y&&w[0]<x+180&&w[1]<y+36)return dlgIndicator();const c=compLa(FO(),...w);if(c&&DEF[c.tip].text)return scrieText(c);if(c){E.fir=null;const i=$('#prop input,#prop textarea');i?.focus();i?.select?.()}});
  cv.addEventListener('wheel',e=>{e.preventDefault();inchideText();const r=cv.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,k=Math.exp(-e.deltaY*.0015),z=Math.max(.4,Math.min(16,E.z*k));E.ox=x-(x-E.ox)*z/E.z;E.oy=y-(y-E.oy)*z/E.z;E.z=z;redes();window.statZoom?.()},{passive:false});
  cv.addEventListener('contextmenu',e=>e.preventDefault());
}
function incadreaza(){const w=cv.clientWidth,h=cv.clientHeight;let W,H;if(E.toate){const g=grila();W=g.c*g.w-25;H=Math.ceil(E.doc.foi.length/g.c)*g.h-25}else[,W,H]=FORMATE[FO().fmt];E.z=Math.min((w-24)/W,(h-(E.toate?56:24))/H);E.ox=(w-W*E.z)/2;E.oy=(h-H*E.z)/2+(E.toate?8:0);redes();window.statZoom?.()}
function aratta(c,fi){if(!c)return;E.fi=fi;window.refaFoi?.();E.z=Math.max(E.z,4);E.ox=cv.clientWidth/2-(c.x+offs(fi)[0])*E.z;E.oy=cv.clientHeight/2-(c.y+offs(fi)[1])*E.z;if(c.id&&!E.sim)E.sel=new Set([c.id]);window.actualizeaza?.();redes()}
function esc(){if(E.mag)E.mag=null;else if(E.fir)E.fir=null;else if(E.pune)E.pune=null;else if(E.un!='sel')E.un='sel';else{E.sel.clear();E.mas=[]}window.actualizeaza?.();redes()}

// ---------- simulare: interactiune ----------
function josSim(e,F,w){const c=compLa(F,...w);
  if(E.un=='masura'){const p=pinLa(F,...w,2.5),f=firLa(F,...w,2);const N=E.sim.N;const n=p?N.pin.get(p.c.id+':'+p.i):f?N.fir.get(f.f.id):null;if(n==null)return;const q=p?p.q:f.q;if(E.mas.length>1)E.mas=[];E.mas.push({n,x:q[0],y:q[1],fi:E.fi});window.panouSim?.();redes();return}
  if(e.button==2){if(c)meniuSim(e,c);return}
  if(!c){E.jos={fel:'pan',x:e.clientX,y:e.clientY,ox:E.ox,oy:E.oy,b:0};return}
  const d=DEF[c.tip],mom=d.click=='mom';if(mom&&E.sim.dev[c.tag].on){E.sim.actiune(c,false);return}E.sim.actiune(c,true);E.jos={fel:'sim',c,tine:!mom||e.ctrlKey};redes()}
function pornesteSim(){if(E.sim)return;const er=verifica(E.doc).filter(x=>x.g!='in');if(er.length)window.toast?.(`Atentie: ${er[0].t}`+(er.length>1?` (si inca ${er.length-1}, vezi Verificare)`:''),'er');E.sel.clear();E.fir=E.pune=E.mag=null;E.hpin=null;E.sim=new Sim(E.doc);E.sim.did=E.did;E.sim.onev=()=>E.evn=1;E.pauza=false;E.tu=performance.now();E.un='sel';E.mas=[];window.modSim?.();redes()}
function opresteSim(){if(!E.sim)return;E.sim=null;E.mas=[];if(E.un=='masura')E.un='sel';window.modSim?.();redes()}
let _acc=0,_pan=0;
function bucla(t){if(E.sim){let dt=Math.min(.1,(t-E.tu)/1000);E.tu=t;if(!E.pauza&&!E.sim.stop){_acc+=dt*E.vit;const h=E.vit>4?.05:.02;let n=0;const t0=performance.now();while(_acc>=h&&n++<200&&performance.now()-t0<24){E.sim.step(h);_acc-=h;if(E.sim.stop)break}if(_acc>1)_acc=0}if(t-_pan>120){_pan=t;window.panouSim?.()}_murd=true}
  if(_murd){_murd=false;randare()}requestAnimationFrame(bucla)}
